"""
流式调用 AI 模型的辅助模块
用于实时推送 AI 生成的内容到 WebSocket
"""
import asyncio
import httpx
import json
from typing import Optional

_manager = None

def set_manager(manager):
    global _manager
    _manager = manager

async def _stream_model(task_id: str, model_info: dict, messages: list) -> str:
    import logging
    _log = logging.getLogger("truthseeker.stream")
    _debug_log = logging.getLogger("truthseeker.debug")
    _debug_log.error("[DEBUG] _stream_model ENTER")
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
    api_key = model_info.get("api_key", "") or ""
    base_url = model_info.get("base_url", "") or ""
    _debug_log.error(f"[DEBUG] vendor={vendor}, model={model_name}")
    if not api_key:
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
    payload = {"model": model_name, "messages": messages, "temperature": 0.7, "max_tokens": 4096, "stream": True}
    _log.error(f"[STREAM] 请求: url={url}, model={model_name}")
    accumulated_content = ""
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                _log.error(f"[STREAM] HTTP {response.status_code}")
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
                        except json.JSONDecodeError:
                            continue
    except httpx.TimeoutException:
        error_msg = "[错误] 请求超时，请检查网络连接"
        if _manager:
            await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg
    except Exception as e:
        _debug_log.error(f"[DEBUG] Stream Exception: {type(e).__name__}: {str(e)[:200]}")
        _debug_log.error("[DEBUG] 尝试 fallback 到非流式调用...")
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
            _debug_log.error(f"[DEBUG] Fallback 也失败了: {fallback_error}")
            error_msg = f"[错误] {str(e)[:100]} (fallback: {str(fallback_error)[:50]})"
            if _manager:
                await _manager.send_message(task_id, {"type": "streaming", "content": error_msg, "is_error": True, "vendor": vendor, "model_name": model_name})
                await _manager.send_message(task_id, {"type": "stream_end"})
            return error_msg
    if _manager:
        await _manager.send_message(task_id, {"type": "stream_end"})
    return accumulated_content
