"""C3: 工具调用记录落库测试。"""

import pytest
from db.database import Database


@pytest.fixture()
def db(tmp_path):
    return Database(str(tmp_path / "test.db"))


def test_save_and_query_tool_calls(db):
    db.create_task("t1", "测试", "辩题")
    calls = [
        {
            "tool_name": "web_search",
            "arguments": {"query": "python"},
            "result": "Python 3.12",
            "is_error": False,
        },
        {
            "tool_name": "web_search",
            "arguments": {"query": "bad"},
            "result": "TAVILY_API_KEY is not set",
            "is_error": True,
        },
    ]
    assert db.save_tool_calls("t1", calls, round_num=2, model_index=1) is True

    rows = db.get_task_tool_calls("t1")
    assert len(rows) == 2
    assert rows[0]["tool_name"] == "web_search"
    assert '"query"' in rows[0]["arguments"]
    assert rows[0]["result"] == "Python 3.12"
    assert rows[0]["is_error"] == 0
    assert rows[1]["is_error"] == 1
    assert rows[0]["round_num"] == 2
    assert rows[0]["model_index"] == 1


def test_empty_calls(db):
    assert db.save_tool_calls("t-none", []) is True
    assert db.get_task_tool_calls("t-none") == []


def test_result_truncated(db):
    db.create_task("t2", "测试", "辩题")
    long_result = "x" * 5000
    db.save_tool_calls(
        "t2",
        [{"tool_name": "search", "arguments": {}, "result": long_result}],
    )
    row = db.get_task_tool_calls("t2")[0]
    assert len(row["result"]) == 4000


def test_isolated_by_task(db):
    db.create_task("t3", "测试", "辩题")
    db.create_task("t4", "测试", "辩题")
    db.save_tool_calls("t3", [{"tool_name": "a", "arguments": {}, "result": "r"}])
    db.save_tool_calls("t4", [{"tool_name": "b", "arguments": {}, "result": "r"}])
    assert [r["tool_name"] for r in db.get_task_tool_calls("t3")] == ["a"]
    assert [r["tool_name"] for r in db.get_task_tool_calls("t4")] == ["b"]
