"""Algorithm unit tests: python -m pytest tests -q"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.clustering import elbow_scan, fit_kmeans, name_clusters
from src.config import DIMENSION_ORDER, DIMENSIONS, PRESETS
from src.data import load_listings, validate
from src.normalize import minmax_matrix
from src.pipeline import INDICATORS, active_dataset, apply_filters, score_pool
from src.topsis import dimension_scores, topsis
from src.weights import dimension_weights, indicator_weights, weights_frame


def test_dataset_passes_validation():
    df = load_listings()
    assert len(df) == 40
    assert validate(df) == []


def test_profile_weights_match_prd():
    expected = {
        "A": {"cost": 29.2, "quality": 12.5, "commute": 41.7, "life": 16.7},
        "B": {"cost": 41.7, "quality": 12.5, "commute": 29.2, "life": 16.7},
        "C": {"cost": 16.7, "quality": 41.7, "commute": 8.3, "life": 33.3},
    }
    for key, want in expected.items():
        w = dimension_weights(PRESETS[key]["p"])
        for dim, pct in want.items():
            assert abs(w[dim] * 100 - pct) < 0.06, (key, dim, w[dim] * 100)


def test_indicator_weights_sum_to_one_and_are_even_within_dimension():
    w = pd.Series(indicator_weights(dimension_weights(PRESETS["A"]["p"])))
    assert abs(w.sum() - 1.0) < 1e-9
    for dim in DIMENSION_ORDER:
        inds = DIMENSIONS[dim]["indicators"]
        assert len(set(np.round(w[inds].values, 12))) == 1


def test_weights_frame_columns():
    df = weights_frame(PRESETS["C"]["p"])
    assert list(df["维度键"]) == DIMENSION_ORDER
    assert df["维度权重"].sum() == 1.0


def test_minmax_direction_and_bounds():
    df = pd.DataFrame({"a": [10, 20, 30], "b": [10, 20, 30]})
    z = minmax_matrix(df, ["a", "b"], direction={"a": 1, "b": -1})
    assert list(z["a"]) == [0.0, 0.5, 1.0]
    assert list(z["b"]) == [1.0, 0.5, 0.0]


def test_minmax_constant_column_returns_one():
    df = pd.DataFrame({"a": [5, 5, 5]})
    z = minmax_matrix(df, ["a"], direction={"a": 1})
    assert list(z["a"]) == [1.0, 1.0, 1.0]


def test_minmax_reference_keeps_scores_comparable():
    base = pd.DataFrame({"a": [0, 100]})
    pool = pd.DataFrame({"a": [0, 50]})
    assert list(minmax_matrix(pool, ["a"], reference=base, direction={"a": 1})["a"]) == [0.0, 0.5]


def test_topsis_hits_theoretical_extremes():
    z = pd.DataFrame({"x": [1.0, 0.0, 0.5], "y": [1.0, 0.0, 0.5]})
    w = pd.Series({"x": 0.5, "y": 0.5})
    out = topsis(z, w)
    assert abs(out.loc[0, "Score"] - 100.0) < 1e-9
    assert abs(out.loc[1, "Score"] - 0.0) < 1e-9
    assert abs(out.loc[2, "Score"] - 50.0) < 1e-9


def test_dimension_scores_ignore_dimension_weight():
    z = pd.DataFrame(
        {
            "Monthly_Rent": [0.2, 0.8],
            "Unit_Price_SqFt": [0.4, 0.6],
            "Saleable_Area": [0.9, 0.1],
            "Building_Age": [0.5, 0.5],
            "Elevator_Security": [1.0, 0.0],
            "MTR_Walk_Mins": [0.3, 0.7],
            "Peak_Commute_Time": [0.6, 0.4],
            "Peak_Delay_Ratio": [0.2, 0.8],
            "Supermarket_Walk_Mins": [0.5, 0.5],
            "Restaurant_Density_5m": [0.7, 0.3],
        }
    )
    low = pd.Series(indicator_weights(dimension_weights({"cost": 1, "quality": 1, "commute": 1, "life": 1})))
    high = pd.Series(indicator_weights(dimension_weights({"cost": 10, "quality": 1, "commute": 1, "life": 1})))
    pd.testing.assert_frame_equal(dimension_scores(z, low), dimension_scores(z, high))


def test_scores_are_bounded_and_ranked():
    df = active_dataset(load_listings(), "HKSYU")
    scored = score_pool(df, PRESETS["A"]["p"])
    assert scored["Score"].between(0, 100).all()
    assert scored["Rank"].min() == 1
    assert scored["Score"].is_monotonic_decreasing


def test_commute_heavy_profile_favours_island_districts():
    df = active_dataset(load_listings(), "HKSYU")
    balanced = score_pool(df, {"cost": 5, "quality": 5, "commute": 5, "life": 5})
    commute_heavy = score_pool(df, {"cost": 1, "quality": 1, "commute": 10, "life": 1})
    top5_bal = balanced.head(5)["Peak_Commute_Time"].mean()
    top5_com = commute_heavy.head(5)["Peak_Commute_Time"].mean()
    assert top5_com <= top5_bal


def test_filter_and_empty_pool():
    df = active_dataset(load_listings(), "HKSYU")
    pool = apply_filters(df, max_rent=15000, districts=["北角"])
    assert len(pool) <= len(df)
    empty = apply_filters(df, max_rent=1, districts=None)
    out = score_pool(empty, PRESETS["A"]["p"])
    assert out.empty
    assert "Score" in out.columns


def test_clustering_k3_and_elbow():
    df = active_dataset(load_listings(), "HKSYU")
    labels, model, X = fit_kmeans(df, k=3)
    assert len(set(labels)) == 3
    names = name_clusters(df, labels)
    assert len(set(names.values())) == 3
    curve = elbow_scan(df, range(2, 6))
    assert list(curve["K"]) == [2, 3, 4, 5]
    assert curve["簇内平方和 SSE"].is_monotonic_decreasing
