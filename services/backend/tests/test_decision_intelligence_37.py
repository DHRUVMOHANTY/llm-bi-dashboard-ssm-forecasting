"""
Phase 37 — Decision Intelligence acceptance tests.

The engine must ELABORATE the canonical decision (Phase 36), never re-author it; it must rank
opportunities, compute a cost of inaction, blend an honest confidence, and refuse to fabricate a
recommendation on a thin dataset. Tests use duck-typed fakes (no DB) — the reasoning is pure.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from decision_intelligence import (
    DecisionScore, build_decision_package, rank_opportunities, cost_of_inaction,
    decision_confidence, inject_dashboard, inject_memo, inject_presentation,
    leadership_decision_card,
)


# ── duck-typed fakes mirroring the real intelligence objects ────────────────────────

@dataclass
class FakeDecision:
    option_a: str
    option_b: str
    chosen: str
    reason: str
    supporting: list = field(default_factory=list)


@dataclass
class FakeAuthority:
    archetype: str
    headline: str
    executive_position: str
    decision: FakeDecision
    confidence: float = 0.6


@dataclass
class FakeStasis:
    is_stasis: bool = True
    periods: int = 5
    headline: str = "Revenue has been effectively flat for five years."
    confidence: float = 0.7


@dataclass
class FakeMember:
    member: str
    current: float


@dataclass
class FakeAttribution:
    dimension: str
    net_delta: float
    members: list = field(default_factory=list)
    stability: str = "below_noise"


@dataclass
class FakeOpportunity:
    kind: str
    entity: str
    dimension: str
    evidence: str
    confidence: float


@dataclass
class FakeRC:
    metric: str = "Revenue"
    stasis: object = None
    chain: object = None
    attributions: list = field(default_factory=list)
    opportunities: list = field(default_factory=list)


@dataclass
class FakeBundle:
    figures: object = None
    forecasts: dict = field(default_factory=dict)
    risks: list = field(default_factory=list)
    model: object = None
    catalog: object = None
    recommendations_v2: list = field(default_factory=list)


def _stagnation_authority() -> FakeAuthority:
    return FakeAuthority(
        archetype="strategic_stagnation",
        headline="The Business Is Standing Still",
        executive_position="Revenue has remained effectively flat for five years.",
        decision=FakeDecision(
            option_a="Build a new growth engine",
            option_b="Continue optimising the existing base",
            chosen="A",
            reason="No organic growth signal exists in the current portfolio.",
            supporting=["largest base USA"]),
        confidence=0.7)


# ── 37.2 scoring ────────────────────────────────────────────────────────────────────

def test_decision_score_weights():
    s = DecisionScore.compute(impact=10, confidence=10, urgency=10, reversibility=10,
                              execution_difficulty=10, strategic_alignment=10)
    assert abs(s.overall_score - 10.0) < 1e-6
    s2 = DecisionScore.compute(impact=10, confidence=0, urgency=0, reversibility=0,
                               execution_difficulty=0, strategic_alignment=0)
    assert abs(s2.overall_score - 3.0) < 1e-6        # impact weight is 0.30


# ── 37.13 A — flat Chinook resolves to Build Growth Engine, moderate confidence ─────

def test_acceptance_a_flat_stasis():
    rc = FakeRC(stasis=FakeStasis())
    pkg = build_decision_package(authority=_stagnation_authority(), rc=rc, bundle=FakeBundle())
    assert pkg.sufficient
    assert "growth engine" in pkg.recommended_action.lower()
    assert "stagnation" in pkg.cost_of_inaction.summary.lower() \
        or "flat" in pkg.cost_of_inaction.summary.lower()
    assert pkg.decision_confidence.label in ("Moderate", "High")
    assert pkg.supporting_evidence                    # 37.11: never evidence-free
    assert pkg.alternative_action.lower().startswith("continue optimis")


# ── 37.13 B — no evidence at all → insufficient, no fabrication ──────────────────────

def test_acceptance_b_insufficient_evidence():
    rc = FakeRC()                                     # no stasis, no chain, no opportunities
    pkg = build_decision_package(authority=None, rc=rc, bundle=FakeBundle())
    assert not pkg.sufficient
    assert "insufficient evidence" in pkg.recommended_action.lower()
    assert pkg.decision_confidence.label == "Low"
    assert pkg.supporting_evidence == []              # 37.12: nothing fabricated
    assert pkg.recommended_option.urgency == "low"    # no fabricated urgency


# ── 37.13 C / 37.4 — strong opportunity produces a ranked list ──────────────────────

def test_acceptance_c_opportunity_ranking():
    rc = FakeRC(
        attributions=[FakeAttribution("Country", 1000.0, members=[
            FakeMember("United Kingdom", 290.0), FakeMember("Finland", 16.0),
            FakeMember("USA", 1000.0)])],
        opportunities=[
            FakeOpportunity("fastest_growing", "United Kingdom", "Country",
                            "United Kingdom grew 190% on a material base.", 0.78),
            FakeOpportunity("fastest_growing", "Finland", "Country",
                            "Finland grew 60% on a small base.", 0.5)])
    ranked = rank_opportunities(rc, metric="Revenue")
    assert [r.entity for r in ranked][0] == "United Kingdom"   # material base wins
    assert ranked[0].ranking == 1 and ranked[1].ranking == 2
    assert ranked[0].opportunity_score > ranked[1].opportunity_score
    assert "growth" in ranked[0].reason.lower()


# ── 37.5 — cost of inaction synthesised from forecast / stasis ───────────────────────

def test_cost_of_inaction_decline():
    @dataclass
    class Fig:
        forecast_growth: float = -11.0
        forecast_horizon: int = 12
    figs = {"Revenue": Fig()}
    figs_obj = type("F", (), {"get": staticmethod(lambda m: figs.get(m))})()
    ir = cost_of_inaction(metric="Revenue", rc=FakeRC(), figures=figs_obj, forecasts={})
    assert "decline" in ir.summary.lower() and ir.severity in ("high", "critical")


def test_cost_of_inaction_stasis_is_stagnation_not_decline():
    ir = cost_of_inaction(metric="Revenue", rc=FakeRC(stasis=FakeStasis()), figures=None, forecasts={})
    assert "stagnation" in ir.expected_erosion.lower()
    assert "decline" not in ir.summary.lower()        # honest: flat ≠ decline


# ── 37.7 — confidence is honest, capped when evidence is thin ───────────────────────

def test_confidence_capped_when_thin():
    dc = decision_confidence(metric="Revenue", rc=FakeRC(), figures=None, forecasts={},
                             risks=[], opportunities=[])
    assert dc.label == "Low" and dc.score <= 45.0


# ── 37.8 / 37.9 / 37.10 — surface injection ─────────────────────────────────────────

def test_surface_injection_all_three():
    rc = FakeRC(stasis=FakeStasis())
    pkg = build_decision_package(authority=_stagnation_authority(), rc=rc, bundle=FakeBundle())

    dash = {"widgets": []}
    inject_dashboard(dash, pkg)
    assert dash["leadershipDecision"]["recommendedAction"]
    assert dash["decisionIntelligence"]["recommendedAction"]
    assert dash["decisionLayer"]["leadershipDecision"]["costOfInaction"]

    memo = {"sections": [{"title": "Decision Required",
                          "paragraphs": ["Option A: ... Option B: ..."]}]}
    inject_memo(memo, pkg)
    dsec = next(s for s in memo["sections"] if s["title"] == "Decision Required")
    joined = " ".join(dsec["paragraphs"]).lower()
    assert "recommended action" in joined and "cost of inaction" in joined
    assert "confidence" in joined

    # 37.10 — decision slide appears immediately before Key Takeaways
    pres = {"slides": [
        {"type": "hero", "title": "H"},
        {"type": "chart", "title": "C"},
        {"type": "summary", "title": "Key Takeaways"}]}
    inject_presentation(pres, pkg)
    types = [s["type"] for s in pres["slides"]]
    di = types.index("decisionRecommendation")
    assert types[di + 1] == "summary"                 # immediately before Key Takeaways
    assert pres["slides"][di]["leadershipDecision"]["recommendedAction"]


# ── 37.11 — every (sufficient) recommendation cites evidence ─────────────────────────

def test_every_recommendation_cites_evidence():
    rc = FakeRC(stasis=FakeStasis())
    pkg = build_decision_package(authority=_stagnation_authority(), rc=rc, bundle=FakeBundle())
    card = leadership_decision_card(pkg)
    assert card["supportingEvidence"]                 # non-empty when sufficient
    assert pkg.recommended_option.supporting_evidence
