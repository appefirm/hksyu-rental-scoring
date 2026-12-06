"""Smart Scoring & Decision-Making System for Rental Properties in Hong Kong · Main Dashboard

To launch: `streamlit run app.py`

The interface handles only three tasks: collecting parameters, invoking `src/scoring.py`, and visualizing the results.
All calculations are performed within the `src/` directory, making them easy to test or replace.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import (
    DIM_COLORS,
    bump_figure,
    cluster_scatter,
    commute_cycle_figure,
    radar_figure,
    satisfaction_grid,
)
from src.clustering import elbow_scan, label_dataframe
from src.config import (
    DEFAULT_DISTRICTS,
    DEFAULT_MAX_RENT,
    DEFAULT_PROFILE,
    DESTINATIONS,
    DIMENSION_ORDER,
    DIMENSIONS,
    DISTRICTS,
    ELEVATOR_LABELS,
    INDICATOR_KIND,
    INDICATOR_META,
    INDICATORS,
    KIND_LABELS,
    PARAM_BOUNDS,
    PRESETS,
    PROJECT_SUBTITLE,
    PROJECT_TITLE,
)
from src.data import DEFAULT_PATH, load_listings
from src.entry import compose_listing
from src.i18n import DEFAULT_LANG, LANGS, t, t_cluster
from src.evaluation import overlap_matrix, rank_correlation, top_k_overlap
from src.pipeline import active_dataset, apply_filters
from src.scoring import (
    METHOD_LABELS,
    default_params,
    explain_listing,
    normalized_weights,
    score_listings,
)

st.set_page_config(
    page_title=PROJECT_TITLE,
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

KIND_SYMBOL = {"upper": "≤", "lower": "≥", "step": "档"}

# ---------------------------------------------------------------- 样式

st.markdown(
    """
    <style>
    html, body, [class*="css"] {
        font-family: -apple-system, 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', sans-serif;
    }
    .block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1400px; }
    h1, h2, h3, h4 { letter-spacing: -0.01em; color: #111827; }
    .app-title { font-size: 1.58rem; font-weight: 700; letter-spacing: -0.02em; color: #0F172A; }
    .app-sub { font-size: .81rem; color: #6B7280; margin-top: .18rem; margin-bottom: 1.2rem; }
    .kpi { background:#fff; border:1px solid #E9EAEE; border-radius:12px; padding:13px 15px 12px; height:100%; }
    .kpi-label { font-size:.70rem; color:#8A8F9C; letter-spacing:.06em; text-transform:uppercase; }
    .kpi-value { font-size:1.30rem; font-weight:650; color:#111827; margin-top:3px; line-height:1.28; }
    .kpi-sub { font-size:.71rem; color:#9CA3AF; margin-top:3px; }
    .sect { font-size:1.0rem; font-weight:650; color:#111827; margin:.1rem 0 .1rem; }
    .sect-sub { font-size:.75rem; color:#8A8F9C; margin-bottom:.55rem; }
    .wchips { font-size:.75rem; color:#4B5563; background:#F3F4F6; border-radius:8px; padding:7px 10px; }
    div[data-testid="stDataFrame"] { border:1px solid #EDEEF2; border-radius:10px; }
    .stTabs [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid #E9EAEE; }
    .stTabs [data-baseweb="tab"] { height: 40px; padding: 0 14px; font-size: .86rem; }
    div[data-testid="stExpander"] { border:1px solid #EDEEF2; border-radius:10px; }
    .pcard-name { font-size:.84rem; font-weight:600; color:#111827; display:flex; align-items:center; gap:6px; }
    .pcard-sym { font-size:.66rem; font-weight:500; color:#6B7280; background:#F3F4F6; border-radius:5px; padding:1px 5px; }
    .wbar { display:flex; height:9px; border-radius:5px; overflow:hidden; margin:10px 0 6px; background:#F3F4F6; }
    .wbar span { display:block; height:100%; }
    .wlegend { font-size:.71rem; color:#6B7280; margin-bottom:2px; }
    div[data-testid="stVerticalBlockBorderWrapper"] { background:#FFFFFF; border-radius:12px; }
    div[data-testid="stVerticalBlockBorderWrapper"] > div { padding:.55rem .75rem; }
    div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stVerticalBlock"] { gap:.15rem; }
    div[data-testid="stSlider"] { padding-bottom:0; }
    div[data-testid="stSlider"] label p { font-size:.72rem; color:#6B7280; }
    div[data-testid="stSegmentedControl"] > div { justify-content:flex-end; }
    div[data-testid="stSegmentedControl"] button { padding:2px 10px; min-height:26px; font-size:.78rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- 状态


def _seed_widgets(profile_key: str) -> None:
    """Write the 10 sets of parameters for a given profile into the `session_state` of the respective sliders—the sliders serve as the sole data source."""
    preset = default_params(profile_key)
    for ind in INDICATORS:
        st.session_state[f"en_{ind}"] = True
        st.session_state[f"tgt_{ind}"] = float(preset[ind]["target"])
        st.session_state[f"tol_{ind}"] = float(preset[ind]["tolerance"])
        st.session_state[f"wgt_{ind}"] = float(preset[ind]["weight"])


def _init_state() -> None:
    if "profile" not in st.session_state:
        st.session_state["profile"] = DEFAULT_PROFILE
        _seed_widgets(DEFAULT_PROFILE)
    else:
        base = default_params(st.session_state["profile"] if st.session_state["profile"] in PRESETS else DEFAULT_PROFILE)
        for ind in INDICATORS:  #Fail-safe: Prevents `KeyError` when new metrics are added via hot updates.
            st.session_state.setdefault(f"en_{ind}", True)
            st.session_state.setdefault(f"tgt_{ind}", float(base[ind]["target"]))
            st.session_state.setdefault(f"tol_{ind}", float(base[ind]["tolerance"]))
            st.session_state.setdefault(f"wgt_{ind}", float(base[ind]["weight"]))
    if "extras" not in st.session_state:
        st.session_state["extras"] = []
    if "lang" not in st.session_state:
        st.session_state["lang"] = DEFAULT_LANG
    if "lang_ui" not in st.session_state:
        st.session_state["lang_ui"] = LANGS[DEFAULT_LANG]


def _apply_profile(key: str) -> None:
    _seed_widgets(key)
    st.session_state["profile"] = key


def _mark_custom() -> None:
    st.session_state["profile"] = "custom"


def _reset_params() -> None:
    key = st.session_state.get("profile", DEFAULT_PROFILE)
    _apply_profile(key if key in PRESETS else DEFAULT_PROFILE)


def _read_params() -> dict[str, dict]:
    return {
        ind: {
            "enabled": bool(st.session_state[f"en_{ind}"]),
            "target": float(st.session_state[f"tgt_{ind}"]),
            "tolerance": float(st.session_state[f"tol_{ind}"]),
            "weight": float(st.session_state[f"wgt_{ind}"]),
        }
        for ind in INDICATORS
    }


_init_state()


@st.cache_data(show_spinner=False)
def _load(_mtime: float) -> pd.DataFrame:
    return load_listings()


def _combined() -> pd.DataFrame:
    base = _load(DEFAULT_PATH.stat().st_mtime)
    extras = st.session_state.get("extras") or []
    if not extras:
        return base
    return pd.concat([base, pd.DataFrame(extras)[base.columns]], ignore_index=True)


def kpi(label: str, value: str, sub: str = "") -> None:
    st.markdown(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------

_lang_spacer, _lang_slot = st.columns([0.70, 0.30])
with _lang_slot:
    _picked = st.segmented_control(
        "lang", list(LANGS.values()), key="lang_ui", label_visibility="collapsed",
    )
_rev = {v: k for k, v in LANGS.items()}
st.session_state["lang"] = _rev.get(_picked or LANGS[DEFAULT_LANG], DEFAULT_LANG)

# ----------------------------------------------------------------

st.markdown(f'<div class="app-title">{t(PROJECT_TITLE)}</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="app-sub">{t("指标级参数化评分 · 目标值 → 满意度曲线 → 权重归一化 → TOPSIS 聚合")}<br>'
    f'{t("数据来源：28Hse / Squarefoot / House730 / 美联物业实时放盘 + Google Maps 路线规划（2026-11-30 采集）")}</div>',
    unsafe_allow_html=True,
)

f1, f2, f3, f4 = st.columns([1.5, 1.5, 1.7, 0.8], gap="medium")
with f1:
    dest_key = st.radio(
        t("通勤目的地"),
        list(DESTINATIONS.keys()),
        format_func=lambda k: t(DESTINATIONS[k]),
        horizontal=True,
    )
with f2:
    max_rent = st.slider(t("月租上限（HKD）"), 6000, 40000, DEFAULT_MAX_RENT, 500,
                         help=t("硬性筛选：高于此价的房源不进入候选池"))
with f3:
    districts = st.multiselect(t("意向片区"), DISTRICTS, default=DEFAULT_DISTRICTS,
                               format_func=t, placeholder=t("全部片区"))
with f4:
    top_n_choice = st.selectbox(t("榜单条数"), [5, 10, 20], index=1)

full = active_dataset(_combined(), dest_key)
pool = apply_filters(full, max_rent=max_rent, districts=districts or DISTRICTS)

# ---------------------------------------------------------------- 主体

top_slot = st.container()
left, right = st.columns([1.08, 1.42], gap="large")

def _param_card(ind: str) -> None:
    """单个指标的卡片：启用开关 + 目标值 / 容差 / 占比 三个滑块。"""
    meta = INDICATOR_META[ind]
    kind = INDICATOR_KIND[ind]
    lo, hi, step = PARAM_BOUNDS[ind]["target"]

    with st.container(border=True):
        c1, c2 = st.columns([0.70, 0.30], vertical_alignment="center")
        with c1:
            st.markdown(
                f'<div class="pcard-name">{t(meta["label"])}'
                f'<span class="pcard-sym">{t(KIND_SYMBOL[kind])}</span></div>',
                unsafe_allow_html=True,
            )
        with c2:
            st.toggle(t("启用"), key=f"en_{ind}", label_visibility="collapsed", on_change=_mark_custom)

        target_label = t("最低等级") if kind == "step" else t("目标值")
        st.slider(
            target_label, lo, hi, step=step, key=f"tgt_{ind}",
            on_change=_mark_custom,
            format="%d" if step >= 1 and hi > 10 else "%.2f",
        )

        if kind == "step":
            st.caption(t("0 唐楼 · 1 单幢洋楼 · 2 屋苑　｜　达标满分，不达标 0 分"))
            st.slider(t("占比"), 0, 60, step=1, key=f"wgt_{ind}", on_change=_mark_custom, format="%d")
        else:
            cc1, cc2 = st.columns(2)
            with cc1:
                st.slider(t("容差"), 0.0, 1.5, step=0.05, key=f"tol_{ind}",
                          on_change=_mark_custom, format="%.2f")
            with cc2:
                st.slider(t("占比"), 0, 60, step=1, key=f"wgt_{ind}",
                          on_change=_mark_custom, format="%d")


with left:
    hdr_l, hdr_r = st.columns([0.76, 0.24], vertical_alignment="center")
    with hdr_l:
        st.markdown(f'<div class="sect">{t("指标仪表盘")}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sect-sub">{t("拖动滑块即时生效，右侧榜单同步重排")}</div>',
                    unsafe_allow_html=True)
    with hdr_r:
        st.button(t("重置"), key="chip_reset", width="stretch", on_click=_reset_params)

    params = _read_params()
    w_now = normalized_weights(params)
    dim_w = {d: float(sum(w_now[i] for i in DIMENSIONS[d]["indicators"])) for d in DIMENSION_ORDER}

    segs = "".join(
        f'<span style="width:{dim_w[d] * 100:.2f}%;background:{DIM_COLORS[d]}"></span>'
        for d in DIMENSION_ORDER if dim_w[d] > 0
    )
    legend = "　".join(
        f'<span style="color:{DIM_COLORS[d]}">■</span> {t(DIMENSIONS[d]["label"])} {dim_w[d]:.0%}'
        for d in DIMENSION_ORDER if dim_w[d] > 0
    )
    st.markdown(
        f'<div class="wbar">{segs}</div><div class="wlegend">{legend}</div>',
        unsafe_allow_html=True,
    )

    switch_row = st.columns([0.55, 0.45], vertical_alignment="center")
    with switch_row[0]:
        st.markdown(f'<div class="sect-sub">{t("6 项核心指标")}</div>',
                    unsafe_allow_html=True)
    with switch_row[1]:
        st.markdown(
            '<div class="sect-sub" style="text-align:right">'
            + t("启用 {n}/6 · 占比合计 {total}").format(
                n=int((w_now > 0).sum()),
                total=int(round(sum(p["weight"] for p in params.values()))),
            )
            + "</div>",
            unsafe_allow_html=True,
        )

    card_cols = st.columns(2, gap="small")
    for i, ind in enumerate(INDICATORS):
        with card_cols[i % 2]:
            _param_card(ind)

if w_now.sum() <= 0:
    st.error(t("当前没有任何启用指标，或占比全为 0。请至少给一个指标分配占比。"))

scored = score_listings(pool, params) if not pool.empty else pool

# ---------------------------------------------------------------- KPI

with top_slot:
    if scored.empty:
        st.warning(t("当前筛选条件下没有房源，请放宽月租上限或增加片区。"))
    else:
        best = scored.iloc[0]
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        with c1:
            kpi(t("候选房源"), t("{n} 套").format(n=len(scored)),
                t("全库 {n} 套中筛出").format(n=len(full)))
        with c2:
            kpi(t("当前榜首"), t(best["Property_Name"]),
                t("{district} ｜ HK${rent:,}/月").format(
                    district=t(best["District"]), rent=int(best["Monthly_Rent"])))
        with c3:
            kpi(t("最高综合分"), f"{best['Score']:.1f}", t("满意度曲线加权后的 0–100 分"))
        with c4:
            kpi(t("候选租金中位数"), f"HK${int(scored['Monthly_Rent'].median()):,}",
                t("均价 HK${price}/尺").format(price=int(scored['Unit_Price_SqFt'].median())))

# ---------------------------------------------------------------- 榜单

with right:
    if scored.empty:
        st.info(t("没有可展示的房源。"))
    else:
        st.markdown(f'<div class="sect">{t("推荐榜 · Top {n}").format(n=top_n_choice)}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sect-sub">{t("维度分 = 该维度内启用指标的加权平均满意度（0–100），与维度之间的权重无关")}</div>',
            unsafe_allow_html=True,
        )
        board = scored.head(top_n_choice).copy()
        wide = st.session_state["lang"] != "en"
        table = pd.DataFrame(
            {
                "排名": board["Rank"].map(lambda r: {1: "🥇", 2: "🥈", 3: "🥉"}.get(r, f"#{r}")),
                "房源": board["Property_Name"].map(t),
                "片区": board["District"].map(t),
                "月租": board["Monthly_Rent"],
                "早高峰": board["Peak_Commute_Time"],
                "综合分": board["Score"],
                "成本": board["Dim_cost"],
                "品质": board["Dim_quality"],
                "通勤": board["Dim_commute"],
                "便利": board["Dim_life"],
                "来源": board["Source_URL"],
            }
        )
        st.dataframe(
            table.rename(columns=t),
            hide_index=True,
            width="stretch",
            column_config={
                t("排名"): st.column_config.TextColumn(width=38),
                t("房源"): st.column_config.TextColumn(width=116 if wide else 100),
                t("片区"): st.column_config.TextColumn(width=50 if wide else 74),
                t("月租"): st.column_config.NumberColumn(format="HK$%d", width=72),
                t("早高峰"): st.column_config.NumberColumn(format=t("%d 分"), width=56),
                t("综合分"): st.column_config.NumberColumn(format="%.1f", width=54),
                t("成本"): st.column_config.NumberColumn(format="%.0f", width=44),
                t("品质"): st.column_config.NumberColumn(format="%.0f", width=44),
                t("通勤"): st.column_config.NumberColumn(format="%.0f", width=44),
                t("便利"): st.column_config.NumberColumn(format="%.0f", width=44 if wide else 50),
                t("来源"): st.column_config.LinkColumn(display_text=t("查看原盘"), width=66),
            },
        )

        with st.expander(t("为什么是「{name}」——指标级拆解").format(
                name=t(scored.iloc[0]["Property_Name"]))):
            exp = explain_listing(pool, params, scored.iloc[0]["Listing_ID"])
            if exp.empty:
                st.write(t("没有可拆解的启用指标。"))
            else:
                view = exp.copy()
                view["目标值"] = view.apply(
                    lambda r: f"{r['目标值']:.{int(r['小数位'])}f} {t(r['单位'])}", axis=1)
                view["实际值"] = view.apply(
                    lambda r: f"{r['实际值']:.{int(r['小数位'])}f} {t(r['单位'])}", axis=1)
                view["权重"] = (view["权重"] * 100).round(1).astype(str) + "%"
                view["形状"] = view["形状"].map(lambda v: t(KIND_LABELS[v]))
                view["指标"] = view["指标"].map(t)
                st.dataframe(
                    view[["指标", "目标值", "实际值", "满意度", "权重", "加权得分", "未达标扣分", "形状"]].rename(columns=t),
                    hide_index=True,
                    width="stretch",
                    column_config={
                        t("满意度"): st.column_config.ProgressColumn(
                            format="%.2f", min_value=0, max_value=1, width=90),
                        t("加权得分"): st.column_config.NumberColumn(format="%.1f", width=74),
                        t("未达标扣分"): st.column_config.NumberColumn(format="%.1f", width=82),
                    },
                )
                st.caption(t("「未达标扣分」= 权重 ×（1 − 满意度）。排最上面的就是这套房最吃亏的地方。"))

# ---------------------------------------------------------------- 分析页

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [t(x) for x in ["Top 3 对比", "通勤周期", "市场结构", "算法验证", "录入房源"]]
)

with tab1:
    if scored.empty:
        st.info(t("没有候选房源。"))
    else:
        top3 = scored.head(3)
        st.markdown(f'<div class="sect">{t("三甲房源的维度画像")}</div>', unsafe_allow_html=True)
        st.caption(t("四个轴是各维度的加权平均满意度（0–100），面积越大越强，「凹陷处」就是短板。"))
        st.plotly_chart(radar_figure(top3), width="stretch")
        is_en = st.session_state["lang"] == "en"
        detail = pd.DataFrame({
            "排名": top3["Rank"].map(lambda r: {1: "🥇", 2: "🥈", 3: "🥉"}.get(r, f"#{r}")),
            "房源": [
                f"{t(n)} ({t(d)})" if is_en else f"{t(n)}（{t(d)}）"
                for n, d in zip(top3["Property_Name"], top3["District"])
            ],
            "月租": top3["Monthly_Rent"],
            "面积": top3["Saleable_Area"],
            "楼龄": top3["Building_Age"],
            "早高峰": top3["Peak_Commute_Time"],
            "综合分": top3["Score"],
            "最强维度": [
                t(DIMENSIONS[str(k)[len("Dim_"):]]["label"])
                for k in top3[[f"Dim_{d}" for d in DIMENSION_ORDER]].idxmax(axis=1)
            ],
            "最弱维度": [
                t(DIMENSIONS[str(k)[len("Dim_"):]]["label"])
                for k in top3[[f"Dim_{d}" for d in DIMENSION_ORDER]].idxmin(axis=1)
            ],
            "来源": top3["Source_URL"],
        })
        detail = detail.rename(columns=t)
        st.dataframe(detail, hide_index=True, width="stretch", column_config={
            t("月租"): st.column_config.NumberColumn(format="HK$%d"),
            t("面积"): st.column_config.NumberColumn(format=t("%d 尺")),
            t("楼龄"): st.column_config.NumberColumn(format=t("%d 年")),
            t("早高峰"): st.column_config.NumberColumn(format=t("%d 分")),
            t("综合分"): st.column_config.NumberColumn(format="%.1f"),
            t("来源"): st.column_config.LinkColumn(display_text=t("查看原盘")),
        })

with tab2:
    st.markdown(f'<div class="sect">{t("通勤周期：同一条路，早晚差多少")}</div>', unsafe_allow_html=True)
    st.caption(
        t("目的地固定为「{dest}」。左图是片区三时段的中位耗时，"
          "右图是早高峰相对平峰的放大倍数 γ——「住得近」之外，第二条被低估的通勤成本。").format(
            dest=t(DESTINATIONS[dest_key]))
    )
    st.plotly_chart(commute_cycle_figure(full), width="stretch")

with tab3:
    st.markdown(f'<div class="sect">{t("市场结构：{n} 套房真的只有三种活法吗").format(n=len(full))}</div>',
                unsafe_allow_html=True)
    st.caption(
        t("K-Means 在标准化后的 8 个特征（月租、尺价、面积、楼龄、电梯、步行港铁、早高峰、延误率）上聚类。")
        + t("这一页固定用全库房源，不受顶部筛选影响——它描述市场结构，不是你的候选清单。")
    )
    head_l, head_r = st.columns([1, 4], gap="large")
    with head_l:
        max_k = max(2, min(6, len(full) - 1))
        k_choice = st.slider(t("簇数 K"), 2, max_k, min(3, max_k))
        curve = elbow_scan(full, range(2, max_k + 1))
        cur = curve[curve["K"] == k_choice].iloc[0]
        best_k = curve.loc[curve["轮廓系数"].idxmax()]
        st.caption(
            t("当前 K={k}：SSE {sse:.0f}，轮廓系数 {sil:.3f}。").format(
                k=k_choice, sse=cur["簇内平方和 SSE"], sil=cur["轮廓系数"])
            + t("轮廓系数在 K={k} 最高（{sil:.3f}）。").format(
                k=int(best_k["K"]), sil=best_k["轮廓系数"])
        )
    with head_r:
        work, _names, prof = label_dataframe(full, k=k_choice)
        st.plotly_chart(cluster_scatter(work), width="stretch")

    prof_view = prof[["簇名", "房源数", "中位月租", "中位面积", "中位楼龄", "中位早高峰", "主流片区"]].copy()
    prof_view["簇名"] = prof_view["簇名"].map(t_cluster)
    prof_view["主流片区"] = prof_view["主流片区"].map(t)
    prof_view = prof_view.rename(columns=t)
    st.dataframe(prof_view, hide_index=True, width="stretch", column_config={
        t("中位月租"): st.column_config.NumberColumn(format="HK$%d"),
        t("中位面积"): st.column_config.NumberColumn(format=t("%d 尺")),
        t("中位楼龄"): st.column_config.NumberColumn(format=t("%d 年")),
        t("中位早高峰"): st.column_config.NumberColumn(format=t("%d 分")),
    })

with tab4:
    st.markdown(f'<div class="sect">{t("算法验证")}</div>', unsafe_allow_html=True)
    st.caption(t("回答三个问题：你的参数把每个指标打成了什么曲线？换一种聚合算子结论变不变？换一套偏好名次怎么动？"))

    st.markdown("##### " + t("① 满意度曲线"))
    st.caption(t("黑线是当前参数下的评分函数，橙点是真实房源落在曲线上的位置，虚线是你的目标值。"))
    st.plotly_chart(satisfaction_grid(full, params), width="stretch")

    st.markdown("##### " + t("② 聚合算子对比"))
    st.caption(t("同一套满意度与权重，换三种聚合方式：TOPSIS 看「离理想解多远」，SAW 直接加权求和，"
        "WPM 用几何加权积（对任何一项不达标都极其敏感）。"))
    if not pool.empty and w_now.sum() > 0:
        ranks = {m: score_listings(pool, params, method=m).set_index("Listing_ID")["Rank"]
                 for m in ("topsis", "saw", "wpm")}
        rows = []
        for m in ("topsis", "saw", "wpm"):
            rows.append({
                t("聚合算子"): t(METHOD_LABELS[m]),
                t("该算子下的榜首"): t(score_listings(pool, params, method=m).iloc[0]["Property_Name"]),
                t("与 TOPSIS 的 Top-3 重合"): "—" if m == "topsis" else f"{top_k_overlap(ranks['topsis'], ranks[m], 3)}/3",
                t("Top-10 重合"): "—" if m == "topsis" else f"{top_k_overlap(ranks['topsis'], ranks[m], 10)}/10",
                t("名次相关 ρ"): "—" if m == "topsis" else f"{rank_correlation(ranks['topsis'], ranks[m]):.3f}",
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption(t("三种算子前十名高度重合 → 结论来自数据本身；分歧很大 → 说明「Top 3 是谁」对算子敏感，"
            "汇报时应强调候选集合而不是单一名次。"))
    else:
        st.info(t("没有可比较的候选房源。"))

    st.markdown("##### " + t("③ 偏好情景下的名次流动"))
    st.caption(t("横轴是三套画像预设 + 你当前的参数。只画「在某个情景进过前三」的房源；"
        "掉出第 15 名的压到底部虚线，名字标在它表现最好的那一刻。"))
    scenario_params = {f"{k} {t(PRESETS[k]['short'])}": default_params(k) for k in PRESETS}
    scenario_params[t("当前参数")] = params
    rank_mat = pd.DataFrame({
        name: score_listings(full, ps).set_index("Listing_ID")["Rank"]
        for name, ps in scenario_params.items()
    })
    meta = full.set_index("Listing_ID")[["Property_Name", "District"]]
    st.plotly_chart(bump_figure(rank_mat, meta), width="stretch")

    st.markdown("##### " + t("④ 情景之间的 Top-10 重合度"))
    overlap = overlap_matrix(rank_mat, k=10)
    st.dataframe(overlap.astype(int).astype(str).replace("10", "—"), width="stretch")
    st.caption(t("格子是两种偏好下前十名相同的套数；自己与自己留空。0 表示前十名完全换血。"))

with tab5:
    st.markdown(f'<div class="sect">{t("现场录入一套新房源")}</div>', unsafe_allow_html=True)
    st.caption(t("Q&A 时听到一套房源，当场录进来、立刻参与排名。只知道片区和租金也能录——"
        "其余指标用「同片区 + 同类型」房源的中位数补齐，录入表里会标出哪些是估算值。"))

    with st.form("entry_form", clear_on_submit=True):
        r1c1, r1c2, r1c3 = st.columns([1.6, 1, 1])
        with r1c1:
            name = st.text_input(t("房源名称"), placeholder=t("例：英皇道 500 号 / 太湖大厦"))
        with r1c2:
            district = st.selectbox(t("片区"), DISTRICTS, format_func=t)
        with r1c3:
            elevator_label = st.selectbox(t("楼宇类型"), list(ELEVATOR_LABELS.values()), format_func=t)

        r2c1, r2c2, r2c3 = st.columns(3)
        with r2c1:
            rent = st.number_input(t("月租（HK$）"), min_value=3000, max_value=120000, value=15000, step=500)
        with r2c2:
            area = st.number_input(t("实用面积（尺）"), min_value=80, max_value=3000, value=300, step=10)
        with r2c3:
            age = st.number_input(t("楼龄（年）"), min_value=0, max_value=80, value=35, step=1)

        r3c1, r3c2, r3c3 = st.columns(3)
        with r3c1:
            target_dest = st.selectbox(
                t("主要面向"), ["HKSYU", "Central"],
                format_func=lambda k: t(DESTINATIONS[k]),
            )
        with r3c2:
            am = st.number_input(t("早高峰通勤（分钟，0 = 不知道）"), min_value=0, max_value=240, value=0, step=1)
        with r3c3:
            off = st.number_input(t("平峰通勤（分钟，0 = 不知道）"), min_value=0, max_value=240, value=0, step=1)

        r4c1, r4c2, r4c3 = st.columns(3)
        with r4c1:
            mtr_walk = st.number_input(t("步行到港铁（分钟，0 = 不知道）"), min_value=0, max_value=60, value=0, step=1)
        with r4c2:
            supermarket = st.number_input(t("超市步行（分钟，0 = 不知道）"), min_value=0, max_value=60, value=0, step=1)
        with r4c3:
            restaurants = st.number_input(t("5 分钟餐饮密度（家，0 = 不知道）"), min_value=0, max_value=200, value=0, step=5)

        submitted = st.form_submit_button(t("加入候选池并重新评分"), type="primary", width="stretch")

    if submitted:
        if not name.strip():
            st.error(t("房源名称不能为空。"))
        else:
            elevator_code = {v: k for k, v in ELEVATOR_LABELS.items()}[elevator_label]
            row = compose_listing(
                _combined(), name=name, district=district, elevator=elevator_code,
                rent=rent, area=area, age=age, target_dest=target_dest,
                am=am or None, off=off or None, mtr_walk=mtr_walk or None,
                supermarket=supermarket or None, restaurants=restaurants or None,
            )
            st.session_state["extras"].append(row)
            st.rerun()

    extras = st.session_state.get("extras") or []
    if extras:
        est = pd.DataFrame(extras)
        est_view = est[[
            "Listing_ID", "Property_Name", "District", "Monthly_Rent",
            "Saleable_Area", "Building_Age", "Elevator_Security",
            "Commute_AM_HKSYU", "Commute_Off_HKSYU",
        ]].rename(columns={
            "Listing_ID": "编号", "Property_Name": "房源", "District": "片区",
            "Monthly_Rent": "月租", "Saleable_Area": "面积", "Building_Age": "楼龄",
            "Elevator_Security": "类型", "Commute_AM_HKSYU": "树仁早高峰",
            "Commute_Off_HKSYU": "树仁平峰",
        })
        est_view["房源"] = est_view["房源"].map(t)
        est_view["片区"] = est_view["片区"].map(t)
        est_view["类型"] = est_view["类型"].map(lambda v: t(ELEVATOR_LABELS[v]))
        st.markdown("##### " + t("已录入 {n} 套").format(n=len(extras)))
        st.dataframe(
            est_view.rename(columns=t),
            hide_index=True, width="stretch",
            column_config={
                t("月租"): st.column_config.NumberColumn(format="HK$%d"),
                t("面积"): st.column_config.NumberColumn(format=t("%d 尺")),
                t("楼龄"): st.column_config.NumberColumn(format=t("%d 年")),
                t("树仁早高峰"): st.column_config.NumberColumn(format=t("%d 分")),
                t("树仁平峰"): st.column_config.NumberColumn(format=t("%d 分")),
            },
        )
        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                t("下载含新录入的完整 CSV"),
                data=_combined().to_csv(index=False).encode("utf-8-sig"),
                file_name="listings_with_new.csv", mime="text/csv", width="stretch",
            )
        with d2:
            if st.button(t("清空现场录入"), width="stretch"):
                st.session_state["extras"] = []
                st.rerun()
        st.caption(t("新录入只存在于当前会话，不会改动 data/listings.csv；需要留档请下载 CSV。"))
    else:
        st.info(t("还没有录入房源。填完上面点「加入候选池」即可，它会立刻出现在排行榜里。"))
