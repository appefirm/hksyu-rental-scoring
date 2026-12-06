"""指标级参数化评分引擎。

与旧版「4 个维度滑块 + 极差标准化」的区别：

旧版把"月租 12,000"和"月租 15,000"的差别交给全库极差决定，用户无法表达
"我的预算就是 15,000，超过就难受"。新版让每个指标自带一条满意度曲线：

    upper（不超过目标，如月租）  x ≤ T → 1；T < x ≤ T(1+τ) → 线性降到 0
    lower（不低于目标，如面积）  x ≥ T → 1；T(1-τ) ≤ x < T → 线性降到 0
    step （等级达标，如电梯）    x ≥ T → 1；否则 0

用户同时决定每个指标的占比 w_j（自动归一化）与是否启用。
聚合仍然默认用 TOPSIS（把 u 当标准化值、理想解 v⁺=w），另提供 SAW 与 WPM 作对照。
"""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from src.config import (
    DEFAULT_PROFILE,
    DIMENSIONS,
    DIMENSION_ORDER,
    INDICATOR_KIND,
    INDICATOR_META,
    INDICATORS,
    PARAM_BOUNDS,
    PRESET_PARAMS,
)

EPS = 1e-9


# ---------------------------------------------------------------- 参数容器


def default_params(profile: str = DEFAULT_PROFILE) -> dict[str, dict]:
    """某个画像的完整参数表（全部启用）。"""
    base = copy.deepcopy(PRESET_PARAMS[profile])
    for ind in INDICATORS:
        base.setdefault(ind, {"target": 1.0, "tolerance": 0.5, "weight": 0})
        base[ind]["enabled"] = True
    return base


def active_indicators(params: dict[str, dict]) -> list[str]:
    return [ind for ind in INDICATORS if params[ind].get("enabled", True)]


def normalized_weights(params: dict[str, dict]) -> pd.Series:
    """把用户填的 0–100 占比归一化到和为 1；未启用/占比为 0 的指标权重为 0。"""
    raw = pd.Series(
        {
            ind: max(0.0, float(params[ind].get("weight", 0)))
            if params[ind].get("enabled", True)
            else 0.0
            for ind in INDICATORS
        },
        dtype=float,
    )
    total = raw.sum()
    if total <= EPS:
        return raw * 0.0
    return raw / total


def params_frame(params: dict[str, dict]) -> pd.DataFrame:
    """交给 st.data_editor 的扁平表。"""
    rows = []
    for ind in INDICATORS:
        p = params[ind]
        rows.append(
            {
                "启用": bool(p.get("enabled", True)),
                "指标": INDICATOR_META[ind]["label"],
                "形状": INDICATOR_KIND[ind],
                "目标值": float(p["target"]),
                "容差": float(p["tolerance"]),
                "占比": float(p["weight"]),
            }
        )
    return pd.DataFrame(rows)


def frame_to_params(frame: pd.DataFrame, params: dict[str, dict]) -> dict[str, dict]:
    """把界面编辑结果写回参数表（按行顺序对应 INDICATORS）。"""
    out = copy.deepcopy(params)
    for i, ind in enumerate(INDICATORS):
        row = frame.iloc[i]
        out[ind]["enabled"] = bool(row["启用"])
        out[ind]["target"] = _clamp_target(ind, float(row["目标值"]))
        out[ind]["tolerance"] = float(np.clip(row["容差"], 0.0, 1.5))
        out[ind]["weight"] = float(np.clip(row["占比"], 0.0, 100.0))
    return out


def _clamp_target(indicator: str, value: float) -> float:
    lo, hi, _ = PARAM_BOUNDS[indicator]["target"]
    return float(np.clip(value, lo, hi))


# ---------------------------------------------------------------- 满意度曲线


def utility(values: pd.Series, indicator: str, target: float, tolerance: float) -> pd.Series:
    kind = INDICATOR_KIND[indicator]
    x = values.astype(float)
    if kind == "step":
        return (x >= target).astype(float)
    span = max(abs(target) * max(tolerance, 0.0), EPS)
    if kind == "upper":
        u = (target + span - x) / span
    else:  # lower：越大越好
        u = (x - (target - span)) / span
    return u.clip(0.0, 1.0)


def utility_matrix(df: pd.DataFrame, params: dict[str, dict]) -> pd.DataFrame:
    """每套房子在每个启用指标上的满意度 u ∈ [0,1]；未启用的指标直接不出现。"""
    data = {}
    for ind in active_indicators(params):
        p = params[ind]
        data[ind] = utility(df[ind], ind, float(p["target"]), float(p["tolerance"]))
    if not data:
        return pd.DataFrame(index=df.index)
    return pd.DataFrame(data, index=df.index)


# ---------------------------------------------------------------- 聚合算子


