"""TOPSIS composite scoring (fixed theoretical ideal solution).

PRD §4.2 Step 3 using theoretical extrema:
    v⁺_j = w_j,  v⁻_j = 0
Therefore:
    D⁺_i = sqrt(sum((w_j * z_ij - w_j)^2)) = sqrt(sum((w_j * (1 - z_ij))^2))
    D⁻_i = sqrt(sum((w_j * z_ij)^2))
    Score_i = D⁻ / (D⁺ + D⁻) * 100

Compared with pool-dependent min/max, fixed theoretical bounds ensure each
listing's score depends solely on its own attributes; filtering, adding/removing
listings, or switching weight profiles will not shift other listings' z-values.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import DIMENSION_ORDER, DIMENSIONS

EPS = 1e-12


def _distances(z: pd.DataFrame, w: pd.Series) -> tuple[pd.Series, pd.Series]:
    v = z.mul(w, axis=1)
    d_plus = np.sqrt(((v - w) ** 2).sum(axis=1))
    d_minus = np.sqrt((v**2).sum(axis=1))
    return d_plus, d_minus


def _to_score(d_plus: pd.Series, d_minus: pd.Series) -> pd.Series:
    denom = d_plus + d_minus
    score = np.where(denom > EPS, d_minus / denom * 100.0, 100.0)
    return pd.Series(score, index=d_plus.index, dtype=float)


def topsis(z: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """Return DataFrame with D_plus, D_minus, and Score columns."""
    z = z[w.index]
    d_plus, d_minus = _distances(z, w)
    return pd.DataFrame(
        {"D_plus": d_plus, "D_minus": d_minus, "Score": _to_score(d_plus, d_minus)},
        index=z.index,
    )


def dimension_scores(z: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """Four dimension sub-scores (0-100) for radar charts and ranking columns.

    Reuses the same TOPSIS formula within each dimension, so dimension sub-scores
    are independent of user-assigned between-dimension weights.
    """
    out = pd.DataFrame(index=z.index)
    for k in DIMENSION_ORDER:
        inds = [j for j in DIMENSIONS[k]["indicators"] if j in z.columns]
        if not inds:
            out[f"Dim_{k}"] = np.nan
            continue
        d_plus, d_minus = _distances(z[inds], w[inds])
        out[f"Dim_{k}"] = _to_score(d_plus, d_minus)
    return out


def contribution_frame(z: pd.DataFrame, w: pd.Series, listing_index) -> pd.DataFrame:
    """Indicator-level breakdown for one listing: normalized score, weight, and gap to ideal."""
    row = z.loc[listing_index]
    v = row * w
    df = pd.DataFrame(
        {
            "指标": v.index,
            "标准化得分": row.values,
            "权重": w.values,
            "加权值": v.values,
            "距正理想": (w - v).values,
            "短板贡献": ((w - v) ** 2).values,
        }
    )
    df["短板贡献占比"] = df["短板贡献"] / df["短板贡献"].sum()
    return df.sort_values("短板贡献", ascending=False).reset_index(drop=True)
