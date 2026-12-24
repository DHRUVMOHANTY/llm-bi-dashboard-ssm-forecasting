"""
Benchmark Framework (Phase 49, Part 3).

Deterministic, synthetic industry schemas that quantify how much the Enterprise Knowledge Layer
improves business understanding over the legacy parser alone. For each benchmark we build a
``SemanticModel`` and run enrichment twice — **legacy only** (annotate + detect_domain) and
**EKL-enhanced** (the same, then ``consult_knowledge``) — and report the difference.

The benchmarks deliberately span domains the EKL covers (retail/finance/manufacturing/logistics/
saas) and ones it does not yet (healthcare/insurance/energy), so the report doubles as evidence of
where knowledge should be authored next. No external data, no AI — the schemas are defined here.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass, field

# ── benchmark schema specs (industry → columns) ──────────────────────────────
# (measure_name, column, format) / (dimension_name, column, kind) / (time_name, column)
BENCHMARKS: list[dict] = [
    {"name": "Retail", "industry": "retail", "table": "sales", "entity": "Sale",
     "measures": [("Net Sales", "net_sales", "currency"), ("Units Sold", "units_sold", "number"),
                  ("Gross Margin", "gross_margin", "percent"), ("Footfall", "footfall", "number"),
                  ("Sell Through", "sell_through", "percent")],
     "dimensions": [("Outlet", "outlet", "categorical"), ("Product", "sku", "categorical"),
                    ("Region", "region", "geographic")],
     "time": ("Order Date", "order_date")},
    {"name": "Finance", "industry": "finance", "table": "ledger", "entity": "Entry",
     "measures": [("Revenue", "revenue", "currency"), ("Cost", "cogs", "currency"),
                  ("Account Balance", "closing_balance", "currency"),
                  ("Budget Variance", "budget_var", "currency")],
     "dimensions": [("Ledger Account", "gl_account", "categorical"),
                    ("Cost Centre", "cost_center", "categorical")],
     "time": ("Period", "period")},
    {"name": "Manufacturing", "industry": "manufacturing", "table": "production", "entity": "Run",
     "measures": [("Units Produced", "produced_qty", "number"), ("OEE", "oee_pct", "percent"),
                  ("Yield", "yield_percent", "percent"), ("Downtime", "downtime_hours", "number"),
                  ("Scrap", "scrap_qty", "number")],
     "dimensions": [("Asset", "machine", "categorical"), ("Plant", "plant", "geographic")],
     "time": ("Date", "production_date")},
    {"name": "Logistics", "industry": "logistics", "table": "shipments", "entity": "Shipment",
     "measures": [("Throughput", "shipped_volume", "number"),
                  ("Pipeline Loss", "pipeline_loss", "number"),
                  ("Transit Time", "transit_days", "number")],
     "dimensions": [("Carrier", "carrier_name", "categorical"), ("Route", "lane", "categorical")],
     "time": ("Dispatch Date", "dispatch_date")},
    {"name": "SaaS", "industry": "saas", "table": "subscriptions", "entity": "Subscription",
     "measures": [("MRR", "monthly_charges", "currency"), ("ARR", "annual_recurring_revenue", "currency"),
                  ("Churn", "churn_rate", "percent"),
                  ("Active Subscriptions", "active_subscriptions", "number")],
     "dimensions": [("Plan", "tier", "categorical")],
     "time": ("Signup Date", "signup_date")},
    {"name": "Healthcare", "industry": "healthcare", "table": "encounters", "entity": "Encounter",
     "measures": [("Length of Stay", "length_of_stay", "number"),
                  ("Readmission Rate", "readmission_rate", "percent"),
                  ("Treatment Cost", "treatment_cost", "currency")],
     "dimensions": [("Department", "department", "categorical"),
                    ("Diagnosis", "diagnosis_code", "categorical")],
     "time": ("Admission Date", "admission_date")},
    {"name": "Insurance", "industry": "insurance", "table": "policies", "entity": "Policy",
     "measures": [("Premium", "premium_amount", "currency"),
                  ("Claims Paid", "claims_paid", "currency"),
                  ("Loss Ratio", "loss_ratio", "percent")],
     "dimensions": [("Product Line", "product_line", "categorical"),
                    ("Region", "region", "geographic")],
     "time": ("Effective Date", "effective_date")},
    {"name": "Energy", "industry": "energy", "table": "pipeline_ops", "entity": "Reading",
     "measures": [("Throughput Volume", "throughput_volume", "number"),
                  ("Line Loss", "line_loss", "number"),
                  ("Tariff Revenue", "tariff_revenue", "currency")],
     "dimensions": [("Terminal", "terminal", "categorical"), ("Pipeline", "pipeline_id", "categorical")],
     "time": ("Reading Date", "reading_date")},
]


@dataclass
class BenchmarkResult:
    name: str
    industry: str
    total_columns: int
    legacy_domain: str
    legacy_confidence: float
    legacy_resolved: int
    ekl_domain: str
    ekl_confidence: float
    ekl_resolved: int
    improvement: int                      # columns EKL resolved that legacy did not
    ekl_filled_columns: list[str]
    detected_kpis: list[str]
    detected_dimensions: list[str]
    unknown_columns: list[str]
    coverage: float                       # ekl_resolved / total

    def to_dict(self) -> dict:
        return {
            "name": self.name, "industry": self.industry, "totalColumns": self.total_columns,
            "legacyDomain": self.legacy_domain, "legacyConfidence": self.legacy_confidence,
            "legacyResolved": self.legacy_resolved,
            "eklDomain": self.ekl_domain, "eklConfidence": self.ekl_confidence,
            "eklResolved": self.ekl_resolved, "improvement": self.improvement,
            "eklFilledColumns": self.ekl_filled_columns,
            "detectedKpis": self.detected_kpis, "detectedDimensions": self.detected_dimensions,
            "unknownColumns": self.unknown_columns, "coverage": self.coverage,
        }


@contextmanager
def _ekl_enabled():
    prev = os.environ.get("EKL_INTEGRATION")
    os.environ["EKL_INTEGRATION"] = "on"
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop("EKL_INTEGRATION", None)
        else:
            os.environ["EKL_INTEGRATION"] = prev


def _build_model(spec: dict):
    from semantic_model.models import (
        Dimension, Entity, FieldRef, Measure, MetricType, SemanticModel, TimeDimension)
    t = spec["table"]
    measures = [Measure(name=n, ref=FieldRef(entity=t, table=t, column=c),
                        aggregation="SUM", metric_type=MetricType.ADDITIVE, format_hint=f)
                for (n, c, f) in spec["measures"]]
    dimensions = [Dimension(name=n, ref=FieldRef(entity=t, table=t, column=c),
                            kind=k, cardinality=10)
                  for (n, c, k) in spec["dimensions"]]
    time_dim = None
    if spec.get("time"):
        tn, tc = spec["time"]
        time_dim = TimeDimension(name=tn, ref=FieldRef(entity=t, table=t, column=tc))
    ent = Entity(name=spec["entity"], table=t, role="fact", grain="row",
                 measures=measures, dimensions=dimensions, time_dimension=time_dim,
                 row_count=spec.get("rows", 5000))
    return SemanticModel(name=spec["name"], entities=[ent])


def run_benchmark(spec: dict) -> BenchmarkResult:
    from semantic_enrichment import annotate_columns, detect_domain
    from semantic_enrichment.knowledge_bridge import consult_knowledge
    from semantic_enrichment.models import KPI_CONCEPTS, ConceptRole

    model = _build_model(spec)
    legacy = detect_domain(model, annotate_columns(model))
    ekl = detect_domain(model, annotate_columns(model))
    with _ekl_enabled():
        consult_knowledge(model, ekl)

    def resolved(p):
        return {a.column for a in p.annotations if a.concept is not ConceptRole.OTHER}

    legacy_cols, ekl_cols = resolved(legacy), resolved(ekl)
    total = len(ekl.annotations)
    by_col = {a.column: a for a in ekl.annotations}

    detected_kpis = sorted({a.concept.value for a in ekl.annotations
                            if a.field_kind == "measure" and a.concept in KPI_CONCEPTS})
    detected_dims = sorted({a.concept.value for a in ekl.annotations
                            if a.field_kind == "dimension"
                            and a.concept is not ConceptRole.OTHER})

    return BenchmarkResult(
        name=spec["name"], industry=spec["industry"], total_columns=total,
        legacy_domain=legacy.domain, legacy_confidence=round(legacy.confidence, 2),
        legacy_resolved=len(legacy_cols),
        ekl_domain=ekl.domain, ekl_confidence=round(ekl.confidence, 2),
        ekl_resolved=len(ekl_cols), improvement=len(ekl_cols - legacy_cols),
        ekl_filled_columns=sorted(ekl_cols - legacy_cols),
        detected_kpis=detected_kpis, detected_dimensions=detected_dims,
        unknown_columns=sorted(c for c in by_col if c not in ekl_cols),
        coverage=round(len(ekl_cols) / total, 4) if total else 0.0)


def run_all_benchmarks() -> list[BenchmarkResult]:
    return [run_benchmark(spec) for spec in BENCHMARKS]


def benchmark_summary(results: list[BenchmarkResult] | None = None) -> dict:
    results = results if results is not None else run_all_benchmarks()
    legacy_total = sum(r.legacy_resolved for r in results)
    ekl_total = sum(r.ekl_resolved for r in results)
    cols_total = sum(r.total_columns for r in results)
    return {
        "benchmarks": len(results),
        "totalColumns": cols_total,
        "legacyResolved": legacy_total,
        "eklResolved": ekl_total,
        "improvement": ekl_total - legacy_total,
        "legacyCoverage": round(legacy_total / cols_total, 4) if cols_total else 0.0,
        "eklCoverage": round(ekl_total / cols_total, 4) if cols_total else 0.0,
        "results": [r.to_dict() for r in results],
    }
