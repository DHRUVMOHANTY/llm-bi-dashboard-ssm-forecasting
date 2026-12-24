"""
Phase 54E — StoryPlan Intelligence Wiring tests.

StoryPlan (presentation_planner) now *can* consume the Phase 54B Narrative Adapter, but:
  * with no adapter (default) or a disabled adapter, the StoryPlan is **byte-identical** to before,
    and so is the `storyPlan` block stamped onto a live deck by `apply_story_plan`;
  * with an enabled adapter, only **additive, read-only** business-context traceability is attached —
    the beats / order / archetypes / focal beats / rhythm are unchanged;
  * StoryPlan consumes adapter interfaces only, never mutating the adapter or context, and generates
    no new story arc and changes no ordering.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    build_business_context, disabled_adapter, narrative_adapter_for, narrative_adapter_from_context,
)
from narrative_graph.models import (
    Decision, Direction, Driver, Evidence, Fact, Forecast, Implication,
    NarrativeGraph, Opportunity, Polarity, Risk, Situation, Thesis)
from presentation_planner import StoryPlan, apply_story_plan, plan_story

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_PLAN_KEYS = {"subject", "thesisHeadline", "archetype", "beatCount", "beats"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _graph() -> NarrativeGraph:
    return NarrativeGraph(
        subject="Northwind",
        headline="Growth Is Real But Concentrated",
        archetype="growth_concentration",
        facts=(
            Fact(id="f0", statement="Revenue grew 18% to $1.4M.", metric="Revenue", value=1.4,
                 polarity=Polarity.POSITIVE, direction=Direction.UP, importance=0.95),
            Fact(id="f1", statement="One region drives 60% of the gain.", polarity=Polarity.NEUTRAL,
                 importance=0.7),
        ),
        drivers=(Driver(id="d0", title="West expansion", statement="The West drove most of the gain.",
                        contribution_pct=62.0, evidence_ids=("e0",)),),
        risks=(Risk(id="r0", title="Concentration risk", statement="60% of growth sits in one region.",
                    severity="high"),),
        opportunities=(Opportunity(id="o0", title="Replicate the West playbook",
                                   statement="Apply the winning motion in the East."),),
        forecasts=(Forecast(id="fc0", metric="Revenue",
                            statement="Revenue is projected to grow 15% over 12 months.",
                            direction=Direction.UP, projected_change_pct=15.0),),
        evidence=(Evidence(id="e0", statement="West +24% YoY", metric="Revenue"),),
        implications=(Implication(id="i0", statement="The growth is fragile — it rests on one region.",
                                  polarity=Polarity.NEGATIVE, importance=0.85),),
        decision=Decision(headline="Diversify the growth base",
                          rationale="Reduce single-region dependence.",
                          cost_of_inaction="A regional shock would erase the gain.", confidence=0.72),
    )


def _thesis() -> Thesis:
    return Thesis(
        headline="Growth Is Real But Concentrated",
        situation=Situation(current_state="Revenue is up 18% but concentrated.", trend_state="growing"),
        business_consequence="A regional shock would erase the gain.",
        what_to_do="Diversify the growth base")


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _deck() -> dict:
    return {"slides": [
        {"id": "s_hero", "type": "hero", "title": "Overview"},
        {"id": "s_decision", "type": "decision", "title": "The Call"},
        {"id": "s_stat", "type": "stat", "title": "Revenue"},
        {"id": "s_chart", "type": "chart", "title": "Trend"},
        {"id": "s_summary", "type": "summary", "title": "Key Takeaways"},
    ]}


# ── byte-identical default / disabled path ───────────────────────────────────
def test_no_adapter_is_byte_identical_and_has_no_business_context():
    plan = plan_story(_graph(), _thesis())
    d = plan.to_dict()
    assert plan.business_context is None
    assert "businessContext" not in d
    assert set(d) == _PLAN_KEYS


def test_disabled_adapter_is_identical_to_no_adapter():
    base = plan_story(_graph(), _thesis()).to_dict()
    dis = plan_story(_graph(), _thesis(), adapter=disabled_adapter()).to_dict()
    assert dis == base
    assert "businessContext" not in dis


def test_low_confidence_adapter_adds_nothing():
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    base = plan_story(_graph(), _thesis()).to_dict()
    out = plan_story(_graph(), _thesis(), adapter=weak).to_dict()
    assert out == base


# ── enabled adapter: additive only, arc unchanged ────────────────────────────
def test_enabled_adapter_attaches_only_additive_traceability():
    base = plan_story(_graph(), _thesis()).to_dict()
    d = plan_story(_graph(), _thesis(), adapter=_enabled_adapter()).to_dict()
    # the arc is unchanged — every pre-existing field is identical
    for key in base:
        assert d[key] == base[key]
    # only one additive key was introduced
    assert set(d) - set(base) == {"businessContext"}
    assert d["businessContext"]["source"] == "narrative_adapter"


def test_ordering_beats_and_focal_unchanged_with_adapter():
    base = plan_story(_graph(), _thesis())
    witha = plan_story(_graph(), _thesis(), adapter=_enabled_adapter())
    # identical beats, order, archetypes, focal points and node ids
    assert [b.to_dict() for b in witha.beats] == [b.to_dict() for b in base.beats]
    assert witha.archetype == base.archetype
    assert witha.thesis_headline == base.thesis_headline
    assert witha.node_ids() == base.node_ids()


def test_business_context_is_adapter_sourced_and_traceable():
    plan = plan_story(_graph(), _thesis(), adapter=_enabled_adapter())
    bc = plan.business_context
    assert bc["domain"]["domain"] == "crm"
    assert bc["domain"]["lineage"]["knowledgePack"] == "generic/crm"
    assert bc["resolvedKpis"] and bc["relationships"]
    assert bc["explainability"] is not None and bc["confidence"] > 0.0
    # traceability: pack + KPI + relationships + confidence + lineage all preserved
    for k in bc["resolvedKpis"]:
        assert k["lineage"]["knowledgePack"] == "generic/crm"
    for r in bc["relationships"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"
    # business events ride the authored-decision channel (each carries a sourceEvent + lineage)
    for e in bc["businessEvents"]:
        assert e["sourceEvent"] and e["lineage"]["knowledgePack"] == "generic/crm"


def test_storyplan_matches_adapter_projection():
    adapter = _enabled_adapter()
    plan = plan_story(_graph(), _thesis(), adapter=adapter)
    bc = plan.business_context
    # the attached context is exactly the adapter's own projection (no re-derivation)
    assert bc["resolvedKpis"] == [k.to_dict() for k in adapter.resolved_kpis()]
    assert bc["relationships"] == [r.to_dict() for r in adapter.relationships()]
    assert bc["executiveDecisions"] == [d.to_dict() for d in adapter.executive_decisions()]


# ── apply_story_plan: deck stamping byte-identical when disabled ──────────────
def test_deck_stamping_is_byte_identical_when_disabled():
    plan_base = plan_story(_graph(), _thesis())
    plan_dis = plan_story(_graph(), _thesis(), adapter=disabled_adapter())
    a, b = _deck(), _deck()
    apply_story_plan(a, plan_base)
    apply_story_plan(b, plan_dis)
    assert a == b
    assert "businessContext" not in a["storyPlan"]


def test_deck_ordering_unchanged_with_adapter():
    # the persuasive re-ordering of a live deck is identical with/without the adapter — only the
    # stamped storyPlan block gains an additive businessContext key.
    plan_base = plan_story(_graph(), _thesis())
    plan_adp = plan_story(_graph(), _thesis(), adapter=_enabled_adapter())
    a, b = _deck(), _deck()
    apply_story_plan(a, plan_base)
    apply_story_plan(b, plan_adp)
    assert [s["id"] for s in a["slides"]] == [s["id"] for s in b["slides"]]
    assert a["storyArc"] == b["storyArc"]
    assert "businessContext" not in a["storyPlan"]
    assert b["storyPlan"]["businessContext"]["source"] == "narrative_adapter"


# ── read-only: no mutation of adapter / context ──────────────────────────────
def test_wiring_does_not_mutate_adapter_or_context():
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    adapter = narrative_adapter_from_context(ctx, enabled=True)
    before_ctx = ctx.fingerprint()
    before_adapter = adapter.fingerprint()
    plan_story(_graph(), _thesis(), adapter=adapter)
    assert ctx.fingerprint() == before_ctx
    assert adapter.fingerprint() == before_adapter


# ── adapter-only consumption / API unchanged ─────────────────────────────────
def test_plan_module_consumes_adapter_interfaces_only():
    # Phase 54E wires StoryPlan to the adapter strictly via read-only, duck-typed interfaces —
    # it must NOT import BusinessContext internals or hard-depend on the EKL package.
    import presentation_planner.plan as p
    import inspect
    src = inspect.getsource(p)
    assert "context.models" not in src
    assert "import enterprise_knowledge" not in src and "from enterprise_knowledge" not in src


def test_public_api_signature_unchanged_for_existing_callers():
    # existing positional call still works (adapter is optional, keyword-only)
    plan = plan_story(_graph(), _thesis())
    assert isinstance(plan, StoryPlan) and plan.beats
    assert plan.business_context is None
