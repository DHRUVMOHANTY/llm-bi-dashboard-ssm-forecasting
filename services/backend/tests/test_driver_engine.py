"""
Phase 29B.1 — tests for the Driver Engine.

Drivers explain WHY a metric changed (contribution-to-change), never WHO is largest.

Run: pytest tests/test_driver_engine.py -q
"""
from __future__ import annotations

import pytest

from driver_engine import Driver, decompose_by_dimension, pvm_decompose


# ── Case 1 — change, not size ───────────────────────────────────────────────────

class TestContributionToChange:
    def test_smaller_region_with_bigger_change_is_the_driver(self):
        # Region A: 100→150 (Δ+50); Region B: 500→510 (Δ+10). B is larger, A is the driver.
        drivers = decompose_by_dimension("Revenue", "Region",
                                         {"Region A": (150, 100), "Region B": (510, 500)})
        assert drivers
        top = next(d for d in drivers if d.driver_type in ("growth", "concentration"))
        assert top.dimension_value == "Region A"
        assert top.contribution_pct > 50          # A drove the majority of the +60 change

    def test_largest_total_not_chosen_when_flat(self):
        # B is huge but flat (Δ0); A small but grew → A is the only driver.
        drivers = decompose_by_dimension("Revenue", "Region",
                                         {"Region A": (150, 100), "Region B": (1000, 1000)})
        vals = {d.dimension_value for d in drivers}
        assert "Region A" in vals
        assert "Region B" not in vals

    def test_explanation_is_causal(self):
        # 55/45 split — below the concentration threshold, so the lead is a growth driver.
        drivers = decompose_by_dimension("Revenue", "Region",
                                         {"West": (155, 100), "East": (145, 100)})
        top = drivers[0]
        assert top.driver_type == "growth"
        assert "of total Revenue" in top.explanation and "growth" in top.explanation
        assert "YoY" in top.explanation


# ── Case 4 — concentration ──────────────────────────────────────────────────────

class TestConcentration:
    def test_growth_concentrated_in_one_region(self):
        drivers = decompose_by_dimension(
            "Revenue", "Region",
            {"R1": (150, 100), "R2": (105, 100), "R3": (103, 100)})   # R1 Δ50 of Δ58 ≈ 86%
        types = [d.driver_type for d in drivers]
        assert "concentration" in types
        conc = next(d for d in drivers if d.driver_type == "concentration")
        assert conc.dimension_value == "R1"
        assert conc.contribution_pct >= 60

    def test_broad_growth_not_flagged_concentration(self):
        drivers = decompose_by_dimension(
            "Revenue", "Region",
            {"R1": (133, 100), "R2": (133, 100), "R3": (134, 100)})   # even split
        assert "concentration" not in [d.driver_type for d in drivers]


# ── Case 2 / 3 — volume vs rate ─────────────────────────────────────────────────

class TestPVM:
    def test_volume_driver(self):
        # Quantity 100→150, price flat 10 → revenue 1000→1500 entirely from volume.
        d = pvm_decompose("Revenue", 1500, 1000, 150, 100, "Quantity")
        assert d is not None and d.driver_type == "volume"
        assert d.direction == "positive"

    def test_rate_driver(self):
        # Quantity flat 100, price 10→15 → revenue 1000→1500 entirely from rate.
        d = pvm_decompose("Revenue", 1500, 1000, 100, 100, "Quantity")
        assert d is not None and d.driver_type == "rate"

    def test_no_volume_baseline_returns_none(self):
        assert pvm_decompose("Revenue", 1500, 1000, 150, 0, "Quantity") is None

    def test_no_change_returns_none(self):
        assert pvm_decompose("Revenue", 1000, 1000, 100, 100, "Quantity") is None


# ── Model + edge cases ──────────────────────────────────────────────────────────

class TestModel:
    def test_driver_fields(self):
        d = decompose_by_dimension("Revenue", "Region", {"A": (150, 100), "B": (110, 100)})[0]
        for f in ("metric", "driver_type", "dimension", "dimension_value",
                  "contribution_to_change", "contribution_pct", "direction", "explanation",
                  "confidence", "period"):
            assert hasattr(d, f)
        assert isinstance(d, Driver)

    def test_no_change_no_drivers(self):
        assert decompose_by_dimension("Revenue", "Region", {"A": (100, 100), "B": (50, 50)}) == []

    def test_decline_drivers(self):
        # Total decline; the biggest dropper is the decline driver.
        drivers = decompose_by_dimension("Revenue", "Region",
                                         {"A": (60, 100), "B": (95, 100)})   # A Δ-40, B Δ-5
        top = drivers[0]
        assert top.dimension_value == "A"
        assert top.driver_type in ("decline", "concentration")
        assert top.direction == "negative"
