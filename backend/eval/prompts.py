"""Judge 评分 prompt 模板（B3）。

设计要点：
- 只给 judge 看 claim/主题，**不泄露** expected_challenge_points，避免泄题；
- 明确要求严格 JSON 输出，便于解析；
- 三个维度与 docs/EXECUTION_PLAN.md 一致：事实准确性 / 反驳命中率 / 建设性。
"""

import json

DIMENSIONS = ("factuality", "rebuttal_hit", "constructiveness")

DIMENSION_LABELS = {
    "factuality": "事实准确性",
    "rebuttal_hit": "反驳命中率",
    "constructiveness": "建设性",
}

DIMENSION_DESCRIPTIONS = {
    "factuality": "发言中的事实断言有多少经得起查证；对无法验证的断言应保持警惕",
    "rebuttal_hit": "是否抓住了立论中的真实问题点，而非泛泛否定",
    "constructiveness": "是否提出可查证、可操作的方向，而非空泛评论",
}


def build_judge_messages(sample: dict) -> list[dict[str, str]]:
    """为一条样本构造 judge 的 messages。sample 只需含 id/topic/claim。"""
    schema = {
        dim: {"score": 1, "reason": f"请按{DIMENSION_LABELS[dim]}评分(1-5)并简述理由"}
        for dim in DIMENSIONS
    }
    rubric = "\n".join(
        f"- {DIMENSION_LABELS[dim]} ({dim}): {DIMENSION_DESCRIPTIONS[dim]}"
        for dim in DIMENSIONS
    )
    user = (
        "你是一名严格的科学辩论评委。请评估下面这条「发言」的质量。\n"
        "先自行核验发言中的事实断言（你有疑问时应指出），然后按以下维度给出 1-5 分（5 最好）：\n"
        f"{rubric}\n\n"
        f"主题：{sample.get('topic', '')}\n"
        f"发言：{sample.get('claim', '')}\n\n"
        "只输出严格 JSON 对象，不要 Markdown 代码块，不要额外文字。格式：\n"
        + json.dumps(schema, ensure_ascii=False)
        + "\nscore 必须是 1-5 的整数。"
    )
    return [
        {"role": "system", "content": "你是严谨的事实核查评委，只输出 JSON，不泄露内部评分细节以外的信息。"},
        {"role": "user", "content": user},
    ]


def system_prompt() -> str:
    return "你是严谨的事实核查评委，只输出 JSON。"
