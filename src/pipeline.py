"""评分流水线：筛选 -> 目的地解析 -> 标准化 -> 动态权重 -> TOPSIS -> 排序。

界面只调用这里的函数，保证"界面上看到的分数"和"测试里验证的分数"同源。
"""

from __future__ import annotations

import pandas as pd

from src.config import DIMENSION_ORDER, DIMENSIONS, PRESETS
from src.data import resolve_destination
from src.normalize import minmax_matrix
from src.topsis import contribution_frame, dimension_scores, topsis
from src.weights import (
    dimension_weights,
    indicator_weights,
    preferences_from_shares,
)

from src.config import INDICATORS  # noqa: E402  （指标列表的唯一来源）


def active_dataset(df: pd.DataFrame, destination: str) -> pd.DataFrame:
    """把宽表解析成当前目的地口径（生成 Peak_Commute_Time 等统一列）。"""
    return resolve_destination(df, destination)


def apply_filters(
    df: pd.DataFrame,
    max_rent: float | None = None,
    districts: list[str] | None = None,
) -> pd.DataFrame:
    out = df
    if max_rent is not None:
        out = out[out["Monthly_Rent"] <= max_rent]
    if districts:
        out = out[out["District"].isin(districts)]
    return out.copy()


def score_pool(
    pool: pd.DataFrame,
    p: dict[str, float],
    reference: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """对候选池打分并排名。

    reference: 标准化基准，默认用候选池本身。界面传全库（已按目的地解析），
    这样筛选条件变化时分数仍然可比。
    """
    if pool.empty:
        return pool.assign(Score=[], Rank=[], **{f"Dim_{k}": [] for k in DIMENSION_ORDER})

    w_dim = dimension_weights(p)
    w = pd.Series(indicator_weights(w_dim), dtype=float)

    z = minmax_matrix(pool, INDICATORS, reference=reference if reference is not None else pool)
    result = topsis(z, w)
    dims = dimension_scores(z, w)

    out = pool.copy()
    out["Score"] = result["Score"].round(2)
    out["D_plus"] = result["D_plus"]
    out["D_minus"] = result["D_minus"]
    for k in DIMENSION_ORDER:
        out[f"Dim_{k}"] = dims[f"Dim_{k}"].round(2)
    # 用未四舍五入的分数排名，避免两位小数把两套不同的房挤成并列
    out["Rank"] = result["Score"].rank(ascending=False, method="min").astype(int)
    return out.sort_values(["Rank", "Monthly_Rent"]).reset_index(drop=True)


def top_n(scored: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return scored.nsmallest(n, "Rank").reset_index(drop=True)


def kpi_summary(scored: pd.DataFrame) -> dict:
    if scored.empty:
        return {"候选总数": 0, "榜首房源": "—", "最高分": "—", "中位租金": "—"}
    best = scored.loc[scored["Score"].idxmax()]
    return {
        "候选总数": int(len(scored)),
        "榜首房源": f"{best['Property_Name']}（{best['District']}）",
        "最高分": f"{best['Score']:.1f}",
        "中位租金": f"HK${int(scored['Monthly_Rent'].median()):,}",
    }


def explain_listing(
    scored: pd.DataFrame,
    listing_id: str,
    p: dict[str, float],
    reference: pd.DataFrame,
) -> pd.DataFrame:
    """单套房源的指标级拆解：哪几条指标在拉低得分。"""
    pool = scored[scored["Listing_ID"] == listing_id]
    z = minmax_matrix(pool, INDICATORS, reference=reference)
    z.index = pool["Listing_ID"].values
    w = pd.Series(indicator_weights(dimension_weights(p)))[INDICATORS]
    return contribution_frame(z, w, listing_id)


# 极端权重情景的目标维度份额（PRD §6 敏感性测试）
SENSITIVITY_SHARES: dict[str, dict[str, float]] = {
    "通勤 70%": {"cost": 0.10, "quality": 0.10, "commute": 0.70, "life": 0.10},
    "成本 70%": {"cost": 0.70, "quality": 0.10, "commute": 0.10, "life": 0.10},
    "品质+便利 70%": {"cost": 0.15, "quality": 0.35, "commute": 0.15, "life": 0.35},
}


def sensitivity_scenarios() -> dict[str, dict[str, float]]:
    """Bump Chart 的横轴：三个画像 + 三个极端权重，共 6 档。"""
    scenarios: dict[str, dict[str, float]] = {}
    for key, preset in PRESETS.items():
        scenarios[f"{key} {preset['short']}"] = dict(preset["p"])
    for name, shares in SENSITIVITY_SHARES.items():
        scenarios[name] = preferences_from_shares(shares)
    return scenarios


def score_under_weights(
    df: pd.DataFrame,
    destination: str,
    scenarios: dict[str, dict[str, float]],
    reference: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """多套权重场景下的排名矩阵，供 Bump Chart 使用（F6）。

    返回 index=Listing_ID，columns=场景名，值为名次（1 为最优）。
    标准化基准固定为全库，确保名次变化只来自权重。
    """
    active = active_dataset(df, destination)
    ref = active if reference is None else reference
    ranks = {}
    for name, p in scenarios.items():
        scored = score_pool(active, p, reference=ref)
        ranks[name] = scored.set_index("Listing_ID")["Rank"]
    return pd.DataFrame(ranks)
