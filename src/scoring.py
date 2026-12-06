"""Indicator-level parameterized scoring engine.

Each indicator carries its own satisfaction curve controlled by (target, tolerance, weight):
    upper (<= target, e.g. rent)   x <= T -> 1; T < x <= T(1 + tau) -> linear to 0
    lower (>= target, e.g. area)   x >= T -> 1; T(1 - tau) <= x < T -> linear to 0
    step  (level met, e.g. lift)   x >= T -> 1; else 0

Users also set each indicator's relative weight (auto-normalized) and toggle.
Default aggregation uses TOPSIS (with v+ = w), alongside SAW and WPM baselines.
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


# ---------------------------------------------------------------- Parameter Container


def default_params(profile: str = DEFAULT_PROFILE) -> dict[str, dict]:
    """Return full parameter dict for a preset profile (all enabled)."""
    base = copy.deepcopy(PRESET_PARAMS[profile])
    for ind in INDICATORS:
        base.setdefault(ind, {"target": 1.0, "tolerance": 0.5, "weight": 0})
        base[ind]["enabled"] = True
    return base


def active_indicators(params: dict[str, dict]) -> list[str]:
    return [ind for ind in INDICATORS if params[ind].get("enabled", True)]


def normalized_weights(params: dict[str, dict]) -> pd.Series:
    """Normalize user weights (0-100) to sum to 1; disabled/zero weights become 0."""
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
    """Build flat parameter table for st.data_editor."""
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
    """Write edited table rows back into the parameter dict (ordered by INDICATORS)."""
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


# ---------------------------------------------------------------- Satisfaction Curves


def utility(values: pd.Series, indicator: str, target: float, tolerance: float) -> pd.Series:
    kind = INDICATOR_KIND[indicator]
    x = values.astype(float)
    if kind == "step":
        return (x >= target).astype(float)
    span = max(abs(target) * max(tolerance, 0.0), EPS)
    if kind == "upper":
        u = (target + span - x) / span
    else:  # lower: higher is better
        u = (x - (target - span)) / span
    return u.clip(0.0, 1.0)


def utility_matrix(df: pd.DataFrame, params: dict[str, dict]) -> pd.DataFrame:
    """Compute satisfaction u in [0, 1] for each listing across enabled indicators."""
    data = {}
    for ind in active_indicators(params):
        p = params[ind]
        data[ind] = utility(df[ind], ind, float(p["target"]), float(p["tolerance"]))
    if not data:
        return pd.DataFrame(index=df.index)
    return pd.DataFrame(data, index=df.index)


# ---------------------------------------------------------------- Aggregation Operators


def aggregate(u: pd.DataFrame, w: pd.Series, method: str = "topsis") -> pd.Series:
    """Aggregate satisfaction matrix into 0-100 composite scores."""
    cols = [c for c in u.columns if w.get(c, 0.0) > 0]
    if not cols:
        return pd.Series(0.0, index=u.index)
    uu = u[cols]
    ww = w[cols]

    if method == "saw":
        return (uu.mul(ww, axis=1).sum(axis=1) * 100).clip(0, 100)

    if method == "wpm":
        # Weighted product model: prod(u_j ^ w_j), heavily penalizes any zero score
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


# ---------------------------------------------------------------- Dimension Sub-Scores


def dimension_scores(u: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """Dimension score = weighted mean satisfaction within that dimension * 100."""
    out = pd.DataFrame(index=u.index)
    for dim in DIMENSION_ORDER:
        cols = [c for c in DIMENSIONS[dim]["indicators"] if c in u.columns and w.get(c, 0) > 0]
        if not cols:
            out[f"Dim_{dim}"] = np.nan
            continue
        sub_w = w[cols]
        out[f"Dim_{dim}"] = (u[cols].mul(sub_w, axis=1).sum(axis=1) / sub_w.sum() * 100).clip(0, 100)
    return out


# ---------------------------------------------------------------- Main Entry


def score_listings(
    df: pd.DataFrame,
    params: dict[str, dict],
    method: str = "topsis",
) -> pd.DataFrame:
    """Score and rank candidate listings; returns df + Score / Rank / Dim_*."""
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
    """Indicator-level breakdown: target, actual, satisfaction, weight, contribution, penalty."""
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
    """Aggregate current normalized weights by dimension."""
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
