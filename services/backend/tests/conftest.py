"""
Shared test fixtures — deterministic synthetic datasets + parsed metadata.

All fixtures are seeded and session-scoped where possible so the suite stays fast
and reproducible (no GPU, no DB, no network).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from semantic_parser.parser import run_semantic_parse

# Column metadata uses the SAME dtype labels the real upload parser assigns:
# temporal | numeric | categorical.
COLUMNS_METADATA = [
    {"name": "date", "dtype": "temporal"},
    {"name": "region", "dtype": "categorical"},
    {"name": "product_category", "dtype": "categorical"},
    {"name": "revenue", "dtype": "numeric"},
    {"name": "units_sold", "dtype": "numeric"},
]

_BASE = {"Premium": 1400.0, "Standard": 800.0, "Economy": 450.0}
# Per-region linear slope over the window: North booms, South declines.
_REGION_SLOPE = {"North": 1.8, "South": -0.6, "East": 0.05, "West": 0.6}


def make_panel(seed: int = 7) -> pd.DataFrame:
    """Panel sales data: multiple rows per date, region trajectories diverge."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2023-01-01", "2024-03-31", freq="D")
    rows = []
    for d in dates:
        t = (d - dates[0]).days / len(dates)
        season = 1 + 0.2 * np.sin(2 * np.pi * (d.dayofyear / 365.0))
        for region, slope in _REGION_SLOPE.items():
            for cat, base in _BASE.items():
                rev = max(50.0, base * (1 + slope * t) * season * rng.normal(1, 0.06))
                rows.append([d.date(), region, cat, round(rev, 2), int(rev / 50)])
    return pd.DataFrame(
        rows, columns=["date", "region", "product_category", "revenue", "units_sold"]
    )


@pytest.fixture(scope="session")
def cols_meta() -> list[dict]:
    return [dict(c) for c in COLUMNS_METADATA]


@pytest.fixture(scope="session")
def panel_df() -> pd.DataFrame:
    return make_panel()


@pytest.fixture(scope="session")
def meta(panel_df, cols_meta):
    return run_semantic_parse(panel_df, cols_meta, dataset_id="test-ds")
