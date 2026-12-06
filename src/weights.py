"""Dynamic preference weights: profile p_k in [1, 10] -> dimension weights -> indicator weights.

PRD §4.2 Step 2:
  w_k = p_k / sum(p)
  w_j = w_k / m_k        (equal split among indicators within the same dimension)
"""

from __future__ import annotations

import pandas as pd

from src.config import DIMENSION_ORDER, DIMENSIONS, PREF_MAX, PREF_MIN


def clamp_preferences(p: dict[str, float]) -> dict[str, float]:
    """Clamp user inputs to [1, 10] and fill any missing dimensions."""
    return {
        k: float(min(PREF_MAX, max(PREF_MIN, p.get(k, 1))))
        for k in DIMENSION_ORDER
    }


def dimension_weights(p: dict[str, float]) -> dict[str, float]:
    p = clamp_preferences(p)
    total = sum(p.values())
    return {k: p[k] / total for k in DIMENSION_ORDER}


def indicator_weights(w_dim: dict[str, float]) -> dict[str, float]:
    """Distribute dimension weights evenly across each dimension's indicators."""
    out: dict[str, float] = {}
    for k in DIMENSION_ORDER:
        inds = DIMENSIONS[k]["indicators"]
        for j in inds:
            out[j] = w_dim[k] / len(inds)
    return out


def weights_frame(p: dict[str, float]) -> pd.DataFrame:
    """Build summary table of dimensions, preferences, and weights for UI display."""
    p = clamp_preferences(p)
    w_dim = dimension_weights(p)
    w_ind = indicator_weights(w_dim)
    rows = []
    for k in DIMENSION_ORDER:
        inds = DIMENSIONS[k]["indicators"]
        rows.append(
            {
                "维度键": k,
                "维度": DIMENSIONS[k]["label"],
                "偏好强度": int(p[k]),
                "维度权重": w_dim[k],
                "维度权重%": f"{w_dim[k] * 100:.1f}%",
                "子指标": " / ".join(inds),
                "子指标权重%": f"{w_dim[k] / len(inds) * 100:.1f}%",
            }
        )
    df = pd.DataFrame(rows)
    assert abs(w_dim_sum(w_dim) - 1.0) < 1e-9
    assert abs(sum(w_ind.values()) - 1.0) < 1e-9
    return df


def w_dim_sum(w_dim: dict[str, float]) -> float:
    return sum(w_dim.values())


def preferences_from_shares(shares: dict[str, float]) -> dict[str, float]:
    """Back-calculate preference intensities p from target dimension shares (max = 10).

    Sensitivity experiments require exact scenarios like 'commute 70%', which
    integer sliders cannot represent directly. Given w_k, solve p_k = 10 * w_k / max(w).
    """
    peak = max(shares.values())
    return {k: 10.0 * shares[k] / peak for k in DIMENSION_ORDER}
