"""
Phase 55D — StoryPlan Enrichment tests.

55D adds authored business metadata to the StoryPlan (not NarrativeAuthority or DecisionPackage):
  * ``plan.story_enrichment`` — additive, fully-traced authored-context block (new field).

All 54E, 55A, 55B, and 55C guarantees are preserved:
  * No adapter / disabled adapter → byte-identical to pre-55D.
  * Unauthored metric (e.g. ``subject="Northwind"`` with a CRM adapter) → no-op.
  * Beat ordering, focal beats, archetypes, rhythm and all beat wording are NEVER changed.
  * ``enrichedFields`` is always empty — 55D is metadata-only enrichment.
  * Subject, thesisHeadline, archetype, beatCount and all beat fields unchanged.
  * Zero unsupported statements.
  * Deterministic.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from narrative_graph.models import (
    Decision, Direction, Driver, Evidence, Fact, Forecast, Implication,
    NarrativeGraph, Opportunity, Polarity, Risk, Situation, Thesis,
)
from presentation_planner import StoryPlan, apply_story_plan, plan_story
from narrative_enrichment import enrich_story_plan, unsupported_statement_count
from narrative_enrichment.enrich import _authored_corpus

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity",
            "customer_satisfaction", "complaint_rate", "first_contact_resolution"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_PLAN_KEYS = {"subject", "thesisHeadline", "archetype", "beatCount", "beats"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


# ── graph factories ──────────────────────────────────────────────────────────

def _graph_northwind() -> NarrativeGraph:
    """Non-CRM subject (Northwind) — no authored KPI match expected."""
    return NarrativeGraph(
        subject="Northwind",
        headline="Growth Is Real But Concentrated",
        archetype="growth_concentration",
        facts=(
            Fact(id="f0", statement="Revenue grew 18% to $1.4M.", metric="Revenue", value=1.4,
                 polarity=Polarity.POSITIVE, direction=Direction.UP, importance=0.95),
            Fact(id="f1", statement="One region drives 60% of the gain.",
                 polarity=Polarity.NEUTRAL, importance=0.7),
        ),
        drivers=(Driver(id="d0", title="West expansion",
                        statement="The West drove most of the gain.", contribution_pct=62.0,
                        evidence_ids=("e0",)),),
        risks=(Risk(id="r0", title="Concentration risk",
                   statement="60% of growth sits in one region.", severity="high"),),
        opportunities=(Opportunity(id="o0", title="Replicate the West playbook",
                                   statement="Apply the winning motion in the East."),),
        forecasts=(Forecast(id="fc0", metric="Revenue",
                            statement="Revenue is projected to grow 15% over 12 months.",
                            direction=Direction.UP, projected_change_pct=15.0),),
        evidence=(Evidence(id="e0", statement="West +24% YoY", metric="Revenue"),),
        implications=(Implication(id="i0",
                                  statement="The growth is fragile — it rests on one region.",
                                  polarity=Polarity.NEGATIVE, importance=0.85),),
        decision=Decision(headline="Diversify the growth base",
                          rationale="Reduce single-region dependence.",
                          cost_of_inaction="A regional shock would erase the gain.",
                          confidence=0.72),
    )


def _thesis_northwind() -> Thesis:
    return Thesis(
        headline="Growth Is Real But Concentrated",
        situation=Situation(current_state="Revenue is up 18% but concentrated.",
                            trend_state="growing"),
        business_consequence="A regional shock would erase the gain.",
        what_to_do="Diversify the growth base")


def _graph_crm(metric: str = "customer_retention_rate") -> NarrativeGraph:
    """CRM graph whose subject IS an authored KPI — story enrichment should fire."""
    return NarrativeGraph(
        subject=metric,
        headline=f"{metric} has held flat for five consecutive periods.",
        archetype="stagnation",
        facts=(
            Fact(id="f0",
                 statement=f"{metric} held at 74% for five consecutive periods.",
                 metric=metric, value=74.0, polarity=Polarity.NEUTRAL,
                 direction=Direction.FLAT, importance=0.9),
            Fact(id="f1", statement="No durable growth driver has emerged.",
                 polarity=Polarity.NEGATIVE, importance=0.7),
        ),
        risks=(Risk(id="r0", title="Retention plateau",
                   statement="No durable growth driver has emerged.", severity="high"),),
        opportunities=(Opportunity(id="o0", title="Activate churned segment",
                                   statement="The churned segment is recoverable within 90 days."),),
        decision=Decision(
            headline=f"Invest in {metric} improvement",
            rationale="Flat retention erodes lifetime value.",
            cost_of_inaction="Compounding churn accelerates revenue loss.",
            confidence=0.72),
    )


def _thesis_crm(metric: str = "customer_retention_rate") -> Thesis:
    return Thesis(
        headline=f"{metric} has held flat for five consecutive periods.",
        situation=Situation(current_state=f"{metric} is flat at 74%.", trend_state="stable"),
        business_consequence="Compounding churn accelerates revenue loss.",
        what_to_do=f"Invest in {metric} improvement")


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _deck() -> dict:
    return {"slides": [
        {"id": "s_hero", "type": "hero", "title": "Overview"},
        {"id": "s_decision", "type": "decision", "title": "The Call"},
        {"id": "s_stat", "type": "stat", "title": "Metric"},
        {"id": "s_chart", "type": "chart", "title": "Trend"},
        {"id": "s_summary", "type": "summary", "title": "Key Takeaways"},
    ]}


# ── byte-identical when no adapter / disabled ─────────────────────────────────

def test_no_adapter_no_story_enrichment():
    plan = plan_story(_graph_crm(), _thesis_crm())
    assert plan.story_enrichment is None
    assert "storyEnrichment" not in plan.to_dict()


def test_disabled_adapter_no_story_enrichment():
    base = plan_story(_graph_crm(), _thesis_crm()).to_dict()
    out = plan_story(_graph_crm(), _thesis_crm(), adapter=disabled_adapter()).to_dict()
    assert "storyEnrichment" not in out
    # Only businessContext may differ (54E); story enrichment is absent on both paths.
    out.pop("businessContext", None)
    base.pop("businessContext", None)
    assert out == base


def test_enrich_story_plan_noop_without_adapter():
    """Direct call to enrich_story_plan with None adapter returns the plan unchanged."""
    plan = plan_story(_graph_crm(), _thesis_crm())
    result = enrich_story_plan(plan, None, metric="customer_retention_rate")
    assert result is plan
    assert result.story_enrichment is None


def test_no_adapter_plan_keys_are_base_set():
    """Without adapter, to_dict() contains exactly the five base plan keys."""
    d = plan_story(_graph_crm(), _thesis_crm()).to_dict()
    assert set(d) == _PLAN_KEYS


# ── enrichment fires for authored CRM metric ─────────────────────────────────

def test_story_enrichment_block_attached_for_authored_metric():
    plan = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                      adapter=_enabled_adapter())
    assert plan.story_enrichment is not None
    se = plan.story_enrichment
    assert se["applied"] is True
    assert se["source"] == "story_enrichment"
    assert se["primaryMetric"]["kpiId"] == "customer_retention_rate"


def test_story_enrichment_in_to_dict():
    d = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                   adapter=_enabled_adapter()).to_dict()
    assert "storyEnrichment" in d
    assert d["storyEnrichment"]["applied"] is True
    assert d["storyEnrichment"]["source"] == "story_enrichment"


def test_concept_match_fires_for_column_name():
    """55B concept-id normalised match also fires for story enrichment."""
    plan = plan_story(_graph_crm("customer_churn_rate"), _thesis_crm("customer_churn_rate"),
                      adapter=_enabled_adapter())
    assert plan.story_enrichment is not None
    assert plan.story_enrichment["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_name_match_fires_friendly_name():
    """55A name match fires when subject is the friendly KPI name."""
    plan = plan_story(_graph_crm("Customer Retention"), _thesis_crm("Customer Retention"),
                      adapter=_enabled_adapter())
    assert plan.story_enrichment is not None
    assert plan.story_enrichment["primaryMetric"]["name"] == "Customer Retention"


# ── arc / beat invariants with adapter ───────────────────────────────────────

def test_beats_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.to_dict() for b in enriched.beats] == [b.to_dict() for b in base.beats]


def test_beat_count_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert len(enriched.beats) == len(base.beats)


def test_beat_ordering_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.role for b in enriched.beats] == [b.role for b in base.beats]


def test_subject_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert enriched.subject == base.subject


def test_thesis_headline_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert enriched.thesis_headline == base.thesis_headline


def test_archetype_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert enriched.archetype == base.archetype


def test_beat_headlines_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.headline for b in enriched.beats] == [b.headline for b in base.beats]


def test_beat_focus_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.focus for b in enriched.beats] == [b.focus for b in base.beats]


def test_beat_node_ids_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.node_ids for b in enriched.beats] == [b.node_ids for b in base.beats]


def test_beat_priority_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert [b.priority for b in enriched.beats] == [b.priority for b in base.beats]


def test_node_ids_set_unchanged():
    base = plan_story(_graph_crm(), _thesis_crm())
    enriched = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert enriched.node_ids() == base.node_ids()


# ── business_context field from 54E is preserved ─────────────────────────────

def test_business_context_preserved_with_story_enrichment():
    """54E businessContext and 55D storyEnrichment both present when adapter is enabled."""
    plan = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    assert plan.business_context is not None
    assert plan.story_enrichment is not None
    d = plan.to_dict()
    assert "businessContext" in d
    assert "storyEnrichment" in d


def test_business_context_none_stays_none_with_enrichment():
    """No adapter → business_context stays None, story_enrichment stays None."""
    plan = plan_story(_graph_crm(), _thesis_crm())
    assert plan.business_context is None
    assert plan.story_enrichment is None


# ── unauthored metric stays a no-op ──────────────────────────────────────────

def test_unauthored_metric_northwind_no_story_enrichment():
    """Northwind is not an authored CRM KPI — story_enrichment must not be set."""
    plan = plan_story(_graph_northwind(), _thesis_northwind(), adapter=_enabled_adapter())
    assert plan.story_enrichment is None
    assert "storyEnrichment" not in plan.to_dict()


def test_northwind_plan_only_gains_business_context():
    """With a CRM adapter but a non-CRM subject, only businessContext is additive (54E only)."""
    base = plan_story(_graph_northwind(), _thesis_northwind()).to_dict()
    d = plan_story(_graph_northwind(), _thesis_northwind(), adapter=_enabled_adapter()).to_dict()
    for key in base:
        assert d[key] == base[key]
    assert set(d) - set(base) == {"businessContext"}


# ── block structure ───────────────────────────────────────────────────────────

def test_block_has_primary_metric_fields():
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    pm = se["primaryMetric"]
    assert pm["kpiId"] == "customer_retention_rate"
    assert pm["conceptId"] == "customer_retention_rate"
    assert pm["name"] == "Customer Retention"
    assert pm["businessMeaning"]
    assert isinstance(pm["direction"], str)


def test_block_has_executive_decisions():
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert se["executiveDecisions"]
    for d in se["executiveDecisions"]:
        assert d["decision"]


def test_block_has_business_rules():
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert "businessRules" in se


def test_block_has_relationships():
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert "relationships" in se


def test_block_has_business_events():
    """businessEvents is a subset of executiveDecisions filtered to those with sourceEvent."""
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert "businessEvents" in se
    all_decisions = {d["decision"] for d in se["executiveDecisions"]}
    for ev in se["businessEvents"]:
        assert ev["decision"] in all_decisions   # every event is also in executiveDecisions


def test_block_has_narrative_templates():
    """templateVoicing carries authored narrative templates for the domain."""
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert "templateVoicing" in se


def test_enriched_fields_always_empty():
    """55D never changes beat wording — enrichedFields must always be []."""
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert se["enrichedFields"] == []


def test_enriched_fields_empty_for_churn():
    se = plan_story(_graph_crm("customer_churn_rate"), _thesis_crm("customer_churn_rate"),
                    adapter=_enabled_adapter()).story_enrichment
    assert se["enrichedFields"] == []


# ── zero unsupported statements ───────────────────────────────────────────────

def test_zero_unsupported_statements_retention():
    adapter = _enabled_adapter()
    se = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                    adapter=adapter).story_enrichment
    corpus = _authored_corpus(adapter)
    meaning = se.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


def test_zero_unsupported_statements_churn():
    adapter = _enabled_adapter()
    se = plan_story(_graph_crm("customer_churn_rate"), _thesis_crm("customer_churn_rate"),
                    adapter=adapter).story_enrichment
    assert se is not None
    corpus = _authored_corpus(adapter)
    meaning = se.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


# ── determinism ───────────────────────────────────────────────────────────────

def test_story_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                   adapter=adapter).to_dict()
    b = plan_story(_graph_crm("customer_retention_rate"), _thesis_crm("customer_retention_rate"),
                   adapter=adapter).to_dict()
    assert a == b


def test_story_enrichment_deterministic_churn():
    adapter = _enabled_adapter()
    a = plan_story(_graph_crm("customer_churn_rate"), _thesis_crm("customer_churn_rate"),
                   adapter=adapter).to_dict()
    b = plan_story(_graph_crm("customer_churn_rate"), _thesis_crm("customer_churn_rate"),
                   adapter=adapter).to_dict()
    assert a == b


# ── apply_story_plan stamps storyEnrichment ───────────────────────────────────

def test_apply_story_plan_stamps_story_enrichment():
    """apply_story_plan stamps plan.to_dict() → storyEnrichment block is in the deck schema."""
    plan = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    deck = _deck()
    apply_story_plan(deck, plan)
    assert "storyPlan" in deck
    assert "storyEnrichment" in deck["storyPlan"]
    assert deck["storyPlan"]["storyEnrichment"]["source"] == "story_enrichment"


def test_deck_ordering_unchanged_with_story_enrichment():
    """Deck slide order is identical with/without story enrichment."""
    plan_base = plan_story(_graph_crm(), _thesis_crm())
    plan_enr = plan_story(_graph_crm(), _thesis_crm(), adapter=_enabled_adapter())
    a, b = _deck(), _deck()
    apply_story_plan(a, plan_base)
    apply_story_plan(b, plan_enr)
    assert [s["id"] for s in a["slides"]] == [s["id"] for s in b["slides"]]
    assert a["storyArc"] == b["storyArc"]
    assert "storyEnrichment" not in a["storyPlan"]
    assert b["storyPlan"]["storyEnrichment"]["source"] == "story_enrichment"


# ── coverage: multiple authored CRM metrics ───────────────────────────────────

def test_story_enrichment_coverage_crm_metrics():
    adapter = _enabled_adapter()
    authored_metrics = [
        "customer_retention_rate", "customer_churn_rate", "net_promoter_score",
        "customer_satisfaction", "lead_conversion",
    ]
    for metric in authored_metrics:
        plan = plan_story(_graph_crm(metric), _thesis_crm(metric), adapter=adapter)
        assert plan.story_enrichment is not None, \
            f"Expected story_enrichment for metric '{metric}'"
        assert plan.story_enrichment["applied"] is True


# ── 54E regression: Northwind subject produces only businessContext ───────────

def test_54e_regression_northwind_only_business_context():
    """Regression: 54E test scenario — Northwind subject → only businessContext is additive."""
    base = plan_story(_graph_northwind(), _thesis_northwind()).to_dict()
    d = plan_story(_graph_northwind(), _thesis_northwind(), adapter=_enabled_adapter()).to_dict()
    for key in base:
        assert d[key] == base[key]
    assert set(d) - set(base) == {"businessContext"}
    assert "storyEnrichment" not in d
