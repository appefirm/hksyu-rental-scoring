"""Chart builders: radar, commute cycle, cluster scatter, elbow curve, and heatmaps.

Centralized here so `app.py` handles layout only. Every function returns
a Plotly Figure without rendering directly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.i18n import t, t_cluster
from src.config import (
    DIMENSIONS,
    DIMENSION_ORDER,
    DISTRICTS,
    INDICATOR_KIND,
    INDICATOR_META,
)

DIM_COLORS = {
    "cost": "#FF7A59",
    "quality": "#2FA37C",
    "commute": "#3B82F6",
    "life": "#E8A33D",
}

DISTRICT_COLORS = {
    "北角": "#2E86AB",
    "炮台山": "#2FA37C",
    "鲗鱼涌": "#E8A33D",
    "红磡": "#E4572E",
    "湾仔": "#8E6BBF",
}

TOP3_COLORS = ["#E4572E", "#2E86AB", "#2FA37C"]

PLOT_BG = "rgba(0,0,0,0)"


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


# ---------------------------------------------------------------- F4 Radar Chart


def radar_figure(board: pd.DataFrame) -> go.Figure:
    """Top-3 four-dimension radar chart with fixed 0-100 radial range."""
    labels = [t(DIMENSIONS[k]["label"]) for k in DIMENSION_ORDER]
    theta = labels + [labels[0]]

    fig = go.Figure()
    for i, (_, row) in enumerate(board.iterrows()):
        values = [float(row[f"Dim_{k}"]) for k in DIMENSION_ORDER]
        values = values + [values[0]]
        color = TOP3_COLORS[i % len(TOP3_COLORS)]
        fig.add_trace(
            go.Scatterpolar(
                r=values,
                theta=theta,
                fill="toself",
                name=f"{t(row['Property_Name'])}｜{t(row['District'])}",
                line=dict(color=color, width=2),
                fillcolor=_rgba(color, 0.13),
                hovertemplate="%{theta}: %{r:.1f}<extra>%{fullData.name}</extra>",
            )
        )

    fig.update_layout(
        height=430,
        margin=dict(l=60, r=60, t=40, b=60),
        paper_bgcolor=PLOT_BG,
        polar=dict(
            bgcolor="rgba(248,248,252,0.7)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[20, 40, 60, 80, 100],
                tickfont=dict(size=10, color="#8A8A9E"),
                gridcolor="rgba(0,0,0,0.08)",
                linecolor="rgba(0,0,0,0.10)",
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color="#3A3A50"),
                gridcolor="rgba(0,0,0,0.08)",
                linecolor="rgba(0,0,0,0.10)",
            ),
        ),
        legend=dict(orientation="h", y=-0.08, x=0.5, xanchor="center", font=dict(size=11)),
        showlegend=True,
    )
    return fig


# ---------------------------------------------------------------- F5-Tab1 Commute Cycle


def commute_cycle_figure(df: pd.DataFrame) -> go.Figure:
    """District 3-window commute line chart + peak delay multiplier bar chart."""
    periods = [
        ("Peak_Commute_Time", t("早高峰 8:30")),
        ("OffPeak_Commute_Time", t("平峰 14:00")),
        ("PM_Commute_Time", t("晚高峰 18:00")),
    ]
    districts = [d for d in DISTRICTS if d in set(df["District"])]

    fig = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.63, 0.37],
        horizontal_spacing=0.12,
        subplot_titles=(t("三时段通勤耗时（片区中位数）"), t("早高峰延误倍数 γ")),
    )

    for d in districts:
        sub = df[df["District"] == d]
        ys = [float(sub[col].median()) for col, _ in periods]
        fig.add_trace(
            go.Scatter(
                x=[label for _, label in periods],
                y=ys,
                mode="lines+markers+text",
                name=t(d),
                line=dict(color=DISTRICT_COLORS[d], width=2.4),
                marker=dict(size=9, color=DISTRICT_COLORS[d]),
                text=[f"{v:.0f}" for v in ys],
                textposition="top center",
                textfont=dict(size=10, color=DISTRICT_COLORS[d]),
                hovertemplate=f"{t(d)}<br>%{{x}} · %{{y:.1f}} min<extra></extra>",
            ),
            row=1,
            col=1,
        )

    gamma = df.groupby("District")["Peak_Delay_Ratio"].median().reindex(districts)
    fig.add_trace(
        go.Bar(
            x=gamma.values,
            y=[t(x) for x in gamma.index],
            orientation="h",
            marker_color=[DISTRICT_COLORS[d] for d in gamma.index],
            text=[f"{v:.2f}×" for v in gamma.values],
            textposition="outside",
            showlegend=False,
            hovertemplate="%{y} · peak is %{x:.2f}× off-peak<extra></extra>",
        ),
        row=1,
        col=2,
    )

    fig.update_xaxes(row=1, col=1, tickfont=dict(size=11))
    fig.update_yaxes(row=1, col=1, title_text=t("分钟"), title_font=dict(size=11))
    fig.update_xaxes(row=1, col=2, visible=False, range=[0, float(gamma.max()) * 1.28])
    fig.update_yaxes(row=1, col=2, autorange="reversed", tickfont=dict(size=11))

    fig.update_layout(
        height=380,
        margin=dict(l=10, r=16, t=52, b=10),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        legend=dict(orientation="h", y=-0.18, x=0.3, xanchor="center", font=dict(size=11)),
        bargap=0.35,
    )
    return fig


# ---------------------------------------------------------------- F5-Tab2 Clustering


def cluster_scatter(df: pd.DataFrame) -> go.Figure:
    """Monthly rent vs. AM commute scatter plot (color = cluster, size = area)."""
    fig = go.Figure()
    names = sorted(df["Cluster_Name"].unique())
    palette = ["#2E86AB", "#E4572E", "#2FA37C", "#E8A33D", "#8E6BBF", "#6B7280", "#D946A0"]

    for i, name in enumerate(names):
        sub = df[df["Cluster_Name"] == name]
        fig.add_trace(
            go.Scatter(
                x=sub["Monthly_Rent"],
                y=sub["Peak_Commute_Time"],
                mode="markers",
                name=f"{t_cluster(name)} ({len(sub)})",
                marker=dict(
                    size=np.sqrt(sub["Saleable_Area"]) * 1.7,
                    color=palette[i % len(palette)],
                    opacity=0.78,
                    line=dict(width=1, color="white"),
                ),
                customdata=np.stack(
                    [
                        sub["District"].map(t),
                        sub["Saleable_Area"],
                        sub["Property_Name"].map(t),
                        sub["Unit_Price_SqFt"],
                    ],
                    axis=-1,
                ),
                hovertemplate=(
                    "<b>%{customdata[2]}</b><br>%{customdata[0]}<br>"
                    "HK$%{x:,.0f} · %{customdata[1]:.0f} sq ft<br>"
                    "AM peak %{y:.0f} min · HK$%{customdata[3]:,.0f}/sq ft<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        height=430,
        margin=dict(l=10, r=10, t=30, b=10),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        xaxis=dict(title=t("月租（HKD）"), gridcolor="rgba(0,0,0,0.06)", tickformat=",.0f"),
        yaxis=dict(title=t("早高峰通勤（分钟）"), gridcolor="rgba(0,0,0,0.06)"),
        legend=dict(orientation="h", y=-0.16, x=0, font=dict(size=10)),
    )
    return fig


def elbow_figure(curve: pd.DataFrame, chosen_k: int) -> go.Figure:
    """Dual-axis elbow curve (SSE and silhouette score) marking current K."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=curve["K"],
            y=curve["簇内平方和 SSE"],
            mode="lines+markers",
            name=t("簇内平方和 SSE"),
            line=dict(color="#2E86AB", width=2),
            marker=dict(size=8),
            hovertemplate="K=%{x}<br>SSE=%{y:.1f}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=curve["K"],
            y=curve["轮廓系数"],
            mode="lines+markers",
            name=t("轮廓系数"),
            line=dict(color="#E4572E", width=2, dash="dot"),
            marker=dict(size=7, symbol="diamond"),
            hovertemplate="K=%{x}<br>silhouette=%{y:.3f}<extra></extra>",
        ),
        secondary_y=True,
    )
    fig.add_vline(
        x=chosen_k,
        line_dash="dash",
        line_color="#9CA3AF",
        annotation_text=f"K={chosen_k}",
        annotation_position="top",
        annotation_font_size=10,
    )
    fig.update_xaxes(title_text=t("簇数 K"), tickmode="array", tickvals=list(curve["K"]))
    fig.update_yaxes(title_text="SSE", secondary_y=False, title_font=dict(size=11))
    fig.update_yaxes(title_text=t("轮廓系数"), secondary_y=True, title_font=dict(size=11))
    fig.update_layout(
        height=300,
        margin=dict(l=10, r=10, t=34, b=10),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        legend=dict(orientation="h", y=-0.28, x=0, font=dict(size=10)),
    )
    return fig


