"""Phase 67A — Executive Metric Intelligence.

Covers the classifier (Ruleset 1/2), the Business Importance Score (Ruleset 3), and the headline
hierarchy gate (Ruleset 1/5), including the mission brief's own headline examples (Record Count
must never win over a Business/Executive candidate; Payroll Cost stays Operational; Customer
Acquisition Cost — an elite cost-role concept — reaches Executive).
"""
from __future__ import annotations

from unittest.mock import patch

from metric_intelligence.models import MetricRole

from evidence_coverage.models import EvidenceCoverage, MetricEvidence
from executive_metric_intelligence.classifier import classify_metric
from executive_metric_intelligence.headline import hierarchy_preferred_headline
from executive_metric_intelligence.importance import score_business_importance
from executive_metric_intelligence.models import MetricClass


# ── fixtures ────────────────────────────────────────────────────────────────────────────

class _Profile:
    def __init__(self, name, tier=3, importance_score=50.0, role="OTHER",
                headline_candidate=False, forecast_target=False):
        self.name = name
        self.tier = tier
        self.importance_score = importance_score
        self.role = role
        self.headline_candidate = headline_candidate
        self.forecast_target = forecast_target


class _KPI:
    def __init__(self, id, name, concept_id):
        self.id = id
        self.name = name
        self.concept_id = concept_id


class _Reasoning:
    def __init__(self, kpi_id, business_impact="", executive_decision=""):
        self.kpi_id = kpi_id
        self.business_impact = business_impact
        self.executive_decision = executive_decision


class _Domain:
    def __init__(self, pack_key):
        self.lineage = {"knowledgePack": pack_key}

    def to_dict(self):
        return {"lineage": self.lineage}


class _Adapter:
    def __init__(self, kpis=None, reasoning=None, available=True, pack_key="generic/hr"):
        self.is_available = available
        self._kpis = kpis or []
        self._reasoning = reasoning or []
        self._pack_key = pack_key

    def resolved_kpis(self, only_resolved: bool = True):
        return tuple(self._kpis)

    def executive_reasoning(self, only_resolved: bool = True):
        return tuple(self._reasoning)

    def business_domain(self):
        return _Domain(self._pack_key)


class _Concept:
    def __init__(self, importance, concept_role):
        self.importance = importance
        self.concept_role = concept_role


class _Pack:
    def __init__(self, concepts: dict):
        self.concepts = concepts


class _Store:
    def __init__(self, packs: dict):
        self._packs = packs

    def get(self, org, bu):
        return self._packs.get(f"{org}/{bu}")


def _patched_store(pack_key, concepts):
    store = _Store({pack_key: _Pack(concepts)})
    return patch("enterprise_knowledge.get_store", return_value=store)


class _Fig:
    def __init__(self, forecast_growth=None):
        self.forecast_growth = forecast_growth


class _Registry:
    def __init__(self, figures):
        self.figures = figures

    def get(self, name):
        return self.figures.get(name)


class _Bundle:
    def __init__(self, figures=None, risks=None):
        self.figures = _Registry(figures or {})
        self.risks = risks or []


class _Risk:
    def __init__(self, metric):
        self.metric = metric


# ── Ruleset 1 — name/profile-only structural & technical (no adapter needed) ──────────────

def test_record_count_classifies_structural_without_adapter():
    c = classify_metric("Record Count", _Profile("Record Count", tier=2, role="COUNT"), None)
    assert c.metric_class is MetricClass.STRUCTURAL


def test_row_count_classifies_structural():
    c = classify_metric("Row Count", _Profile("Row Count"), None)
    assert c.metric_class is MetricClass.STRUCTURAL


def test_id_suffixed_column_classifies_structural():
    c = classify_metric("customer_id", _Profile("customer_id"), None)
    assert c.metric_class is MetricClass.STRUCTURAL


def test_missing_values_classifies_technical():
    c = classify_metric("Missing Values", None, None)
    assert c.metric_class is MetricClass.TECHNICAL


def test_vanity_count_profile_classifies_structural():
    p = _Profile("Circuit Count", tier=3, role=MetricRole.COUNT)
    with patch("executive_metric_intelligence.classifier.find_authored_kpi", return_value=None):
        c = classify_metric("Circuit Count", p, None)
    assert c.metric_class is MetricClass.STRUCTURAL


# ── Ruleset 1/4 — authored EKL importance thresholds ───────────────────────────────────────

