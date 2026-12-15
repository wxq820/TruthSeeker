"""C7: Agent 决策轨迹测试 —— 结构、耗时、落库、回放、agent_loop 集成。"""

import asyncio
import json

import pytest
from core.agent_loop import ModelReply, agent_loop
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec
from core.trace import (
    PHASE_FINALIZE,
    PHASE_MODEL_CALL,
    PHASE_TOOL_CALL,
    PHASE_TOOL_RESULT,
    STATUS_ERROR,
    STATUS_SUCCESS,
    STATUS_TIMEOUT,
    TraceEvent,
    TraceRecorder,
    replay_trace,
)
from db.database import Database


@pytest.fixture()
def db(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    database.create_task("t-trace", "title", "requirement")
    return database


def test_trace_event_roundtrip():
    event = TraceEvent(
        task_id="t1",
        step=2,
        timestamp="2026-01-01T00:00:00",
        phase=PHASE_TOOL_CALL,
        tool_name="web_search",
        tool_args={"query": "模型上下文协议"},
        status=STATUS_SUCCESS,
        elapsed_ms=12,
    )
    restored = TraceEvent.from_dict(event.to_dict())
    assert restored == event
    assert json.loads(json.dumps(event.to_dict(), ensure_ascii=False))["tool_name"] == "web_search"


def test_recorder_all_phases_and_seq():
    recorder = TraceRecorder("t1", model_name="gpt-4o")
    recorder.add_model_call(
        step=1,
        messages=[{"role": "user", "content": "hello"}],
        reply_text="thinking...",
        elapsed_ms=10,
    )
    recorder.add_tool_call(step=1, tool_name="search", tool_args={"q": "x"})
    recorder.add_tool_result(
        step=1, tool_name="search", result="found", elapsed_ms=50
    )
    recorder.add_finalize(step=1, text="answer", termination="natural", elapsed_ms=60)

    events = recorder.to_list()
    assert [e["phase"] for e in events] == [
        PHASE_MODEL_CALL, PHASE_TOOL_CALL, PHASE_TOOL_RESULT, PHASE_FINALIZE
    ]
    assert [e["seq"] for e in events] == [1, 2, 3, 4]
    assert events[0]["model_name"] == "gpt-4o"
    assert events[0]["tokens_used"] > 0
    assert events[0]["elapsed_ms"] == 10
    assert events[1]["tool_args"] == {"q": "x"}
    assert events[2]["tool_result_preview"] == "found"
    assert events[3]["reasoning_preview"] == "answer"


def test_recorder_error_and_timeout_status():
    recorder = TraceRecorder("t1")
    recorder.add_model_call(
        step=1, messages=[], reply_text="", elapsed_ms=5, error="rate limit"
    )
    recorder.add_tool_result(
        step=1, tool_name="search", result=None, elapsed_ms=1000,
        status=STATUS_TIMEOUT, error="timeout after 1s"
    )
    events = recorder.to_list()
    assert events[0]["status"] == STATUS_ERROR
    assert events[0]["error_message"] == "rate limit"
    assert events[1]["status"] == STATUS_TIMEOUT
    assert "timeout" in events[1]["tool_result_preview"]


def test_reasoning_preview_truncated_to_200():
    recorder = TraceRecorder("t1")
    recorder.add_model_call(
        step=1, messages=[], reply_text="x" * 500, elapsed_ms=1
    )
    assert len(recorder.to_list()[0]["reasoning_preview"]) == 200


def test_sink_called_on_each_event():
    seen = []
    recorder = TraceRecorder("t1", sinks=[seen.append])
    recorder.add(PHASE_MODEL_CALL, step=1)
    recorder.add(PHASE_FINALIZE, step=1)
    assert len(seen) == 2
    assert all(isinstance(e, TraceEvent) for e in seen)


def test_db_persistence(db):
    recorder = TraceRecorder("t-trace", sinks=[db.save_trace_event])
    recorder.add_model_call(step=1, messages=[], reply_text="think", elapsed_ms=7)
    recorder.add_tool_call(step=1, tool_name="search", tool_args={"q": "mcp"})
    recorder.add_tool_result(
        step=1, tool_name="search", result="MCP is a protocol", elapsed_ms=42
    )
    recorder.add_finalize(step=1, text="done", termination="natural")

    rows = db.get_task_trace("t-trace")
    assert len(rows) == 4
    assert rows[0]["phase"] == "model_call"
    assert rows[0]["elapsed_ms"] == 7
    assert rows[1]["tool_args"] == {"q": "mcp"}
    assert rows[2]["tool_result_preview"] == "MCP is a protocol"
    assert rows[3]["phase"] == "finalize"


def test_db_persists_error_status(db):
    recorder = TraceRecorder("t-trace", sinks=[db.save_trace_event])
    recorder.add_tool_result(
        step=2, tool_name="search", result=None, elapsed_ms=3,
        status=STATUS_ERROR, error="TAVILY_API_KEY is not set"
    )
    rows = db.get_task_trace("t-trace")
    assert rows[0]["status"] == "error"
    assert rows[0]["error_message"] == "TAVILY_API_KEY is not set"


def test_replay_trace_readable():
    recorder = TraceRecorder("t1")
    recorder.add_model_call(step=1, messages=[], reply_text="let me search", elapsed_ms=1)
    recorder.add_tool_call(step=1, tool_name="search", tool_args={"q": "mcp"})
    recorder.add_tool_result(step=1, tool_name="search", result="result", elapsed_ms=2)
    recorder.add_finalize(step=1, text="answer", termination="natural")
    text = replay_trace(recorder.to_list())
    assert "模型调用" in text
    assert "search" in text
    assert "工具结果" in text
    assert "收敛" in text


@pytest.mark.asyncio()
async def test_agent_loop_writes_trace_with_failed_tool():
    """agent_loop 集成：模型调用 + 工具调用 + 失败结果 + finalize 全部入 trace。"""
    recorder = TraceRecorder("t-loop", model_name="mock-model")
    registry = ToolRegistry()
    registry.register(
        ToolSpec(name="search", description="search", parameters={"type": "object", "properties": {}}),
        lambda args: (_ for _ in ()).throw(RuntimeError("backend down")),
    )

    call_count = 0

    async def caller(messages, tools):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelReply(
                text="",
                tool_calls=[{"id": "c1", "name": "search", "arguments": {}}],
            )
        return ModelReply(text="工具失败，我无法核实")

    result = await agent_loop(
        [{"role": "user", "content": "hello"}],
        caller,
        tool_registry=registry,
        trace_recorder=recorder,
    )

    events = recorder.to_list()
    phases = [e["phase"] for e in events]
    assert PHASE_MODEL_CALL in phases
    assert PHASE_TOOL_CALL in phases
    assert PHASE_TOOL_RESULT in phases
    assert PHASE_FINALIZE in phases
    tool_result = next(e for e in events if e["phase"] == PHASE_TOOL_RESULT)
    assert tool_result["status"] == STATUS_ERROR
    assert "backend down" in tool_result["error_message"]
    assert result.verification_status == "unavailable"


@pytest.mark.asyncio()
async def test_agent_loop_trace_success_path():
    recorder = TraceRecorder("t-loop")
    registry = ToolRegistry()
    registry.register(
        ToolSpec(name="search", description="search", parameters={"type": "object", "properties": {}}),
        lambda args: asyncio.sleep(0, result="ok"),
    )

    call_count = 0

    async def caller(messages, tools):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelReply(
                text="", tool_calls=[{"id": "c1", "name": "search", "arguments": {}}]
            )
        return ModelReply(text="verified answer")

    await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=registry,
        trace_recorder=recorder,
    )
    result_event = next(
        e for e in recorder.to_list() if e["phase"] == PHASE_TOOL_RESULT
    )
    assert result_event["status"] == STATUS_SUCCESS
    assert result_event["tool_result_preview"] == "ok"
    assert result_event["elapsed_ms"] >= 0


def test_api_trace_endpoint(db, monkeypatch):
    """GET /api/tasks/{id}/trace 返回完整轨迹。"""
    from api.routes import tasks as tasks_module
    from fastapi.testclient import TestClient
    from main import app

    recorder = TraceRecorder("t-trace", sinks=[db.save_trace_event])
    recorder.add_model_call(step=1, messages=[], reply_text="x", elapsed_ms=1)
    recorder.add_finalize(step=1, text="y", termination="natural")

    monkeypatch.setattr(tasks_module, "get_db", lambda: db)
    client = TestClient(app)
    resp = client.get("/api/tasks/t-trace/trace")
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_id"] == "t-trace"
    assert data["count"] == 2
    assert data["events"][0]["phase"] == "model_call"
