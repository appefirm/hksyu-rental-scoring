"""方向对齐与极差标准化（Min-Max Normalization）。

PRD §4.2 第一步：
  - 正向指标 z = (x - min) / (max - min)
  - 负向指标 z = (max - x) / (max - min)
  - 边界保护：max == min 时 z = 1.0，避免除零

关于 reference（标准化基准）
--------------------------
默认以「全库」为基准，这样同一套房源在不同筛选条件、不同权重场景下的 z 值不变，
分数可横向比较（Bump Chart 与敏感性实验的前提）。
若要严格按 PRD「当前筛选集合」的措辞做池内标准化，传入 reference=pool 即可。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import DIRECTION

EPS = 1e-12


def minmax_matrix(
    df: pd.DataFrame,
    columns: list[str],
    reference: pd.DataFrame | None = None,
    direction: dict[str, int] | None = None,
) -> pd.DataFrame:
    """返回与 df 同索引的 [0,1] 标准化矩阵，值越大表现越好。"""
    direction = direction or DIRECTION
    ref = df if reference is None else reference

    out = pd.DataFrame(index=df.index, columns=columns, dtype=float)
    for col in columns:
        ref_col = pd.to_numeric(ref[col], errors="coerce").astype(float)
        x = pd.to_numeric(df[col], errors="coerce").astype(float)

        lo, hi = float(ref_col.min()), float(ref_col.max())
        if not np.isfinite(lo) or not np.isfinite(hi) or (hi - lo) < EPS:
            out[col] = 1.0  # 边界保护
            continue

        sign = direction.get(col, 1)
        if sign > 0:
            out[col] = (x - lo) / (hi - lo)
        else:
            out[col] = (hi - x) / (hi - lo)

    # 超出基准范围（例如新增房源比全库更便宜）时截断到 [0,1]
    return out.clip(lower=0.0, upper=1.0)


def raw_boundaries(reference: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """记录每个指标的最小/最大值，供界面解释"满分/零分"锚点。"""
    rows = []
    for col in columns:
        series = pd.to_numeric(reference[col], errors="coerce").astype(float)
        rows.append({"indicator": col, "min": series.min(), "max": series.max()})
    return pd.DataFrame(rows)
