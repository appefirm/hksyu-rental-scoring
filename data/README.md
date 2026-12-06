# 房源数据集说明 (data/README.md)

## 1. 数据性质

`listings.csv` 为**模拟数据集**（seed=42 可复现），用于系统开发与课堂演示：

- 屋苑 / 街道名取自真实香港物业与街道，便于汇报时对照阅读；
- 租金、面积、楼龄按 2026 年市况量级构造，并保证 `月租 ÷ 实用面积 = 尺价` 内部自洽；
- 通勤时间由「线路 + 高峰期延误系数」模型估算（见 `scripts/build_dataset.py` 的 `_commute`）；
- **不是**真实挂牌数据，不得作为市场结论引用。

替换真实数据时，只要列名与下方数据字典一致，系统无需改代码。

## 2. 字段字典

| 字段 | 含义 | 类型 | 单位/取值 | 方向 |
| :--- | :--- | :--- | :--- | :--- |
| `Listing_ID` | 房源唯一编号 | str | `NP_001` / `HH_015` … | 标识 |
| `Property_Name` | 去营销词的客观名称 | str | — | 标识 |
| `District` | 所属片区 | str | 北角 / 炮台山 / 鲗鱼涌 / 红磡 / 湾仔 | 分组 |
| `Target_Dest` | 主目标通勤地 | str | `HKSYU` / `Central` | 分组 |
| `Monthly_Rent` | 月租金 | float | HKD/月 | 负向 |
| `Unit_Price_SqFt` | 实用尺价 = 月租 ÷ 实用面积 | float | HKD/尺 | 负向 |
| `Saleable_Area` | 实用面积 | float | 平方尺 | 正向 |
| `Building_Age` | 楼龄 = 2026 − 入伙年份 | int | 年 | 负向 |
| `Elevator_Security` | 0 唐楼 / 1 单幢洋楼 / 2 屋苑 | int | {0,1,2} | 正向 |
| `MTR_Walk_Mins` | 步行至最近港铁站/核心巴士站 | int | 分钟 | 负向 |
| `Commute_AM_HKSYU` | 周二 08:30 出发至树仁（宝马山） | int | 分钟 | 负向 |
| `Commute_PM_HKSYU` | 周二 18:00 出发至树仁 | int | 分钟 | 参照 |
| `Commute_Off_HKSYU` | 周二 14:00 出发至树仁 | int | 分钟 | 基准 |
| `Peak_Delay_Ratio_HKSYU` | γ = 早高峰 ÷ 平峰 | float | 倍数 | 负向 |
| `Commute_AM_Central` | 周二 08:30 出发至中环 | int | 分钟 | 负向 |
| `Commute_PM_Central` | 周二 18:00 出发至中环 | int | 分钟 | 参照 |
| `Commute_Off_Central` | 周二 14:00 出发至中环 | int | 分钟 | 基准 |
| `Peak_Delay_Ratio_Central` | γ = 早高峰 ÷ 平峰 | float | 倍数 | 负向 |
| `Supermarket_Walk_Mins` | 步行至最近大型超市 | int | 分钟 | 负向 |
| `Restaurant_Density_5m` | 步行 5 分钟圈餐饮/便利店数 | int | 家 | 正向 |

### 为什么通勤是「双目的地 × 三时段」宽表

PRD 的 `Target_Dest` 是每套房源一个目的地，但 F1 要求用户能自由切换「树仁 / 中环」。
若按单目的地存，切换后房源池会被腰斩。因此通勤字段按目的地展开，
评分时由 `src/data.resolve_destination()` 把选中目的地的三列映射为统一列名
（`Peak_Commute_Time` / `PM_Commute_Time` / `OffPeak_Commute_Time` / `Peak_Delay_Ratio`），
算法层完全不感知目的地差异。

## 3. 当前分布

| 维度 | 概况 |
| :--- | :--- |
| 样本量 | 80 套（5 区 × 16 套） |
| 类型 | 唐楼 27 / 单幢洋楼 28 / 屋苑 25 |
| 月租 | 7,500 – 34,000 HKD，中位 15,200 |
| 实用面积 | 140 – 630 尺 |
| 楼龄 | 7 – 66 年 |
| 早高峰延误倍数 γ | 1.38 – 1.93 |

| 片区 | 至树仁 早高峰(中位) | 至中环 早高峰(中位) |
| :--- | ---: | ---: |
| 北角 | 28 min | 34 min |
| 炮台山 | 41 min | 31 min |
| 鲗鱼涌 | 51 min | 46 min |
| 湾仔 | 58 min | 21 min |
| 红磡 | 72 min | 42 min |

## 4. 如何接入真实数据

1. 按上表列名整理 CSV（可多出列，加载时忽略）；
2. 覆盖 `data/listings.csv`，或调用 `load_listings("你的路径.csv")`；
3. 运行 `python3 -m pytest tests/` 或 `src.data.validate(df)` 检查字段一致性与逻辑约束
   （平峰 > 0、早/晚高峰 ≥ 平峰、γ = 早峰/平峰、尺价 = 租金/面积）；
4. 若要回填真实通勤：`python3 scripts/fetch_google_commute.py --key YOUR_KEY`
   （见脚本内说明，支持 `--dry-run`、`--limit`、`--district`）。
