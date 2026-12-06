"""Scoring pipeline: filter -> destination mapping -> normalize -> weights -> TOPSIS -> rank.

The UI calls functions here so displayed scores always match unit tests.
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

from src.config import INDICATORS  # noqa: E402  (single source of truth for indicators)


def active_dataset(df: pd.DataFrame, destination: str) -> pd.DataFrame:
    """Map wide commute table to the selected destination (Peak_Commute_Time, etc.)."""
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
    """Score and rank the candidate pool.

    reference: normalization baseline (defaults to pool itself; UI passes full
    destination-mapped dataset so scores stay comparable across filters).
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
    # Rank using unrounded scores to avoid artificial ties at 2 decimal places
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
    """Indicator-level breakdown showing which attributes lower a listing's score."""
    pool = scored[scored["Listing_ID"] == listing_id]
    z = minmax_matrix(pool, INDICATORS, reference=reference)
    z.index = pool["Listing_ID"].values
    w = pd.Series(indicator_weights(dimension_weights(p)))[INDICATORS]
    return contribution_frame(z, w, listing_id)


# Target dimension shares for extreme weight sensitivity scenarios (PRD §6)
SENSITIVITY_SHARES: dict[str, dict[str, float]] = {
    "通勤 70%": {"cost": 0.10, "quality": 0.10, "commute": 0.70, "life": 0.10},
    "成本 70%": {"cost": 0.70, "quality": 0.10, "commute": 0.10, "life": 0.10},
    "品质+便利 70%": {"cost": 0.15, "quality": 0.35, "commute": 0.15, "life": 0.35},
}


def sensitivity_scenarios() -> dict[str, dict[str, float]]:
    """Scenarios on the bump chart x-axis: 3 presets + 3 extreme weight profiles."""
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
    """Rank matrix across multiple weight scenarios for the bump chart (F6).

    Returns index=Listing_ID, columns=scenario, values=rank (1 = best),
    normalized against the full dataset so rank shifts reflect weights only.
    """
    active = active_dataset(df, destination)
    ref = active if reference is None else reference
    ranks = {}
    for name, p in scenarios.items():
        scored = score_pool(active, p, reference=ref)
        ranks[name] = scored.set_index("Listing_ID")["Rank"]
    return pd.DataFrame(ranks)
