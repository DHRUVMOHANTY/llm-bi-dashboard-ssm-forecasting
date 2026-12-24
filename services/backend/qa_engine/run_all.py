"""
Phase 66A — run the Executive QA Engine across the full domain validation set and dump a JSON
results file. See ``qa_engine/__init__.py`` for the module's scope and contract.
"""

from __future__ import annotations

import asyncio
import json
import sys

from data_connectors import ConnectionConfig, SourceKind

from . import runner

DATA = "/app/data"

# ── Tier 1: real, connector-backed datasets (full pipeline) ───────────────────
FULL_DATASETS = [
    ("HPCL Retail", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hpcl_retail_data.csv",
                                     display_name="hpcl_retail")),
    ("HPCL Marketing", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/marketing_data.csv",
                                        display_name="marketing")),
    ("HPCL Pipeline", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hpcl_pipeline_data.csv",
                                       display_name="hpcl_pipeline")),
    ("HPCL LPG", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hpcl_lpg_data.csv",
                                  display_name="hpcl_lpg")),
    ("Supply Chain", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hpcl_supply_chain_data.csv",
                                      display_name="hpcl_supply_chain")),
    ("CRM", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/crm_data.csv", display_name="crm")),
    ("Finance", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hpcl_finance_data.csv",
                                 display_name="hpcl_finance")),
    ("HR", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/hr_data.csv", display_name="hr")),
    ("Northwind", ConnectionConfig(kind=SourceKind.SQLITE, database=f"{DATA}/northwind.db",
                                   display_name="northwind")),
    ("Chinook", ConnectionConfig(kind=SourceKind.SQLITE, database=f"{DATA}/chinook.db",
                                 display_name="chinook")),
    ("Superstore", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/superstore.csv",
                                    display_name="superstore")),
    # v1.1 Task 5 — promoted from columns-only to full-pipeline: synthetic sample datasets
    # generated for these 3 domains (data/gen_synthetic_datasets.py), closing Phase 66A's own
    # documented "no authored sample CSV" limitation.
    ("Manufacturing", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/manufacturing_data.csv",
                                       display_name="manufacturing")),
    ("Logistics", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/logistics_data.csv",
                                   display_name="logistics")),
    ("SaaS", ConnectionConfig(kind=SourceKind.CSV, file_path=f"{DATA}/saas_data.csv",
                              display_name="saas")),
]

# ── Tier 2: no dedicated sample dataset authored yet (columns-only wiring check) ──
# Empty as of v1.1 — all 14 named domains now have a full-pipeline sample dataset. Kept as an
# empty list (not deleted) so a future domain without a sample dataset has a documented place to
# register at the lighter tier, matching Phase 66A's own two-tier design.
COLUMNS_ONLY_DATASETS: list = []


def _check_summary(res: runner.DomainResult) -> dict:
    out = {}
    for name, cr in res.check_results.items():
        out[name] = {
            "status": cr.status, "score": round(cr.score, 3), "applicable": cr.applicable,
            "n_items": len(cr.verdicts),
            "failures": [{"ref": v.ref, "reason": v.reason} for v in cr.failures()],
        }
    return out


async def main() -> None:
    results = []
    for name, cfg in FULL_DATASETS:
        print(f"--- running {name} ...", file=sys.stderr)
        res = await runner.run_full(name, cfg)
        results.append({
            "name": res.name, "tier": res.tier, "resolved_domain": res.resolved_domain,
            "resolved_confidence": res.resolved_confidence, "metric": res.metric,
            "error": res.error, "notes": res.notes,
            "sample_recommendation": res.sample_recommendation,
            "sample_risk": res.sample_risk, "sample_briefing": res.sample_briefing,
            "plausibility_confidence": res.plausibility_confidence,
            "plausibility_reasons": res.plausibility_reasons,
            "metric_class": res.metric_class,
            "business_importance_score": res.business_importance_score,
            "checks": _check_summary(res),
        })
        print(f"    done: domain={res.resolved_domain} conf={res.resolved_confidence} "
              f"metric={res.metric} error={res.error}", file=sys.stderr)

    for name, cols, tables in COLUMNS_ONLY_DATASETS:
        print(f"--- running {name} (columns-only) ...", file=sys.stderr)
        res = runner.run_columns_only(name, cols, tables)
        results.append({
            "name": res.name, "tier": res.tier, "resolved_domain": res.resolved_domain,
            "resolved_confidence": res.resolved_confidence, "metric": res.metric,
            "error": res.error, "notes": res.notes,
            "sample_recommendation": res.sample_recommendation,
            "sample_risk": res.sample_risk, "sample_briefing": res.sample_briefing,
            "plausibility_confidence": res.plausibility_confidence,
            "plausibility_reasons": res.plausibility_reasons,
            "metric_class": res.metric_class,
            "business_importance_score": res.business_importance_score,
            "checks": _check_summary(res),
        })
        print(f"    done: domain={res.resolved_domain} conf={res.resolved_confidence}", file=sys.stderr)

    with open("/app/qa_engine/phase66a_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("wrote qa_engine/phase66a_results.json", file=sys.stderr)
    # Phase 66B — same run, same file; the 6 new checks (metric_ranges, derived_kpis,
    # business_semantics, forecast_plausibility, narrative_duplication, domain_constraints) and
    # the plausibility_confidence/reasons fields are additive columns in the same result set, not
    # a parallel pipeline — a second copy is written under the Phase 66B name purely so a reader
    # who only knows the Phase 66A report's filename doesn't silently get the extended schema.
    with open("/app/qa_engine/phase66b_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("wrote qa_engine/phase66b_results.json", file=sys.stderr)
    # Phase 67A — same run, same file again; the 4 new checks (headline_priority, metric_class,
    # business_importance, structural_metric_usage) and the metric_class/business_importance_score
    # fields are additive columns, not a parallel pipeline. Separate file for the same reason as
    # Phase 66B's copy above.
    with open("/app/qa_engine/phase67a_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("wrote qa_engine/phase67a_results.json", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
