"""
Phase 35 — Entity Root Cause Intelligence.

The point of these tests is the ANTI-FABRICATION guard: the engine must name an entity as
a cause ONLY when the data is concentrated and material, and must REFUSE (honestly) on the
noisy / offsetting / diffuse cases that dominate real small datasets like Chinook.
"""
from __future__ import annotations

from entity_intelligence import attribute, detect_stasis


# ── concentrated, material change → a real entity cause ─────────────────────────────

def test_concentrated_material_change_names_entity():
    prev = {"USA": 1000.0, "Canada": 200.0, "Brazil": 150.0}
    cur = {"USA": 600.0, "Canada": 205.0, "Brazil": 150.0}     # USA -400 dominates
    res = attribute("Revenue", "Country", prev, cur)
    assert res.stability == "concentrated"
    assert res.reports_causes
    assert res.top_movers[0].member == "USA"
    assert res.top_movers[0].share_of_gross > 0.9


# ── Chinook trap: small net, large offsetting gross → refuse to attribute ────────────

def test_offsetting_churn_is_not_reported_as_cause():
    # net ≈ -27 but gross movement is large and offsetting (USA -43, others +/-)
    prev = {"USA": 128.0, "Sweden": 25.0, "Brazil": 53.0, "Germany": 40.0}
    cur = {"USA": 85.0, "Sweden": 0.0, "Brazil": 38.0, "Germany": 90.0}   # Germany +50 offsets
    res = attribute("Revenue", "Country", prev, cur)
    assert res.stability in ("offsetting", "below_noise")
    assert not res.reports_causes
    # the >100%-of-net artifact exists in the data but is NOT surfaced as a cause
    usa = next(m for m in res.members if m.member == "USA")
    assert usa.share_of_net is not None and abs(usa.share_of_net) > 1.0   # the trap...
    assert "not reported" in res.note.lower() or "churn" in res.note.lower()  # ...is refused


# ── net change within normal variation → below noise, no cause ──────────────────────

def test_below_noise_change_reports_no_cause():
    prev = {"A": 100.0, "B": 100.0, "C": 100.0}
    cur = {"A": 101.0, "B": 99.0, "C": 100.5}     # net +0.5 on 300 base
    res = attribute("Revenue", "Segment", prev, cur)
    assert res.stability == "below_noise"
    assert not res.reports_causes


# ── material but evenly spread → diffuse, no single cause ────────────────────────────

def test_diffuse_change_reports_no_single_cause():
    prev = {f"M{i}": 100.0 for i in range(8)}
    cur = {f"M{i}": 70.0 for i in range(8)}        # everyone down ~30%, no dominant member
    res = attribute("Revenue", "Segment", prev, cur)
    assert res.stability == "diffuse"
    assert not res.reports_causes
    assert res.top_movers[0].share_of_gross < 0.4


# ── 35.7 stasis ─────────────────────────────────────────────────────────────────────

def test_stasis_detected_on_flat_series():
    finding = detect_stasis([449, 481, 470, 478, 451], unit="Revenue")   # real Chinook years
    assert finding is not None and finding.is_stasis
    assert "growth engine" in finding.headline.lower()


def test_stasis_not_flagged_on_real_growth():
    finding = detect_stasis([100, 140, 190, 260, 360], unit="Revenue")   # compounding
    assert finding is not None and not finding.is_stasis


def test_stasis_requires_minimum_history():
    assert detect_stasis([100, 102, 101]) is None     # too few periods to claim "no engine"


# ── opportunity engine must not be fooled by tiny-base blips ────────────────────────

def test_opportunity_ignores_tiny_base_blip():
    from entity_intelligence.engine import _opportunities
    prev = {"Finland": 1.0, "USA": 100.0, "UK": 30.0}
    cur = {"Finland": 16.0, "USA": 105.0, "UK": 60.0}   # Finland +1500% but $1 base
    res = attribute("Revenue", "Country", prev, cur)
    growing = [o for o in _opportunities([res]) if o.kind == "fastest_growing"]
    assert growing
    assert growing[0].entity == "UK"          # material base wins
    assert growing[0].entity != "Finland"     # the $1→$16 blip is refused

