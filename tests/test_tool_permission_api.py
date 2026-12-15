"""C6: 工具权限确认端点测试 —— POST 唤醒等待中的 agent 循环。"""

import asyncio

import pytest
from api.routes import tasks as tasks_mod
from core.agent_loop import PermissionRequest


@pytest.mark.asyncio()
async def test_permission_endpoint_wakes_waiter():
    """callback 阻塞等待，POST 端点 set event 后返回 True。"""
    task_id = "perm-task-1"
    tasks_mod.tasks_storage[task_id] = {"state": "MODEL_GENERATING"}

    callback = tasks_mod.make_permission_callback(task_id)
    req = PermissionRequest("req-1", "write_file", {"message": "x"}, "call-1")

    result = {}

    async def run_callback():
        result["approved"] = await callback(req)

    task = asyncio.create_task(run_callback())
    await asyncio.sleep(0.05)  # 让 callback 注册 waiter 并开始等待

    assert "req-1" in tasks_mod._permission_waiters[task_id]
    assert not task.done()

    response = await tasks_mod.decide_tool_permission(
        task_id,
        tasks_mod.ToolPermissionDecision(request_id="req-1", approved=True),
    )
    assert response["approved"] is True

    await asyncio.wait_for(task, timeout=1)
    assert result["approved"] is True
    assert "req-1" not in tasks_mod._permission_waiters[task_id]

    # 清理
    tasks_mod.tasks_storage.pop(task_id, None)


@pytest.mark.asyncio()
async def test_permission_endpoint_unknown_request():
    """未知 request_id 返回 404（已回答/过期/错 task）。"""
    task_id = "perm-task-2"
    tasks_mod.tasks_storage[task_id] = {"state": "MODEL_GENERATING"}
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await tasks_mod.decide_tool_permission(
            task_id,
            tasks_mod.ToolPermissionDecision(request_id="nonexistent", approved=True),
        )
    assert exc.value.status_code == 404
    tasks_mod.tasks_storage.pop(task_id, None)


@pytest.mark.asyncio()
async def test_permission_callback_timeout_defaults_deny(monkeypatch):
    """超时默认拒绝（安全默认）。"""
    task_id = "perm-task-3"
    tasks_mod.tasks_storage[task_id] = {"state": "MODEL_GENERATING"}
    monkeypatch.setattr(tasks_mod, "PERMISSION_TIMEOUT_SECONDS", 0.05)

    callback = tasks_mod.make_permission_callback(task_id)
    req = PermissionRequest("req-3", "write_file", {"message": "x"})

    approved = await callback(req)
    assert approved is False
    tasks_mod.tasks_storage.pop(task_id, None)


@pytest.mark.asyncio()
async def test_state_callback_updates_task_state():
    """state_callback 把 task 状态切到 WAITING_TOOL_PERMISSION。"""
    task_id = "perm-task-4"
    tasks_mod.tasks_storage[task_id] = {"state": "MODEL_GENERATING"}

    callback = tasks_mod.make_state_callback(task_id)
    await callback("WAITING_TOOL_PERMISSION", {"request_id": "r1"})

    assert tasks_mod.tasks_storage[task_id]["state"] == "WAITING_TOOL_PERMISSION"
    tasks_mod.tasks_storage.pop(task_id, None)
