"""Baseline algorithms and robustness metrics (PRD §6 validation).

TOPSIS is not the only aggregator. This module provides:
1. SAW (Simple Additive Weighting) as a classic linear baseline using the same
   normalized values and weights. High Top-N agreement confirms that rankings
   stem from the underlying data rather than formula bias.
2. Top-N overlap and rank correlation to quantify sensitivity across methods/profiles.
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from src.config import DIMENSION_ORDER
from src.topsis import topsis


def saw_frame(z: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """Simple Additive Weighting: v_ij = w_j * z_ij, Score = sum(v_ij)."""
    v = z.mul(w, axis=1)
    score = v.sum(axis=1)
    out = pd.DataFrame({"SAW_Score": score}, index=z.index)
    # Rescale to 0-100 for side-by-side comparison with TOPSIS (order unchanged)
    lo, hi = score.min(), score.max()
    out["SAW_Score_100"] = 100.0 if hi - lo < 1e-12 else (score - lo) / (hi - lo) * 100
    return out


def top_k_ids(ranks: pd.Series, k: int) -> set:
    return set(ranks.nsmallest(k).index)


def top_k_overlap(ranks_a: pd.Series, ranks_b: pd.Series, k: int = 10) -> int:
    """Count how many listings appear in both Top-k sets."""
    return len(top_k_ids(ranks_a, k) & top_k_ids(ranks_b, k))


def jaccard(ranks_a: pd.Series, ranks_b: pd.Series, k: int = 10) -> float:
    a, b = top_k_ids(ranks_a, k), top_k_ids(ranks_b, k)
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def rank_correlation(ranks_a: pd.Series, ranks_b: pd.Series) -> float:
    """Spearman rank correlation (Pearson correlation on rank vectors)."""
    joined = pd.concat([ranks_a, ranks_b], axis=1).dropna()
    if len(joined) < 3:
        return float("nan")
    return float(joined.iloc[:, 0].corr(joined.iloc[:, 1], method="pearson"))


def overlap_matrix(ranks: pd.DataFrame, k: int = 10) -> pd.DataFrame:
    """Pairwise Top-k overlap count matrix across scenarios (diagonal = k)."""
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
    """Compare ranking consistency between TOPSIS and SAW."""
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
