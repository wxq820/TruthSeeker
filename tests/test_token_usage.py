"""A6：token_usage 表落库与按 task 聚合测试。"""

from db.database import Database


def test_save_and_aggregate_token_usage(tmp_path):
    db = Database(str(tmp_path / "usage.db"))
    assert db.save_token_usage("task1", "gpt-4o", 100, 50, 0.00125)
    assert db.save_token_usage("task1", "gpt-4o", 100, 50, 0.00125, is_estimated=True)

    summary = db.get_task_token_usage("task1")
    assert summary["prompt_tokens"] == 200
    assert summary["completion_tokens"] == 100
    assert summary["total_tokens"] == 300
    assert summary["calls"] == 2
    assert abs(summary["cost_usd"] - 0.0025) < 1e-9


def test_empty_task_token_usage_is_zero(tmp_path):
    db = Database(str(tmp_path / "usage.db"))
    summary = db.get_task_token_usage("missing")
    assert summary["total_tokens"] == 0
    assert summary["cost_usd"] == 0
    assert summary["calls"] == 0


def test_token_usage_isolated_per_task(tmp_path):
    db = Database(str(tmp_path / "usage.db"))
    db.save_token_usage("a", "m", 10, 5, 0.001)
    db.save_token_usage("b", "m", 20, 10, 0.002)
    assert db.get_task_token_usage("a")["total_tokens"] == 15
    assert db.get_task_token_usage("b")["total_tokens"] == 30
