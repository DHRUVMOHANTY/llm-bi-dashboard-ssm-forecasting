"""
Phase 38 — Impact Simulation & Outcome Modeling acceptance tests.

The model must translate a decision into QUALITATIVE best/base/worst scenarios (no fabricated
precision), expand the cost of inaction, answer the five executive questions, and stay honest
when evidence is weak. Pure reasoning over duck-typed fakes (no DB).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from decision_intelligence import build_decision_package
from outcome_modeling import (
    build_scenarios, answer_executive_question, expand_inaction,
    inject_dashboard, inject_memo, inject_presentation,
)


@dataclass
class FakeDecision:
    option_a: str; option_b: str; chosen: str; reason: str
    supporting: list = field(default_factory=list)


@dataclass
class FakeAuthority:
    archetype: str; headline: str; executive_position: str
    decision: FakeDecision; confidence: float = 0.7


@dataclass
class FakeStasis:
    is_stasis: bool = True; periods: int = 5
    headline: str = "Revenue has been effectively flat for five years."
    confidence: float = 0.7


@dataclass
class FakeMember:
    member: str; current: float


@dataclass
class FakeAttribution:
    dimension: str; net_delta: float
    members: list = field(default_factory=list); stability: str = "below_noise"


@dataclass
class FakeOpportunity:
    kind: str; entity: str; dimension: str; evidence: str; confidence: float


@dataclass
class FakeRC:
    metric: str = "Revenue"; stasis: object = None; chain: object = None
    attributions: list = field(default_factory=list); opportunities: list = field(default_factory=list)


@dataclass
class FakeBundle:
    figures: object = None; forecasts: dict = field(default_factory=dict)
    risks: list = field(default_factory=list); model: object = None; catalog: object = None
    recommendations_v2: list = field(default_factory=list)


def _stagnation_pkg():
    auth = FakeAuthority(
        archetype="strategic_stagnation",
        headline="The Business Is Standing Still",
        executive_position="Revenue has remained effectively flat for five years.",
        decision=FakeDecision("Build a new growth engine", "Continue optimising the existing base",
                              "A", "No organic growth signal exists.", ["largest base USA"]))
    rc = FakeRC(stasis=FakeStasis(),
                attributions=[FakeAttribution("Country", 1000.0, members=[
                    FakeMember("United Kingdom", 290.0), FakeMember("USA", 1000.0)])],
                opportunities=[FakeOpportunity("fastest_growing", "United Kingdom", "Country",
                                               "United Kingdom grew 190% on a material base.", 0.78)])
    return build_decision_package(authority=auth, rc=rc, bundle=FakeBundle())


# ── 38.2 / 38.4 — three qualitative scenarios, no fabricated precision ──────────────

def test_three_qualitative_scenarios():
    m = build_scenarios(_stagnation_pkg())
    s = m.scenario
    assert s.best_case and s.base_case and s.worst_case
    assert "growth" in s.best_case.lower()
    assert "flat" in s.worst_case.lower()
    # NO fabricated precision — no "17.3%" style numbers in any case narrative
    for text in (s.best_case, s.base_case, s.worst_case):
        assert not re.search(r"\d+(\.\d+)?\s*%", text)
    assert s.time_horizon == "12–24 months"           # build → 12–24 months heuristic


# ── 38.5 — every case carries upside / downside / risk drivers ──────────────────────

def test_cases_have_risk_framing():
    m = build_scenarios(_stagnation_pkg())
    assert len(m.cases) == 3
    for c in m.cases:
        assert c.upside and c.downside and c.risk_drivers
    # likelihood is qualitative, never a probability
    assert {c.likelihood for c in m.cases} <= {"likely", "plausible", "unlikely", "uncertain"}


# ── 38.6 — cost of inaction is expanded into tangible bullets ───────────────────────

def test_inaction_expansion_tangible():
    bullets = expand_inaction(_stagnation_pkg())
    joined = " ".join(bullets).lower()
    assert len(bullets) >= 2
    assert "flat" in joined
    assert "united kingdom" in joined                 # names the weakening opportunity


# ── 38.7 — executive question mode ──────────────────────────────────────────────────

def test_executive_questions():
    pkg = _stagnation_pkg()
    m = build_scenarios(pkg)
    q = m.questions
    assert {"whyThis", "whyNow", "whatIfWeWait", "whatIfAlternative", "whatToExpect"} <= set(q)
    assert "now" in answer_executive_question(pkg, "Why now?", model=m).lower()
    assert answer_executive_question(pkg, "what if we wait?", model=m).lower().startswith("if we wait")
    assert "optimis" in answer_executive_question(pkg, "why not the alternative?", model=m).lower()
    assert "confidence" in answer_executive_question(pkg, "what outcome should we expect?", model=m).lower()


# ── 38.8 / 38.9 / 38.10 — surface injection ─────────────────────────────────────────

def test_surface_injection():
    pkg = _stagnation_pkg()
    m = build_scenarios(pkg)

    # 38.8 dashboard Expected Outcome card
    dash = {"leadershipDecision": {"recommendedAction": pkg.recommended_action}}
    inject_dashboard(dash, m)
    assert dash["expectedOutcome"]["expectedOutcome"]
    assert dash["expectedOutcome"]["timeHorizon"] == "12–24 months"
    assert dash["leadershipDecision"]["outcomeScenarios"]["best"]

    # 38.9 memo Expected Outcomes section
    memo = {"sections": [{"title": "Decision Required", "paragraphs": ["..."]}]}
    inject_memo(memo, m)
    sec = next(s for s in memo["sections"] if "expected outcome" in s["title"].lower())
    joined = " ".join(sec["paragraphs"]).lower()
    assert "if we act" in joined and "if we do nothing" in joined

    # 38.10 Outcome Scenarios slide immediately AFTER the decision recommendation slide
    pres = {"slides": [
        {"type": "hero", "title": "H"},
        {"id": "slide_leadership_decision", "type": "decisionRecommendation", "title": "The Decision"},
        {"type": "summary", "title": "Key Takeaways"}]}
    inject_presentation(pres, m)
    ids = [s.get("id") or s["type"] for s in pres["slides"]]
    oi = ids.index("slide_outcome_scenarios")
    assert pres["slides"][oi - 1]["id"] == "slide_leadership_decision"   # immediately after


# ── 38.11 — honesty: weak / insufficient evidence → no fabricated upside ────────────

def test_honesty_insufficient_no_fabricated_outcome():
    pkg = build_decision_package(authority=None, rc=FakeRC(), bundle=FakeBundle())
    m = build_scenarios(pkg)
    assert m.uncertain
    for c in m.cases:
        assert "uncertain" in c.narrative.lower() or "insufficient" in c.narrative.lower()
        assert c.upside == ""                          # no invented upside
    assert "insufficient" in m.impact.expected_benefit.lower()
    assert "uncertain" in " ".join(m.inaction_expansion).lower()


def test_honesty_low_confidence_dampens_upside():
    # A SUFFICIENT but low-confidence package (a weak opportunity, diffuse attribution, no
    # forecast) must surface the low confidence in the risk drivers and not oversell the upside.
    auth = FakeAuthority("mixed_picture", "A Mixed Picture", "Mixed.",
                         FakeDecision("Investigate before committing", "Hold", "B",
                                      "No single driver dominates.", []))
    rc = FakeRC(attributions=[FakeAttribution("Country", 5.0,
                members=[FakeMember("X", 5.0)], stability="diffuse")],
                opportunities=[FakeOpportunity("fastest_growing", "X", "Country",
                                               "X grew on a small base.", 0.45)])
    pkg = build_decision_package(authority=auth, rc=rc, bundle=FakeBundle())
    m = build_scenarios(pkg)
    assert not m.uncertain or pkg.decision_confidence.label == "Low"
    risk_text = " ".join(d for c in m.cases for d in c.risk_drivers).lower()
    assert "low" in risk_text or "weak" in risk_text or "directional" in risk_text
    # best case is flagged as uncertain on weak evidence
    assert any("uncertain" in c.narrative.lower() for c in m.cases if c.label == "best")
