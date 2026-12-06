"""对照算法与稳健性指标（PRD §6 的验证部分）。

TOPSIS 不是唯一解。这一模块提供：
1. SAW（Simple Additive Weighting，简单加权和）——最经典的替代方案，
   用同一套标准化值与权重算加权和直接排序。两套算法如果给出高度一致的
   Top-N，说明结论不是 TOPSIS 这个公式带来的，而是数据本身如此。
2. Top-N 重合度与名次相关，用于量化「换偏好 / 换算法，榜单动多少」。
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from src.config import DIMENSION_ORDER
from src.topsis import topsis


def saw_frame(z: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """简单加权和：v_ij = w_j · z_ij，得分 = Σ v_ij（越大越好）。"""
    v = z.mul(w, axis=1)
    score = v.sum(axis=1)
    out = pd.DataFrame({"SAW_Score": score}, index=z.index)
    # 归一到 0–100，便于和 TOPSIS 分数并排看（排序不受影响）
    lo, hi = score.min(), score.max()
    out["SAW_Score_100"] = 100.0 if hi - lo < 1e-12 else (score - lo) / (hi - lo) * 100
    return out


def top_k_ids(ranks: pd.Series, k: int) -> set:
    return set(ranks.nsmallest(k).index)


def top_k_overlap(ranks_a: pd.Series, ranks_b: pd.Series, k: int = 10) -> int:
    """两套排名在 Top-k 里命中了几套相同的房源。"""
    return len(top_k_ids(ranks_a, k) & top_k_ids(ranks_b, k))


def jaccard(ranks_a: pd.Series, ranks_b: pd.Series, k: int = 10) -> float:
    a, b = top_k_ids(ranks_a, k), top_k_ids(ranks_b, k)
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def rank_correlation(ranks_a: pd.Series, ranks_b: pd.Series) -> float:
    """名次的 Spearman 相关（对名次序列直接取 Pearson 等价于 Spearman）。"""
    joined = pd.concat([ranks_a, ranks_b], axis=1).dropna()
    if len(joined) < 3:
        return float("nan")
    return float(joined.iloc[:, 0].corr(joined.iloc[:, 1], method="pearson"))


def overlap_matrix(ranks: pd.DataFrame, k: int = 10) -> pd.DataFrame:
    """情景两两之间的 Top-k 重合数（对角线填 k）。"""
    names = list(ranks.columns)
    mat = pd.DataFrame(k, index=names, columns=names, dtype=float)
    for a, b in itertools.combinations(names, 2):
        n = top_k_overlap(ranks[a], ranks[b], k=k)
        mat.loc[a, b] = n
        mat.loc[b, a] = n
    return mat


def compare_with_saw(
    active: pd.DataFrame,
    z: pd.DataFrame,
    w: pd.Series,
    reference_label: str,
) -> dict:
    """TOPSIS vs SAW 的一致性对照。"""
    topsis_ranks = topsis(z, w)["Score"].rank(ascending=False, method="min")
    saw = saw_frame(z, w)
    saw_ranks = saw["SAW_Score"].rank(ascending=False, method="min")
    return {
        "对照": reference_label,
        "Top-3 重合": f"{top_k_overlap(topsis_ranks, saw_ranks, 3)}/3",
        "Top-10 重合": f"{top_k_overlap(topsis_ranks, saw_ranks, 10)}/10",
        "Top-10 雅卡尔": round(jaccard(topsis_ranks, saw_ranks, 10), 3),
        "名次相关 ρ": round(rank_correlation(topsis_ranks, saw_ranks), 4),
        "TOPSIS 榜首": active.loc[topsis_ranks.idxmin(), "Property_Name"],
        "SAW 榜首": active.loc[saw_ranks.idxmin(), "Property_Name"],
    }


def dimension_share_note(w_dim: pd.Series) -> str:
    return " ｜ ".join(f"{k} {w_dim[k]:.1%}" for k in DIMENSION_ORDER if isinstance(k, str))
