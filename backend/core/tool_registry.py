"""
工具注册中心：注册工具、参数校验、同步/并发分发、安全治理（C6）。

工具 processor 是一个 async callable：async def handler(arguments) -> Any。
本模块只做抽象层的分发，不关心工具来自 MCP、本地函数还是 HTTP。

C6: call() 前先经 ToolSecurityPolicy 判定；mutating 工具通过异步
confirmation_hook 等待用户确认（默认拒绝，安全默认）。
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.tool_security import PermissionLevel, ToolSecurityPolicy
from core.tool_spec import ToolSpec

logger = logging.getLogger("truthseeker.tools.registry")

ToolHandler = Callable[[Dict[str, Any]], Awaitable[Any]]
# C6: (tool_name, arguments, call_id) -> 是否批准
ConfirmationHook = Callable[[str, Dict[str, Any], Optional[str]], Awaitable[bool]]


async def _deny_confirmation(tool_name: str, arguments: Dict[str, Any], call_id: Optional[str]) -> bool:
    """默认拒绝 mutating 工具（安全默认；接入 UI 后由上层覆盖）。"""
    logger.warning("Mutating tool %s denied (no confirmation hook)", tool_name)
    return False


class ToolValidationError(ValueError):
    """工具参数校验失败。"""


@dataclass
class ToolCallRequest:
    """一次工具调用请求。"""

    tool_name: str
    arguments: Dict[str, Any]
    call_id: Optional[str] = None


@dataclass
class ToolCallResult:
    """一次工具调用结果。"""

    call_id: Optional[str]
    tool_name: str
    result: Any = None
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        return self.error is None


@dataclass
class _RegisteredTool:
    spec: ToolSpec
    handler: ToolHandler


class ToolRegistry:
    """工具注册表。"""

    def __init__(
        self,
        policy: Optional[ToolSecurityPolicy] = None,
        confirmation_hook: Optional[ConfirmationHook] = None,
    ) -> None:
        self._tools: Dict[str, _RegisteredTool] = {}
        self.policy = policy or ToolSecurityPolicy()
        self.confirmation_hook = confirmation_hook or _deny_confirmation

    def register(self, spec: ToolSpec, handler: ToolHandler) -> None:
        """注册一个工具；同名工具会被覆盖。"""
        if not spec.name:
            raise ValueError("tool name must not be empty")
        if not callable(handler):
            raise TypeError(f"handler for {spec.name!r} must be callable")
        self._tools[spec.name] = _RegisteredTool(spec=spec, handler=handler)
        # C6: 让策略知道工具声明的权限级别
        try:
            self.policy.permissions[spec.name] = PermissionLevel(spec.permission)
        except ValueError as exc:
            raise ValueError(f"invalid permission for {spec.name!r}: {spec.permission}") from exc
        logger.debug("Registered tool: %s (permission=%s)", spec.name, spec.permission)

    def unregister(self, name: str) -> bool:
        """注销工具；返回是否原先存在。"""
        return self._tools.pop(name, None) is not None

    def list_specs(self) -> List[ToolSpec]:
        """列出所有已注册工具的统一描述。"""
        return [entry.spec for entry in self._tools.values()]

    def get_spec(self, name: str) -> Optional[ToolSpec]:
        """查询单个工具描述。"""
        entry = self._tools.get(name)
        return entry.spec if entry else None

    def has(self, name: str) -> bool:
        return name in self._tools

    def has_any(self) -> bool:
        """是否注册了至少一个工具（C4 收敛兜底判断用）。"""
        return bool(self._tools)

    def validate(self, name: str, arguments: Dict[str, Any]) -> None:
        """按工具的 JSON Schema 做基础参数校验。

        只校验 required 字段与类型，不引入 jsonschema 依赖。
        """
        entry = self._tools.get(name)
        if entry is None:
            raise ToolValidationError(f"Unknown tool: {name}")
        if not isinstance(arguments, dict):
            raise ToolValidationError(f"Arguments for {name!r} must be a dict")

        schema = entry.spec.parameters or {}
        properties = schema.get("properties", {}) or {}
        required = schema.get("required", []) or []

        for key in required:
            if key not in arguments:
                raise ToolValidationError(f"Missing required argument: {key}")

        type_map = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "object": dict,
            "array": list,
        }
        for key, value in arguments.items():
            prop_schema = properties.get(key)
            if not isinstance(prop_schema, dict):
                continue
            expected = type_map.get(prop_schema.get("type"))
            # bool 是 int 的子类，单独排除避免 True 被当成 number
            if expected and not isinstance(value, expected):
                raise ToolValidationError(
                    f"Argument {key!r} must be {prop_schema['type']}, got {type(value).__name__}"
                )
            if prop_schema.get("type") == "number" and isinstance(value, bool):
                raise ToolValidationError(f"Argument {key!r} must be number, got bool")

    async def call(self, request: ToolCallRequest) -> ToolCallResult:
        """调用单个工具；校验失败或执行异常都返回 ToolCallResult.error，不抛给调用方。"""
        try:
            self.validate(request.tool_name, request.arguments)
        except ToolValidationError as exc:
            return ToolCallResult(request.call_id, request.tool_name, error=str(exc))

        entry = self._tools[request.tool_name]

        # C6: 安全策略判定（危险拒绝 / 参数白名单 / mutating 需确认）
        decision = self.policy.check(request.tool_name, request.arguments)
        if decision.action.value == "deny":
            return ToolCallResult(
                request.call_id,
                request.tool_name,
                error=f"[安全拦截] {decision.reason}: {'; '.join(decision.violations)}",
            )
        if decision.action.value == "require_confirm":
            approved = await self.confirmation_hook(
                request.tool_name, request.arguments, request.call_id
            )
            if not approved:
                return ToolCallResult(
                    request.call_id,
                    request.tool_name,
                    error="[安全拦截] 用户拒绝或未提供确认，写操作未执行",
                )

        try:
            result = await entry.handler(request.arguments)
        except Exception as exc:  # noqa: BLE001 - 工具失败需降级，不能炸掉 agent 循环
            logger.warning("Tool %s failed: %s", request.tool_name, exc)
            return ToolCallResult(request.call_id, request.tool_name, error=str(exc))
        return ToolCallResult(request.call_id, request.tool_name, result=result)

    async def call_many(
        self, requests: List[ToolCallRequest], concurrency: int = 5
    ) -> List[ToolCallResult]:
        """并发分发多个工具调用；部分失败不影响其他结果。

        结果顺序与请求顺序一致，便于按 tool_call_id 回填消息。
        """
        if not requests:
            return []
        semaphore = asyncio.Semaphore(max(1, concurrency))

        async def _bounded(req: ToolCallRequest) -> ToolCallResult:
            async with semaphore:
                return await self.call(req)

        return await asyncio.gather(*(_bounded(req) for req in requests))


# 全局默认注册表，供 agent 循环直接使用；测试可自行构造独立实例。
default_registry = ToolRegistry()
