"""TOPSIS 综合评分（固定理论最优解版本）。

PRD §4.2 第三步，按已确认口径采用理论极值：
    v⁺_j = w_j,  v⁻_j = 0
于是
    D⁺_i = √Σ (w_j·z_ij − w_j)² = √Σ (w_j·(1 − z_ij))²
    D⁻_i = √Σ (w_j·z_ij)²
    Score_i = D⁻ / (D⁺ + D⁻) × 100

相比 min/max 取自当前候选池，理论极值让分数只由房源自身属性决定：
过滤、增删房源、切换权重画像都不会改变其它房源的 z 值，
因此 Bump Chart 的名次变化完全来自权重本身。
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
    """返回 D_plus / D_minus / Score 三列。"""
    z = z[w.index]
    d_plus, d_minus = _distances(z, w)
    return pd.DataFrame(
        {"D_plus": d_plus, "D_minus": d_minus, "Score": _to_score(d_plus, d_minus)},
        index=z.index,
    )


def dimension_scores(z: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """四大维度子得分（0-100），用于雷达图与排行榜分列展示。

    每个维度内部复用同一套 TOPSIS 公式，因此维度得分与用户权重无关——
    它回答的是"这套房在该维度上有多强"，而不是"你多看重它"。
    （距离比在权重同乘一个常数时不变，所以维度权重不影响结果。）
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
    """单套房源的指标级贡献拆解：标准化得分、权重、与理想解的差距。"""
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