def aggregate(u: pd.DataFrame, w: pd.Series, method: str = "topsis") -> pd.Series:
    """把满意度矩阵聚合成 0–100 分。"""
    cols = [c for c in u.columns if w.get(c, 0.0) > 0]
    if not cols:
        return pd.Series(0.0, index=u.index)
    uu = u[cols]
    ww = w[cols]

    if method == "saw":
        return (uu.mul(ww, axis=1).sum(axis=1) * 100).clip(0, 100)

    if method == "wpm":
        # 几何加权积：Π u_j^{w_j}，对任何一项为 0 都极其敏感
        logs = np.log(uu.clip(lower=1e-6)).mul(ww, axis=1).sum(axis=1)
        return (np.exp(logs) * 100).clip(0, 100)

    if method != "topsis":
        raise ValueError(f"未知聚合算子：{method}")

    v = uu.mul(ww, axis=1)
    d_plus = np.sqrt(((v - ww) ** 2).sum(axis=1))
    d_minus = np.sqrt((v**2).sum(axis=1))
    denom = d_plus + d_minus
    score = np.where(denom <= EPS, 1.0, d_minus / denom.replace(0, np.nan))
    return pd.Series(score, index=u.index).fillna(1.0) * 100


METHOD_LABELS = {
    "topsis": "TOPSIS（离理想解距离）",
    "saw": "SAW（加权求和）",
    "wpm": "WPM（几何加权积）",
}


# ---------------------------------------------------------------- 维度子分


def dimension_scores(u: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """维度得分 = 该维度内启用指标的加权平均满意度 × 100（与维度间权重无关）。"""
    out = pd.DataFrame(index=u.index)
    for dim in DIMENSION_ORDER:
        cols = [c for c in DIMENSIONS[dim]["indicators"] if c in u.columns and w.get(c, 0) > 0]
        if not cols:
            out[f"Dim_{dim}"] = np.nan
            continue
        sub_w = w[cols]
        out[f"Dim_{dim}"] = (u[cols].mul(sub_w, axis=1).sum(axis=1) / sub_w.sum() * 100).clip(0, 100)
    return out


# ---------------------------------------------------------------- 主入口


def score_listings(
    df: pd.DataFrame,
    params: dict[str, dict],
    method: str = "topsis",
) -> pd.DataFrame:
    """给候选池打分并排名。返回原表 + Score / Rank / Dim_*。"""
    if df.empty:
        return df.assign(Score=[], Rank=[], **{f"Dim_{k}": [] for k in DIMENSION_ORDER})

    w = normalized_weights(params)
    u = utility_matrix(df, params)
    scores = aggregate(u, w, method=method)
    dims = dimension_scores(u, w) if not u.empty else pd.DataFrame(index=df.index)

    out = df.copy()
    out["Score"] = scores.round(2).values
    for dim in DIMENSION_ORDER:
        col = f"Dim_{dim}"
        out[col] = dims[col].round(2).values if col in dims else np.nan
    out = out.sort_values(["Score", "Monthly_Rent"], ascending=[False, True]).reset_index(drop=True)
    out["Rank"] = range(1, len(out) + 1)
    return out


def explain_listing(df: pd.DataFrame, params: dict[str, dict], listing_id: str) -> pd.DataFrame:
    """单套房源的指标级拆解：目标值、实际值、满意度、权重、加权贡献、扣分。"""
    row = df[df["Listing_ID"] == listing_id]
    if row.empty:
        return pd.DataFrame()
    w = normalized_weights(params)
    rows = []
    for ind in active_indicators(params):
        if w.get(ind, 0.0) <= 0:
            continue
        p = params[ind]
        x = float(row[ind].iloc[0])
        u = float(utility(pd.Series([x]), ind, float(p["target"]), float(p["tolerance"])).iloc[0])
        meta = INDICATOR_META[ind]
        rows.append(
            {
                "指标": meta["label"],
                "目标值": float(p["target"]),
                "实际值": x,
                "满意度": round(u, 3),
                "权重": float(w[ind]),
                "加权得分": round(u * float(w[ind]) * 100, 1),
                "未达标扣分": round((1 - u) * float(w[ind]) * 100, 1),
                "形状": INDICATOR_KIND[ind],
                "单位": meta["unit"],
                "小数位": meta["decimals"],
            }
        )
    return pd.DataFrame(rows).sort_values("未达标扣分", ascending=False).reset_index(drop=True)


def weight_breakdown(params: dict[str, dict]) -> pd.DataFrame:
    """按维度汇总当前权重，供展示"实际权重分布"。"""
    w = normalized_weights(params)
    rows = []
    for dim in DIMENSION_ORDER:
        inds = [i for i in DIMENSIONS[dim]["indicators"] if i in w.index]
        enabled = [i for i in inds if w[i] > 0]
        rows.append(
            {
                "维度": DIMENSIONS[dim]["label"],
                "维度权重": float(w[inds].sum()) if inds else 0.0,
                "启用指标数": len(enabled),
                "指标总数": len(inds),
            }
        )
    return pd.DataFrame(rows)
