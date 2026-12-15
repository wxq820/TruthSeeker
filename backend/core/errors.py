"""
Agent 循环错误类型（C4）。

统一的错误分类便于降级逻辑判断：工具失败/超时可重试，模型失败写入发言但不中断辩论。
"""

from typing import Any, Dict, Optional


class AgentError(Exception):
    """Agent 循环基础错误。"""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ToolError(AgentError):
    """工具执行失败（可重试、可降级）。"""

    def __init__(
        self,
        tool_name: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, details)
        self.tool_name = tool_name


class ToolTimeout(ToolError):
    """工具超时（ToolError 的子类，便于单独统计）。"""

    def __init__(
        self,
        tool_name: str,
        timeout_seconds: float,
        message: str = "tool timeout",
    ) -> None:
        super().__init__(tool_name, message, {"timeout_seconds": timeout_seconds})
        self.timeout_seconds = timeout_seconds


class ModelError(AgentError):
    """模型调用失败（发言标注错误，辩论不中断）。"""

    def __init__(self, model_name: str, message: str) -> None:
        super().__init__(message, {"model_name": model_name})
        self.model_name = model_name
