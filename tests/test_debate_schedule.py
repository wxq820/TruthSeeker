"""run_debate 调度逻辑测试：mock 模型调用，验证角色分配、干预行为、落库"""

import asyncio

import api.routes.tasks as tasks_mod
import pytest
from api.routes.tasks import run_debate

from utils.state_enum import TaskStatus

MODELS = [
    {"id": "m1", "vendor": "openai", "model_name": "model-1", "api_key": "k",
     "base_url": "https://relay.example/v1", "enable": True, "sort_index": 0},
    {"id": "m2", "vendor": "openai", "model_name": "model-2", "api_key": "k",
     "base_url": "https://relay.example/v1", "enable": True, "sort_index": 1},
]


@pytest.fixture()
def debate_env(tmp_db, monkeypatch):
    tasks_mod.tasks_storage.clear()
    tasks_mod.models_storage.clear()
    for m in MODELS:
        tasks_mod.models_storage[m["id"]] = dict(m)

    calls = []

    async def fake_stream(task_id, model_info, messages):
        calls.append({"model": model_info["id"], "messages": messages})
        return f"{model_info['model_name']} 的发言"

    async def fake_call(model_info, messages):
        calls.append({"model": model_info["id"], "messages": messages, "final": True})
        return "终审报告内容"

    monkeypatch.setattr(tasks_mod, "_stream_model", fake_stream)
    monkeypatch.setattr(tasks_mod, "_call_model", fake_call)
    return calls


def make_task(rounds=1, model_ids=("m1", "m2")):
    task_id = "t1"
    tasks_mod.tasks_storage[task_id] = {
        "task_id": task_id,
        "title": "测试任务",
        "requirement": "辩题内容",
        "state": "MODEL_GENERATING",
        "current_round": 0,
        "target_rounds": rounds,
        "model_ids": list(model_ids),
        "created_at": "",
        "updated_at": "",
    }
    return task_id


async def wait_for_state(task, state, timeout=10):
    loop = asyncio.get_event_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if task.get("state") == state:
            return
        await asyncio.sleep(0.02)
    raise TimeoutError(f"等待状态 {state} 超时，当前 {task.get('state')}")


async def test_single_round_roles_and_completion(debate_env):
    task_id = make_task(rounds=1)
    tasks_mod.get_db().create_task(task_id, "测试任务", "辩题内容")

    await asyncio.wait_for(run_debate(task_id), timeout=15)
    task = tasks_mod.tasks_storage[task_id]

    # 第 1 轮：首个模型立论，第二个模型辩驳（末位不再是终审者）
    assert [r["role"] for r in task["responses"]] == ["initiator", "evolver"]
    # 最后一轮结束后额外生成终审报告
    assert task["final_report"] == "终审报告内容"
    assert task["state"] == "ALL_FINISH"

    row = tasks_mod.get_db().get_task(task_id)
    assert row["status"] == TaskStatus.COMPLETED.value
    assert row["final_conclusion"] == "终审报告内容"
    assert len(tasks_mod.get_db().get_task_responses(task_id)) == 2


async def test_multi_round_continue(debate_env):
    task_id = make_task(rounds=2)
    tasks_mod.get_db().create_task(task_id, "测试任务", "辩题内容")

    runner = asyncio.ensure_future(run_debate(task_id))
    task = tasks_mod.tasks_storage[task_id]

    await wait_for_state(task, "WAITING_USER")
    task["last_interrupt"] = {"action": "CONTINUE", "content": None, "timestamp": ""}

    await asyncio.wait_for(runner, timeout=15)

    roles = [r["role"] for r in task["responses"]]
    # 第 1 轮 initiator + 辩驳者，之后每轮全部辩驳者，末尾终审报告
    assert roles == ["initiator", "evolver", "evolver", "evolver"]
    assert task["final_report"] == "终审报告内容"
    assert len(debate_env) == 5  # 4 次发言 + 1 次终审


async def test_modify_injects_user_content(debate_env):
    task_id = make_task(rounds=2)
    tasks_mod.get_db().create_task(task_id, "测试任务", "辩题内容")

    runner = asyncio.ensure_future(run_debate(task_id))
    task = tasks_mod.tasks_storage[task_id]

    await wait_for_state(task, "WAITING_USER")
    task["last_interrupt"] = {"action": "MODIFY", "content": "请聚焦事实核查", "timestamp": ""}

    await asyncio.wait_for(runner, timeout=15)

    # 第 2 轮的两个辩驳者 prompt 都应包含用户注入的意见
    assert "请聚焦事实核查" in debate_env[2]["messages"][0]["content"]
    assert "请聚焦事实核查" in debate_env[3]["messages"][0]["content"]

    # 终审报告 prompt 应包含用户最终意见
    assert "请聚焦事实核查" in debate_env[4]["messages"][0]["content"]

    # 干预记录落库
    rows = tasks_mod.get_db().get_task_interventions(task_id)
    assert len(rows) == 1
    assert rows[0]["action"] == "MODIFY"
    assert rows[0]["content"] == "请聚焦事实核查"


async def test_stop_cancels_task(debate_env):
    task_id = make_task(rounds=3)
    tasks_mod.get_db().create_task(task_id, "测试任务", "辩题内容")

    runner = asyncio.ensure_future(run_debate(task_id))
    task = tasks_mod.tasks_storage[task_id]

    await wait_for_state(task, "WAITING_USER")
    task["last_interrupt"] = {"action": "STOP", "content": None, "timestamp": ""}

    await asyncio.wait_for(runner, timeout=15)

    assert task["state"] == "ALL_FINISH"
    assert task.get("final_report") is None
    # 只执行了第 1 轮的两次发言
    assert len(debate_env) == 2

    row = tasks_mod.get_db().get_task(task_id)
    assert row["status"] == TaskStatus.CANCELLED.value


async def test_error_response_persisted_as_failed(debate_env, monkeypatch):
    async def failing_stream(task_id, model_info, messages):
        return "[错误] 401 未授权"

    monkeypatch.setattr(tasks_mod, "_stream_model", failing_stream)

    task_id = make_task(rounds=1)
    tasks_mod.get_db().create_task(task_id, "测试任务", "辩题内容")

    await asyncio.wait_for(run_debate(task_id), timeout=15)

    rows = tasks_mod.get_db().get_task_responses(task_id)
    assert rows[0]["status"] == "FAILED"
    assert "401" in rows[0]["error_message"]


async def test_no_enabled_models_sends_error(debate_env):
    tasks_mod.models_storage["m1"]["enable"] = False
    tasks_mod.models_storage["m2"]["enable"] = False

    task_id = make_task(rounds=1)
    await asyncio.wait_for(run_debate(task_id), timeout=5)
    assert debate_env == []
