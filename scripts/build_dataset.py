"""Generate a sample dataset of 80 rental listings in Hong Kong (reproducible, seed=42).

[Data Characteristics] Simulated data, intended for system development and demonstration:
- Estate and street names are drawn from actual Hong Kong properties and locations, facilitating easy reference during reviews or presentations.
- Rental prices, floor areas, and building ages are modeled based on projected 2026 market conditions, ensuring internal consistency (i.e., Rent / Area = Price per unit area).
- Commute times are estimated using a model based on "transit lines + peak-hour delay coefficients" (see `_commute`); these can later be replaced with real-world data or updated by running `scripts/fetch_google_commute.py`.

Execution: `python3 scripts/build_dataset.py`
Output: `data/listings.csv`
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import DISTRICT_CODE, DISTRICTS  # noqa: E402

OUT_PATH = ROOT / "data" / "listings.csv"
SEED = 42

# --------------------------------------------------------------------------
# 物业目录：(名称, 类型 0唐楼/1洋楼/2屋苑, 入伙年份, 面积下限, 面积上限, 中心尺价, 是否宝马山半山)
# --------------------------------------------------------------------------
CATALOG: dict[str, list[tuple]] = {
    "北角": [
        ("健威花园", 2, 1983, 480, 620, 50, False),
        ("和富中心", 2, 1984, 520, 680, 53, False),
        ("港运城", 2, 1999, 420, 560, 62, False),
        ("健康村", 2, 1988, 380, 500, 46, False),
        ("百福花园", 2, 1982, 480, 620, 46, False),
        ("丹拿花园", 2, 1984, 500, 640, 49, False),
        ("宝马山花园", 2, 1981, 560, 700, 45, True),
        ("新都城大厦", 1, 1967, 300, 430, 44, False),
        ("侨冠大厦", 1, 1966, 320, 450, 42, False),
        ("英皇道 386 号", 1, 1972, 280, 400, 43, False),
        ("马宝道 28 号", 1, 1975, 260, 380, 45, False),
        ("春秧街 46 号", 0, 1962, 150, 240, 40, False),
        ("渣华道 128 号", 0, 1965, 140, 230, 39, False),
        ("马宝道 66 号", 0, 1968, 160, 260, 41, False),
        ("北角道 18 号", 0, 1960, 130, 220, 38, False),
        ("继园街 22 号", 0, 1970, 150, 250, 40, False),
    ],
    "炮台山": [
        ("城市花园", 2, 1986, 450, 620, 56, False),
        ("富泽花园", 2, 1989, 420, 580, 54, False),
        ("维港颂", 2, 2019, 360, 480, 70, False),
        ("柏傲山", 2, 2016, 400, 560, 63, False),
        ("炮台山道 12 号", 1, 1978, 280, 400, 46, False),
        ("电气道 78 号", 1, 1980, 300, 420, 47, False),
        ("木星街 18 号", 1, 1982, 280, 390, 45, False),
        ("京华道 5 号", 1, 1976, 260, 380, 44, False),
        ("电气道 132 号", 1, 1985, 290, 410, 46, False),
        ("英皇道 1010 号", 1, 1983, 270, 390, 45, False),
        ("水星街 22 号", 0, 1964, 150, 240, 40, False),
        ("清风街 10 号", 0, 1966, 140, 230, 39, False),
        ("麦连街 8 号", 0, 1968, 150, 250, 41, False),
        ("炮台山道 46 号", 0, 1962, 130, 220, 38, False),
        ("电气道 152 号", 0, 1969, 160, 250, 40, False),
        ("琉璃街 12 号", 0, 1965, 140, 240, 39, False),
    ],
    "鲗鱼涌": [
        ("太古城", 2, 1979, 500, 680, 52, False),
        ("康怡花园", 2, 1988, 460, 620, 50, False),
        ("南丰新邨", 2, 1978, 400, 520, 47, False),
        ("惠安苑", 2, 1981, 420, 560, 48, False),
        ("英皇道 1022 号", 1, 1979, 300, 420, 45, False),
        ("鲗鱼涌街 18 号", 1, 1981, 290, 410, 46, False),
        ("滨海街 30 号", 1, 1983, 280, 400, 44, False),
        ("华兰路 12 号", 1, 1980, 300, 430, 46, False),
        ("英皇道 1088 号", 1, 1977, 270, 390, 43, False),
        ("芬尼街 6 号", 1, 1984, 280, 400, 45, False),
        ("船坞里 8 号", 0, 1963, 150, 240, 40, False),
        ("糖厂街 20 号", 0, 1966, 140, 230, 38, False),
        ("鲗鱼涌街 46 号", 0, 1968, 150, 250, 41, False),
        ("滨海街 66 号", 0, 1961, 130, 220, 37, False),
        ("芬尼街 22 号", 0, 1965, 150, 240, 39, False),
        ("英皇道 986 号", 0, 1970, 160, 260, 40, False),
    ],
    "红磡": [
        ("黄埔花园", 2, 1989, 460, 640, 50, False),
        ("海逸豪园", 2, 1999, 520, 700, 52, False),
        ("半岛豪庭", 2, 2000, 480, 650, 54, False),
        ("红磡湾中心", 2, 1982, 400, 520, 44, False),
        ("家维邨", 2, 1983, 380, 480, 38, False),
        ("必嘉街 24 号", 1, 1978, 280, 400, 42, False),
        ("芜湖街 90 号", 1, 1980, 300, 420, 43, False),
        ("马头围道 128 号", 1, 1975, 270, 390, 41, False),
        ("宝其利街 18 号", 1, 1982, 280, 410, 42, False),
        ("漆咸道北 268 号", 1, 1984, 290, 420, 43, False),
        ("差馆里 14 号", 1, 1976, 260, 380, 40, False),
        ("机利士南路 10 号", 0, 1964, 150, 240, 38, False),
        ("曲街 12 号", 0, 1966, 140, 230, 36, False),
        ("温思劳街 20 号", 0, 1968, 150, 250, 38, False),
        ("宝其利街 44 号", 0, 1962, 130, 220, 35, False),
        ("必嘉街 60 号", 0, 1970, 160, 260, 38, False),
    ],
    "湾仔": [
        ("嘉荟轩", 2, 2007, 350, 480, 72, False),
        ("壹环", 2, 2013, 380, 520, 70, False),
        ("修顿花园", 2, 1982, 420, 560, 52, False),
        ("湾景中心", 2, 1984, 400, 520, 50, False),
        ("星域轩", 2, 2001, 450, 600, 60, False),
        ("庄士敦道 128 号", 1, 1979, 280, 400, 50, False),
        ("洛克道 260 号", 1, 1981, 290, 410, 51, False),
        ("谢斐道 168 号", 1, 1983, 280, 390, 49, False),
        ("轩尼诗道 268 号", 1, 1977, 300, 430, 50, False),
        ("湾仔道 88 号", 1, 1980, 270, 390, 48, False),
        ("摩理臣山道 12 号", 1, 1985, 280, 400, 49, False),
        ("太原街 22 号", 0, 1963, 150, 240, 42, False),
        ("春园街 12 号", 0, 1966, 140, 230, 40, False),
        ("石水渠街 30 号", 0, 1968, 150, 250, 42, False),
        ("交加街 8 号", 0, 1961, 130, 220, 38, False),
        ("湾仔道 120 号", 0, 1964, 150, 240, 40, False),
    ],
}

# --------------------------------------------------------------------------
# 通勤估算模型
#   off_peak = 0.85 * 步行至站点 + 乘车时间 + 候车 3.5min + 出站步行 4min
#   am_peak  = off_peak * 高峰延误系数（按片区/线路模式的潮汐拥堵经验值）
#   pm_peak  = off_peak * 返程延误系数（多数线路较去程略轻）
# --------------------------------------------------------------------------
HKSYU_RIDE = {"北角": 6, "炮台山": 13, "鲗鱼涌": 17, "红磡": 26, "湾仔": 22}
CENTRAL_RIDE = {"北角": 15, "炮台山": 13, "鲗鱼涌": 21, "红磡": 14, "湾仔": 6}
HKSYU_DELAY = {"北角": 1.52, "炮台山": 1.58, "鲗鱼涌": 1.60, "红磡": 1.80, "湾仔": 1.66}
CENTRAL_DELAY = {"北角": 1.22, "炮台山": 1.18, "鲗鱼涌": 1.26, "红磡": 1.46, "湾仔": 1.12}

WAIT_MIN = 3.5
EGRESS_MIN = 4.0


def _trip(district: str, access: float, ride: float, delay: float, rng: random.Random) -> tuple[int, int, int]:
    """返回 (早高峰, 晚高峰, 平峰) 分钟。"""
    off = round(access * 0.85 + ride + WAIT_MIN + EGRESS_MIN)
    off = max(off, 6)
    am = max(off + 1, round(off * delay * rng.uniform(0.97, 1.03) + rng.uniform(0.0, 0.9)))
    pm = max(off + 1, round(off * delay * rng.uniform(0.86, 1.02) + rng.uniform(0.0, 0.6)))
    return am, pm, off


def _commute(district: str, access: float, hill: bool, rng: random.Random) -> dict:
    if hill:  # 宝马山半山：上山靠小巴，去中环要下山转港铁
        h = _trip(district, access, 2, 1.30, rng)
        c = _trip(district, access, 23, 1.30, rng)
    else:
        h = _trip(district, access, HKSYU_RIDE[district], HKSYU_DELAY[district], rng)
        c = _trip(district, access, CENTRAL_RIDE[district], CENTRAL_DELAY[district], rng)
    return {
        "Commute_AM_HKSYU": h[0],
        "Commute_PM_HKSYU": h[1],
        "Commute_Off_HKSYU": h[2],
        "Peak_Delay_Ratio_HKSYU": round(h[0] / h[2], 2),
        "Commute_AM_Central": c[0],
        "Commute_PM_Central": c[1],
        "Commute_Off_Central": c[2],
        "Peak_Delay_Ratio_Central": round(c[0] / c[2], 2),
    }


# 各类型房源的步行 / 配套基准
MTR_WALK = {2: (3, 10), 1: (2, 9), 0: (3, 12)}
SUPERMARKET_WALK = {2: (1, 6), 1: (2, 8), 0: (3, 10)}
RESTAURANT = {"湾仔": (60, 140), "北角": (50, 120), "炮台山": (40, 100), "鲗鱼涌": (35, 90), "红磡": (40, 110)}


def build() -> list[dict]:
    rng = random.Random(SEED)
    rows: list[dict] = []

    for district in DISTRICTS:
        code = DISTRICT_CODE[district]
        for idx, (name, btype, year, lo, hi, upsf, hill) in enumerate(CATALOG[district], start=1):
            area = rng.randrange(int(lo), int(hi) + 1, 5)

            # 小面积单位存在"纳米溢价"：尺价上调
            local_upsf = float(upsf)
            if area < 200:
                local_upsf *= 1.32
            elif area < 260:
                local_upsf *= 1.12

            rent = area * local_upsf * rng.uniform(0.94, 1.06)
            rent = int(round(rent / 100.0)) * 100
            rent = max(7500, min(rent, 34000))

            # 步行至港铁：屋苑有专线/近站，唐楼略远，宝马山半山最远
            mtr_lo, mtr_hi = MTR_WALK[btype]
            if hill:
                mtr_lo, mtr_hi = 12, 16
            elif district == "红磡" and btype == 2:
                mtr_lo, mtr_hi = 5, 12
            mtr_walk = rng.randint(mtr_lo, mtr_hi)

            access = 4.0 if hill else float(mtr_walk) * 0.9 + rng.uniform(0.0, 1.5)
            commute = _commute(district, access, hill, rng)

            sm_lo, sm_hi = SUPERMARKET_WALK[btype]
            if hill:
                sm_lo, sm_hi = 8, 15
            restaurant_lo, restaurant_hi = RESTAURANT[district]
            if hill:
                restaurant_lo, restaurant_hi = 4, 16

            target_dest = "Central" if district == "湾仔" or (btype == 2 and rent > 25000) else "HKSYU"

            rows.append(
                {
                    "Listing_ID": f"{code}_{idx:03d}",
                    "Property_Name": name,
                    "District": district,
                    "Target_Dest": target_dest,
                    "Monthly_Rent": float(rent),
                    "Unit_Price_SqFt": round(rent / area, 1),
                    "Saleable_Area": float(area),
                    "Building_Age": 2026 - year,
                    "Elevator_Security": btype,
                    "MTR_Walk_Mins": mtr_walk,
                    "Supermarket_Walk_Mins": rng.randint(sm_lo, sm_hi),
                    "Restaurant_Density_5m": rng.randint(restaurant_lo, restaurant_hi),
                    **commute,
                }
            )
    return rows


COLUMNS = [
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


def main() -> None:
    rows = build()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"已生成 {len(rows)} 条房源 -> {OUT_PATH}")


if __name__ == "__main__":
    main()
