"""K-Means market structure clustering and correlation analysis (F5 Tab 2).

Clustering features (numeric, z-score standardized):
    Monthly_Rent, Unit_Price_SqFt, Saleable_Area, Building_Age,
    Elevator_Security, MTR_Walk_Mins, Peak_Commute_Time, Peak_Delay_Ratio.

Peak commute and delay ratio follow the active destination, so switching
destinations recomputes cluster structure to stay consistent with scatter axes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from src.config import KMEANS_K, RANDOM_SEED

CLUSTER_FEATURES = [
    "Monthly_Rent",
    "Unit_Price_SqFt",
    "Saleable_Area",
    "Building_Age",
    "Elevator_Security",
    "MTR_Walk_Mins",
    "Peak_Commute_Time",
    "Peak_Delay_Ratio",
]

CORR_FEATURES = [
    "Monthly_Rent",
    "Unit_Price_SqFt",
    "Saleable_Area",
    "Building_Age",
    "Elevator_Security",
    "MTR_Walk_Mins",
    "Peak_Commute_Time",
    "OffPeak_Commute_Time",
    "Peak_Delay_Ratio",
    "Supermarket_Walk_Mins",
    "Restaurant_Density_5m",
]

CLUSTER_TEMPLATES = {
    "老旧小户型唐楼群": {"Building_Age": +1.0, "Saleable_Area": -0.8, "Elevator_Security": -0.8},
    "高溢价纳米单位": {"Unit_Price_SqFt": +1.0, "Saleable_Area": -1.0},
    "大面积屋苑群": {"Saleable_Area": +1.0, "Elevator_Security": +0.8, "Building_Age": -0.6},
}

# Fallback cluster naming: combine the most distinctive features relative to dataset mean
FEATURE_PHRASES = {
    ("Building_Age", +1): "高楼龄",
    ("Building_Age", -1): "新楼",
    ("Saleable_Area", +1): "大面积",
    ("Saleable_Area", -1): "小面积",
    ("Unit_Price_SqFt", +1): "高尺价",
    ("Unit_Price_SqFt", -1): "低尺价",
    ("Monthly_Rent", +1): "高租金",
    ("Monthly_Rent", -1): "低租金",
    ("Elevator_Security", +1): "有电梯",
    ("Elevator_Security", -1): "无电梯",
    ("Peak_Commute_Time", +1): "通勤远",
    ("Peak_Commute_Time", -1): "通勤近",
    ("Peak_Delay_Ratio", +1): "高延误",
    ("Peak_Delay_Ratio", -1): "低延误",
    ("MTR_Walk_Mins", +1): "离港铁远",
    ("MTR_Walk_Mins", -1): "近港铁",
}

TEMPLATE_MIN_SCORE = 0.40


def _matrix(df: pd.DataFrame, features: list[str]) -> np.ndarray:
    return df[features].astype(float).to_numpy()


def standardize(df: pd.DataFrame, features: list[str] | None = None):
    features = features or CLUSTER_FEATURES
    scaler = StandardScaler()
    X = scaler.fit_transform(_matrix(df, features))
    return X, scaler


def fit_kmeans(df: pd.DataFrame, k: int = KMEANS_K, seed: int = RANDOM_SEED):
    """Return (labels, model, X_scaled). Caps k at sample count if data is small."""
    k = int(max(2, k))
    X, _ = standardize(df)
    k = min(k, len(df))
    model = KMeans(n_clusters=k, n_init=10, random_state=seed)
    labels = model.fit_predict(X)
    return labels, model, X


def elbow_scan(df: pd.DataFrame, k_range: range = range(2, 9), seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Compute elbow SSE and silhouette score across k_range to validate K."""
    X, _ = standardize(df)
    rows = []
    for k in k_range:
        if k >= len(df):
            break
        model = KMeans(n_clusters=k, n_init=10, random_state=seed)
        labels = model.fit_predict(X)
        rows.append(
            {
                "K": k,
                "簇内平方和 SSE": float(model.inertia_),
                "轮廓系数": float(silhouette_score(X, labels)),
            }
        )
    return pd.DataFrame(rows)