def test_attrition_rate_authored_high_importance_classifies_executive():
    kpi = _KPI("employee_attrition_rate", "Attrition Rate", "employee_attrition_rate")
    adapter = _Adapter(kpis=[kpi])
    with _patched_store("generic/hr", {"employee_attrition_rate": _Concept(0.85, "retention")}):
        c = classify_metric("Attrition Rate", None, adapter)
    assert c.metric_class is MetricClass.EXECUTIVE


def test_payroll_cost_stays_operational_despite_medium_importance():
    """Mission success criterion: 'Payroll Cost is treated as operational unless explicitly
    promoted by business rules.' Authored at importance 0.65 (medium), concept_role=cost."""
    kpi = _KPI("payroll_cost", "Payroll Cost", "payroll_cost")
    adapter = _Adapter(kpis=[kpi])
    with _patched_store("generic/hr", {"payroll_cost": _Concept(0.65, "cost")}):
        c = classify_metric("Payroll Cost", None, adapter)
    assert c.metric_class is MetricClass.OPERATIONAL


def test_elite_cost_role_kpi_reaches_executive():
    """Customer Acquisition Cost is authored at 0.85 importance despite concept_role=cost — an
    elite unit-economics metric, a genuine headline for its domain."""
    kpi = _KPI("customer_acquisition_cost", "Customer Acquisition Cost", "customer_acquisition_cost")
    adapter = _Adapter(kpis=[kpi], pack_key="generic/marketing")
    with _patched_store("generic/marketing",
                        {"customer_acquisition_cost": _Concept(0.85, "cost")}):
        c = classify_metric("Customer Acquisition Cost", None, adapter)
    assert c.metric_class is MetricClass.EXECUTIVE


def test_low_importance_authored_kpi_classifies_operational():
    kpi = _KPI("dock_utilization", "Dock Utilization", "dock_utilization")
    adapter = _Adapter(kpis=[kpi])
    with _patched_store("generic/hr", {"dock_utilization": _Concept(0.5, "utilization")}):
        c = classify_metric("Dock Utilization", None, adapter)
    assert c.metric_class is MetricClass.OPERATIONAL


def test_mid_importance_authored_kpi_classifies_business():
    kpi = _KPI("inventory_days", "Inventory Days", "inventory_days")
    adapter = _Adapter(kpis=[kpi])
    with _patched_store("generic/hr", {"inventory_days": _Concept(0.7, "tenure")}):
        c = classify_metric("Inventory Days", None, adapter)
    assert c.metric_class is MetricClass.BUSINESS


# ── Ruleset 2 — no EKL authoring falls back to metric_intelligence's own tier ─────────────

def test_unauthored_tier1_derived_strategic_profile_classifies_executive():
    # v2.0 Task 1/2: only metric_intelligence's OWN "genuinely strategic" signal
    # (DERIVED_STRATEGIC) auto-promotes an unauthored tier-1 metric to Executive.
    p = _Profile("Revenue", tier=1, importance_score=90.0, role=MetricRole.DERIVED_STRATEGIC)
    c = classify_metric("Revenue", p, None)
    assert c.metric_class is MetricClass.EXECUTIVE


def test_unauthored_tier1_currency_additive_profile_classifies_business():
    # v2.0 Task 1/2: found live — a raw currency-additive fact (Payroll Cost, any cost/spend
    # measure) is NOT confirmed genuinely strategic by metric_intelligence's own metadata-only
    # tiering; without authoring it is Business, not Executive, so it can never silently outrank
    # an authored, high-importance ratio KPI (Attrition Rate, OEE) elsewhere in the ranking.
    p = _Profile("Payroll Cost", tier=1, importance_score=88.0, role=MetricRole.CURRENCY_ADDITIVE)
    c = classify_metric("Payroll Cost", p, None)
    assert c.metric_class is MetricClass.BUSINESS


def test_unauthored_tier2_profile_classifies_business():
    p = _Profile("Order Count", tier=2, importance_score=66.0, role="COUNT")
    c = classify_metric("Order Count", p, None)
    assert c.metric_class is MetricClass.BUSINESS


def test_unauthored_tier4_profile_classifies_operational():
    p = _Profile("Unit Price", tier=4, importance_score=30.0, role="PER_UNIT")
    c = classify_metric("Unit Price", p, None)
    assert c.metric_class is MetricClass.OPERATIONAL


def test_no_profile_no_adapter_defaults_operational_never_structural():
    c = classify_metric("Some Random Metric", None, None)
    assert c.metric_class is MetricClass.OPERATIONAL


# ── Ruleset 3 — Business Importance Score ──────────────────────────────────────────────────

