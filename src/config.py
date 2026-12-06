"""Global configuration: dimensions, indicators, directions, and preset profiles.

Code-level data dictionary centralizing indicator directions, units, and
dimension mappings so the scoring engine, charts, and UI stay consistent.
"""

from __future__ import annotations

PROJECT_TITLE = "香港租房智能评分决策系统"
PROJECT_SUBTITLE = "HKSYU & HK Island Edition · 动态多维加权 + TOPSIS"

# ---------------------------------------------------------------- Commute Destinations
DESTINATIONS: dict[str, str] = {
    "HKSYU": "香港树仁大学（宝马山慧翠道）",
    "Central": "中环核心商业区",
}

# ---------------------------------------------------------------- Districts
DISTRICTS: list[str] = ["北角", "炮台山"]
DEFAULT_DISTRICTS: list[str] = ["北角", "炮台山"]

DISTRICT_CODE: dict[str, str] = {
    "北角": "NP",
    "炮台山": "FH",
    "鲗鱼涌": "QB",
    "红磡": "HH",
    "湾仔": "WC",
}

# ---------------------------------------------------------------- Dimension Definitions
DIMENSION_ORDER: list[str] = ["cost", "quality", "commute", "life"]

DIMENSIONS: dict[str, dict] = {
    "cost": {
        "label": "预算成本",
        "icon": "💰",
        "indicators": ["Monthly_Rent"],
    },
    "quality": {
        "label": "居住品质",
        "icon": "🏢",
        "indicators": ["Saleable_Area", "Elevator_Security"],
    },
    "commute": {
        "label": "动态通勤",
        "icon": "🚇",
        "indicators": ["Peak_Commute_Time", "Peak_Delay_Ratio"],
    },
    "life": {
        "label": "生活便利",
        "icon": "🛒",
        "indicators": ["Supermarket_Walk_Mins"],
    },
}

# Indicator direction: +1 higher is better, -1 lower is better
DIRECTION: dict[str, int] = {
    "Monthly_Rent": -1,
    "Saleable_Area": +1,
    "Elevator_Security": +1,
    "Peak_Commute_Time": -1,
    "Peak_Delay_Ratio": -1,
    "Supermarket_Walk_Mins": -1,
}

# Six core scoring indicators (ordered by dimension -> within-dimension order)
INDICATORS: list[str] = [j for k in DIMENSION_ORDER for j in DIMENSIONS[k]["indicators"]]

# Display metadata: label, unit, and decimal places
INDICATOR_META: dict[str, dict] = {
    "Monthly_Rent": {"label": "月租", "unit": "HKD", "decimals": 0},
    "Unit_Price_SqFt": {"label": "实用尺价", "unit": "HKD/尺", "decimals": 0},
    "Saleable_Area": {"label": "实用面积", "unit": "尺", "decimals": 0},
    "Building_Age": {"label": "楼龄", "unit": "年", "decimals": 0},
    "Elevator_Security": {"label": "电梯安保", "unit": "级", "decimals": 0},
    "MTR_Walk_Mins": {"label": "步行至港铁", "unit": "分钟", "decimals": 0},
    "Peak_Commute_Time": {"label": "早高峰通勤", "unit": "分钟", "decimals": 0},
    "Peak_Delay_Ratio": {"label": "高峰延误", "unit": "x", "decimals": 2},
    "OffPeak_Commute_Time": {"label": "平峰通勤", "unit": "分钟", "decimals": 0},
    "PM_Commute_Time": {"label": "晚高峰通勤", "unit": "分钟", "decimals": 0},
    "Supermarket_Walk_Mins": {"label": "超市步行", "unit": "分钟", "decimals": 0},
    "Restaurant_Density_5m": {"label": "5分钟餐饮", "unit": "家", "decimals": 0},
}

ELEVATOR_LABELS: dict[int, str] = {0: "唐楼", 1: "单幢洋楼", 2: "屋苑/洋楼"}

# ---------------------------------------------------------------- Preset Personas
# Three typical tenant profiles (PRD §2), p_k in [1, 10]
PRESETS: dict[str, dict] = {
    "A": {
        "name": "赶早八学生党",
        "short": "赶早八",
        "desc": "树仁在读，8:30 前到校，最恨早高峰小巴排队",
        "p": {"cost": 7, "quality": 3, "commute": 10, "life": 4},
    },
    "B": {
        "name": "预算敏感合租党",
        "short": "合租党",
        "desc": "刚毕业留港，追求租金性价比与港铁可达",
        "p": {"cost": 10, "quality": 3, "commute": 7, "life": 4},
    },
    "C": {
        "name": "品质宅家生活党",
        "short": "品质党",
        "desc": "居家时间长，看重面积楼龄与楼下生活圈",
        "p": {"cost": 4, "quality": 10, "commute": 2, "life": 8},
    },
}

