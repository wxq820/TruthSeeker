"""
流式调用 AI 模型的辅助模块
用于实时推送 AI 生成的内容到 WebSocket
"""
import asyncio
import json
import logging

import httpx
from api.routes.debate_defaults import MAX_TOKENS, TEMPERATURE
from api.routes.models import _storage as models_storage_crypto
from core.config import settings
from core.crypto_storage import resolve_api_key
from core.tokens import resolve_usage

logger = logging.getLogger("truthseeker.stream")

_manager = None
_last_tool_calls: list[dict] = []


def set_last_tool_calls(calls: list[dict]) -> None:
    """C3: 流式调用结束后写回 tool_calls，供 agent loop 读取。"""
    global _last_tool_calls
    _last_tool_calls = calls


def get_last_tool_calls() -> list[dict]:
    return list(_last_tool_calls)


def set_manager(manager):
    global _manager
    _manager = manager

async def _stream_model(
    task_id: str, model_info: dict, messages: list, tools: list | None = None
) -> str:
    """流式调用模型。tools 为 OpenAI tools 数组（C3 agent loop 传入）。"""
    vendor = model_info.get("vendor", "unknown")
    if isinstance(vendor, bool):
        vendor = "unknown"
    else:
        vendor = str(vendor).lower()
    model_name = model_info.get("model_name", "unknown")
    if isinstance(model_name, bool):
        model_name = "unknown"
    else:
        model_name = str(model_name)
    api_key = resolve_api_key(model_info, models_storage_crypto)
    base_url = model_info.get("base_url", "") or ""
    if str(model_info.get("vendor", "")).lower() in ("openai",):
        base_url = base_url or settings.OPENAI_BASE_URL
    logger.debug(f"流式调用: vendor={vendor}, model={model_name}")
    if not api_key:
        set_last_tool_calls([])
        error_msg = f"[错误] {model_name} 的 API Key 未设置"
        if _manager:
            await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg
    supported = ("openai", "deepseek", "groq", "claude", "anthropic")
    if vendor not in supported:
        from api.routes.tasks import _call_model
        return await _call_model(model_info, messages)
    if not base_url or not base_url.strip():
        set_last_tool_calls([])
        error_msg = f"[错误] {model_name} 的 API 端点未设置"
        if _manager:
            await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg
    base = base_url.rstrip("/")
    if not base.endswith("/v1") and not base.endswith("/v1/"):
        base = base + "/v1"
    url = f"{base}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"model": model_name, "messages": messages, "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS, "stream": True}
    if tools:
        payload["tools"] = tools
    logger.info(f"流式请求: url={url}, model={model_name}, tools={len(tools) if tools else 0}")
    accumulated_content = ""
    stream_last_usage = None
    accumulated_tool_calls: list[dict] = []
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                logger.debug(f"流式响应: HTTP {response.status_code}")
                if response.status_code != 200:
                    error_text = await response.text()
                    error_msg = f"[调用失败] HTTP {response.status_code}: {error_text[:200]}"
                    if _manager:
                        await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
                        await _manager.send_message(task_id, {"type": "stream_end"})
                    return error_msg
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            if "choices" in data and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                if "content" in delta:
                                    chunk = delta["content"]
                                    accumulated_content += chunk
                                    if _manager:
                                        await _manager.send_message(task_id, {"type": "streaming", "content": chunk, "is_error": False, "vendor": vendor, "model_name": model_name})
                                # C3: 累积流式 tool_calls（按 index 合并 arguments 分片）
                                for tc_delta in delta.get("tool_calls", []) or []:
                                    idx = tc_delta.get("index", 0)
                                    while len(accumulated_tool_calls) <= idx:
                                        accumulated_tool_calls.append(
                                            {"id": "", "type": "function",
                                             "function": {"name": "", "arguments": ""}}
                                        )
                                    slot = accumulated_tool_calls[idx]
                                    if tc_delta.get("id"):
                                        slot["id"] = tc_delta["id"]
                                    func_delta = tc_delta.get("function", {}) or {}
                                    if func_delta.get("name"):
                                        slot["function"]["name"] += func_delta["name"]
                                    if func_delta.get("arguments"):
                                        slot["function"]["arguments"] += func_delta["arguments"]
                            # A6: 部分中转站在最后一个 chunk 里附带 usage
                            if "usage" in data:
                                stream_last_usage = data
                        except json.JSONDecodeError:
                            continue
    except httpx.TimeoutException:
        error_msg = "[错误] 请求超时，请检查网络连接"
        if _manager:
            await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg
    except Exception as e:
        logger.warning(f"流式调用异常，尝试 fallback 到非流式: {type(e).__name__}: {str(e)[:200]}")
        try:
            from api.routes.tasks import _call_model
            result = await _call_model(model_info, messages)
            if result.startswith("[错误]") or result.startswith("[调用失败]"):
                if _manager:
                    await _manager.send_message(task_id, {"type": "streaming", "content": result, "is_error": True, "vendor": vendor, "model_name": model_name})
                    await _manager.send_message(task_id, {"type": "stream_end"})
            else:
                for i in range(0, len(result), 50):
                    chunk = result[i:i+50]
                    if _manager:
                        await _manager.send_message(task_id, {"type": "streaming", "content": chunk, "is_error": False, "vendor": vendor, "model_name": model_name})
                    await asyncio.sleep(0.05)
            if _manager:
                await _manager.send_message(task_id, {"type": "stream_end"})
            return result
        except Exception as fallback_error:
            logger.error(f"非流式 fallback 也失败: {fallback_error}")
            error_msg = f"[错误] {str(e)[:100]} (fallback: {str(fallback_error)[:50]})"
            if _manager:
                await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
                await _manager.send_message(task_id, {"type": "stream_end"})
            return error_msg
    if _manager:
        await _manager.send_message(task_id, {"type": "stream_end"})
    # A6/C3: 流式结束写回 usage 与 tool_calls（真实 usage 优先，缺失则估算）
    from api.routes.tasks import get_last_call_usage, set_last_call_usage  # noqa: PLC0415

    set_last_call_usage(resolve_usage(stream_last_usage, messages, accumulated_content))
    set_last_tool_calls([tc for tc in accumulated_tool_calls if tc["function"]["name"]])
    logger.info(
        f"流式用量: model={model_name}, total={get_last_call_usage().total_tokens}, "
        f"estimated={not get_last_call_usage().is_real}"
    )
    return accumulated_content