def correlation_heatmap(corr: pd.DataFrame) -> go.Figure:
    """Annotated Pearson correlation heatmap."""
    labels = [INDICATOR_META.get(c, {}).get("label", c) for c in corr.columns]
    z = corr.values
    text = [[f"{v:.2f}" for v in row] for row in z]

    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=labels,
            y=labels,
            colorscale="RdBu_r",
            zmin=-1,
            zmax=1,
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=9),
            hovertemplate="%{y} × %{x}<br>r = %{z:.3f}<extra></extra>",
            colorbar=dict(thickness=10, len=0.8, tickfont=dict(size=10)),
        )
    )
    fig.update_layout(
        height=520,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor=PLOT_BG,
        xaxis=dict(tickangle=-40, tickfont=dict(size=10)),
        yaxis=dict(autorange="reversed", tickfont=dict(size=10)),
    )
    return fig


# ---------------------------------------------------------------- F6 Bump Chart


def bump_figure(
    ranks: pd.DataFrame,
    meta: pd.DataFrame,
    top_k: int = 3,
    clip_at: int = 15,
    max_lines: int = 12,
) -> go.Figure:
    """Rank flow bump chart: x-axis = preference scenarios, y-axis = rank (1 at top).

    Plots only listings that entered the top-k in at least one scenario;
    ranks beyond `clip_at` are clipped to the bottom dotted baseline.
    """
    scenarios = list(ranks.columns)
    in_top = ranks.index[(ranks <= top_k).any(axis=1)]
    if len(in_top) > max_lines:
        in_top = ranks.loc[in_top].min(axis=1).nsmallest(max_lines).index
    sub = ranks.loc[in_top].copy()
    sub = sub.loc[sub.iloc[:, 0].sort_values().index]

    drawn = sub.clip(upper=clip_at)
    fig = go.Figure()
    for lid, row in drawn.iterrows():
        info = meta.loc[lid]
        real = sub.loc[lid]
        color = DISTRICT_COLORS.get(info["District"], "#6B7280")
        values = row.tolist()
        last = real.iloc[-1]
        texts = [""] * len(values)
        prop_label = t(info["Property_Name"])
        dist_label = t(info["District"])
        if last <= clip_at:
            texts[-1] = f"{prop_label}·{int(last)}"
            pos = "middle right"
        else:
            # Label dropped lines at their best rank to avoid crowding at the bottom
            best_i = int(real.values.argmin())
            texts[best_i] = prop_label
            pos = "top center"

        fig.add_trace(
            go.Scatter(
                x=scenarios,
                y=values,
                mode="lines+markers+text",
                name=f"{prop_label} ({dist_label})",
                line=dict(color=color, width=1.6),
                marker=dict(size=7, color=color, line=dict(width=1, color="#FFFFFF")),
                text=texts,
                textposition=pos,
                textfont=dict(size=10, color=color),
                cliponaxis=False,
                customdata=real.tolist(),
                hovertemplate=(
                    f"<b>{prop_label}</b><br>"
                    f"{dist_label} · {t('名次')} %{{customdata}}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        height=560,
        margin=dict(l=56, r=210, t=26, b=34),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        showlegend=False,
        font=dict(family="-apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif", size=12),
        xaxis=dict(
            title="",
            showgrid=False,
            tickfont=dict(size=11),
            range=[-0.25, len(scenarios) - 0.75],
        ),
        yaxis=dict(
            title=None,
            tickmode="array",
            tickvals=[1, 3, 5, 10, clip_at],
            range=[clip_at + 0.6, 0.3],
            tickangle=0,
            automargin=True,
            showgrid=True,
            gridcolor="rgba(0,0,0,0.06)",
            zeroline=False,
            tickfont=dict(size=12),
        ),
    )
    fig.add_hrect(y0=0.3, y1=3.5, fillcolor="rgba(228,87,46,0.07)", line_width=0)
    fig.add_hline(
        y=clip_at, line_dash="dot", line_color="rgba(0,0,0,0.22)", line_width=1,
    )
    return fig


# ---------------------------------------------------------------- Robustness: Overlap Matrix


def overlap_heatmap(mat: pd.DataFrame, k: int = 10) -> go.Figure:
    """Pairwise Top-k overlap count heatmap across scenarios (diagonal left blank)."""
    z = mat.to_numpy(dtype=float).copy()
    np.fill_diagonal(z, np.nan)
    labels = np.where(np.isnan(z), "", np.nan_to_num(z).astype(int).astype(str))
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=list(mat.columns),
            y=list(mat.index),
            zmin=0,
            zmax=k,
            colorscale=[
                [0.0, "#FBF3F0"],
                [0.35, "#F5C3B4"],
                [0.7, "#E07A5F"],
                [1.0, "#A83A22"],
            ],
            text=labels,
            texttemplate="%{text}",
            textfont=dict(size=13),
            hovertemplate="%{y} × %{x}<br>Top-%{k} 重合 %{text} 套<extra></extra>".replace(
                "%{k}", str(k)
            ),
            showscale=True,
            colorbar=dict(title=dict(text=t("重合套数"), side="top"), thickness=9, len=0.65),
            xgap=3,
            ygap=3,
        )
    )
    fig.update_layout(
        height=430,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        font=dict(family="-apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif", size=11),
        xaxis=dict(tickangle=-22, showgrid=False, side="bottom"),
        yaxis=dict(autorange="reversed", showgrid=False),
    )
    return fig


