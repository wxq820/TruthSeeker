"""
Agent 循环（C3 骨架 + C4 终止/降级）。

三层终止条件：
  1. 自然收敛 — 模型不再发起 tool_calls
  2. 步数上限 — max_steps
  3. token 预算 — 直接调用 A6 的 check_budget()

错误降级链：
  工具失败 → 重试 1 次（指数退避 0.5s）→ 仍失败 → 注入"工具不可用"提示 → 辩论继续

收敛兜底：
  模型文本出现"怀疑幻觉/引用可疑"但未调用工具时，注入提示要求查证（只触发一次）。

结果截断：工具返回超 4000 字符截断。
"""

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional

from core.errors import AgentError
from core.tokens import check_budget, estimate_messages_tokens
from core.tool_registry import ToolCallRequest, ToolCallResult, ToolRegistry
from core.tool_spec import ToolSpec
from core.trace import STATUS_ERROR, STATUS_SUCCESS, STATUS_TIMEOUT, TraceRecorder

logger = logging.getLogger("truthseeker.agent_loop")


@dataclass
class PermissionRequest:
    """C6: 一次需要用户确认的 mutating 工具请求。"""

    request_id: str
    tool_name: str
    arguments: Dict[str, Any]
    call_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "call_id": self.call_id,
        }


# C6: 权限确认回调 —— 上层发 WebSocket 请求并等待用户 POST 确认后返回
PermissionCallback = Callable[[PermissionRequest], Awaitable[bool]]
# C6: 状态通知回调 —— 通知上层进入/退出 WAITING_TOOL_PERMISSION
StateCallback = Callable[[str, Dict[str, Any]], Awaitable[None]]
# C8: 工具调用三态推送回调（running/success/error），同步；上层内部 create_task 发 WS
ToolEventCallback = Callable[[Dict[str, Any]], None]

MAX_TOOL_RESULT_CHARS = 4000
DEFAULT_RETRY_DELAY = 0.5
VERIFICATION_HINT = (
    "[系统提示] 你怀疑这条引用存在问题，但没有调用工具查证。"
    "请调用工具核实后再给出最终结论。"
)
TOOL_UNAVAILABLE_HINT = "[系统提示] 工具不可用，本条引用未能核实。请据此继续回答。"


@dataclass
class ModelReply:
    """模型一次调用的返回。"""

    text: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    raw: Optional[Dict[str, Any]] = None
    error: Optional[str] = None  # C4: 模型 API 失败时填写，辩论不中断

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


ModelCaller = Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], Awaitable[ModelReply]]


@dataclass
class AgentResult:
    """Agent 循环的最终结果。"""

    text: str
    steps: int
    tool_call_count: int
    tool_results: List[Any] = field(default_factory=list)
    converged_naturally: bool = True
    # C4: 终止原因与验证状态
    termination: str = "natural"  # natural / max_steps / token_budget / model_error
    verification_status: str = "unverified"  # verified / unverified / unavailable
    model_error: Optional[str] = None
    used_tokens: int = 0


# C4: 模型文本中"怀疑幻觉但未调用工具"的兜底触发模式
_SUSPICION_PATTERN = re.compile(
    r"怀疑|不确定|可能(?:是)?(?:幻觉|编造)|引用.*?(?:可疑|存疑)|未能?核实|需要查证",
    re.IGNORECASE,
)


