"""动态偏好权重：画像 p_k ∈ [1,10] -> 一级维度权重 -> 二级指标权重。

PRD §4.2 第二步：
  w_k = p_k / Σp
  w_j = w_k / m_k        （同维度子指标默认等权）
"""

from __future__ import annotations

import pandas as pd

from src.config import DIMENSION_ORDER, DIMENSIONS, PREF_MAX, PREF_MIN


def clamp_preferences(p: dict[str, float]) -> dict[str, float]:
    """把用户输入夹到 [1,10]，并补齐缺失维度。"""
    return {
        k: float(min(PREF_MAX, max(PREF_MIN, p.get(k, 1))))
        for k in DIMENSION_ORDER
    }


def dimension_weights(p: dict[str, float]) -> dict[str, float]:
    p = clamp_preferences(p)
    total = sum(p.values())
    return {k: p[k] / total for k in DIMENSION_ORDER}


def indicator_weights(w_dim: dict[str, float]) -> dict[str, float]:
    """把一级权重均摊到各维度下的采集指标。"""
    out: dict[str, float] = {}
    for k in DIMENSION_ORDER:
        inds = DIMENSIONS[k]["indicators"]
        for j in inds:
            out[j] = w_dim[k] / len(inds)
    return out


def weights_frame(p: dict[str, float]) -> pd.DataFrame:
    """界面展示用：维度、偏好强度、维度权重、子指标及其权重。"""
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
    """按目标维度权重反推偏好强度 p（令最大者为 10）。

    敏感性实验需要「通勤占 70%」这类精确情景，而 p 是整数滑块值凑不出整数百分比，
    因此直接给定 w_k，再由 w_k = p_k / Σp 反解：p_k = 10 · w_k / max(w)。
    只要最小份额不低于最大份额的 1/10，得到的 p 就仍在 [1,10] 内。
    """
    peak = max(shares.values())
    return {k: 10.0 * shares[k] / peak for k in DIMENSION_ORDER}
