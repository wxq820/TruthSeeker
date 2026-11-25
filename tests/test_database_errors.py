"""数据库异常路径测试：写入失败时不应崩溃，应返回 False

这些分支在生产中很少触发，但正是它们决定"数据库挂了整个应用会不会挂"。
"""


from db.database import Database


def test_update_task_with_no_fields_returns_false(tmp_db):
    """没有任何更新字段时应返回 False，而不是发出空 UPDATE"""
    assert tmp_db.update_task("t1") is False


def test_update_conversation_with_no_fields_returns_false(tmp_db):
    tmp_db.create_conversation("c1", "标题")
    assert tmp_db.update_conversation("c1") is False


def test_save_message_with_none_content_returns_false(tmp_db):
    """None 内容不应写入"""
    assert tmp_db.save_message("m1", "c1", role="user", content=None) is False


def test_update_message_with_none_content_returns_false(tmp_db):
    tmp_db.create_conversation("c1", "标题")
    tmp_db.save_message("m1", "c1", role="user", content="x")
    assert tmp_db.update_message("m1", None) is False


def test_save_prompt_preserves_created_at(tmp_db):
    tmp_db.save_prompt("p1", "role", "名称", "描述", "模板")
    first = tmp_db.get_prompt("p1")

    tmp_db.save_prompt("p1", "role", "新名称", "描述", "新模板")
    second = tmp_db.get_prompt("p1")

    assert second["created_at"] == first["created_at"]
    assert second["name"] == "新名称"


def test_init_default_prompts_is_idempotent(tmp_db):
    """重复初始化不应覆盖用户改过的模板"""
    tmp_db.init_default_prompts()
    tmp_db.save_prompt("initiator", "initiator", "我改的名字", "d", "我改的模板")

    tmp_db.init_default_prompts()
    prompt = tmp_db.get_prompt("initiator")
    assert prompt["prompt_template"] == "我改的模板"


def test_get_all_conversations_limit(tmp_db):
    for i in range(5):
        tmp_db.create_conversation(f"c{i}", f"标题{i}")
    assert len(tmp_db.get_all_conversations(limit=3)) == 3


def test_get_all_tasks_limit(tmp_db):
    for i in range(5):
        tmp_db.create_task(f"t{i}", f"标题{i}", f"需求{i}")
    assert len(tmp_db.get_all_tasks(limit=2)) == 2


def test_task_summary_truncates_long_requirement(tmp_db):
    tmp_db.create_task("t1", "标题", "长" * 200)
    summary = tmp_db.get_all_tasks()[0]
    assert summary.requirement_preview.endswith("...")
    assert len(summary.requirement_preview) == 103


def test_conversations_is_pinned_migration(tmp_path):
    """老库缺 is_pinned 列时应自动补上"""
    import sqlite3

    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE conversations (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            preview TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    db = Database(str(db_path))
    with db.get_connection() as c:
        columns = [row[1] for row in c.execute("PRAGMA table_info(conversations)")]
    assert "is_pinned" in columns
