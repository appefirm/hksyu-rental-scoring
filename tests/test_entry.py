"""Tests for sensitivity scenarios and live listing entry."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data import load_listings, validate
from src.entry import compose_listing, estimate_indicators, next_listing_id
from src.pipeline import (
    SENSITIVITY_SHARES,
    score_under_weights,
    sensitivity_scenarios,
)
from src.weights import dimension_weights


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return load_listings()


def test_scenarios_cover_presets_and_extremes():
    scenarios = sensitivity_scenarios()
    assert len(scenarios) == 6
    assert "A 赶早八" in scenarios and "品质+便利 70%" in scenarios


def test_extreme_scenarios_hit_target_shares():
    scenarios = sensitivity_scenarios()
    for name, shares in SENSITIVITY_SHARES.items():
        w = dimension_weights(scenarios[name])
        for dim, target in shares.items():
            assert w[dim] == pytest.approx(target, abs=1e-9), f"{name}/{dim}"


def test_rank_matrix_is_a_permutation(df):
    ranks = score_under_weights(df, "HKSYU", sensitivity_scenarios())
    assert ranks.shape == (len(df), 6)
    for col in ranks.columns:
        assert sorted(ranks[col].tolist()) == list(range(1, len(df) + 1))


def test_rank_one_is_the_best_scoring_listing(df):
    from src.pipeline import active_dataset, score_pool

    scenarios = sensitivity_scenarios()
    ranks = score_under_weights(df, "HKSYU", scenarios)
    full = active_dataset(df, "HKSYU")
    for name, prefs in scenarios.items():
        scored = score_pool(full, prefs, reference=full)
        assert ranks.loc[scored.loc[scored["Score"].idxmax(), "Listing_ID"], name] == 1


def test_estimate_uses_same_district_medians(df):
    est = estimate_indicators(df, "北角", 0)
    assert est["Commute_Off_HKSYU"] > 0
    assert 0.5 <= est["Peak_Delay_Ratio_HKSYU"] <= 3.0


def test_compose_listing_passes_validation(df):
    row = compose_listing(
        df, name="测试大厦", district="北角", elevator=1,
        rent=13500, area=280, age=45, target_dest="HKSYU",
    )
    combined = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    assert validate(combined) == []
    assert row["Unit_Price_SqFt"] == pytest.approx(13500 / 280, abs=1.0)


def test_compose_respects_given_peak_commute(df):
    row = compose_listing(
        df, name="只知早高峰", district="炮台山", elevator=0,
        rent=9000, area=180, age=60, target_dest="Central", am=25,
    )
    assert row["Commute_AM_Central"] == pytest.approx(25, abs=0.01)
    assert row["Peak_Delay_Ratio_Central"] == pytest.approx(
        row["Commute_AM_Central"] / row["Commute_Off_Central"], abs=0.01
    )


def test_compose_keeps_other_destination_consistent(df):
    row = compose_listing(
        df, name="双向一致", district="炮台山", elevator=2,
        rent=22000, area=450, age=20, target_dest="HKSYU",
    )
    for dest in ("HKSYU", "Central"):
        am = row[f"Commute_AM_{dest}"]
        pm = row[f"Commute_PM_{dest}"]
        off = row[f"Commute_Off_{dest}"]
        assert am >= off and pm >= off
        assert row[f"Peak_Delay_Ratio_{dest}"] == pytest.approx(am / off, abs=0.02)


def test_next_listing_id_skips_used(df):
    assert next_listing_id(df["Listing_ID"]) == "NEW_001"
    assert next_listing_id(list(df["Listing_ID"]) + ["NEW_001", "NEW_002"]) == "NEW_003"
