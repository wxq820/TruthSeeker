"""
统一工具描述与多厂商格式转换。

一条 ToolSpec 是工具的厂商无关描述，可转换为：
  - OpenAI tools 数组（type=function, function={name, description, parameters}）
  - Anthropic tool_use schema（name, description, input_schema）

这样后端只需维护一份工具定义，agent 循环按模型族选择格式。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ToolSpec:
    """厂商无关的工具描述。

    parameters 使用 JSON Schema draft-07 子集（type/properties/required）。
    """

    name: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    # C6: 权限级别（read_only / mutating / dangerous），默认 read_only
    permission: str = "read_only"

    def to_openai(self) -> Dict[str, Any]:
        """转成 OpenAI tools 数组中的一项。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self._normalize_parameters(),
            },
        }

    def to_anthropic(self) -> Dict[str, Any]:
        """转成 Anthropic tool_use 工具定义。"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self._normalize_parameters(),
        }

    def _normalize_parameters(self) -> Dict[str, Any]:
        """保证 parameters 是合法的 object schema。"""
        schema = dict(self.parameters) if self.parameters else {}
        schema.setdefault("type", "object")
        schema.setdefault("properties", {})
        return schema


def to_openai_tools(specs: List[ToolSpec]) -> List[Dict[str, Any]]:
    """批量转成 OpenAI tools 数组。"""
    return [spec.to_openai() for spec in specs]


def to_anthropic_tools(specs: List[ToolSpec]) -> List[Dict[str, Any]]:
    """批量转成 Anthropic tools 数组。"""
    return [spec.to_anthropic() for spec in specs]


def parse_tool_name(tool_call: Dict[str, Any], vendor: str) -> str | None:
    """从模型返回的 tool_call 中解析工具名（兼容 OpenAI/Anthropic 两种结构）。"""
    if vendor.lower() in ("anthropic", "claude"):
        return tool_call.get("name")
    function = tool_call.get("function")
    if isinstance(function, dict):
        return function.get("name")
    return tool_call.get("name")
