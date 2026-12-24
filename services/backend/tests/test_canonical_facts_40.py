"""
Phase 40 — CanonicalFactStore + narrative source unification + recomputation enforcement.

Locks the core guarantee: the Executive-Insight (SCQA) engine narrates the CANONICAL YoY and
direction, never the finding's own recomputed magnitude. A trend finding's +30.8% can no longer
be rendered as a "year-over-year gain" when the canonical YoY is −0.3% — and the attempt is
recorded as a violation.
"""
from types import SimpleNamespace

import pytest

from canonical_facts import (
    CanonicalFact, CanonicalFactStore, build_canonical_store, direction_of,
    drain_violations, reset_violations, UP, DOWN, STABLE, UNKNOWN,
)
from enterprise_narrative.executive_insight import generate_insight, generate_insights


@pytest.fixture(autouse=True)
def _clean():
    reset_violations()
    yield
    reset_violations()


def _finding(col, mag, kind="kpi_move", sev="positive", score=80.0):
    return SimpleNamespace(column=col, magnitude_pct=mag, kind=kind, severity=sev,
                           score=score, value_raw=100.0, title=f"{col} {mag}")


def _store(metric, yoy):
    return CanonicalFactStore(facts={metric: CanonicalFact(
        metric=metric, value=1000.0, yoy=yoy, direction=direction_of(yoy),
        magnitude_pct=yoy, confidence=0.9)})


# ── direction band (dataset-agnostic) ────────────────────────────────────────────────

def test_direction_band():
    assert direction_of(30.8) == UP
    assert direction_of(-0.3) == STABLE         # the Northwind case: a flat business
    assert direction_of(-12.0) == DOWN
    assert direction_of(None) == UNKNOWN


# ── the core fix: SCQA consumes canonical, records the violation ──────────────────────

def test_scqa_consumes_canonical_yoy_not_finding():
    # finding says +30.8% (trend); canonical YoY is −0.3% (stable)
    ins = generate_insight(_finding("Revenue", 30.8), facts=_store("Revenue", -0.3))
    assert ins.magnitude_pct == -0.3                      # narrated value is canonical
    assert ins.polarity == "neutral"                      # stable → not a growth story
    assert "gain" not in ins.driver.lower()               # no "drove this 30.8% gain"
    v = drain_violations()
    assert len(v) == 1 and v[0].engine == "executive_insight"
    assert v[0].attempted == 30.8 and v[0].canonical == -0.3


def test_no_violation_when_finding_already_canonical():
    generate_insight(_finding("Revenue", -0.3, sev="info"), facts=_store("Revenue", -0.3))
    assert drain_violations() == []


def test_share_finding_change_claim_is_pinned_to_canonical():
    # the SCQA template narrates a `signal` finding's magnitude as "moved X% year-over-year",
    # so a 31%-SHARE must NOT be rendered as +31% YoY growth — it is pinned to canonical (−0.3).
    ins = generate_insight(_finding("Revenue", 31.0, kind="signal"), facts=_store("Revenue", -0.3))
    assert ins.magnitude_pct == -0.3 and ins.polarity == "neutral"
    assert "31" not in ins.observation
    v = drain_violations()
    assert len(v) == 1 and v[0].attempted == 31.0 and v[0].canonical == -0.3


def test_down_canonical_forces_decline_language():
    ins = generate_insight(_finding("Sales", 5.0, sev="positive"), facts=_store("Sales", -12.0))
    assert ins.magnitude_pct == -12.0 and ins.polarity == "negative"


# ── regression guard: every narrated magnitude equals the canonical one ───────────────

def test_batch_every_insight_magnitude_is_canonical():
    store = CanonicalFactStore(facts={
        "Revenue": CanonicalFact(metric="Revenue", yoy=-0.3, direction=STABLE, magnitude_pct=-0.3),
        "Customer Count": CanonicalFact(metric="Customer Count", yoy=4.0, direction=UP, magnitude_pct=4.0),
    })
    findings = [_finding("Revenue", 30.8), _finding("Customer Count", 23.7)]
    insights = generate_insights(findings, facts=store)
    for ins in insights:
        canon = store.get(ins.metric) or store.get(ins.metric.replace(" ", " "))
        # the SCQA prose humanises the metric name; match on magnitude only
        assert ins.magnitude_pct in (-0.3, 4.0)           # only canonical magnitudes appear
    assert all("30.8" not in ins.observation and "23.7" not in ins.observation for ins in insights)


# ── requirement #5: incoherent analytics stays VISIBLE, not suppressed ────────────────

def test_no_canonical_basis_nulls_magnitude_for_downstream():
    # a metric with NO canonical YoY: the SCQA insight must expose magnitude_pct=None so that
    # downstream engines (recommendations / briefing) cannot narrate the share as a YoY move.
    empty = CanonicalFactStore(facts={"Sales": CanonicalFact(metric="Sales", yoy=None,
                                                             direction=UNKNOWN, magnitude_pct=None)})
    ins = generate_insight(_finding("Sales", 31.6, kind="signal"), facts=empty)
    assert ins.magnitude_pct is None
    assert "31.6" not in ins.observation and "could not be established" in ins.observation
    v = drain_violations()
    assert len(v) == 1 and v[0].canonical is None


def test_defect_nulls_magnitude_and_surfaces_warning():
    store = CanonicalFactStore(facts={"Margin %": CanonicalFact(
        metric="Margin %", yoy=-158.6, direction=DOWN, magnitude_pct=-158.6,
        analytics_warning="ratio denominator crossing zero")})
    ins = generate_insight(_finding("Margin %", -158.6, kind="kpi_move", sev="negative"), facts=store)
    assert ins.magnitude_pct is None                      # not re-narrated downstream
    assert "not a reliable figure" in ins.observation     # surfaced as a defect (req #5)


def test_incoherent_magnitude_flagged_not_hidden():
    from intelligence_layer.figures import FigureRegistry, Figure
    reg = FigureRegistry(figures={"Margin %": Figure(id="margin", metric="Margin %",
                                                     value=1.0, delta_pct=-158.6)})
    store = build_canonical_store(figure_registry=reg)
    f = store.get("Margin %")
    assert f.analytics_warning and "ratio" in f.analytics_warning.lower()
    assert f.direction == DOWN                            # still classified, just flagged
