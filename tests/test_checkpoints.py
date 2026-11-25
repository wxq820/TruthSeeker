"""断点快照（checkpoints）测试

这批方法当前在生产代码里没有调用方（阶段 G2 会激活），
但它们已经存在，必须有测试保护 —— 否则激活时才发现是坏的。
"""

from utils.state_enum import AppState, SessionContext, TaskStatus


def make_session(task_id="t1", **overrides):
    ctx = SessionContext(
        task_id=task_id,
        current_round=2,
        total_models=3,
        state=AppState.MODEL_GENERATING,
        task_status=TaskStatus.RUNNING,
        user_requirement="辩题内容",
    )
    for k, v in overrides.items():
        setattr(ctx, k, v)
    return ctx


def test_save_checkpoint(tmp_db):
    tmp_db.create_task("t1", "标题", "需求")
    session = make_session()
    history = [{"role": "initiator", "content": "立论"}]

    assert tmp_db.save_checkpoint("t1", session, history)

    row = tmp_db.load_checkpoint("t1")
    assert row is not None
    assert row["task_id"] == "t1"


def test_load_checkpoint_returns_none_for_unknown_task(tmp_db):
    assert tmp_db.load_checkpoint("ghost") is None


def test_checkpoint_preserves_created_at_on_update(tmp_db):
    """二次保存应保留首次创建时间，只更新 updated_at"""
    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_checkpoint("t1", make_session(), [])

    first = tmp_db.load_checkpoint("t1")
    tmp_db.save_checkpoint("t1", make_session(current_round=5), [])
    second = tmp_db.load_checkpoint("t1")

    assert second["created_at"] == first["created_at"]


def test_checkpoint_is_replaced_not_duplicated(tmp_db):
    """同一 task_id 多次保存只保留一条"""
    tmp_db.create_task("t1", "标题", "需求")
    for i in range(3):
        tmp_db.save_checkpoint("t1", make_session(current_round=i), [])

    with tmp_db.get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM checkpoints WHERE task_id = ?", ("t1",)
        ).fetchone()[0]
    assert count == 1


def test_checkpoint_session_context_is_valid_json(tmp_db):
    """session_context 应能被 SessionContext 重新解析"""
    import json

    from utils.state_enum import SessionContext

    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_checkpoint("t1", make_session(), [])

    row = tmp_db.load_checkpoint("t1")
    restored = SessionContext.model_validate(json.loads(row["session_context"]))
    assert restored.task_id == "t1"
    assert restored.current_round == 2
    assert restored.user_requirement == "辩题内容"


def test_checkpoint_debate_history_is_valid_json(tmp_db):
    import json

    tmp_db.create_task("t1", "标题", "需求")
    history = [{"role": "initiator", "content": "立论"}]
    tmp_db.save_checkpoint("t1", make_session(), history)

    row = tmp_db.load_checkpoint("t1")
    assert json.loads(row["debate_history"]) == history


def test_delete_checkpoint(tmp_db):
    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_checkpoint("t1", make_session(), [])

    assert tmp_db.delete_checkpoint("t1")
    assert tmp_db.load_checkpoint("t1") is None


def test_delete_checkpoint_for_unknown_task_is_safe(tmp_db):
    assert tmp_db.delete_checkpoint("ghost") is True


def test_get_latest_checkpoint_task_id(tmp_db):
    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_checkpoint("t1", make_session(), [])

    assert tmp_db.get_latest_checkpoint_task_id() == "t1"


def test_get_latest_checkpoint_task_id_empty_db(tmp_db):
    assert tmp_db.get_latest_checkpoint_task_id() is None


def test_delete_task_cascades_to_checkpoints(tmp_db):
    """删除任务时快照也应被清理，不能留孤儿数据"""
    tmp_db.create_task("t1", "标题", "需求")
    tmp_db.save_checkpoint("t1", make_session(), [])

    assert tmp_db.delete_task("t1")
    assert tmp_db.load_checkpoint("t1") is None
