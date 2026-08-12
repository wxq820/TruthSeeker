"""
流式调用 AI 模型的辅助模块
用于实时推送 AI 生成的内容到 WebSocket 客户端
"""

import httpx
import json
from typing import Optional

# 全局 manager 引用
_manager = None


def set_manager(manager):
    """设置全局 manager 引用，用于 WebSocket 消息推送"""
    global _manager
    _manager = manager


async def _stream_model(task_id: str, model_info: dict, messages: list) -> str:
    """流式调用 AI 模型，实时推送内容到 WebSocket"""
    import logging
    _log = logging.getLogger("truthseeker.stream")
    _log.error(f"[STREAM] task_id={task_id}, vendor={model_info.get('vendor')}, model={model_info.get('model_name')}, api_key={'有' if model_info.get('api_key') else '无'}")
    _log.error(f"[STREAM] base_url={model_info.get('base_url')}")

    vendor = model_info.get("vendor", "").lower()
    model_name = model_info.get("model_name", "")
    api_key = model_info.get("api_key", "")
    base_url = model_info.get("base_url", "")

    if not api_key:
        error_msg = f"[错误] {model_name} 的 API Key 未设置，请在设置中配置"
        if _manager:
            await _manager.send_message(task_id, {
                "type": "streaming",
                "content": error_msg,
                "is_error": True,
                "vendor": vendor,
                "model_name": model_name
            })
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg

    # 仅 OpenAI/DeepSeek/Groq/Claude（中转站） 支持流式调用
    if vendor not in ("openai", "deepseek", "groq", "claude", "anthropic"):
        # 降级为非流式调用
        from api.routes.tasks import _call_model
        return await _call_model(model_info, messages)

    # 构建请求
    if not base_url or not base_url.strip():
        error_msg = f"[错误] {model_name} 的 API 端点未设置，请在设置中填写中转站或官方 API 地址"
        if _manager:
            await _manager.send_message(task_id, {
                "type": "streaming",
                "content": error_msg,
                "is_error": True,
                "vendor": vendor,
                "model_name": model_name
            })
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg

    base = base_url.rstrip("/")
    if not base.endswith("/v1") and not base.endswith("/v1/"):
        base = base + "/v1"
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 4096,
        "stream": True
    }
    _log.error(f"[STREAM] 发送请求: url={url}, model={model_name}")

    accumulated_content = ""

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                _log.error(f"[STREAM] HTTP {response.status_code}")
                if response.status_code != 200:
                    error_text = await response.text()
                    error_msg = f"[调用失败] HTTP {response.status_code}: {error_text[:200]}"
                    if _manager:
                        await _manager.send_message(task_id, {
                            "type": "streaming",
                            "content": error_msg,
                            "is_error": True,
                            "vendor": vendor,
                            "model_name": model_name
                        })
                        await _manager.send_message(task_id, {"type": "stream_end"})
                    return error_msg

                # 逐行处理 SSE 流
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data_str = line[6:]  # 去掉 "data: " 前缀
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            # 提取 content delta
                            if "choices" in data and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                if "content" in delta:
                                    chunk = delta["content"]
                                    accumulated_content += chunk
                                    if _manager:
                                        await _manager.send_message(task_id, {
                                            "type": "streaming",
                                            "content": chunk,
                                            "is_error": False,
                                            "vendor": vendor,
                                            "model_name": model_name
                                        })
                        except json.JSONDecodeError:
                            continue

    except httpx.TimeoutException:
        error_msg = "[错误] 请求超时，请检查网络连接或增加超时时间"
        if _manager:
            await _manager.send_message(task_id, {
                "type": "streaming",
                "content": error_msg,
                "is_error": True,
                "vendor": vendor,
                "model_name": model_name
            })
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg
    except Exception as e:
        error_msg = f"[错误] {str(e)[:200]}"
        if _manager:
            await _manager.send_message(task_id, {
                "type": "streaming",
                "content": error_msg,
                "is_error": True,
                "vendor": vendor,
                "model_name": model_name
            })
            await _manager.send_message(task_id, {"type": "stream_end"})
        return error_msg

    # 流式传输完成
    if _manager:
        await _manager.send_message(task_id, {"type": "stream_end"})

    return accumulated_content
