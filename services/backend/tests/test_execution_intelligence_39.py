"""
Phase 39 — Execution Intelligence & Action Planning acceptance tests.

The plan must turn a decision into executable actions (linked to evidence), a first-90-days
roadmap, an honest owner (Leadership when unclear, never a fabricated department), leading/lagging
metrics (or "No reliable KPI identified"), a review cadence, and an "unknown" health at build
time. Weak evidence ⇒ validate-first. Pure planning over duck-typed fakes (no DB).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from decision_intelligence import build_decision_package
from outcome_modeling import build_scenarios
from execution_intelligence import (
    build_execution_plan, OWNER_TYPES, owner_for, success_metrics,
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


def _plan():
    pkg = _stagnation_pkg()
    return pkg, build_execution_plan(pkg, outcome=build_scenarios(pkg))


# ── 39.2 / 39.3 — plan with evidence-linked actions ─────────────────────────────────

def test_plan_actions_linked_to_evidence():
    pkg, plan = _plan()
    assert plan.actions and len(plan.actions) >= 3
    a0 = plan.actions[0]
    assert "united kingdom" in a0.title.lower()                  # names the opportunity
    assert a0.priority == "high"
    assert "strongest emerging opportunity" in a0.rationale.lower()
    assert a0.linked_evidence                                     # 39.3 linked_evidence


# ── 39.4 — first 90 days (validate → pilot → measure for an unproven move) ───────────

def test_first_90_days_validate_first():
    _, plan = _plan()
    assert plan.validation_first                                  # building new = validate first
    windows = [m.window for m in plan.milestones]
    assert windows == ["Days 0–30", "Days 30–60", "Days 60–90"]
    foci = " ".join(m.focus for m in plan.milestones).lower()
    assert "validate" in foci and "pilot" in foci and "measure" in foci


# ── 39.5 — ownership from a fixed set, Leadership when unclear ───────────────────────

def test_ownership_fixed_set_and_default():
    _, plan = _plan()
    assert plan.owner_type in OWNER_TYPES
    for a in plan.actions:
        assert a.owner in OWNER_TYPES                            # never a fabricated department
    assert owner_for("something totally ambiguous") == "Leadership"
    assert owner_for("Launch UK acquisition experiment") == "Marketing"


# ── 39.6 — leading + lagging success metrics ────────────────────────────────────────

def test_success_metrics_leading_and_lagging():
    # v1.2 Task 2/7: "New customer acquisition" was hardcoded for EVERY domain (found live on
    # an HR dataset, where it's nonsensical for Payroll Cost) — now domain-aware, defaulting to
    # a generic, honest phrase when no domain is known (as here).
    _, plan = _plan()
    sm = plan.success_metrics
    assert sm.leading and sm.lagging
    assert any("new initiative" in x.lower() for x in sm.leading)
    assert any("revenue" in x.lower() for x in sm.lagging)


def test_success_metrics_domain_aware():
    pkg = _stagnation_pkg()
    sm_hr = success_metrics(metric=pkg.metric, archetype=pkg.archetype, entity=None,
                            sufficient=pkg.sufficient, domain="hr")
    assert any("hire" in x.lower() or "vacancy" in x.lower() for x in sm_hr.leading)
    assert not any("acquisition" in x.lower() for x in sm_hr.leading)


# ── 39.7 / 39.8 — review cadence + honest unknown health ────────────────────────────

def test_reviews_and_health():
    _, plan = _plan()
    ats = [r.at for r in plan.review_schedule]
    assert ats == ["30-day", "90-day", "180-day"]
    allq = " ".join(q for r in plan.review_schedule for q in r.questions).lower()
    assert "execution" in allq and "outcome" in allq and "strategy" in allq
    assert plan.health.status == "unknown"                       # nothing executed yet


# ── 39.9 / 39.10 / 39.11 — surface injection ────────────────────────────────────────

def test_surface_injection():
    pkg, plan = _plan()

    dash = {"leadershipDecision": {"recommendedAction": pkg.recommended_action}}
    inject_dashboard(dash, plan)
    assert dash["actionPlan"]["nextStep"] and dash["actionPlan"]["owner"] in OWNER_TYPES
    assert dash["actionPlan"]["review"] == "30-day"

    memo = {"sections": [{"title": "Expected Outcomes", "paragraphs": ["..."]}]}
    inject_memo(memo, plan)
    sec = next(s for s in memo["sections"] if s["title"] == "Execution Plan")
    joined = " ".join(sec["paragraphs"]).lower()
    assert "what happens next" in joined and "who owns it" in joined
    assert "how success is measured" in joined and "leadership reviews" in joined

    # 39.11 — roadmap slide after Outcome Scenarios, before Key Takeaways
    pres = {"slides": [
        {"id": "slide_outcome_scenarios", "type": "outcomeScenarios", "title": "Outcomes"},
        {"type": "summary", "title": "Key Takeaways"}]}
    inject_presentation(pres, plan)
    ids = [s.get("id") or s["type"] for s in pres["slides"]]
    ri = ids.index("slide_execution_roadmap")
    assert pres["slides"][ri - 1]["id"] == "slide_outcome_scenarios"
    assert pres["slides"][ri + 1]["type"] == "summary"


# ── 39.12 — honesty: insufficient evidence → validate/gather-evidence plan, no KPI ──

def test_honesty_insufficient_plan():
    pkg = build_decision_package(authority=None, rc=FakeRC(), bundle=FakeBundle())
    plan = build_execution_plan(pkg, outcome=build_scenarios(pkg))
    assert plan.validation_first
    assert "evidence" in plan.actions[0].title.lower()
    assert plan.owner_type in OWNER_TYPES
    sm = plan.success_metrics
    assert sm.note and not sm.leading and not sm.lagging        # 39.12 "No reliable KPI identified"
    assert "no reliable kpi" in sm.note.lower()


# ── 39.5 — owner mapping by action type ─────────────────────────────────────────────

def test_owner_mapping():
    assert owner_for("Optimise operational efficiency") == "Operations"
    assert owner_for("Improve product retention") == "Product"
    assert owner_for("Protect margin and pricing") == "Finance"
    assert owner_for("Double-fund the proven sales segment") == "Sales"
