"""db/database.py CRUD 往返测试"""

from datetime import datetime

from utils.state_enum import (
    InterventionAction,
    ModelStatus,
    RoleType,
    TaskStatus,
)
from utils.state_enum import (
    ModelResponse as ModelResponseRecord,
)


def test_task_create_update_get(tmp_db):
    assert tmp_db.create_task("t1", "标题", "需求内容")

    row = tmp_db.get_task("t1")
    assert row["title"] == "标题"
    assert row["status"] == TaskStatus.PENDING.value

    assert tmp_db.update_task(
        "t1", status=TaskStatus.COMPLETED, total_rounds=3, models_used=2,
        final_conclusion="结论", completed_at=datetime.now(),
    )
    row = tmp_db.get_task("t1")
    assert row["status"] == TaskStatus.COMPLETED.value
    assert row["total_rounds"] == 3
    assert row["models_used"] == 2
    assert row["final_conclusion"] == "结论"
    assert row["completed_at"]


def test_get_all_tasks(tmp_db):
    for i in range(3):
        tmp_db.create_task(f"t{i}", f"标题{i}", f"需求{i}")
    tasks = tmp_db.get_all_tasks()
    assert len(tasks) == 3
    assert all(t.task_id.startswith("t") for t in tasks)


def test_model_response_roundtrip(tmp_db):
    tmp_db.create_task("t1", "标题", "需求")
    record = ModelResponseRecord(
        model_id="m1", model_name="model-1", vendor="openai",
        role=RoleType.INITIATOR, content="观点内容",
        status=ModelStatus.SUCCESS,
    )
    assert tmp_db.save_model_response("t1", record, round_num=1, model_index=0)

    rows = tmp_db.get_task_responses("t1")
    assert len(rows) == 1
    assert rows[0]["model_id"] == "m1"
    assert rows[0]["role"] == RoleType.INITIATOR.value
    assert rows[0]["content"] == "观点内容"
    assert rows[0]["round_num"] == 1


def test_failed_response_keeps_error_message(tmp_db):
    tmp_db.create_task("t1", "标题", "需求")
    record = ModelResponseRecord(
        model_id="m1", model_name="model-1", vendor="openai",
        role=RoleType.EVOLVER, content="[错误] key 无效",
        status=ModelStatus.FAILED, error_message="[错误] key 无效",
    )
    tmp_db.save_model_response("t1", record, 1, 0)
    row = tmp_db.get_task_responses("t1")[0]
    assert row["status"] == ModelStatus.FAILED.value
    assert row["error_message"] == "[错误] key 无效"


def test_intervention_roundtrip(tmp_db):
    from utils.state_enum import InterventionRecord

    tmp_db.create_task("t1", "标题", "需求")
    record = InterventionRecord(
        round=1, model_index=1,
        action=InterventionAction.MODIFY, content="请补充证据",
    )
    assert tmp_db.save_intervention("t1", record)
    rows = tmp_db.get_task_interventions("t1")
    assert len(rows) == 1
    assert rows[0]["action"] == InterventionAction.MODIFY.value
    assert rows[0]["content"] == "请补充证据"


def test_delete_task_cascades(tmp_db):
    from utils.state_enum import InterventionRecord

    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_model_response(
        "t1",
        ModelResponseRecord(
            model_id="m1", model_name="model-1", vendor="openai",
            role=RoleType.INITIATOR, content="c",
        ),
        1, 0,
    )
    tmp_db.save_intervention(
        "t1",
        InterventionRecord(round=1, model_index=0, action=InterventionAction.CONTINUE),
    )

    assert tmp_db.delete_task("t1")
    assert tmp_db.get_task("t1") is None
    assert tmp_db.get_task_responses("t1") == []
    assert tmp_db.get_task_interventions("t1") == []


def test_conversation_and_messages(tmp_db):
    assert tmp_db.create_conversation("c1", "对话标题", "预览")

    conv = tmp_db.get_conversation("c1")
    assert conv["title"] == "对话标题"

    tmp_db.save_message("msg1", "c1", role="user", content="你好")
    tmp_db.save_message("msg2", "c1", role="model", content="回答", model_name="m", vendor="v")
    messages = tmp_db.get_conversation_messages("c1")
    assert [m["id"] for m in messages] == ["msg1", "msg2"]

    assert tmp_db.update_conversation("c1", title="新标题", is_pinned=True)
    conv = tmp_db.get_conversation("c1")
    assert conv["title"] == "新标题"
    assert bool(conv["is_pinned"]) is True

    assert tmp_db.delete_conversation("c1")
    assert tmp_db.get_conversation("c1") is None
    assert tmp_db.get_conversation_messages("c1") == []