def test_business_importance_score_bounded_and_explained():
    p = _Profile("Revenue", tier=1, importance_score=90.0, forecast_target=True)
    b = score_business_importance("Revenue", p, None, None, None)
    # No evidence_coverage supplied: driver_strength/recommendation_strength (Production
    # Integration sprint) both contribute 0, so the score stays bounded by the original 7-factor
    # 100-point total — byte-identical to pre-integration behavior.
    assert 0.0 <= b.score <= 100.0
    assert len(b.reasons) == 9
    assert "decision_impact" in b.components
    assert b.components["driver_strength"] == 0.0
    assert b.components["recommendation_strength"] == 0.0


def test_business_importance_never_uses_statistical_score_alone():
    """A metric with a very high statistical importance_score but no EKL/risk/forecast/decision
    signal should score far below 100 — statistical significance alone cannot dominate."""
    p = _Profile("Record Count", tier=2, importance_score=100.0, role="COUNT")
    b = score_business_importance("Record Count", p, None, None, None)
    assert b.score < 20.0  # only the 8-point statistical weight contributes


def test_business_importance_decision_impact_not_yet_computable_pre_selection():
    p = _Profile("Revenue", tier=1)
    b = score_business_importance("Revenue", p, None, None, decision_package=None)
    assert b.components["decision_impact"] == 0.0
    assert any("not yet computable" in r for r in b.reasons)


def test_business_importance_risk_contribution_scored():
    bundle = _Bundle(risks=[_Risk("Revenue")])
    p = _Profile("Revenue", tier=1)
    b = score_business_importance("Revenue", p, None, bundle, None)
    assert b.components["risk_contribution"] > 0.0


# ── Ruleset 1/5 — the headline hierarchy gate ────────────────────────────────────────────

def test_gate_replaces_structural_winner_with_executive_candidate():
    """The mission's own regression case: Record Count wins by raw statistical score (no tier-1
    metric exists), but an authored Executive KPI exists elsewhere in the ranking."""
    record_count = _Profile("Record Count", tier=2, importance_score=68.0, role="COUNT")
    attrition = _Profile("Attrition Rate", tier=3, importance_score=40.0)
    kpi = _KPI("employee_attrition_rate", "Attrition Rate", "employee_attrition_rate")
    adapter = _Adapter(kpis=[kpi])
    with _patched_store("generic/hr", {"employee_attrition_rate": _Concept(0.85, "retention")}):
        result = hierarchy_preferred_headline(
            [record_count, attrition], "Record Count", adapter, bundle=None)
    assert result == "Attrition Rate"


def test_gate_is_noop_when_default_already_business_or_executive():
    revenue = _Profile("Revenue", tier=1, importance_score=95.0)
    other = _Profile("Something Else", tier=2, importance_score=40.0)
    result = hierarchy_preferred_headline([revenue, other], "Revenue", None, bundle=None)
    assert result is None


def test_gate_prefers_operational_over_structural_when_nothing_better_exists():
    """Sprint 2 — Structural/Technical are not business metrics at all, so a merely Operational
    candidate (unauthored, unremarkable "Unit Price") is still a real improvement over a
    structural row-count when no Business/Executive candidate exists anywhere. This was the
    confirmed live root cause of Record Count/Maintenance Cost/Freight Spend/Payroll Cost winning
    headline on Manufacturing/Pipeline/Logistics/LPG: every genuine operational KPI on those
    dashboards was correctly computed but classified Operational, and the OLD floor here only
    accepted Business/Executive replacements."""
    record_count = _Profile("Record Count", tier=2, importance_score=68.0, role="COUNT")
    unit_price = _Profile("Unit Price", tier=4, importance_score=30.0, role="PER_UNIT")
    result = hierarchy_preferred_headline([record_count, unit_price], "Record Count", None)
    assert result == "Unit Price"


def test_gate_is_noop_when_truly_nothing_outranks_structural():
    """Only other Structural/Technical candidates exist — genuinely nothing to replace with."""
    record_count = _Profile("Record Count", tier=2, importance_score=68.0, role="COUNT")
    row_count = _Profile("Row Count", tier=4, importance_score=10.0, role="OTHER")
    result = hierarchy_preferred_headline([record_count, row_count], "Record Count", None)
    assert result is None