async def agent_loop(
    messages: List[Dict[str, Any]],
    model_caller: ModelCaller,
    tool_registry: Optional[ToolRegistry] = None,
    tools: Optional[List[ToolSpec]] = None,
    max_steps: int = 8,
    token_budget: int = 0,
    retry_delay: float = DEFAULT_RETRY_DELAY,
    max_concurrent_tools: int = 5,
    permission_callback: Optional[PermissionCallback] = None,
    state_callback: Optional[StateCallback] = None,
    trace_recorder: Optional[TraceRecorder] = None,
    tool_event_callback: Optional[ToolEventCallback] = None,
) -> AgentResult:
    """运行一个 Agent 循环（C4 增强版）。

    Args:
        messages: 初始消息列表（会被复制，不修改调用方对象）
        model_caller: 模型调用回调
        tool_registry: 工具注册表；为空时工具调用返回错误
        tools: 工具描述；为空时从 registry 推导
        max_steps: 最大模型调用次数
        token_budget: token 预算上限（0/负数表示不限）；直接复用 A6 check_budget()
        retry_delay: 工具失败重试退避秒数
        max_concurrent_tools: 单次响应内工具调用并发上限（C5）
        permission_callback: C6 mutating 工具的用户确认回调；未提供时拒绝所有 mutating
        state_callback: C6 状态通知（进入/退出 WAITING_TOOL_PERMISSION）
        trace_recorder: C7 决策轨迹记录器；每层关键步骤写入
        tool_event_callback: C8 工具三态推送（running/success/error）

    Returns:
        AgentResult，含终止原因、验证状态、token 用量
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

    # C6: 把权限确认回调桥接到 ToolRegistry；状态通知包裹在回调两侧
    current_step = {"value": 0}
    if permission_callback is not None:
        async def _confirm(req: PermissionRequest) -> bool:
            if state_callback:
                await state_callback(
                    "WAITING_TOOL_PERMISSION",
                    {"request": req.to_dict(), "step": current_step["value"]},
                )
            try:
                return await permission_callback(req)
            finally:
                if state_callback:
                    await state_callback("MODEL_GENERATING", {"request_id": req.request_id})

        async def confirmation_hook(
            tool_name: str, arguments: Dict[str, Any], call_id: Optional[str]
        ) -> bool:
            return await _confirm(
                PermissionRequest(
                    request_id=call_id or f"perm-{tool_name}-{id(arguments)}",
                    tool_name=tool_name,
                    arguments=arguments,
                    call_id=call_id,
                )
            )

        tool_registry.confirmation_hook = confirmation_hook

    def _finish(**kwargs: Any) -> AgentResult:
        """调用 _finalize 并写 finalize trace。"""
        result = _finalize(**kwargs)
        if trace_recorder:
            trace_recorder.add_finalize(
                step=kwargs.get("steps", 0),
                text=result.text,
                termination=result.termination,
            )
        return result

    tool_calls_total = 0
    all_tool_results: List[Any] = []
    hint_injected = False
    had_tool_error = False

    for step in range(1, max_steps + 1):
        current_step["value"] = step
        # 终止条件 3：token 预算（复用 A6）
        used = estimate_messages_tokens(conversation)
        if not check_budget(used, token_budget):
            logger.info("Agent terminated by token budget: %d >= %d", used, token_budget)
            return _finish(
                text=reply_text_safe(conversation, "已达到 token 预算上限，停止进一步查证。"),
                steps=step - 1,
                tool_call_count=tool_calls_total,
                tool_results=all_tool_results,
                converged_naturally=False,
                termination="token_budget",
                had_tool_error=had_tool_error,
                used_tokens=used,
            )

        model_start = time.monotonic()
        reply = await _safe_model_call(model_caller, conversation, tool_specs_openai)
        model_elapsed_ms = int((time.monotonic() - model_start) * 1000)
        if trace_recorder:
            trace_recorder.add_model_call(
                step=step,
                messages=conversation,
                reply_text=reply.text,
                elapsed_ms=model_elapsed_ms,
                error=reply.error,
            )

        # 模型 API 报错：标注错误，辩论不中断
        if reply.error:
            return _finish(
                text=reply.text or f"[模型调用失败] {reply.error}",
                steps=step,
                tool_call_count=tool_calls_total,
                tool_results=all_tool_results,
                converged_naturally=False,
                termination="model_error",
                had_tool_error=had_tool_error,
                used_tokens=used,
                model_error=reply.error,
            )

        if not reply.has_tool_calls:
            # 收敛兜底：模型怀疑幻觉但未调用工具 → 注入提示，触发一次工具调用
            if (
                not hint_injected
                and tool_registry.has_any()
                and _SUSPICION_PATTERN.search(reply.text or "")
            ):
                hint_injected = True
                conversation.append({"role": "assistant", "content": reply.text})
                conversation.append({"role": "user", "content": VERIFICATION_HINT})
                continue  # 兜底提示占一步；步数上限仍生效

            return _finish(
                text=reply.text,
                steps=step,
                tool_call_count=tool_calls_total,
                tool_results=all_tool_results,
                converged_naturally=True,
                termination="natural",
                had_tool_error=had_tool_error,
                used_tokens=used,
            )

        # assistant tool_calls 消息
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

        requests = [
            ToolCallRequest(
                tool_name=_tool_name(call),
                arguments=_tool_arguments(call),
                call_id=call.get("id", f"call_{step}_{idx}"),
            )
            for idx, call in enumerate(reply.tool_calls)
        ]
        # C5: 并发分发（Semaphore 限流），gather 保序，结果按 call_id 回填
        semaphore = asyncio.Semaphore(max(1, max_concurrent_tools))

        async def _bounded_call(req: ToolCallRequest) -> ToolCallResult:
            async with semaphore:
                return await _call_with_retry(tool_registry, req, retry_delay)

        # C7/C8: 工具调用开始 —— 记录 trace + 推送 running 三态
        if trace_recorder:
            for req in requests:
                trace_recorder.add_tool_call(
                    step=step,
                    tool_name=req.tool_name,
                    tool_args=req.arguments,
                )
        if tool_event_callback:
            for req in requests:
                tool_event_callback({
                    "tool_call_id": req.call_id or "",
                    "tool_name": req.tool_name,
                    "arguments": req.arguments,
                    "status": "running",
                    "result_preview": "",
                    "elapsed_ms": 0,
                    "step": step,
                })

        tool_start = time.monotonic()
        results = await asyncio.gather(*(_bounded_call(req) for req in requests))
        tool_elapsed_ms = int((time.monotonic() - tool_start) * 1000)
        tool_calls_total += len(results)
        all_tool_results.extend(results)

        # C7/C8: 工具结果 —— trace + 推送 success/error 三态
        if trace_recorder or tool_event_callback:
            for req, result in zip(requests, results):
                status = STATUS_SUCCESS if result.success else (
                    STATUS_TIMEOUT if "timeout" in str(result.error).lower() else STATUS_ERROR
                )
                if trace_recorder:
                    trace_recorder.add_tool_result(
                        step=step,
                        tool_name=req.tool_name,
                        result=result.result,
                        elapsed_ms=tool_elapsed_ms,  # 并发批次墙钟耗时
                        status=status,
                        error=result.error,
                    )
                if tool_event_callback:
                    preview = (
                        str(result.result)[:200] if result.success
                        else str(result.error)[:200]
                    )
                    tool_event_callback({
                        "tool_call_id": req.call_id or "",
                        "tool_name": req.tool_name,
                        "arguments": req.arguments,
                        "status": "success" if result.success else "error",
                        "result_preview": preview,
                        "elapsed_ms": tool_elapsed_ms,
                        "step": step,
                    })

        # C4: 注入"工具不可用"提示（只在第一次失败时）
        failed = [r for r in results if not r.success]
        if failed and not any(
            m.get("role") == "user" and TOOL_UNAVAILABLE_HINT in str(m.get("content", ""))
            for m in conversation
        ):
            conversation.append({"role": "user", "content": TOOL_UNAVAILABLE_HINT})
        if failed:
            had_tool_error = True

        for result in results:
            content = result.result if result.success else f"[工具错误] {result.error}"
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False, default=str)
            content = truncate_tool_result(content)
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": result.call_id or "",
                    "content": content,
                }
            )

    # 步数耗尽
    used = estimate_messages_tokens(conversation)
    return _finish(
        text=reply_text_safe(conversation, "[Agent 达到最大步数，未产生最终结论]"),
        steps=max_steps,
        tool_call_count=tool_calls_total,
        tool_results=all_tool_results,
        converged_naturally=False,
        termination="max_steps",
        had_tool_error=had_tool_error,
        used_tokens=used,
    )


async def _safe_model_call(
    caller: ModelCaller,
    messages: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
) -> ModelReply:
    """模型调用异常转成 ModelReply.error，辩论不中断。"""
    try:
        return await caller(messages, tools)
    except AgentError as exc:
        return ModelReply(text="", error=exc.message)
    except Exception as exc:  # noqa: BLE001 - 模型失败需降级
        logger.warning("Model call failed: %s", exc)
        return ModelReply(text="", error=str(exc)[:200])


async def _call_with_retry(
    registry: ToolRegistry,
    request: ToolCallRequest,
    retry_delay: float,
) -> ToolCallResult:
    """工具失败重试 1 次（指数退避 retry_delay），仍失败返回结果.error。"""
    result = await registry.call(request)
    if result.success:
        return result
    logger.info("Tool %s failed (%s), retrying once", request.tool_name, result.error)
    await asyncio.sleep(retry_delay)
    retried = await registry.call(request)
    if retried.success:
        return retried
    return ToolCallResult(
        call_id=request.call_id,
        tool_name=request.tool_name,
        error=f"retried once: {retried.error}",
    )


def truncate_tool_result(text: str, limit: int = MAX_TOOL_RESULT_CHARS) -> str:
    """工具返回超长截断，标注截断事实避免模型误以为内容完整。"""
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n[工具返回已截断：原长 {len(text)} 字符，上限 {limit}]"


def _finalize(
    *,
    text: str,
    steps: int,
    tool_call_count: int,
    tool_results: List[Any],
    converged_naturally: bool,
    termination: str,
    had_tool_error: bool,
    used_tokens: int,
    model_error: Optional[str] = None,
) -> AgentResult:
    """统一构造最终结果，计算 verification_status。"""
    if termination == "model_error":
        status = "unavailable"
    elif had_tool_error:
        status = "unavailable"
    elif tool_call_count > 0:
        status = "verified"
    else:
        status = "unverified"
    return AgentResult(
        text=text,
        steps=steps,
        tool_call_count=tool_call_count,
        tool_results=tool_results,
        converged_naturally=converged_naturally,
        termination=termination,
        verification_status=status,
        model_error=model_error,
        used_tokens=used_tokens,
    )


def reply_text_safe(conversation: List[Dict[str, Any]], fallback: str) -> str:
    """从对话中取最后一条 assistant 文本，作为强制终止时的最终发言。"""
    for msg in reversed(conversation):
        if msg.get("role") == "assistant" and isinstance(msg.get("content"), str):
            if msg["content"] and not msg.get("tool_calls"):
                return msg["content"]
    return fallback


def _tool_name(call: Dict[str, Any]) -> str:
    function = call.get("function")
    if isinstance(function, dict) and function.get("name"):
        return function["name"]
    return call.get("name", "")


def _tool_arguments(call: Dict[str, Any]) -> Dict[str, Any]:
    function = call.get("function")
    raw = function.get("arguments") if isinstance(function, dict) else call.get("input")
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    if isinstance(raw, dict):
        return raw
    return {}
