"""stream_helper 测试：流式解析、错误降级、fallback 行为"""

import json

import api.routes.stream_helper as sh_mod
import httpx
import pytest
from api.routes.stream_helper import _stream_model


@pytest.fixture()
def capture_messages(monkeypatch):
    """捕获通过 manager 推送的消息"""
    sent = []

    class FakeManager:
        async def send_message(self, task_id, message):
            sent.append(message)

    monkeypatch.setattr(sh_mod, "_manager", FakeManager())
    return sent


def sse_lines(chunks):
    """构造 SSE 字节流"""
    lines = []
    for chunk in chunks:
        lines.append(f"data: {json.dumps(chunk)}")
        lines.append("")
    lines.append("data: [DONE]")
    lines.append("")
    return "\n".join(lines).encode("utf-8")


def make_model(**overrides):
    model = {
        "vendor": "openai",
        "model_name": "gpt-4o",
        "api_key": "sk-test",
        "base_url": "https://api.openai.com/v1",
    }
    model.update(overrides)
    return model


class FakeStreamResponse:
    """模拟 httpx 的流式响应上下文管理器"""

    def __init__(self, status_code=200, content=b""):
        self.status_code = status_code
        self._content = content

    async def aiter_lines(self):
        for line in self._content.decode("utf-8").split("\n"):
            yield line

    async def text(self):
        return self._content.decode("utf-8")

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeAsyncClient:
    """替换 httpx.AsyncClient，记录请求参数"""

    def __init__(self, response=None, raises=None):
        self._response = response
        self._raises = raises
        self.requests = []

    def stream(self, method, url, headers=None, json=None):
        self.requests.append({
            "method": method, "url": url, "headers": headers, "json": json,
        })
        if self._raises:
            raise self._raises
        return self._response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def install_client(monkeypatch, client):
    monkeypatch.setattr(sh_mod.httpx, "AsyncClient", lambda *a, **k: client)


async def test_stream_accumulates_content(monkeypatch, capture_messages):
    payload = sse_lines([
        {"choices": [{"delta": {"content": "你好"}}]},
        {"choices": [{"delta": {"content": "世界"}}]},
    ])
    fake = FakeStreamResponse(content=payload)
    install_client(monkeypatch, FakeAsyncClient(response=fake))

    result = await _stream_model("t1", make_model(), [{"role": "user", "content": "hi"}])

    assert result == "你好世界"
    # 每个 chunk 应实时推送
    streaming = [m for m in capture_messages if m["type"] == "streaming"]
    assert len(streaming) == 2
    assert streaming[0]["content"] == "你好"


async def test_stream_sends_end_marker(monkeypatch, capture_messages):
    payload = sse_lines([{"choices": [{"delta": {"content": "x"}}]}])
    install_client(monkeypatch, FakeAsyncClient(response=FakeStreamResponse(content=payload)))

    await _stream_model("t1", make_model(), [])
    assert capture_messages[-1]["type"] == "stream_end"


async def test_stream_skips_empty_choices(monkeypatch, capture_messages):
    """choices 为空或缺失的行应被跳过，不应崩溃"""
    payload = sse_lines([
        {"choices": []},
        {"usage": {"total_tokens": 10}},
        {"choices": [{"delta": {"content": "有效"}}]},
    ])
    install_client(monkeypatch, FakeAsyncClient(response=FakeStreamResponse(content=payload)))

    result = await _stream_model("t1", make_model(), [])
    assert result == "有效"


async def test_stream_handles_invalid_json_line(monkeypatch, capture_messages):
    """损坏的 SSE 行应跳过而非中断整个流"""
    raw = b'data: {"choices": [{"delta": {"content": "A"}}]}\n\ndata: {broken json\n\ndata: [DONE]\n\n'
    install_client(monkeypatch, FakeAsyncClient(response=FakeStreamResponse(content=raw)))

    result = await _stream_model("t1", make_model(), [])
    assert result == "A"


async def test_stream_non_200_reports_error(monkeypatch, capture_messages):
    fake = FakeStreamResponse(status_code=401, content=b'{"error": "invalid key"}')
    install_client(monkeypatch, FakeAsyncClient(response=fake))

    result = await _stream_model("t1", make_model(), [])

    assert result.startswith("[调用失败]")
    assert "401" in result
    error_msgs = [m for m in capture_messages if m.get("is_error")]
    assert error_msgs


async def test_stream_missing_api_key(monkeypatch, capture_messages):
    result = await _stream_model("t1", make_model(api_key=""), [])
    assert result.startswith("[错误]")
    assert "API Key" in result


async def test_stream_missing_base_url(monkeypatch, capture_messages):
    result = await _stream_model("t1", make_model(base_url=""), [])
    assert result.startswith("[错误]")
    assert "端点" in result


async def test_stream_builds_correct_url_and_payload(monkeypatch, capture_messages):
    payload = sse_lines([{"choices": [{"delta": {"content": "x"}}]}])
    client = FakeAsyncClient(response=FakeStreamResponse(content=payload))
    install_client(monkeypatch, client)

    await _stream_model("t1", make_model(base_url="https://relay.example"), [])

    req = client.requests[0]
    assert req["url"] == "https://relay.example/v1/chat/completions"
    assert req["json"]["stream"] is True
    assert req["headers"]["Authorization"] == "Bearer sk-test"


async def test_stream_timeout_returns_error(monkeypatch, capture_messages):
    install_client(monkeypatch, FakeAsyncClient(raises=httpx.TimeoutException("timeout")))

    result = await _stream_model("t1", make_model(), [])
    # 超时后走 fallback，最终应返回错误信息
    assert result.startswith("[错误]")
    assert "超时" in result


async def test_stream_unsupported_vendor_falls_back_to_call_model(monkeypatch, capture_messages):
    """未支持的厂商（如 dashscope）走 _call_model 而非流式路径"""
    import api.routes.tasks as tasks_mod

    called = {}

    async def fake_call(model_info, messages):
        called["model"] = model_info["model_name"]
        return "非流式结果"

    monkeypatch.setattr(tasks_mod, "_call_model", fake_call)

    result = await _stream_model("t1", make_model(vendor="dashscope"), [])

    assert result == "非流式结果"
    assert called["model"] == "gpt-4o"


async def test_stream_fallback_on_exception(monkeypatch, capture_messages):
    """流式请求抛异常时应降级到非流式调用，并把结果切片推送"""
    import api.routes.tasks as tasks_mod

    class BoomClient:
        def stream(self, *args, **kwargs):
            raise RuntimeError("连接被重置")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    install_client(monkeypatch, BoomClient())

    async def fake_call(model_info, messages):
        return "降级后的完整结果"

    monkeypatch.setattr(tasks_mod, "_call_model", fake_call)

    result = await _stream_model("t1", make_model(), [])

    assert result == "降级后的完整结果"
    streaming = [m for m in capture_messages if m["type"] == "streaming"]
    assert len(streaming) >= 1
    assert all(m.get("is_error") is False for m in streaming)


async def test_stream_fallback_also_fails(monkeypatch, capture_messages):
    """流式与非流式都失败时应返回错误信息而非崩溃"""
    import api.routes.tasks as tasks_mod

    class BoomClient:
        def stream(self, *args, **kwargs):
            raise RuntimeError("连接被重置")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    install_client(monkeypatch, BoomClient())

    async def failing_call(model_info, messages):
        raise RuntimeError("彻底挂了")

    monkeypatch.setattr(tasks_mod, "_call_model", failing_call)

    result = await _stream_model("t1", make_model(), [])

    assert result.startswith("[错误]")
    assert "彻底挂了" in result
