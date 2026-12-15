"""F2: 手写 Fleiss' kappa（多评分者一致性，不引第三方统计库）。

输入是 N 个样本 × k 个评分者的类别编号（0..m-1），输出 kappa：
    P_i = (Σ_j n_ij² - k) / (k(k-1))      # 单样本内两两一致比例
    P̄   = mean(P_i)
    p_j = Σ_i n_ij / (Nk)                 # 全体评分中类别 j 的占比
    P_e = Σ_j p_j²
    κ   = (P̄ - P_e) / (1 - P_e)

k>=2、N>=2 才有意义；所有评分者完全一致时 κ=1。
"""

from __future__ import annotations

from typing import Any, Sequence


def fleiss_kappa(matrix: Sequence[Sequence[int]], categories: int | None = None) -> float:
    """计算 Fleiss' kappa；矩阵为 N×k 的类别编号。"""
    n = len(matrix)
    if n == 0:
        raise ValueError("empty rating matrix")
    k = len(matrix[0])
    if k < 2 or any(len(row) != k for row in matrix):
        raise ValueError("each sample needs >=2 raters with equal row length")
    labels = {label for row in matrix for label in row}
    if any(not isinstance(x, int) or isinstance(x, bool) or x < 0 for x in labels):
        raise ValueError("labels must be non-negative integers")
    m = categories if categories is not None else max(labels) + 1
    if m < 2:
        raise ValueError("need at least 2 categories")

    p_i: list[float] = []
    counts = [0] * m
    for row in matrix:
        if max(row) >= m:
            raise ValueError("label out of range")
        row_counts = [0] * m
        for label in row:
            row_counts[label] += 1
            counts[label] += 1
        p_i.append((sum(c * c for c in row_counts) - k) / (k * (k - 1)))

    p_bar = sum(p_i) / n
    total = n * k
    p_e = sum((c / total) ** 2 for c in counts)
    if abs(1.0 - p_e) < 1e-12:
        return 1.0  # 全体类别唯一：定义上完全一致
    return round((p_bar - p_e) / (1.0 - p_e), 4)


def agreement_report(
    ratings_by_sample: dict[str, list[int]],
    *,
    categories: int | None = None,
    threshold: float = 0.6,
) -> dict[str, Any]:
    """按样本 ID 字典计算 kappa，附统计口径与合格线。"""
    if not ratings_by_sample:
        raise ValueError("no ratings")
    matrix = list(ratings_by_sample.values())
    kappa = fleiss_kappa(matrix, categories=categories)
    raters = len(matrix[0])
    return {
        "kappa": kappa,
        "n_samples": len(matrix),
        "n_raters": raters,
        "categories": categories or (max(max(row) for row in matrix) + 1),
        "threshold": threshold,
        "meets_threshold": kappa >= threshold,
        "fallback_policy": (
            "kappa < 0.6 → 减至 2 judge → 仍 < 0.6 → 换 prompt 模板 → "
            "仍 < 0.6 → 接受现实并如实记录「judge 一致率有限，需谨慎引用」"
        ),
        "per_sample": {sid: list(row) for sid, row in ratings_by_sample.items()},
    }
