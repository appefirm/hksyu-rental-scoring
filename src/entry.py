"""现场录入新房源（F7）。

原则：现场 Q&A 时讲师/听众通常只报得出「片区 + 月租 + 面积 + 楼龄」，
其余指标用「同片区 + 同类型」房源的中位数补齐，并在界面上明确标注哪些是估算值。
"""

from __future__ import annotations

import pandas as pd

from src.config import DISTRICT_CODE

# 需要估算的数值列
ESTIMATE_COLUMNS = [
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

MIN_PEERS = 3


def peer_pool(df: pd.DataFrame, district: str, elevator: int) -> pd.DataFrame:
    """优先用同片区同类型；样本太薄则退回同片区全部。"""
    same_district = df[df["District"] == district]
    same_type = same_district[same_district["Elevator_Security"] == elevator]
    return same_type if len(same_type) >= MIN_PEERS else same_district


def estimate_indicators(df: pd.DataFrame, district: str, elevator: int) -> dict:
    pool = peer_pool(df, district, elevator)
    return {col: float(pool[col].median()) for col in ESTIMATE_COLUMNS}


def _tidy_commute(off: float, gamma: float, pm_ratio: float) -> tuple[float, float, float]:
    """由平峰耗时 + 延误倍数还原早/晚高峰，并保证 am ≥ off、pm ≥ off。"""
    off = max(1.0, float(off))
    gamma = max(1.0, float(gamma))
    am = max(off, round(off * gamma, 1))
    pm = max(off, round(off * pm_ratio, 1))
    return am, pm, am / off


def next_listing_id(existing_ids) -> str:
    used = set(existing_ids)
    for i in range(1, 1000):
        candidate = f"NEW_{i:03d}"
        if candidate not in used:
            return candidate
    raise RuntimeError("现场录入编号已用尽")


def compose_listing(
    df: pd.DataFrame,
    *,
    name: str,
    district: str,
    elevator: int,
    rent: float,
    area: float,
    age: float,
    target_dest: str,
    am: float | None = None,
    off: float | None = None,
    mtr_walk: float | None = None,
    supermarket: float | None = None,
    restaurants: float | None = None,
) -> dict:
    """合成一行完整记录（schema 与 data/listings.csv 一致）。"""
    est = estimate_indicators(df, district, elevator)
    rent, area = float(rent), float(area)

    # 主目的地：优先用用户给的数，缺一项时用邻域延误倍数/平峰耗时反推
    gamma_main = est[f"Peak_Delay_Ratio_{target_dest}"]
    if off is None and am is not None:
        off = max(1.0, am / max(1.0, gamma_main))
    if off is None:
        off = est[f"Commute_Off_{target_dest}"]
    off = max(1.0, float(off))
    am_main = float(am) if am is not None else round(off * gamma_main, 1)
    am_main = max(off, am_main)
    pm_ratio = est[f"Commute_PM_{target_dest}"] / max(1.0, est[f"Commute_Off_{target_dest}"])
    pm_main = max(off, round(off * pm_ratio, 1))
    gamma_final = am_main / off

    # 另一目的地：直接用邻域中位数，并按同一套规则保证内部一致
    other = "Central" if target_dest == "HKSYU" else "HKSYU"
    off_o = max(1.0, est[f"Commute_Off_{other}"])
    am_o, pm_o, gamma_o = _tidy_commute(
        off_o,
        est[f"Peak_Delay_Ratio_{other}"],
        est[f"Commute_PM_{other}"] / off_o,
    )

    def _pick(value, key):
        return float(value) if value is not None and value > 0 else float(est[key])

    row = {
        "Listing_ID": next_listing_id(df["Listing_ID"]),
        "Property_Name": name.strip(),
        "District": district,
        "Target_Dest": target_dest,
        "Monthly_Rent": round(rent, 0),
        "Unit_Price_SqFt": round(rent / max(area, 1.0), 1),
        "Saleable_Area": round(area, 0),
        "Building_Age": round(float(age), 0),
        "Elevator_Security": int(elevator),
        "MTR_Walk_Mins": round(_pick(mtr_walk, "MTR_Walk_Mins"), 0),
        "Supermarket_Walk_Mins": round(_pick(supermarket, "Supermarket_Walk_Mins"), 0),
        "Restaurant_Density_5m": round(_pick(restaurants, "Restaurant_Density_5m"), 0),
    }
    row.update(
        {
            f"Commute_AM_{target_dest}": am_main,
            f"Commute_PM_{target_dest}": pm_main,
            f"Commute_Off_{target_dest}": off,
            f"Peak_Delay_Ratio_{target_dest}": round(gamma_final, 2),
            f"Commute_AM_{other}": am_o,
            f"Commute_PM_{other}": pm_o,
            f"Commute_Off_{other}": off_o,
            f"Peak_Delay_Ratio_{other}": round(gamma_o, 2),
            "Nearest_Supermarket": "",
            "Source_Platform": "现场录入",
            "Source_URL": "",
            "Captured_Date": "2026-11-30",
        }
    )
    return row


def estimated_fields(
    am: float | None, off: float | None, mtr_walk: float | None,
    supermarket: float | None, restaurants: float | None,
) -> list[str]:
    """返回哪些字段是由系统估算的，用于界面标注。"""
    labels = {
        "am": "早高峰通勤",
        "off": "平峰通勤",
        "mtr": "步行港铁",
        "super": "超市步行",
        "rest": "餐饮密度",
    }
    estimated = []
    if not am:
        estimated.append(labels["am"])
    if not off:
        estimated.append(labels["off"])
    if not mtr_walk:
        estimated.append(labels["mtr"])
    if not supermarket:
        estimated.append(labels["super"])
    if not restaurants:
        estimated.append(labels["rest"])
    return estimated
