"""
v1.1 — run the Column Resolution Audit (Task 2) across every full-pipeline sample dataset and
dump a JSON results file. Reuses the exact same domain/dataset roster ``qa_engine`` already
validates against (Phase 66A's own registry) — no second, parallel dataset list invented.
"""

from __future__ import annotations

import json
import sys

from qa_engine.run_all import FULL_DATASETS

from . import column_resolution as cr


def main() -> None:
    results = []
    for name, cfg in FULL_DATASETS:
        print(f"--- auditing {name} ...", file=sys.stderr)
        try:
            columns, tables = cr.dataset_columns(cfg)
        except Exception as e:
            print(f"    skipped ({type(e).__name__}: {e})", file=sys.stderr)
            results.append({"dataset": name, "error": f"{type(e).__name__}: {e}"})
            continue
        res = cr.audit_dataset(name, columns, tables)
        results.append({
            "dataset": res.dataset, "domain": res.domain,
            "domainConfidence": res.domain_confidence, "knowledgePack": res.knowledge_pack,
            "error": res.error,
            "total": res.total, "resolved": res.resolved_count, "partial": res.partial_count,
            "unresolved": res.unresolved_count, "resolvedPct": res.resolved_pct,
            "columns": [
                {"column": v.column, "status": v.status, "closestConcept": v.closest_concept,
                 "closestConceptName": v.closest_concept_name, "confidence": v.confidence,
                 "similarity": v.similarity, "reason": v.reason}
                for v in res.verdicts
            ],
        })
        print(f"    done: domain={res.domain} resolved={res.resolved_count}/{res.total} "
              f"({res.resolved_pct}%) partial={res.partial_count} unresolved={res.unresolved_count}",
              file=sys.stderr)

    with open("/app/knowledge_audit/column_resolution_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("wrote knowledge_audit/column_resolution_results.json", file=sys.stderr)


if __name__ == "__main__":
    main()