def test_gate_respects_direction_conflict_guard():
    """Mirrors RC1 D-02's own discipline: a swap that would flip reported sentiment direction is
    refused, even when the replacement is otherwise eligible."""
    record_count = _Profile("Record Count", tier=2, importance_score=68.0, role="COUNT")
    attrition = _Profile("Attrition Rate", tier=3, importance_score=40.0)
    kpi = _KPI("employee_attrition_rate", "Attrition Rate", "employee_attrition_rate")
    adapter = _Adapter(kpis=[kpi])

    def _always_conflicts(bundle, default_name, candidate_name):
        return True

    with _patched_store("generic/hr", {"employee_attrition_rate": _Concept(0.85, "retention")}):
        result = hierarchy_preferred_headline(
            [record_count, attrition], "Record Count", adapter, bundle=None,
            direction_conflicts=_always_conflicts)
    assert result is None


# ── Production Integration sprint — EvidenceCoverage-aware scoring + eligibility widening ─────
# (Decision C from GO_NO_GO_DECISION.md, following the Shadow Ranking Validation sprint.)

def _coverage(**by_metric) -> EvidenceCoverage:
    return EvidenceCoverage(candidates=list(by_metric), by_metric=by_metric,
                            cap=len(by_metric))


def test_business_importance_sources_forecast_and_risk_from_evidence_coverage():
    p = _Profile("Revenue", tier=1, importance_score=50.0)
    ev = _coverage(Revenue=MetricEvidence(metric="Revenue", forecast=object(),
                                          risks=["r1"], drivers=["d1"], recommendations=["rec1"]))
    b = score_business_importance("Revenue", p, None, None, None, evidence_coverage=ev)
    assert b.components["forecast_relevance"] == 15.0
    assert b.components["risk_contribution"] == 12.0
    assert b.components["driver_strength"] == 8.0
    assert b.components["recommendation_strength"] == 8.0
    assert any("EvidenceCoverage" in r for r in b.reasons)


def test_business_importance_falls_back_when_candidate_has_no_coverage_entry():
    """A candidate beyond the Evidence Coverage cap (or when coverage is unavailable for it)
    degrades to the pre-integration bundle-sourced signals — never silently scored as zero."""
    bundle = _Bundle(risks=[_Risk("Revenue")])
    p = _Profile("Revenue", tier=1, importance_score=50.0)
    ev = _coverage(SomeOtherMetric=MetricEvidence(metric="SomeOtherMetric"))
    b = score_business_importance("Revenue", p, None, bundle, None, evidence_coverage=ev)
    assert b.components["risk_contribution"] > 0.0   # sourced from bundle.risks, not evidence_coverage
    assert b.components["driver_strength"] == 0.0     # no evidence_coverage entry — no shadow-only credit


def test_gate_leaves_business_default_untouched_without_evidence_coverage():
    """The BUSINESS -> OPERATIONAL widening (Change 5) must never fire without evidence_coverage
    supplied — this is exactly what the Shadow Ranking Validation sprint measured, and nothing
    else."""
    ad_spend = _Profile("Ad Spend", tier=1, importance_score=90.0)          # -> BUSINESS
    cost_per_click = _Profile("Cost Per Click", tier=3, importance_score=20.0)  # -> OPERATIONAL
    result = hierarchy_preferred_headline([ad_spend, cost_per_click], "Ad Spend", None, bundle=None)
    assert result is None


def test_gate_widens_business_to_operational_when_evidence_coverage_clears_margin():
    ad_spend = _Profile("Ad Spend", tier=1, importance_score=90.0)              # -> BUSINESS
    cost_per_click = _Profile("Cost Per Click", tier=3, importance_score=20.0)  # -> OPERATIONAL
    ev = _coverage(**{"Cost Per Click": MetricEvidence(
        metric="Cost Per Click", forecast=object(), risks=["r1"],
        drivers=["d1"], recommendations=["rec1"])})
    result = hierarchy_preferred_headline([ad_spend, cost_per_click], "Ad Spend", None, bundle=None,
                                          evidence_coverage=ev)
    assert result == "Cost Per Click"


def test_gate_business_to_operational_requires_the_margin():
    """A real but modest evidence lead (below _CROSS_CLASS_MARGIN) must not swap the headline —
    the same materiality discipline as the existing same-class margin."""
    ad_spend = _Profile("Ad Spend", tier=1, importance_score=90.0)              # -> BUSINESS
    cost_per_click = _Profile("Cost Per Click", tier=3, importance_score=20.0)  # -> OPERATIONAL
    ev = _coverage(**{"Cost Per Click": MetricEvidence(
        metric="Cost Per Click", recommendations=["rec1"])})   # only 8 points of evidence credit
    result = hierarchy_preferred_headline([ad_spend, cost_per_click], "Ad Spend", None, bundle=None,
                                          evidence_coverage=ev)
    assert result is None
