"""数据层：加载、校验、按目的地展开通勤列。

设计要点
--------
CSV 采用"双目的地 × 三时段"宽表以支持前端自由切换目标地；
评分引擎只认识 canonical 列名（Peak_Commute_Time 等），
由 resolve_destination() 把选中目的地的列重命名后注入，避免算法层感知目的地差异。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DESTINATIONS, DISTRICTS

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "data" / "listings.csv"

# 原始 CSV 必需列
REQUIRED_COLUMNS: list[str] = [
    "Listing_ID",
    "Property_Name",
    "District",
    "Target_Dest",
    "Monthly_Rent",
    "Unit_Price_SqFt",
    "Saleable_Area",
    "Building_Age",
    "Elevator_Security",
    "MTR_Walk_Mins",
    "Commute_AM_HKSYU",
    "Commute_PM_HKSYU",
    "Commute_Off_HKSYU",
    "Peak_Delay_Ratio_HKSYU",
    "Commute_AM_Central",
    "Commute_PM_Central",
    "Commute_Off_Central",
    "Peak_Delay_Ratio_Central",
    "Supermarket_Walk_Mins",
    "Restaurant_Density_5m",
]

PROVENANCE_COLUMNS: list[str] = [
    "Nearest_Supermarket",
    "Source_Platform",
    "Source_URL",
    "Captured_Date",
]

NUMERIC_COLUMNS: list[str] = [c for c in REQUIRED_COLUMNS if c not in {"Listing_ID", "Property_Name", "District", "Target_Dest"}]


def load_listings(path: str | Path | None = None) -> pd.DataFrame:
    """读取房源 CSV，并统一 dtype。"""
    path = Path(path) if path else DEFAULT_PATH
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"数据集缺少必需列：{', '.join(missing)}")

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["Listing_ID"] = df["Listing_ID"].astype(str).str.strip()
    df["Property_Name"] = df["Property_Name"].astype(str).str.strip()
    df["District"] = df["District"].astype(str).str.strip()
    df["Target_Dest"] = df["Target_Dest"].astype(str).str.strip()
    df["Elevator_Security"] = df["Elevator_Security"].astype(int)
    df["Building_Age"] = df["Building_Age"].astype(int)
    for col in PROVENANCE_COLUMNS:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str).str.strip()
    # Elevator_Security 用于正向标准化，保留为数值
    return df.reset_index(drop=True)


def resolve_destination(df: pd.DataFrame, dest: str) -> pd.DataFrame:
    """把目标地的三时段通勤列映射为 canonical 列名。

    返回副本，新增/覆盖：
      Peak_Commute_Time    早高峰通勤（用于评分）
      PM_Commute_Time      晚高峰通勤（用于周期模式图）
      OffPeak_Commute_Time 平峰通勤（基准）
      Peak_Delay_Ratio     高峰延误倍数 γ
    """
    if dest not in DESTINATIONS:
        raise ValueError(f"未知目的地：{dest}")

    out = df.copy()
    out["Peak_Commute_Time"] = out[f"Commute_AM_{dest}"].astype(float)
    out["PM_Commute_Time"] = out[f"Commute_PM_{dest}"].astype(float)
    out["OffPeak_Commute_Time"] = out[f"Commute_Off_{dest}"].astype(float)
    out["Peak_Delay_Ratio"] = out[f"Peak_Delay_Ratio_{dest}"].astype(float)
    out["Target_Dest_Active"] = dest
    return out


def validate(df: pd.DataFrame) -> list[str]:
    """返回问题清单；空列表表示通过。"""
    issues: list[str] = []

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        issues.append(f"缺少列：{', '.join(missing)}")
        return issues

    nulls = df[NUMERIC_COLUMNS].isna().sum()
    for col, n in nulls.items():
        if n:
            issues.append(f"{col} 存在 {n} 个空值/非数值")

    if (df["Monthly_Rent"] <= 0).any():
        issues.append("Monthly_Rent 存在非正值")
    if (df["Saleable_Area"] <= 0).any():
        issues.append("Saleable_Area 存在非正值")
    if (df["Building_Age"] < 0).any():
        issues.append("Building_Age 存在负值")
    if not df["Elevator_Security"].isin([0, 1, 2]).all():
        issues.append("Elevator_Security 超出 {0,1,2}")
    if (df["Restaurant_Density_5m"] < 0).any():
        issues.append("Restaurant_Density_5m 存在负值")

    unknown = sorted(set(df["District"]) - set(DISTRICTS))
    if unknown:
        issues.append(f"未知片区：{', '.join(unknown)}")

    dup = df["Listing_ID"][df["Listing_ID"].duplicated()]
    if not dup.empty:
        issues.append(f"Listing_ID 重复：{', '.join(dup.unique()[:5])}")

    # 尺价内部一致性
    if not issues:
        calc = df["Monthly_Rent"] / df["Saleable_Area"]
        bad = (calc - df["Unit_Price_SqFt"]).abs() > 1.0
        if bad.any():
            issues.append(f"尺价与 租金/面积 不一致：{int(bad.sum())} 行")

    # 通勤内部一致性：三时段 > 0，延误倍数 = 早峰/平峰（真实公交时刻表允许早高峰因班次更密略短于平峰）
    for dest in DESTINATIONS:
        am = df[f"Commute_AM_{dest}"]
        pm = df[f"Commute_PM_{dest}"]
        off = df[f"Commute_Off_{dest}"]
        ratio = df[f"Peak_Delay_Ratio_{dest}"]
        if (off <= 0).any() or (am <= 0).any() or (pm <= 0).any():
            issues.append(f"{dest} 通勤耗时存在非正值")
        if ((am / off - ratio).abs() > 0.02).any():
            issues.append(f"{dest} 延误倍数与 早峰/平峰 不一致")

    return issues


def dataset_summary(df: pd.DataFrame) -> dict:
    """概览统计，供 KPI 卡片与自检使用。"""
    return {
        "total": int(len(df)),
        "districts": int(df["District"].nunique()),
        "rent_min": float(df["Monthly_Rent"].min()),
        "rent_median": float(df["Monthly_Rent"].median()),
        "rent_max": float(df["Monthly_Rent"].max()),
        "area_min": float(df["Saleable_Area"].min()),
        "area_max": float(df["Saleable_Area"].max()),
        "age_median": float(df["Building_Age"].median()),
        "by_district": df.groupby("District").size().reindex(DISTRICTS).to_dict(),
        "by_type": df["Elevator_Security"].value_counts().sort_index().to_dict(),
    }
