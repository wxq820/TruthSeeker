"""
Agent 循环骨架（C3）。

实现"模型 → 工具 → 结果 → 模型"的基本循环，与 HTTP/模型厂商细节解耦：
  - model_caller: async (messages, tools) -> ModelReply
  - tool_registry: ToolRegistry（C1）
  - 循环自然收敛：模型不再发起 tool_calls 时返回最终文本

C4 将在此追加步数/预算终止、重试降级、结果截断。
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional

from core.tool_registry import ToolCallRequest, ToolRegistry
from core.tool_spec import ToolSpec

logger = logging.getLogger("truthseeker.agent_loop")


@dataclass
class ModelReply:
    """模型一次调用的返回。"""

    text: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    raw: Optional[Dict[str, Any]] = None

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


# 模型调用器：接收 messages + tools（OpenAI 格式），返回 ModelReply
ModelCaller = Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], Awaitable[ModelReply]]


@dataclass
class AgentResult:
    """Agent 循环的最终结果。"""

    text: str
    steps: int
    tool_call_count: int
    tool_results: List[Any] = field(default_factory=list)
    converged_naturally: bool = True


async def agent_loop(
    messages: List[Dict[str, Any]],
    model_caller: ModelCaller,
    tool_registry: Optional[ToolRegistry] = None,
    tools: Optional[List[ToolSpec]] = None,
    max_steps: int = 8,
) -> AgentResult:
    """运行一个 Agent 循环。

    Args:
        messages: 初始消息列表（会被复制，不修改调用方对象）
        model_caller: 模型调用回调
        tool_registry: 工具注册表；为空时模型发起的 tool_calls 会返回错误提示
        tools: 传给模型的工具描述；为空时从 registry.list_specs() 推导
        max_steps: 最大模型调用次数（防止无限循环）

    Returns:
        AgentResult，包含最终文本与工具调用统计
    """
    conversation = list(messages)
    specs = tools if tools is not None else (
        tool_registry.list_specs() if tool_registry else []
    )
    tool_specs_openai = [spec.to_openai() for spec in specs]

    if tool_registry is None:
        tool_registry = ToolRegistry()
    if max_steps < 1:
        raise ValueError("max_steps must be >= 1")

    tool_calls_total = 0
    all_tool_results: List[Any] = []

    for step in range(1, max_steps + 1):
        reply = await model_caller(conversation, tool_specs_openai)

        if not reply.has_tool_calls:
            return AgentResult(
                text=reply.text,
                steps=step,
                tool_call_count=tool_calls_total,
                tool_results=all_tool_results,
                converged_naturally=True,
            )

        # 把 assistant 的工具调用消息追加进对话
        assistant_msg: Dict[str, Any] = {
            "role": "assistant",
            "content": reply.text or None,
            "tool_calls": [
                {
                    "id": call.get("id", f"call_{step}_{idx}"),
                    "type": "function",
                    "function": {
                        "name": _tool_name(call),
                        "arguments": _tool_arguments(call),
                    },
                }
                for idx, call in enumerate(reply.tool_calls)
            ],
        }
        conversation.append(assistant_msg)

        # 并发执行工具（ToolRegistry.call_many 已内置 Semaphore 与失败降级）
        requests = [
            ToolCallRequest(
                tool_name=_tool_name(call),
                arguments=_tool_arguments(call),
                call_id=call.get("id", f"call_{step}_{idx}"),
            )
            for idx, call in enumerate(reply.tool_calls)
        ]
        results = await tool_registry.call_many(requests)
        tool_calls_total += len(results)
        all_tool_results.extend(results)

        # 把工具结果追加进对话（OpenAI tool message 格式）
        for result in results:
            content = result.result if result.success else f"[工具错误] {result.error}"
            if not isinstance(content, str):
                import json

                content = json.dumps(content, ensure_ascii=False, default=str)
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": result.call_id or "",
                    "content": content,
                }
            )

    # 步数耗尽：用最后一次文本收敛（C4 会加入更强的预算终止与提示注入）
    final_text = reply.text if reply.text else "[Agent 达到最大步数，未产生最终结论]"
    return AgentResult(
        text=final_text,
        steps=max_steps,
        tool_call_count=tool_calls_total,
        tool_results=all_tool_results,
        converged_naturally=False,
    )


def _tool_name(call: Dict[str, Any]) -> str:
    """兼容 OpenAI function 结构与 Anthropic name 结构。"""
    function = call.get("function")
    if isinstance(function, dict) and function.get("name"):
        return function["name"]
    return call.get("name", "")


def _tool_arguments(call: Dict[str, Any]) -> Dict[str, Any]:
    """兼容 JSON 字符串（OpenAI）与 dict（Anthropic/测试）。"""
    function = call.get("function")
    raw = function.get("arguments") if isinstance(function, dict) else call.get("input")
    if raw is None and isinstance(function, dict):
        raw = function.get("arguments")
    if isinstance(raw, str):
        import json

        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    if isinstance(raw, dict):
        return raw
    return {}
