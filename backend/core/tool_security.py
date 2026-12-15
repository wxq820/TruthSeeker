"""
工具安全与参数治理（C6）。

三层防护：
  1. 权限分级 — read_only / mutating / dangerous
  2. 参数白名单 — 长度、字符、URL scheme、数值范围
  3. 危险操作拦截 — dangerous 直接拒绝 + 日志审计

参数校验结果记入 SecurityStats，可计算「参数正确率」指标。
"""

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

logger = logging.getLogger("truthseeker.tool_security")


class PermissionLevel(str, Enum):
    READ_ONLY = "read_only"     # 直接执行
    MUTATING = "mutating"       # 需用户确认
    DANGEROUS = "dangerous"     # 直接拒绝


class DecisionAction(str, Enum):
    ALLOW = "allow"
    REQUIRE_CONFIRM = "require_confirm"
    DENY = "deny"


@dataclass
class SecurityDecision:
    action: DecisionAction
    reason: str = ""
    violations: List[str] = field(default_factory=list)

    @property
    def allowed(self) -> bool:
        return self.action == DecisionAction.ALLOW


@dataclass
class ValidationStats:
    """参数正确率统计（C6 指标落点）。"""

    passed: int = 0
    blocked: int = 0
    block_reasons: Dict[str, int] = field(default_factory=dict)

    def record(self, decision: SecurityDecision) -> None:
        if decision.allowed or decision.action == DecisionAction.REQUIRE_CONFIRM:
            self.passed += 1
        else:
            self.blocked += 1
            key = decision.reason or "blocked"
            self.block_reasons[key] = self.block_reasons.get(key, 0) + 1

    @property
    def total(self) -> int:
        return self.passed + self.blocked

    @property
    def accuracy(self) -> float:
        """参数正确率；无校验时返回 1.0。"""
        return self.passed / self.total if self.total else 1.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "blocked": self.blocked,
            "total": self.total,
            "accuracy": round(self.accuracy, 4),
            "block_reasons": dict(self.block_reasons),
        }


@dataclass
class ParamRule:
    """单个参数的白名单规则。"""

    type: Optional[str] = None           # string/number/integer/boolean
    max_length: Optional[int] = None
    min_length: Optional[int] = None
    allowed_scheme: Optional[list[str]] = None  # URL 参数
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    pattern: Optional[str] = None        # 正则（如仅允许安全字符）


# 常见工具参数的默认白名单
DEFAULT_PARAM_RULES: Dict[str, ParamRule] = {
    "query": ParamRule(
        type="string",
        min_length=1,
        max_length=500,
        pattern=r"^[\w\u4e00-\u9fff\s.,:;!?'\"()\[\]{}/@#$%^&*+=~`|\\-]+$",
    ),
    "url": ParamRule(
        type="string",
        allowed_scheme=["http", "https"],
        max_length=2000,
    ),
    "top_k": ParamRule(type="integer", min_value=1, max_value=50),
    "message": ParamRule(type="string", min_length=1, max_length=2000),
}

# 工具权限声明（默认 read_only；未在表中的工具也按 read_only，但可显式声明覆盖）
DEFAULT_PERMISSIONS: Dict[str, PermissionLevel] = {
    "ping": PermissionLevel.READ_ONLY,
    "web_search": PermissionLevel.READ_ONLY,
    "kb_search": PermissionLevel.READ_ONLY,
    # 示例写操作/危险操作（本阶段不接真实实现，仅验证安全层行为）
    "write_file": PermissionLevel.MUTATING,
    "send_http_request": PermissionLevel.MUTATING,
    "delete_file": PermissionLevel.DANGEROUS,
    "execute_shell": PermissionLevel.DANGEROUS,
}


class ToolSecurityPolicy:
    """工具安全策略：权限判定 + 参数白名单校验 + 统计。"""

    def __init__(
        self,
        permissions: Optional[Dict[str, PermissionLevel]] = None,
        param_rules: Optional[Dict[str, ParamRule]] = None,
    ) -> None:
        self.permissions = {**DEFAULT_PERMISSIONS, **(permissions or {})}
        self.param_rules = {**DEFAULT_PARAM_RULES, **(param_rules or {})}
        self.stats = ValidationStats()

    def permission_of(self, tool_name: str) -> PermissionLevel:
        return self.permissions.get(tool_name, PermissionLevel.READ_ONLY)

    def check(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> SecurityDecision:
        """返回安全决策；不做任何执行，交给调用方处理。"""
        level = self.permission_of(tool_name)

        # 危险操作直接拒绝 + 审计日志
        if level == PermissionLevel.DANGEROUS:
            logger.warning(
                "SECURITY AUDIT: dangerous tool denied: tool=%s args=%s",
                tool_name,
                _safe_args(arguments),
            )
            decision = SecurityDecision(
                DecisionAction.DENY,
                reason="dangerous_tool_denied",
                violations=[f"tool {tool_name!r} is classified as dangerous"],
            )
            self.stats.record(decision)
            return decision

        violations = self.validate_params(tool_name, arguments)
        if violations:
            logger.warning(
                "SECURITY AUDIT: param validation failed: tool=%s violations=%s",
                tool_name,
                violations,
            )
            decision = SecurityDecision(
                DecisionAction.DENY,
                reason="param_validation_failed",
                violations=violations,
            )
            self.stats.record(decision)
            return decision

        decision = SecurityDecision(
            DecisionAction.REQUIRE_CONFIRM if level == PermissionLevel.MUTATING
            else DecisionAction.ALLOW
        )
        self.stats.record(decision)
        return decision

    def validate_params(self, tool_name: str, arguments: Dict[str, Any]) -> List[str]:
        """按参数名白名单校验；返回违规说明列表（空表示通过）。"""
        violations: List[str] = []
        for key, value in arguments.items():
            rule = self.param_rules.get(key)
            if rule is None:
                # 未在白名单中的参数：拒绝（防模型塞入意外参数）
                violations.append(f"unexpected parameter: {key!r}")
                continue
            violations.extend(_validate_one(key, value, rule))
        return violations


def _validate_one(key: str, value: Any, rule: ParamRule) -> List[str]:
    problems: List[str] = []

    type_map = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
    }
    expected = type_map.get(rule.type or "")
    if expected and not isinstance(value, expected):
        problems.append(f"{key}: expected {rule.type}, got {type(value).__name__}")
        return problems  # 类型错误时后续校验无意义
    if rule.type in ("number", "integer") and isinstance(value, bool):
        problems.append(f"{key}: bool is not a valid {rule.type}")
        return problems

    if isinstance(value, str):
        if rule.min_length is not None and len(value) < rule.min_length:
            problems.append(f"{key}: shorter than {rule.min_length}")
        if rule.max_length is not None and len(value) > rule.max_length:
            problems.append(f"{key}: longer than {rule.max_length}")
        if rule.pattern and not re.match(rule.pattern, value):
            problems.append(f"{key}: contains disallowed characters")
        if rule.allowed_scheme:
            scheme = urlparse(value).scheme.lower()
            if scheme not in rule.allowed_scheme:
                problems.append(f"{key}: scheme {scheme!r} not allowed")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if rule.min_value is not None and value < rule.min_value:
            problems.append(f"{key}: below minimum {rule.min_value}")
        if rule.max_value is not None and value > rule.max_value:
            problems.append(f"{key}: above maximum {rule.max_value}")

    return problems


def _safe_args(arguments: Dict[str, Any]) -> str:
    """审计日志中避免打印完整敏感参数。"""
    return str({k: (str(v)[:50] + "..." if len(str(v)) > 50 else v) for k, v in arguments.items()})