# ---------------------------------------------------------------- Satisfaction Curves


def satisfaction_grid(df: pd.DataFrame, params: dict, ncols: int = 3) -> go.Figure:
    """Satisfaction curve u(x) per enabled indicator with actual listing scatter."""
    from src.scoring import active_indicators, utility

    inds = active_indicators(params)
    if not inds:
        fig = go.Figure()
        fig.add_annotation(text=t("尚未启用任何指标"), showarrow=False)
        return fig

    nrows = int(np.ceil(len(inds) / ncols))
    titles = []
    for ind in inds:
        meta = INDICATOR_META[ind]
        unit = meta["unit"]
        label = t(meta["label"])
        titles.append(label + (f" ({t(unit)})" if unit not in ("级",) else ""))

    fig = make_subplots(
        rows=nrows,
        cols=ncols,
        subplot_titles=titles,
        vertical_spacing=0.30 if nrows > 1 else 0.02,
        horizontal_spacing=0.07,
    )

    for idx, ind in enumerate(inds):
        r, c = idx // ncols + 1, idx % ncols + 1
        target = float(params[ind]["target"])
        tol = float(params[ind]["tolerance"])
        vals = df[ind].astype(float)
        lo, hi = float(vals.min()), float(vals.max())
        kind = INDICATOR_KIND[ind]
        if kind == "step":
            xs = np.linspace(max(0, lo - 0.5), hi + 0.5, 60)
        else:
            span = abs(target) * max(tol, 0.01)
            xs = np.linspace(min(lo, target - span) * 0.95, max(hi, target + span) * 1.05, 120)
        ys = utility(pd.Series(xs), ind, target, tol).to_numpy()

        fig.add_trace(
            go.Scatter(
                x=xs, y=ys, mode="lines",
                line=dict(color="#1F2937", width=2),
                name=meta_label(ind), showlegend=False,
                hovertemplate="%{x:.0f} → %{y:.2f}<extra></extra>",
            ),
            row=r, col=c,
        )
        us = utility(vals, ind, target, tol).to_numpy()
        fig.add_trace(
            go.Scatter(
                x=vals, y=us, mode="markers",
                marker=dict(size=5, color="#E4572E", opacity=0.45, line=dict(width=0)),
                showlegend=False, hoverinfo="skip",
            ),
            row=r, col=c,
        )
        fig.add_vline(x=target, line_dash="dot", line_color="#9CA3AF", line_width=1, row=r, col=c)
        fig.update_xaxes(range=[float(xs.min()), float(xs.max())], row=r, col=c)
        fig.update_yaxes(range=[-0.05, 1.08], tickvals=[0, 0.5, 1], row=r, col=c)

    fig.update_layout(
        height=190 * nrows + 40,
        margin=dict(l=34, r=16, t=34, b=18),
        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,
        font=dict(family="-apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif", size=11),
        showlegend=False,
    )
    fig.update_annotations(font_size=11.5, font_color="#374151")
    for ax in fig.layout:
        if ax.startswith(("xaxis", "yaxis")):
            fig.layout[ax].update(showgrid=True, gridcolor="rgba(0,0,0,0.05)", zeroline=False,
                                  tickfont=dict(size=9))
    return fig


def meta_label(ind: str) -> str:
    return t(INDICATOR_META[ind]["label"])
