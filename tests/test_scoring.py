"""Unit tests for the indicator-level scoring engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import INDICATORS, PRESETS
from src.data import load_listings
from src.pipeline import active_dataset
from src.scoring import (
    aggregate,
    default_params,
    dimension_scores,
    explain_listing,
    frame_to_params,
    normalized_weights,
    params_frame,
    score_listings,
    utility,
    utility_matrix,
)


@pytest.fixture(scope="module")
def df():
    return active_dataset(load_listings(), "HKSYU")


# ---------------------------------------------------------------- Satisfaction Curves


def test_upper_curve_hits_target_and_zero():
    p = default_params("A")
    t, tol = p["Monthly_Rent"]["target"], p["Monthly_Rent"]["tolerance"]
    u = utility(pd.Series([t - 5000, t, t * (1 + tol / 2), t * (1 + tol), t * 2]),
                "Monthly_Rent", t, tol)
    assert u.iloc[0] == 1.0                      # Within budget -> full score
    assert u.iloc[1] == 1.0                      # Exactly at target
    assert abs(u.iloc[2] - 0.5) < 1e-9           # Midpoint of tolerance -> 0.5
    assert u.iloc[3] == pytest.approx(0.0, abs=1e-9)
    assert u.iloc[4] == 0.0                      # Well above target -> 0.0


def test_lower_curve_is_mirror():
    p = default_params("A")
    t, tol = p["Saleable_Area"]["target"], p["Saleable_Area"]["tolerance"]
    u = utility(pd.Series([t + 100, t, t * (1 - tol / 2), t * (1 - tol)]),
                "Saleable_Area", t, tol)
    assert u.iloc[0] == 1.0 and u.iloc[1] == 1.0
    assert abs(u.iloc[2] - 0.5) < 1e-9
    assert u.iloc[3] == pytest.approx(0.0, abs=1e-9)


def test_step_curve_is_binary():
    p = default_params("A")
    t = p["Elevator_Security"]["target"]
    u = utility(pd.Series([0, 1, 2]), "Elevator_Security", t, 0.0)
    expected = [1.0 if x >= t else 0.0 for x in (0, 1, 2)]
    assert u.tolist() == expected


# ---------------------------------------------------------------- Weights


def test_weights_normalise_to_one():
    w = normalized_weights(default_params("A"))
    assert w.sum() == pytest.approx(1.0)
    assert (w >= 0).all()


def test_disabled_indicator_gets_zero_weight():
    p = default_params("A")
    p["Peak_Commute_Time"]["enabled"] = False
    w = normalized_weights(p)
    assert w["Peak_Commute_Time"] == 0.0
    assert w.sum() == pytest.approx(1.0)
    assert w["Monthly_Rent"] > 0


def test_all_zero_weights_does_not_crash():
    p = default_params("A")
    for ind in INDICATORS:
        p[ind]["weight"] = 0
    w = normalized_weights(p)
    assert w.sum() == 0.0
    u = utility_matrix(active_dataset(load_listings(), "HKSYU"), p)
    score = aggregate(u, w, "topsis")
    assert (score == 0).all()


# ---------------------------------------------------------------- Aggregation


def test_saw_of_perfect_listing_is_100():
    u = pd.DataFrame({ind: [1.0, 0.0] for ind in INDICATORS}, index=[0, 1])
    w = normalized_weights(default_params("A"))
    saw = aggregate(u, w, "saw")
    assert saw.iloc[0] == pytest.approx(100.0)
    assert saw.iloc[1] == pytest.approx(0.0)


def test_wpm_punishes_a_single_zero_more_than_saw():
    u = pd.DataFrame({ind: [1.0] for ind in INDICATORS}, index=[0])
    u.iloc[0, 0] = 0.0
    w = normalized_weights(default_params("A"))
    assert aggregate(u, w, "wpm").iloc[0] < aggregate(u, w, "saw").iloc[0]


def test_all_methods_stay_in_range(df):
    p = default_params("A")
    u = utility_matrix(df, p)
    w = normalized_weights(p)
    for method in ("topsis", "saw", "wpm"):
        s = aggregate(u, w, method)
        assert s.between(0, 100).all(), method


# ---------------------------------------------------------------- Ranking & Breakdown


def test_ranking_is_sorted_and_unique(df):
    out = score_listings(df, default_params("A"))
    assert out["Score"].is_monotonic_decreasing
    assert set(out["Rank"]) == set(range(1, len(out) + 1))
    assert len(out) == len(df)


def test_profile_changes_the_winner(df):
    winner = {k: score_listings(df, default_params(k)).iloc[0]["Property_Name"] for k in PRESETS}
    assert len(set(winner.values())) >= 2, winner


def test_dimension_scores_ignore_dimension_level_weight(df):
    """Dimension sub-scores depend only on within-dimension relative weights."""
    p1 = default_params("A")
    p2 = default_params("A")
    for ind in ("Peak_Commute_Time", "Peak_Delay_Ratio"):
        p2[ind]["weight"] *= 3
    w1, w2 = normalized_weights(p1), normalized_weights(p2)
    d1 = dimension_scores(utility_matrix(df, p1), w1)["Dim_commute"]
    d2 = dimension_scores(utility_matrix(df, p2), w2)["Dim_commute"]
    assert np.allclose(d1, d2)


def test_explain_covers_every_enabled_indicator(df):
    p = default_params("A")
    exp = explain_listing(df, p, df.iloc[0]["Listing_ID"])
    assert len(exp) == len(INDICATORS)
    assert exp["满意度"].between(0, 1).all()
    assert exp["权重"].sum() == pytest.approx(1.0)
    # Penalty = weight * (1 - satisfaction)
    assert np.allclose(exp["未达标扣分"], (1 - exp["满意度"]) * exp["权重"] * 100, atol=0.11)


def test_frame_roundtrip():
    p = default_params("B")
    frame = params_frame(p)
    back = frame_to_params(frame, p)
    for ind in INDICATORS:
        assert back[ind]["target"] == pytest.approx(p[ind]["target"])
        assert back[ind]["weight"] == pytest.approx(p[ind]["weight"])
        assert back[ind]["enabled"] == p[ind]["enabled"]