# Default preference intensities (Profile A)
DEFAULT_P: dict[str, int] = dict(PRESETS["A"]["p"])

# ---------------------------------------------------------------- Indicator-Level Parameter Model
# Satisfaction curve shapes per indicator:
#   upper -- lower is better; target is the tolerable ceiling (rent, commute, delay, etc.)
#   lower -- higher is better; target is the desired floor (floor area)
#   step  -- binary threshold; target is the minimum acceptable level (1 if met else 0)
INDICATOR_KIND: dict[str, str] = {
    "Monthly_Rent": "upper",
    "Saleable_Area": "lower",
    "Elevator_Security": "step",
    "Peak_Commute_Time": "upper",
    "Peak_Delay_Ratio": "upper",
    "Supermarket_Walk_Mins": "upper",
}

KIND_LABELS: dict[str, str] = {
    "upper": "不超过目标",
    "lower": "不低于目标",
    "step": "等级达标",
}

# Default parameters per profile: (target, tolerance, weight), summing to 100
# Calibrated to the 40 real North Point & Fortress Hill listings and Google Maps transit data
PRESET_PARAMS: dict[str, dict[str, dict]] = {
    "A": {  # Early-class student: commute dominates, moderate budget
        "Monthly_Rent": {"target": 15000, "tolerance": 0.35, "weight": 26},
        "Saleable_Area": {"target": 280, "tolerance": 0.35, "weight": 10},
        "Elevator_Security": {"target": 1, "tolerance": 0.0, "weight": 8},
        "Peak_Commute_Time": {"target": 16, "tolerance": 0.50, "weight": 34},
        "Peak_Delay_Ratio": {"target": 1.00, "tolerance": 0.20, "weight": 14},
        "Supermarket_Walk_Mins": {"target": 3, "tolerance": 1.00, "weight": 8},
    },
    "B": {  # Budget-sensitive sharer: monthly rent is top priority
        "Monthly_Rent": {"target": 12000, "tolerance": 0.40, "weight": 46},
        "Saleable_Area": {"target": 220, "tolerance": 0.40, "weight": 10},
        "Elevator_Security": {"target": 1, "tolerance": 0.0, "weight": 5},
        "Peak_Commute_Time": {"target": 20, "tolerance": 0.50, "weight": 21},
        "Peak_Delay_Ratio": {"target": 1.02, "tolerance": 0.25, "weight": 10},
        "Supermarket_Walk_Mins": {"target": 4, "tolerance": 1.00, "weight": 8},
    },
    "C": {  # Quality nester: floor area, lift security, and supermarket access
        "Monthly_Rent": {"target": 28000, "tolerance": 0.40, "weight": 15},
        "Saleable_Area": {"target": 500, "tolerance": 0.45, "weight": 36},
        "Elevator_Security": {"target": 2, "tolerance": 0.0, "weight": 18},
        "Peak_Commute_Time": {"target": 22, "tolerance": 0.50, "weight": 7},
        "Peak_Delay_Ratio": {"target": 1.05, "tolerance": 0.30, "weight": 4},
        "Supermarket_Walk_Mins": {"target": 2, "tolerance": 1.00, "weight": 20},
    },
}

DEFAULT_PROFILE = "A"

# Adjustable target bounds (min, max, step) for UI inputs
PARAM_BOUNDS: dict[str, dict] = {
    "Monthly_Rent": {"target": (3000, 60000, 500)},
    "Saleable_Area": {"target": (80, 900, 10)},
    "Elevator_Security": {"target": (0, 2, 1)},
    "Peak_Commute_Time": {"target": (5, 90, 1)},
    "Peak_Delay_Ratio": {"target": (0.70, 2.00, 0.02)},
    "Supermarket_Walk_Mins": {"target": (1, 30, 1)},
}

# ---------------------------------------------------------------- Algorithm Parameters
PREF_MIN, PREF_MAX = 1, 10          # Slider range
CROWDING_ALPHA = 0.5                # Periodic crowding penalty coefficient alpha (PRD §4.1)
DEFAULT_MAX_RENT = 20000            # Default hard monthly rent cap
KMEANS_K = 3                        # Default number of K-Means clusters
RANDOM_SEED = 42
