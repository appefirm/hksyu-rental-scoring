"""Live listing entry (F7).

During Q&A, users may only know district + rent + area + age; remaining
indicators are imputed from same-district/same-type medians and flagged in UI.
"""

from __future__ import annotations

import pandas as pd

from src.config import DISTRICT_CODE

# Numeric columns eligible for peer-median imputation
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
    """Prefer same district and building type; fall back to district if sample is small."""
    same_district = df[df["District"] == district]
    same_type = same_district[same_district["Elevator_Security"] == elevator]
    return same_type if len(same_type) >= MIN_PEERS else same_district


def estimate_indicators(df: pd.DataFrame, district: str, elevator: int) -> dict:
    pool = peer_pool(df, district, elevator)
    return {col: float(pool[col].median()) for col in ESTIMATE_COLUMNS}


def _tidy_commute(off: float, gamma: float, pm_ratio: float) -> tuple[float, float, float]:
    """Derive AM/PM commutes from off-peak + delay ratio, keeping am >= off and pm >= off."""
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
    """Build a complete listing record matching the data/listings.csv schema."""
    est = estimate_indicators(df, district, elevator)
    rent, area = float(rent), float(area)

    # Primary destination: use user values first, infer missing values from peer medians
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

    # Secondary destination: fill from peer medians using the same consistency rules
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
    """Return field labels that were imputed by the system for UI display."""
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
