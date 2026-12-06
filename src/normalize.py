"""Direction alignment and Min-Max Normalization.

PRD §4.2 Step 1:
  - Positive indicator: z = (x - min) / (max - min)
  - Negative indicator: z = (max - x) / (max - min)
  - Boundary guard: if max == min, set z = 1.0 to avoid division by zero

About `reference` (normalization baseline)
-----------------------------------------
Defaults to the full dataset so that a listing's z-scores stay invariant
across filter or weight changes, enabling cross-scenario comparisons
(prerequisite for bump charts and sensitivity experiments).
Pass `reference=pool` to normalize strictly within the filtered pool.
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
    """Return a [0, 1] normalized matrix indexed like df (higher is better)."""
    direction = direction or DIRECTION
    ref = df if reference is None else reference

    out = pd.DataFrame(index=df.index, columns=columns, dtype=float)
    for col in columns:
        ref_col = pd.to_numeric(ref[col], errors="coerce").astype(float)
        x = pd.to_numeric(df[col], errors="coerce").astype(float)

        lo, hi = float(ref_col.min()), float(ref_col.max())
        if not np.isfinite(lo) or not np.isfinite(hi) or (hi - lo) < EPS:
            out[col] = 1.0  # Boundary guard
            continue

        sign = direction.get(col, 1)
        if sign > 0:
            out[col] = (x - lo) / (hi - lo)
        else:
            out[col] = (hi - x) / (hi - lo)

    # Clip to [0, 1] when new listings fall outside the baseline range
    return out.clip(lower=0.0, upper=1.0)


def raw_boundaries(reference: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Record min/max bounds per indicator for UI anchor explanations."""
    rows = []
    for col in columns:
        series = pd.to_numeric(reference[col], errors="coerce").astype(float)
        rows.append({"indicator": col, "min": series.min(), "max": series.max()})
    return pd.DataFrame(rows)
