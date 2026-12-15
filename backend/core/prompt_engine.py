"""
Prompt 引擎模块
负责动态生成各角色的 Prompt，支持增量追加和上下文构建
"""

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_sys_root = Path(__file__).resolve().parents[2]
if str(_sys_root / "backend") not in sys.path:
    sys.path.insert(0, str(_sys_root / "backend"))
from rag.citation import citation_instruction  # noqa: E402
from rag.conflict_prompt import conflict_instruction  # noqa: E402
from rag.reranker import refusal_instruction  # noqa: E402

logger = logging.getLogger(__name__)


class PromptEngine:
    """Prompt 动态生成引擎"""

    def __init__(self):
        self.role_templates: Dict[str, Dict] = {}
        self._load_prompts_from_db()

    def _load_prompts_from_db(self):
        """从数据库加载角色提示词模板"""
        try:
            from db.database import get_db
            db = get_db()
            # 初始化默认模板
            db.init_default_prompts()
            # 获取所有模板
            prompts = db.get_all_prompts()
            for p in prompts:
                self.role_templates[p["role"]] = {
                    "name": p["name"],
                    "description": p.get("description", ""),
                    "prompt_template": p["prompt_template"],
                }
            logger.info(f"Loaded prompts for {len(self.role_templates)} roles from database")
        except Exception as e:
            logger.error(f"Failed to load prompts from database: {e}")
            # Fallback to file
            self._load_prompts_from_file()

    def _load_prompts_from_file(self):
        """从 JSON 文件加载（备用）"""
        try:
            # prompt_engine.py 在 backend/core/ 下，config/ 在项目根，需要往上 3 层
            _project_root = Path(__file__).parent.parent.parent.resolve()
            prompts_path = str(_project_root / "config" / "role_prompts.json")
            path = Path(prompts_path)
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.role_templates = data.get("roles", {})
                logger.info(f"Loaded prompts for {len(self.role_templates)} roles from file")
            else:
                logger.warning(f"Prompts file not found: {prompts_path}")
        except Exception as e:
            logger.error(f"Failed to load prompts from file: {e}")

    def reload(self):
        """重新加载提示词"""
        self.role_templates = {}
        self._load_prompts_from_db()

    def build_initiator_prompt(
        self,
        user_requirement: str,
        context_history: str = ""
    ) -> List[Dict[str, str]]:
        """构建立论者 Prompt"""
        template = self.role_templates.get("initiator", {}).get("prompt_template", "")

        prompt = template.format(
            user_requirement=user_requirement,
            context_history=f"\n\n【历史上下文】\n{context_history}" if context_history else ""
        )

        return [{"role": "user", "content": prompt}]

    def build_evolver_prompt(
        self,
        user_requirement: str,
        previous_role: str,
        previous_response: str,
        user_intervention: str = "",
        context_history: str = ""
    ) -> List[Dict[str, str]]:
        """构建审查进化者 Prompt"""
        template = self.role_templates.get("evolver", {}).get("prompt_template", "")

        prompt = template.format(
            user_requirement=user_requirement,
            previous_role=previous_role,
            previous_response=previous_response,
            user_intervention=f"\n\n【用户追加意见】\n{user_intervention}" if user_intervention else "",
            context_history=f"\n\n【历史上下文】\n{context_history}" if context_history else ""
        )
        # D5/D6/E2: 引用规范、证据不足拒答规则与冲突裁决规则（仅注入辩论角色）
        prompt += citation_instruction() + refusal_instruction() + conflict_instruction()

        return [{"role": "user", "content": prompt}]

    def build_validator_prompt(
        self,
        user_requirement: str,
        debate_history: str,
        user_final_notes: str = ""
    ) -> List[Dict[str, str]]:
        """构建终审者 Prompt"""
        template = self.role_templates.get("validator", {}).get("prompt_template", "")

        prompt = template.format(
            user_requirement=user_requirement,
            debate_history=debate_history,
            user_final_notes=f"\n\n【用户最终意见】\n{user_final_notes}" if user_final_notes else ""
        )
        prompt += citation_instruction() + refusal_instruction() + conflict_instruction()

        return [{"role": "user", "content": prompt}]

    def build_compressor_prompt(self, long_context: str) -> List[Dict[str, str]]:
        """构建上下文压缩 Prompt"""
        template = self.role_templates.get("compressor", {}).get("prompt_template", "")

        prompt = template.format(long_context=long_context)

        return [{"role": "user", "content": prompt}]

    def build_debate_history(
        self,
        responses: List[Dict[str, Any]],
        include_content: bool = True
    ) -> str:
        """
        构建辩论历史摘要

        Args:
            responses: 模型响应列表
            include_content: 是否包含完整内容

        Returns:
            格式化的辩论历史字符串
        """
        if not responses:
            return ""

        history_parts = []

        for idx, resp in enumerate(responses):
            role = resp.get("role_display") or resp.get("role", "未知角色")
            model = resp.get("model_name", "")
            content = resp.get("content", "")
            round_num = resp.get("round_num", 0)
            model_idx = resp.get("model_index", 0)

            if include_content:
                history_parts.append(
                    f"【第{round_num}轮 · 模型{ model_idx + 1} · {role}】\n"
                    f"模型：{model}\n"
                    f"内容：\n{content}\n"
                )
            else:
                history_parts.append(
                    f"【第{round_num}轮 · 模型{ model_idx + 1} · {role}】"
                    f"{model}: {content[:200]}..."
                )

        return "\n\n" + "="*60 + "\n\n".join(history_parts)

    def build_debate_summary(self, responses: List[Dict[str, Any]]) -> str:
        """
        构建辩论摘要（用于后续轮次，减少 Token）
        """
        if not responses:
            return ""

        summary_parts = [f"【辩论摘要 · 共 {len(responses)} 条发言】\n"]

        for idx, resp in enumerate(responses):
            role = resp.get("role", "未知角色")
            model = resp.get("model_name", "")
            content = resp.get("content", "")

            # 截取前200字作为摘要
            short_content = content[:200] + "..." if len(content) > 200 else content

            summary_parts.append(f"{idx+1}. [{role}] {model}: {short_content}")

        return "\n".join(summary_parts)

    def update_role_prompt(self, role: str, template: str) -> bool:
        """更新角色 Prompt 模板并持久化到数据库"""
        if role not in self.role_templates:
            return False
        try:
            from db.database import get_db
            db = get_db()
            for p in db.get_all_prompts():
                if p["role"] == role:
                    ok = db.save_prompt(p["id"], role, p["name"], p.get("description", ""), template)
                    if not ok:
                        logger.error(f"Failed to persist prompt for role: {role}")
                        return False
                    self.role_templates[role]["prompt_template"] = template
                    logger.info(f"Updated prompt for role: {role}")
                    return True
            logger.warning(f"No prompt record found in database for role: {role}")
            return False
        except Exception as e:
            logger.error(f"Failed to update prompt for role {role}: {e}")
            return False

    def get_role_info(self, role: str) -> Optional[Dict[str, str]]:
        """获取角色信息"""
        return self.role_templates.get(role)


# 全局实例
_prompt_engine: Optional[PromptEngine] = None


def get_prompt_engine() -> PromptEngine:
    """获取 Prompt 引擎单例"""
    global _prompt_engine
    if _prompt_engine is None:
        _prompt_engine = PromptEngine()
    return _prompt_engine


def reload_prompt_engine() -> PromptEngine:
    """重新加载 Prompt 引擎"""
    global _prompt_engine
    _prompt_engine = PromptEngine()
    return _prompt_engine