def cluster_profile(df: pd.DataFrame, labels) -> pd.DataFrame:
    """Summarize median raw-scale attributes per cluster for interpretation."""
    work = df.copy()
    work["簇"] = labels
    agg = work.groupby("簇").agg(
        房源数=("Listing_ID", "count"),
        中位月租=("Monthly_Rent", "median"),
        中位尺价=("Unit_Price_SqFt", "median"),
        中位面积=("Saleable_Area", "median"),
        中位楼龄=("Building_Age", "median"),
        中位早高峰=("Peak_Commute_Time", "median"),
        中位延误率=("Peak_Delay_Ratio", "median"),
        主流片区=("District", lambda s: s.mode().iloc[0]),
    )
    return agg.reset_index()


def name_clusters(df: pd.DataFrame, labels) -> dict[int, str]:
    """Assign readable cluster names.

    For K=3, greedily match canonical market templates first; any unmatched
    cluster (or other K values) falls back to descriptive feature-based names.
    """
    uniq = sorted(set(int(x) for x in labels))
    X, _ = standardize(df)
    centroids = pd.DataFrame(
        [X[np.asarray(labels) == c].mean(axis=0) for c in uniq],
        index=uniq,
        columns=CLUSTER_FEATURES,
    )

    assigned: dict[int, str] = {}
    if len(uniq) == 3:
        scores = {}
        for c in uniq:
            for tpl_name, spec in CLUSTER_TEMPLATES.items():
                scores[(c, tpl_name)] = float(
                    np.mean([sign * centroids.loc[c, feat] for feat, sign in spec.items()])
                )
        used: set[str] = set()
        for (c, tpl_name), score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True):
            if c in assigned or tpl_name in used or score < TEMPLATE_MIN_SCORE:
                continue
            assigned[c] = tpl_name
            used.add(tpl_name)

    for c in uniq:
        if c in assigned:
            continue
        z = centroids.loc[c]
        strong = z.sort_values(key=np.abs, ascending=False)
        top_abs = float(abs(strong.iloc[0]))
        if top_abs >= 0.8:
            phrases = [
                FEATURE_PHRASES[(feat, 1 if val > 0 else -1)]
                for feat, val in strong.items()
                if abs(val) >= 0.5 and (feat, 1 if val > 0 else -1) in FEATURE_PHRASES
            ]
            assigned[c] = " · ".join(phrases[:2]) + "型"
        else:
            # Near global average across features -> describe mid-tier cluster by district, rent, and age
            sub = df[np.asarray(labels) == c]
            district = sub["District"].mode().iloc[0]
            rent = float(sub["Monthly_Rent"].median())
            lo, hi = df["Monthly_Rent"].quantile([0.33, 0.66])
            tier = "低租金" if rent < lo else ("高租金" if rent > hi else "中价")
            age_word = "旧楼" if sub["Building_Age"].median() > df["Building_Age"].median() else "楼宇"
            assigned[c] = f"{district}{tier}{age_word}群"
    return assigned


def correlation_matrix(df: pd.DataFrame, method: str = "pearson") -> pd.DataFrame:
    cols = [c for c in CORR_FEATURES if c in df.columns]
    return df[cols].astype(float).corr(method=method)


def label_dataframe(df: pd.DataFrame, k: int = KMEANS_K) -> tuple[pd.DataFrame, dict[int, str], pd.DataFrame]:
    """Return labeled DataFrame, cluster name mapping, and cluster profile table."""
    labels, _, _ = fit_kmeans(df, k=k)
    names = name_clusters(df, labels)
    work = df.copy()
    work["Cluster"] = [int(x) for x in labels]
    work["Cluster_Name"] = work["Cluster"].map(names)
    prof = cluster_profile(df, labels)
    prof["簇名"] = prof["簇"].map(names)
    return work, names, prof
