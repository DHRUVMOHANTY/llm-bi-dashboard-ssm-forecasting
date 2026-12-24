"""
Knowledge Coverage Dashboard (Phase 49, Part 7).

A developer-only diagnostics view that aggregates coverage, quality, gaps and validation across
every registered pack into one report — the answer to "how good is our business knowledge, and
where is it weakest?". This is internal tooling, NOT part of the customer-facing product.

    python -m enterprise_knowledge.evaluation.dashboard            # text report
    python -m enterprise_knowledge.evaluation.dashboard --json     # machine-readable
    python -m enterprise_knowledge.evaluation.dashboard --benchmark # include legacy-vs-EKL run
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field

from ..loader import KnowledgeStore, get_store
from ..validate import validate_store
from .coverage import coverage_for_all
from .gaps import gaps_for_all
from .quality import quality_for_all


@dataclass
class KnowledgeDashboard:
    business_units: int
    concepts: int
    own_concepts: int
    kpis: int
    dimensions: int
    relationships: int
    overall_coverage: float       # mean over packs, 0–1
    overall_quality: float        # mean over packs, 0–100
    unknown_concepts: int
    validation_errors: int
    validation_warnings: int
    packs_rejected: int
    weakest_unit: str | None
    packs: list[dict] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "businessUnits": self.business_units,
            "concepts": self.concepts, "ownConcepts": self.own_concepts,
            "kpis": self.kpis, "dimensions": self.dimensions,
            "relationships": self.relationships,
            "overallCoverage": self.overall_coverage,
            "overallCoveragePct": round(self.overall_coverage * 100),
            "overallQuality": self.overall_quality,
            "unknownConcepts": self.unknown_concepts,
            "validationErrors": self.validation_errors,
            "validationWarnings": self.validation_warnings,
            "packsRejected": self.packs_rejected,
            "weakestUnit": self.weakest_unit,
            "packs": self.packs,
            "recommendations": self.recommendations,
        }


def knowledge_dashboard(store: KnowledgeStore | None = None) -> KnowledgeDashboard:
    store = store or get_store()
    cov = {c.pack: c for c in coverage_for_all(store)}
    qual = {q.pack: q for q in quality_for_all(store)}
    gap = {g.pack: g for g in gaps_for_all(store)}
    packs = sorted(store.all_packs(), key=lambda p: p.key)

    concepts = sum(len(p.concepts) for p in packs)
    own = sum(len(p.own_concept_ids) for p in packs)
    kpis = sum(len(p.kpis) for p in packs)
    dims = sum(len(p.dimensions) for p in packs)
    rels = sum(len(p.relationships) for p in packs)
    unknown = sum(len(cov[p.key].unknown_concepts) for p in packs)

    issues = validate_store(store)
    n_err = sum(1 for i in issues if i.severity == "error")
    n_warn = sum(1 for i in issues if i.severity == "warning")

    mean_cov = round(sum(cov[p.key].overall_coverage for p in packs) / len(packs), 4) if packs else 0.0
    mean_qual = round(sum(qual[p.key].overall_quality for p in packs) / len(packs), 1) if packs else 0.0
    weakest = min(packs, key=lambda p: cov[p.key].overall_coverage).key if packs else None

    rows = []
    for p in packs:
        rows.append({
            "pack": p.key, "domain": p.domain,
            "coverage": cov[p.key].overall_coverage,
            "coveragePct": cov[p.key].overall_pct,
            "quality": qual[p.key].overall_quality,
            "concepts": len(p.concepts), "kpis": len(p.kpis),
            "dimensions": len(p.dimensions), "relationships": len(p.relationships),
            "unknownConcepts": cov[p.key].unknown_concepts,
            "gapCount": gap[p.key].gap_count,
            "topRecommendation": gap[p.key].recommendations[0] if gap[p.key].recommendations else "",
        })

    # enterprise-level recommendation: focus on the weakest pack(s) first
    recs: list[str] = []
    if weakest:
        recs.append(f"Lowest coverage: {weakest} ({cov[weakest].overall_pct}%) — author here next.")
    for p in sorted(packs, key=lambda p: gap[p.key].gap_count, reverse=True)[:3]:
        if gap[p.key].gap_count:
            recs.append(f"{p.key}: {gap[p.key].recommendations[0]}")

    return KnowledgeDashboard(
        business_units=len(packs), concepts=concepts, own_concepts=own,
        kpis=kpis, dimensions=dims, relationships=rels,
        overall_coverage=mean_cov, overall_quality=mean_qual,
        unknown_concepts=unknown, validation_errors=n_err, validation_warnings=n_warn,
        packs_rejected=len(store.rejected()), weakest_unit=weakest,
        packs=rows, recommendations=recs)


def render_dashboard(dash: KnowledgeDashboard | None = None) -> str:
    dash = dash or knowledge_dashboard()
    lines = [
        "=" * 64,
        " ENTERPRISE KNOWLEDGE STATUS  (developer diagnostics)",
        "=" * 64,
        f" Business Units      {dash.business_units}",
        f" Concepts            {dash.concepts}  ({dash.own_concepts} own + "
        f"{dash.concepts - dash.own_concepts} inherited)",
        f" KPIs                {dash.kpis}",
        f" Dimensions          {dash.dimensions}",
        f" Relationships       {dash.relationships}",
        f" Coverage            {round(dash.overall_coverage * 100)}%   (mean)",
        f" Quality             {dash.overall_quality}/100   (mean)",
        f" Unknown Concepts    {dash.unknown_concepts}",
        f" Validation Errors   {dash.validation_errors}",
        f" Warnings            {dash.validation_warnings}",
        f" Packs Rejected      {dash.packs_rejected}",
        "-" * 64,
        f" {'PACK':<24}{'COV':>5}{'QUAL':>6}{'CONC':>6}{'KPI':>5}{'GAPS':>6}",
        "-" * 64,
    ]
    for r in dash.packs:
        lines.append(f" {r['pack']:<24}{r['coveragePct']:>4}%{r['quality']:>6}"
                     f"{r['concepts']:>6}{r['kpis']:>5}{r['gapCount']:>6}")
    lines.append("-" * 64)
    lines.append(" RECOMMENDED NEXT:")
    for rec in dash.recommendations:
        lines.append(f"   • {rec}")
    lines.append("=" * 64)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    dash = knowledge_dashboard()
    if "--json" in argv:
        out = dash.to_dict()
        if "--benchmark" in argv:
            from .benchmark import benchmark_summary
            out["benchmark"] = benchmark_summary()
        print(json.dumps(out, indent=2))
    else:
        print(render_dashboard(dash))
        if "--benchmark" in argv:
            from .benchmark import run_all_benchmarks
            print("\n LEGACY  vs  EKL-ENHANCED PARSER")
            print(" " + "-" * 56)
            for r in run_all_benchmarks():
                print(f"  {r.name:<14} {r.industry:<14} "
                      f"legacy={r.legacy_resolved:>2}/{r.total_columns}  "
                      f"ekl={r.ekl_resolved:>2}/{r.total_columns}  (+{r.improvement})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
