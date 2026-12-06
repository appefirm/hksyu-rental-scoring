"""Trilingual UI localization: Simplified Chinese / Traditional Chinese / English.

Design notes:
- Uses Simplified Chinese source strings directly as lookup keys instead of
  abstract key namespaces so UI code stays readable.
- Traditional Chinese entries are stored in `src/locales/zh-Hant.json`.
- Missing translations fall back to the input string safely.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

LOCALE_DIR = Path(__file__).with_name("locales")

LANGS: dict[str, str] = {"zht": "繁體", "zh": "简体", "en": "EN"}
DEFAULT_LANG = "zht"

# --------------------------------------------------------------------- English Translations

EN: dict[str, str] = {
    # Page layout
    "香港租房智能评分决策系统": "HK Rental Scoring System",
    "指标级参数化评分 · 目标值 → 满意度曲线 → 权重归一化 → TOPSIS 聚合":
        "Indicator-level scoring · target → satisfaction curve → normalised weights → TOPSIS",
    # Top filters
    "通勤目的地": "Commute to",
    "月租上限（HKD）": "Rent cap (HKD)",
    "硬性筛选：高于此价的房源不进入候选池":
        "Hard filter: anything above this rent leaves the pool",
    "意向片区": "Districts",
    "全部片区": "All districts",
    "榜单条数": "Rows",
    # Destinations
    "香港树仁大学（宝马山慧翠道）": "HKSYU (Braemar Hill)",
    "中环核心商业区": "Central CBD",
    # Districts
    "北角": "North Point",
    "炮台山": "Fortress Hill",
    "鲗鱼涌": "Quarry Bay",
    "红磡": "Hung Hom",
    "湾仔": "Wan Chai",
    # Profiles
    "赶早八学生党": "Early-class student",
    "预算敏感合租党": "Budget sharer",
    "品质宅家生活党": "Quality nester",
    "赶早八": "Student",
    "合租党": "Sharer",
    "品质党": "Nester",
    "重置": "Reset",
    "已手动调整 → 自定义画像": "Manually adjusted → custom profile",
    # Dimensions
    "预算成本": "Cost",
    "居住品质": "Quality",
    "动态通勤": "Commute",
    "生活便利": "Lifestyle",
    # Indicators
    "月租": "Rent",
    "实用尺价": "Price / sq ft",
    "实用面积": "Area",
    "楼龄": "Building age",
    "电梯安保": "Lift & security",
    "步行至港铁": "Walk to MTR",
    "早高峰通勤": "AM commute",
    "高峰延误": "Peak delay",
    "超市步行": "Supermarket walk",
    "5 分钟餐饮": "Dining within 5 min",
    "5分钟餐饮": "Dining (5 min)",
    # Curve shapes
    "不超过目标": "≤ target",
    "不低于目标": "≥ target",
    "等级达标": "meets level",
    "档": "lvl",
    # Parameter panel
    "指标仪表盘": "Indicator board",
    "拖动滑块即时生效，右侧榜单同步重排":
        "Drag a slider — the ranking on the right re-sorts instantly",
    "启用": "On",
    "目标值": "Target",
    "最低等级": "Min level",
    "容差": "Tolerance",
    "占比": "Weight",
    "0 唐楼 · 1 单幢洋楼 · 2 屋苑　｜　达标满分，不达标 0 分":
        "0 walk-up · 1 single block · 2 estate　|　full score if met, else 0",
    "6 项核心指标": "6 core indicators",
    "启用 {n}/6 · 占比合计 {total}": "On {n}/6 · total {total}",
    "当前没有任何启用指标，或占比全为 0。请至少给一个指标分配占比。":
        "No indicator is enabled, or every weight is zero. Give at least one weight.",
    "尚未启用任何指标": "No indicators enabled yet",
    # KPI
    "候选房源": "Candidates",
    "{n} 套": "{n}",
    "全库 {n} 套中筛出": "of {n} listings",
    "当前榜首": "Top pick",
    "「{name}」": "{name}",
    "{district} ｜ HK${rent:,}/月": "{district} · HK${rent:,}/mo",
    "最高综合分": "Top score",
    "满意度曲线加权后的 0–100 分": "0–100 after weighting",
    "候选租金中位数": "Median rent",
    "均价 HK${price}/尺": "avg HK${price}/sq ft",
    # Ranking board
    "推荐榜 · Top {n}": "Ranking · Top {n}",
    "维度分 = 该维度内启用指标的加权平均满意度（0–100），与维度之间的权重无关":
        "Dimension score = weighted-average satisfaction inside that dimension (0–100), independent of between-dimension weights",
    "排名": "Rank",
    "名次": "Rank",
    "房源": "Listing",
    "片区": "District",
    "早高峰": "AM peak",
    "综合分": "Score",
    "成本": "Cost",
    "品质": "Quality",
    "通勤": "Commute",
    "便利": "Life",
    "面积": "Area",
    "%d 分": "%d min",
    "%d 尺": "%d sq ft",
    "%d 年": "%d yr",
    "没有可展示的房源。": "Nothing to show.",
    # Charts and units
    "通勤周期：同一条路，早晚差多少": "Commute cycle: how much does the clock cost?",
    "为什么是「{name}」——指标级拆解": "Why {name} — indicator breakdown",
    "三时段通勤耗时（片区中位数）": "Median commute time by district",
    "早高峰延误倍数 γ": "Peak delay multiplier γ",
    "早高峰 8:30": "AM peak 8:30",
    "平峰 14:00": "Off-peak 14:00",
    "晚高峰 18:00": "PM peak 18:00",
    "早高峰通勤（分钟）": "AM peak commute (min)",
    "月租（HKD）": "Rent (HKD)",
    "簇内平方和 SSE": "Within-cluster SSE",
    "重合套数": "Overlap",
    "分钟": "min",
    "TOPSIS（离理想解距离）": "TOPSIS (closest to ideal)",
    "SAW（加权求和）": "SAW (weighted sum)",
    "WPM（几何加权积）": "WPM (weighted product)",
    "尺": "sq ft",
    "年": "yr",
    "家": "places",
    "HKD/尺": "HKD/sq ft",
    "级": "level",
    "当前筛选条件下没有房源，请放宽月租上限或增加片区。":
        "No listing matches these filters — raise the rent cap or add districts.",
    # Breakdown
    "指标": "Indicator",
    "实际值": "Actual",
    "满意度": "Satisfaction",
    "权重": "Weight",
    "加权得分": "Weighted",
    "未达标扣分": "Penalty",
    "形状": "Shape",
    "没有可拆解的启用指标。": "No enabled indicator to break down.",
    "「未达标扣分」= 权重 ×（1 − 满意度）。排最上面的就是这套房最吃亏的地方。":
        "Penalty = weight × (1 − satisfaction). Whatever sits on top is where this listing hurts most.",
    # Tab names
    "Top 3 对比": "Top 3",
    "通勤周期": "Commute cycle",
    "市场结构": "Market structure",
    "算法验证": "Algorithm",
    "录入房源": "Add listing",
    # Radar chart
    "三甲房源的维度画像": "Dimension profile of the top 3",
    "四个轴是各维度的加权平均满意度（0–100），面积越大越强，「凹陷处」就是短板。":
        "Each axis is weighted-average satisfaction per dimension (0–100). The dent is the weak spot.",
    "最强维度": "Strongest",
    "最弱维度": "Weakest",
    "没有候选房源。": "No candidates.",
    # Commute cycle
    "片区三时段通勤": "Commute by district and time window",
    "目的地固定为「{dest}」。左图是片区三时段的中位耗时，"
    "右图是早高峰相对平峰的放大倍数 γ——「住得近」之外，第二条被低估的通勤成本。":
        "Destination fixed to {dest}. Left: median travel time per district across three windows. "
        "Right: peak-to-off-peak multiplier γ — the second, often ignored commute cost.",
    # Market structure
    "市场结构：{n} 套房真的只有三种活法吗": "Market structure: only three ways to live in {n} listings?",
    "市场结构：{n} 套房真的只有三种活法吗？": "Market structure: only three ways to live in {n} listings?",
    "K-Means 在标准化后的 8 个特征（月租、尺价、面积、楼龄、电梯、步行港铁、早高峰、延误率）上聚类。":
        "K-Means over 8 standardised features: rent, price/sq ft, area, building age, lift level, walk to MTR, AM commute, peak delay.",
    "这一页固定用全库房源，不受顶部筛选影响——它描述市场结构，不是你的候选清单。":
        "This tab always uses the full dataset — it describes the market, not your shortlist.",
    "簇数 K": "Clusters K",
    "轮廓系数": "Silhouette",
    "当前 K={k}：SSE {sse:.0f}，轮廓系数 {sil:.3f}。": "K={k}: SSE {sse:.0f}, silhouette {sil:.3f}.",
    "轮廓系数在 K={k} 最高（{sil:.3f}）。": "Silhouette peaks at K={k} ({sil:.3f}).",
    "为什么默认 K=3：K=2 只是把小面积旧楼和大面积较新楼一刀切开，等于「有钱 / 没钱」；"
    "K=3 才把中价旧楼群单独拆出来，对应三类真实租客的取舍空间。":
        "Why K=3 by default: K=2 only splits cheap-and-small from big-and-newer, i.e. 'has money / has none'. "
        "K=3 separates the mid-priced older block, which matches the three real tenant trade-offs.",
    "簇名": "Cluster",
    "房源数": "n",
    "中位月租": "Median rent",
    "中位面积": "Median area",
    "中位楼龄": "Median age",
    "中位早高峰": "Median AM",
    "主流片区": "Main district",
    # Cluster names and dynamic phrases
    "老旧小户型唐楼群": "Older compact walk-ups",
    "高溢价纳米单位": "High-psf nano flats",
    "大面积屋苑群": "Spacious housing estates",
    "高楼龄": "Older",
    "新楼": "Newer",
    "大面积": "Larger",
    "小面积": "Smaller",
    "高尺价": "High psf",
    "低尺价": "Low psf",
    "高租金": "High rent",
    "低租金": "Low rent",
    "有电梯": "With lift",
    "无电梯": "No lift",
    "通勤远": "Long commute",
    "通勤近": "Short commute",
    "高延误": "High delay",
    "低延误": "Low delay",
    "离港铁远": "Far from MTR",
    "近港铁": "Near MTR",
    "中价": "mid-priced",
    "旧楼": "older blocks",
    "楼宇": "blocks",
    # Algorithm tab
    "回答三个问题：你的参数把每个指标打成了什么曲线？换一种聚合算子结论变不变？换一套偏好名次怎么动？":
        "Three questions: what curve does each indicator become? Does the conclusion survive a different aggregator? "
        "How do ranks move when preferences change?",
    "① 满意度曲线": "① Satisfaction curves",
    "黑线是当前参数下的评分函数，橙点是真实房源落在曲线上的位置，虚线是你的目标值。":
        "Black line: your scoring function. Orange dots: where real listings land on it. Dashed line: your target.",
    "② 聚合算子对比": "② Aggregation operators",
    "同一套满意度与权重，换三种聚合方式：TOPSIS 看「离理想解多远」，SAW 直接加权求和，"
    "WPM 用几何加权积（对任何一项不达标都极其敏感）。":
        "Same satisfaction scores and weights, three aggregators: TOPSIS measures distance to the ideal point, "
        "SAW is a plain weighted sum, WPM is a weighted geometric mean (brutal about any single miss).",
    "聚合算子": "Operator",
    "该算子下的榜首": "Top pick",
    "与 TOPSIS 的 Top-3 重合": "Top-3 overlap",
    "Top-10 重合": "Top-10 overlap",
    "名次相关 ρ": "Rank ρ",
    "三种算子前十名高度重合 → 结论来自数据本身；分歧很大 → 说明「Top 3 是谁」对算子敏感，"
    "汇报时应强调候选集合而不是单一名次。":
        "Heavy overlap means the conclusion comes from the data; large divergence means the top 3 is "
        "operator-sensitive, so present the shortlist rather than a single winner.",
    "没有可比较的候选房源。": "No candidates to compare.",
    "③ 偏好情景下的名次流动": "③ Rank flow across preference scenarios",
    "横轴是三套画像预设 + 你当前的参数。只画「在某个情景进过前三」的房源；"
    "掉出第 15 名的压到底部虚线，名字标在它表现最好的那一刻。":
        "X axis: three presets plus your current parameters. Only listings that cracked the top 3 somewhere "
        "are drawn; anything below rank 15 is pinned to the bottom line, and each name sits at its best moment.",
    "当前参数": "Your params",
    "④ 情景之间的 Top-10 重合度": "④ Top-10 overlap between scenarios",
    "格子是两种偏好下前十名相同的套数；自己与自己留空。0 表示前十名完全换血。":
        "Each cell counts listings shared by both top-10 lists. Diagonal left blank. 0 means a total reshuffle.",
    # Live entry
    "现场录入一套新房源": "Add a listing on the spot",
    "Q&A 时听到一套房源，当场录进来、立刻参与排名。只知道片区和租金也能录——"
    "其余指标用「同片区 + 同类型」房源的中位数补齐，录入表里会标出哪些是估算值。":
        "Hear about a flat during Q&A? Add it here and it joins the ranking immediately. District and rent are "
        "enough — the rest are filled with the median of same-district, same-type listings.",
    "房源名称": "Name",
    "例：英皇道 500 号 / 太湖大厦": "e.g. 500 King's Road / Tai Wu Building",
    "楼宇类型": "Building type",
    "月租（HK$）": "Rent (HK$)",
    "实用面积（尺）": "Area (sq ft)",
    "楼龄（年）": "Building age",
    "主要面向": "Commute to",
    "早高峰通勤（分钟，0 = 不知道）": "AM commute (min, 0 = unknown)",
    "平峰通勤（分钟，0 = 不知道）": "Off-peak commute (min, 0 = unknown)",
    "步行到港铁（分钟，0 = 不知道）": "Walk to MTR (min, 0 = unknown)",
    "超市步行（分钟，0 = 不知道）": "Supermarket walk (min, 0 = unknown)",
    "5 分钟餐饮密度（家，0 = 不知道）": "Dining within 5 min (count, 0 = unknown)",
    "加入候选池并重新评分": "Add to pool and rescore",
    "房源名称不能为空。": "Name cannot be empty.",
    "已录入 {n} 套": "{n} added",
    "编号": "ID",
    "类型": "Type",
    "树仁早高峰": "HKSYU AM",
    "树仁平峰": "HKSYU off-peak",
    "下载含新录入的完整 CSV": "Download CSV with new rows",
    "清空现场录入": "Clear",
    "新录入只存在于当前会话，不会改动 data/listings.csv；需要留档请下载 CSV。":
        "New rows live only in this session; data/listings.csv is untouched. Download the CSV to keep them.",
    "还没有录入房源。填完上面点「加入候选池」即可，它会立刻出现在排行榜里。":
        "Nothing added yet. Fill the form and hit add — it appears in the ranking at once.",
    # Building types
    "唐楼": "Walk-up",
    "单幢洋楼": "Single block",
    "屋苑/洋楼": "Estate / block",
    "屋苑": "Estate",
    # Legacy property and street names (HK English)
    "健威花园": "Healthy Gardens",
    "和富中心": "Provident Centre",
    "港运城": "Island Place",
    "健康村": "Healthy Village",
    "百福花园": "Bedford Gardens",
    "丹拿花园": "Tanner Garden",
    "宝马山花园": "Braemar Hill Mansions",
    "新都城大厦": "Metropole Building",
    "侨冠大厦": "Kiu Kwan Mansion",
    "英皇道 386 号": "386 King's Road",
    "马宝道 28 号": "28 Marble Road",
    "春秧街 46 号": "46 Chun Yeung Street",
    "渣华道 128 号": "128 Java Road",
    "马宝道 66 号": "66 Marble Road",
    "北角道 18 号": "18 North Point Road",
    "继园街 22 号": "22 Kai Yuen Street",
    "城市花园": "City Garden",
    "富泽花园": "Fortress Metro Tower",
    "维港颂": "Harbour Glory",
    "柏傲山": "The Pavilia Hill",
    "炮台山道 12 号": "12 Fortress Hill Road",
    "电气道 78 号": "78 Electric Road",
    "木星街 18 号": "18 Jupiter Street",
    "京华道 5 号": "5 King Wah Road",
    "电气道 132 号": "132 Electric Road",
    "英皇道 1010 号": "1010 King's Road",
    "水星街 22 号": "22 Mercury Street",
    "清风街 10 号": "10 Tsing Fung Street",
    "麦连街 8 号": "8 Merlin Street",
    "炮台山道 46 号": "46 Fortress Hill Road",
    "电气道 152 号": "152 Electric Road",
    "琉璃街 12 号": "12 Lau Li Street",
    "太古城": "Taikoo Shing",
    "康怡花园": "Kornhill",
    "南丰新邨": "Nan Fung Sun Chuen",
    "惠安苑": "Westlands Gardens",
    "英皇道 1022 号": "1022 King's Road",
    "鲗鱼涌街 18 号": "18 Quarry Bay Street",
    "滨海街 30 号": "30 Pan Hoi Street",
    "华兰路 12 号": "12 Westlands Road",
    "英皇道 1088 号": "1088 King's Road",
    "芬尼街 6 号": "6 Finnie Street",
    "船坞里 8 号": "8 Shipyard Lane",
    "糖厂街 20 号": "20 Tong Chong Street",
    "鲗鱼涌街 46 号": "46 Quarry Bay Street",
    "滨海街 66 号": "66 Pan Hoi Street",
    "芬尼街 22 号": "22 Finnie Street",
    "英皇道 986 号": "986 King's Road",
    "黄埔花园": "Whampoa Garden",
    "海逸豪园": "Laguna Verde",
    "半岛豪庭": "Royal Peninsula",
    "红磡湾中心": "Hung Hom Bay Centre",
    "家维邨": "Ka Wai Chuen",
    "必嘉街 24 号": "24 Baker Street",
    "芜湖街 90 号": "90 Wuhu Street",
    "马头围道 128 号": "128 Ma Tau Wai Road",
    "宝其利街 18 号": "18 Bulkeley Street",
    "漆咸道北 268 号": "268 Chatham Road North",
    "差馆里 14 号": "14 Station Lane",
    "机利士南路 10 号": "10 Gillies Avenue South",
    "曲街 12 号": "12 Cooke Street",
    "温思劳街 20 号": "20 Winslow Street",
    "宝其利街 44 号": "44 Bulkeley Street",
    "必嘉街 60 号": "60 Baker Street",
    "嘉荟轩": "J Residence",
    "壹环": "One Wanchai",
    "修顿花园": "Southorn Garden",
    "湾景中心": "Causeway Centre",
    "星域轩": "Starcrest",
    "庄士敦道 128 号": "128 Johnston Road",
    "洛克道 260 号": "260 Lockhart Road",
    "谢斐道 168 号": "168 Jaffe Road",
    "轩尼诗道 268 号": "268 Hennessy Road",
    "湾仔道 88 号": "88 Wan Chai Road",
    "摩理臣山道 12 号": "12 Morrison Hill Road",
    "太原街 22 号": "22 Tai Yuen Street",
    "春园街 12 号": "12 Spring Garden Lane",
    "石水渠街 30 号": "30 Stone Nullah Lane",
    "交加街 8 号": "8 Cross Street",
    "湾仔道 120 号": "120 Wan Chai Road",
    # Verified real listings and provenance labels (North Point 20 + Fortress Hill 20)
    "数据来源：28Hse / Squarefoot / House730 / 美联物业实时放盘 + Google Maps 路线规划（2026-11-30 采集）":
        "Sources: live listings from 28Hse / Squarefoot / House730 / Midland + Google Maps transit (captured 2026-11-30)",
    "来源": "Source",
    "查看原盘": "Listing ↗",
    "现场录入": "Manual entry",
    "港运城 (3房)": "Island Place (3BR)",
    "港运城 (1房)": "Island Place (1BR)",
    "柏蔚山": "Fleur Pavilia",
    "乐嘉中心": "Roca Centre",
    "君誉峰": "Novum Point",
    "富雅花园": "Full Wealth Gardens",
    "怡新洋楼": "Sunshine Mansion",
    "富兰苑": "Fulham Court",
    "宜安大厦": "Yee On Mansion",
    "恒英大厦": "Hang Ying House",
    "尚誉": "One Prestige",
    "美轮大厦": "Maylun Apartments",
    "仁德大厦": "Yen Dack Building",
    "北角大厦": "North Point Mansion",
    "春秧街98-100号": "98-100 Chun Yeung Street",
    "富泽花园 (696尺)": "Fortress Garden (696 sq ft)",
    "富泽花园 (645尺)": "Fortress Garden (645 sq ft)",
    "城市花园 (835尺)": "City Garden (835 sq ft)",
    "城市花园 (626尺)": "City Garden (626 sq ft)",
    "DIVA": "DIVA",
    "维多利中心": "Victoria Centre",
    "豪廷峰": "Le Sommet",
    "海峰园": "Harbour Heights",
    "形品": "Lime Habitat",
    "康泽花园 (574尺)": "Fortress Metro Tower (574 sq ft)",
    "康泽花园 (396尺)": "Fortress Metro Tower (396 sq ft)",
    "光超台": "Kwong Chiu Terrace",
    "缙景台": "Jupiter Terrace",
    "维峯·浚汇": "The Consonance",
    "侨裕大厦": "Gain Yu Building",
    "昌盛洋楼": "Cheong Shing Building",
    "电气道102号": "102 Electric Road",
    "恒宝大厦": "Hang Po Building",
    "兆年大厦": "Siu Nin Building",
    "泰华大厦": "Tai Wah Building",
}


def _load_zht() -> dict[str, str]:
    path = LOCALE_DIR / "zh-Hant.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


ZHT: dict[str, str] = _load_zht()


def current_lang() -> str:
    import streamlit as st

    lang = st.session_state.get("lang", DEFAULT_LANG)
    return lang if lang in LANGS else DEFAULT_LANG


def t(text: str) -> str:
    """Translate Simplified Chinese text into the active language; fallback to input."""
    lang = current_lang()
    if lang == "zh":
        return text
    table = EN if lang == "en" else ZHT
    return table.get(text, text)


_MID_CLUSTER_RE = re.compile(r"^(北角|炮台山|鲗鱼涌|红磡|湾仔)(低租金|高租金|中价)(旧楼|楼宇)群$")


def t_cluster(name: str) -> str:
    """Translate cluster names (supports both fixed templates and dynamic K names)."""
    lang = current_lang()
    if lang == "zh":
        return name
    direct = (EN if lang == "en" else ZHT).get(name)
    if direct:
        return direct

    # Dynamic feature-based cluster name (e.g. 'Older · Smaller')
    if name.endswith("型"):
        parts = [p.strip() for p in name[:-1].split("·")]
        translated = [t(p) for p in parts]
        return " · ".join(translated) if lang == "en" else " · ".join(translated) + "型"

    # Dynamic mid-tier cluster name (e.g. 'North Point mid-priced older blocks')
    m = _MID_CLUSTER_RE.match(name)
    if m:
        dist, tier, age = m.groups()
        if lang == "en":
            return f"{t(dist)} {t(tier).lower()} {t(age)}"
        return f"{t(dist)}{t(tier)}{t(age)}群"

    return name


def locale_table() -> dict[str, str]:
    """Return full Simplified Chinese key table for `scripts/build_locales.py`."""
    return EN
