"""B2：幻觉检出集质量门槛测试（数量/覆盖/难度/防污染）。"""

from pathlib import Path

from backend.eval.dataset import load_dataset, sample_dataset

ROOT = Path(__file__).parent.parent
DATASET = ROOT / "data" / "eval" / "hallucination_v1.json"
METHOD_DOC = ROOT / "docs" / "EVAL_METHOD.md"


def _samples():
    _, samples = load_dataset(DATASET)
    return samples


def test_sample_count_in_range():
    assert 30 <= len(_samples()) <= 50


def test_hallucination_types_cover_at_least_three():
    types = {s.hallucination_type for s in _samples()}
    assert len(types) >= 3


def test_difficulty_levels_have_five_each():
    samples = _samples()
    for level in ("easy", "medium", "hard"):
        assert sum(s.difficulty == level for s in samples) >= 5


def test_every_sample_has_challenge_points():
    assert all(s.expected_challenge_points for s in _samples())


def test_generated_by_is_not_openai_family():
    """B2 人工构造，judge 用 OpenAI 族；此处防止混入同源样本。"""
    for s in _samples():
        assert s.generated_by == "human-manual"
        assert "gpt" not in s.generated_by.lower()
        assert "openai" not in s.generated_by.lower()


def test_no_internal_doc_leakage():
    """样本不得引用阶段 D 的模拟企业文档标题。"""
    internal_titles = ("API 设计规范", "数据安全红线", "发布流程要求", "日志规范", "依赖管理规范",
                       "权限与访问控制", "数据库迁移流程", "监控与告警规范", "技术债登记与偿还")
    for s in _samples():
        for title in internal_titles:
            assert title not in s.claim and title not in s.topic


def test_sampling_is_reproducible_and_sized():
    samples = _samples()
    picked = sample_dataset(samples, 8, seed=42)
    assert len(picked) == 8
    assert picked == sample_dataset(samples, 8, seed=42)


def test_eval_method_doc_records_manual_review():
    doc = METHOD_DOC.read_text(encoding="utf-8")
    assert "human-manual" in doc
    assert "抽查" in doc
    assert "OpenAI" in doc  # 异源声明
