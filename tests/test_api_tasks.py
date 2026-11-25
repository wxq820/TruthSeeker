"""任务 API 端到端测试（FastAPI TestClient）"""

import api.routes.tasks as tasks_mod
import pytest

from utils.state_enum import TaskStatus


@pytest.fixture(autouse=True)
def clear_tasks():
    """每个用例前后清空内存任务状态"""
    tasks_mod.tasks_storage.clear()
    yield
    tasks_mod.tasks_storage.clear()


def test_create_task_persists_to_db(client, tmp_db):
    resp = client.post("/api/tasks", json={"requirement": "AI 会取代程序员吗", "target_rounds": 2})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True

    task_id = body["task_id"]
    assert task_id in tasks_mod.tasks_storage

    row = tmp_db.get_task(task_id)
    assert row is not None
    assert row["requirement"] == "AI 会取代程序员吗"
    assert row["status"] == TaskStatus.PENDING.value


def test_create_task_derives_title_from_requirement(client):
    resp = client.post("/api/tasks", json={"requirement": "短标题"})
    title = resp.json()["title"]
    # 无显式 title 时用 requirement 前 30 字 + 省略号
    assert title.startswith("短标题")
    assert title.endswith("...")


def test_create_task_uses_explicit_title(client):
    resp = client.post("/api/tasks", json={"requirement": "x", "title": "我的标题"})
    assert resp.json()["title"] == "我的标题"


def test_get_task_from_memory(client):
    task_id = client.post("/api/tasks", json={"requirement": "辩题"}).json()["task_id"]
    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["task_id"] == task_id


def test_get_task_falls_back_to_db_after_restart(client, tmp_db):
    """内存丢失后应能从 SQLite 读回任务详情"""
    task_id = client.post("/api/tasks", json={"requirement": "重启前的辩题"}).json()["task_id"]
    # 模拟重启：清空内存存储
    tasks_mod.tasks_storage.clear()

    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["task_id"] == task_id
    assert body["requirement"] == "重启前的辩题"


def test_get_task_not_found(client):
    resp = client.get("/api/tasks/nonexistent")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_get_task_status_progress(client):
    task_id = client.post("/api/tasks", json={"requirement": "x", "target_rounds": 4}).json()["task_id"]
    resp = client.get(f"/api/tasks/{task_id}/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["state"] == "INIT"
    assert body["current_round"] == 0
    assert body["target_rounds"] == 4
    assert body["progress_percent"] == 0.0


def test_get_task_status_progress_advances(client):
    task_id = client.post("/api/tasks", json={"requirement": "x", "target_rounds": 4}).json()["task_id"]
    tasks_mod.tasks_storage[task_id]["state"] = "MODEL_GENERATING"
    tasks_mod.tasks_storage[task_id]["current_round"] = 2

    body = client.get(f"/api/tasks/{task_id}/status").json()
    assert body["progress_percent"] == 50.0


def test_get_task_status_caps_at_95(client):
    """未完成状态进度上限 95%，避免前端显示已完成"""
    task_id = client.post("/api/tasks", json={"requirement": "x", "target_rounds": 2}).json()["task_id"]
    tasks_mod.tasks_storage[task_id]["state"] = "MODEL_GENERATING"
    tasks_mod.tasks_storage[task_id]["current_round"] = 99

    body = client.get(f"/api/tasks/{task_id}/status").json()
    assert body["progress_percent"] == 95.0


def test_get_task_status_all_finish_is_100(client):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    tasks_mod.tasks_storage[task_id]["state"] = "ALL_FINISH"
    assert client.get(f"/api/tasks/{task_id}/status").json()["progress_percent"] == 100.0


def test_get_task_status_not_found(client):
    resp = client.get("/api/tasks/nonexistent/status")
    assert resp.status_code == 404


def test_start_task_sets_state(client, tmp_db):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.post(f"/api/tasks/{task_id}/start")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert tasks_mod.tasks_storage[task_id]["state"] == "MODEL_GENERATING"

    row = tmp_db.get_task(task_id)
    assert row["status"] == TaskStatus.RUNNING.value


def test_start_task_not_found(client):
    resp = client.post("/api/tasks/nonexistent/start")
    assert resp.status_code == 404


def test_interrupt_continue_sets_last_interrupt(client):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.post(f"/api/tasks/{task_id}/interrupt", json={"action": "CONTINUE"})
    assert resp.status_code == 200

    interrupt = tasks_mod.tasks_storage[task_id]["last_interrupt"]
    assert interrupt["action"] == "CONTINUE"
    assert interrupt["content"] is None
    assert interrupt["timestamp"]


def test_interrupt_modify_carries_content(client):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.post(
        f"/api/tasks/{task_id}/interrupt",
        json={"action": "MODIFY", "content": "请聚焦事实核查"},
    )
    assert resp.status_code == 200
    assert tasks_mod.tasks_storage[task_id]["last_interrupt"]["content"] == "请聚焦事实核查"


def test_interrupt_modify_requires_content(client):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.post(f"/api/tasks/{task_id}/interrupt", json={"action": "MODIFY"})
    assert resp.status_code == 400
    assert "Content is required" in resp.json()["detail"]


def test_interrupt_invalid_action_rejected(client):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.post(f"/api/tasks/{task_id}/interrupt", json={"action": "EXPLODE"})
    assert resp.status_code == 400
    assert "Invalid action" in resp.json()["detail"]


def test_interrupt_not_found(client):
    resp = client.post("/api/tasks/nonexistent/interrupt", json={"action": "CONTINUE"})
    assert resp.status_code == 404


def test_list_tasks_merges_db_and_memory(client, tmp_db):
    # 一条只在数据库里的历史任务
    tmp_db.create_task("old", "旧任务", "旧需求")
    # 一条运行中的内存任务
    new_id = client.post("/api/tasks", json={"requirement": "新需求"}).json()["task_id"]

    tasks = client.get("/api/tasks").json()
    ids = {t["task_id"] for t in tasks}
    assert "old" in ids
    assert new_id in ids


def test_get_responses_from_db(client, tmp_db):
    from utils.state_enum import ModelResponse as ModelResponseRecord
    from utils.state_enum import RoleType

    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    tmp_db.save_model_response(
        task_id,
        ModelResponseRecord(
            model_id="m1", model_name="model-1", vendor="openai",
            role=RoleType.INITIATOR, content="立论内容",
        ),
        round_num=1, model_index=0,
    )

    rows = client.get(f"/api/tasks/{task_id}/responses").json()
    assert len(rows) == 1
    assert rows[0]["content"] == "立论内容"
    assert rows[0]["role"] == "initiator"
    # role_display 应翻译成中文
    assert rows[0]["role_display"] == "立论者"


def test_get_responses_not_found(client):
    resp = client.get("/api/tasks/nonexistent/responses")
    assert resp.status_code == 404


def test_delete_task_removes_from_memory_and_db(client, tmp_db):
    task_id = client.post("/api/tasks", json={"requirement": "x"}).json()["task_id"]
    resp = client.delete(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["success"] is True

    assert task_id not in tasks_mod.tasks_storage
    assert tmp_db.get_task(task_id) is None


def test_delete_task_is_idempotent(client):
    """删除不存在的任务不应报错"""
    resp = client.delete("/api/tasks/nonexistent")
    assert resp.status_code == 200
