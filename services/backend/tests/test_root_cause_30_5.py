"""
Phase 30.5 — root-cause regression tests.

#1/#2 — presentation/memo ids must be URL-safe (CSV uploads pass a FILE PATH as dataset_id,
        which produced ids with slashes/spaces that broke the /presentation/[id] route → 404).
#3    — the driver engine must decompose over the headline's ACTUAL period (MoM/QoQ/YTD/YoY),
        not a hardcoded YoY window, or drivers are silently dropped when the headline isn't YoY.

Run: pytest tests/test_root_cause_30_5.py -q
"""
from __future__ import annotations

from datetime import date

import pytest

from schema_assembler.presentation_builder import safe_dataset_slug


# ── #1/#2 — route-safe artifact ids ──────────────────────────────────────────────

class TestArtifactIdSafety:
    @pytest.mark.parametrize("dataset_id", [
        "/tmp/ss/Sample Superstore.csv",          # CSV upload → full path
        "/app/data/northwind.db",
        "Sample Superstore",                       # spaces
        "Cross-Sell Q3 2024",
        "C:\\Users\\x\\Data Set.xlsx",            # windows path
    ])
    def test_id_fragment_has_no_route_breaking_chars(self, dataset_id):
        slug = safe_dataset_slug(dataset_id)
        pres_id = f"pres-{slug}-detailed"
        memo_id = f"memo-{slug}-detailed"
        for id_ in (pres_id, memo_id):
            assert "/" not in id_ and "\\" not in id_ and " " not in id_, id_
            assert id_ == id_.strip()

    def test_path_is_reduced_to_basename(self):
        # Readable basename prefix + a uniqueness hash (Phase 30.6): same basename, different paths
        # must not collide, so the id carries a hash suffix.
        assert safe_dataset_slug("/tmp/ss/Sample Superstore.csv").startswith("sample-superstor-")

    def test_empty_falls_back(self):
        assert safe_dataset_slug("").startswith("data")
        assert safe_dataset_slug(None).startswith("data")


# ── #3 — driver engine decomposes over the headline's period ─────────────────────

class TestDriverPeriodAwareness:
    def _daily(self, monthly: dict[tuple[int, int], float]) -> list[tuple[date, float]]:
        """Expand {(year,month): monthly_total} into one point per month (day 15)."""
        return sorted((date(y, m, 15), v) for (y, m), v in monthly.items())

    def test_mom_window_differs_from_yoy_window(self):
        from driver_engine.engine import _period_windows
        from time_intelligence.models import TimePeriod
        # 14 months: last month 50, prior month 200 → MoM should compare 50 vs 200,
        # NOT a trailing-12-month YoY sum.
        pts = self._daily({(2023, m): 100.0 for m in range(1, 13)}
                          | {(2024, 1): 200.0, (2024, 2): 50.0})
        mom = _period_windows(pts, "Sales", "date", TimePeriod.MOM)
        assert mom == (50.0, 200.0)              # last vs prior calendar month
        yoy = _period_windows(pts, "Sales", "date", TimePeriod.YOY)
        assert yoy != mom                         # YoY is a different (trailing-12m) window

    def test_unknown_period_falls_back_to_yoy(self):
        from driver_engine.engine import _period_windows
        pts = self._daily({(2023, m): 100.0 for m in range(1, 13)}
                          | {(2024, 1): 130.0})
        w = _period_windows(pts, "Sales", "date", None)
        assert w is not None and w[0] != w[1]    # trailing-12m vs prior-12m

    def test_short_series_returns_none(self):
        from driver_engine.engine import _period_windows
        from time_intelligence.models import TimePeriod
        assert _period_windows([(date(2024, 1, 1), 5.0)], "Sales", "date", TimePeriod.MOM) is None

    def test_dimension_decomposition_matches_signal_period(self):
        # Two regions, MoM movement. Decomposed over MoM, the per-region deltas must sum to the
        # overall MoM delta (so the consistency gate in build_drivers passes and drivers appear).
        from driver_engine.engine import _period_windows
        from time_intelligence.models import TimePeriod
        west = self._daily({(2024, 1): 100.0, (2024, 2): 40.0})
        east = self._daily({(2024, 1): 100.0, (2024, 2): 90.0})
        w = _period_windows(west, "Sales", "date", TimePeriod.MOM)
        e = _period_windows(east, "Sales", "date", TimePeriod.MOM)
        assert w == (40.0, 100.0) and e == (90.0, 100.0)
        dim_total = (w[0] - w[1]) + (e[0] - e[1])     # -60 + -10
        assert dim_total == -70.0                      # matches the overall MoM delta
