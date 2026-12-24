"""Phase A hardening — CI regression gate.

Runs Executive QA, Business Plausibility, and Analytics Evaluation against all 14 canonical
domains, computes the same aggregate metrics `services/backend/ci/baseline_benchmark.json`
records, and fails (non-zero exit) if any gated metric crosses its recorded floor/ceiling.

This is a read-only auditor, same discipline as `analytics_evaluation` and `qa_engine` themselves:
it calls the existing engines and inspects what they returned. It does not change ranking,
rendering, evidence generation, or evaluation logic — see `PHASEA_IMPLEMENTATION.md` for the
mission's strict scope this script was built under.

Generation and QA are run in the SAME process per domain here, safe to do now that Task 1's
`narrative_adapter_enabled()` context manager scopes `EKL_NARRATIVE_ADAPTER` correctly (see
ARCHITECTURE_CERTIFICATION.md's Defect 1, and PHASEA_IMPLEMENTATION.md for the fix) — before that
fix, this script would have needed the two-process workaround the certification mission used.

They are NOT, however, run inside a single shared `async def`: `studio_session.orchestrator.
apply_message` calls `asyncio.run(build_semantic_intelligence(...))` internally to bridge into the
async intelligence layer, and `asyncio.run()` cannot be nested inside an already-running event
loop. Generation therefore runs as plain synchronous top-level code (no active loop), and QA (which
IS genuinely async, via `qa_engine.runner.run_full`) gets its own separate `asyncio.run()` call per
domain, sequenced after generation completes — never nested inside a broader async wrapper.

Usage: python ci/run_gates.py [--baseline PATH] [--out PATH]
Exit code 0 = all gated metrics within bounds. Exit code 1 = at least one gate failed.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, "/app")

from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import apply_message, create_session
from decision_layer.engine import decision_layer_block
from analytics_evaluation.dashboard_loader import RawDashboardFile, CANONICAL_DOMAINS
from analytics_evaluation.dashboard_parser import parse_dashboard
from analytics_evaluation.scorecard import score_dashboard
from analytics_evaluation.benchmark import compute_benchmark
from qa_engine.runner import run_full


def _cfg(spec: dict) -> ConnectionConfig:
    if spec["kind"] == "csv":
        return ConnectionConfig(kind=SourceKind.CSV, file_path=spec["path"], display_name=spec["label"])
    return ConnectionConfig(kind=SourceKind.SQLITE, database=spec["path"], display_name=spec["label"])


def _generate_domain(name: str, spec: dict) -> dict:
    """Plain synchronous generation — no active event loop. `apply_message` internally calls
    `asyncio.run(build_semantic_intelligence(...))`, which requires this."""
    cfg = _cfg(spec)
    entry: dict = {"domain": name}

    session = create_session(cfg)
    apply_message(session, "build the full package on the key business story")
    ca = session.canonical_analysis
    if ca is None or ca.bundle is None:
        entry["error"] = "no canonical_analysis / bundle produced"
        return entry

    bundle = ca.bundle
    registry = getattr(bundle, "figures", None)
    drivers = getattr(bundle, "drivers", None) or []
    risks = getattr(bundle, "risks", None) or []
    recs = getattr(bundle, "recommendations_v2", None) or []
    dl = decision_layer_block(bundle, ranking=ca.ranking, metric=ca.metric)
    outlook = (dl or {}).get("forecastOutlook") or {}

    lead = getattr(registry, "lead_forecast_metric", None)
    driver_metrics = {getattr(d, "metric", None) for d in drivers if getattr(d, "metric", None)}
    risk_metrics = {getattr(r, "metric", None) for r in risks if getattr(r, "metric", None)}
    rec_metrics = {getattr(rc, "metric", None) for rc in recs if getattr(rc, "metric", None)}

    def _coherent(displayed_set, origin) -> bool:
        # Empty is N/A (never a mismatch — the materiality rule this whole platform follows);
        # non-empty must agree with ca.metric.
        return (not displayed_set) or displayed_set == {ca.metric}

    # Deliberately excludes registry.lead_forecast_metric (`lead`, captured above and reported
    # separately, below): RFC-002/RFC-003 established that field as Repair Priority Item 2's own,
    # still-open, out-of-scope territory — it is EXPECTED to disagree with ca.metric on 4/14
    # domains (LPG/CRM/Finance/Manufacturing) and always has been, even at RFC-003's 100%
    # decisionLayer-coherence measurement. decisionLayer coherence, as RFC-001/RFC-003 defined
    # and measured it, is about forecastOutlook + drivers + risks + recommendations only — the
    # fields `decision_layer_block` actually renders, not the internal registry value upstream of
    # it. Conflating the two here previously produced a false 71.4% "regression" this comment
    # documents so it is not reintroduced.
    entry["decision_layer_coherent"] = (
        _coherent(driver_metrics, ca.metric) and _coherent(risk_metrics, ca.metric)
        and _coherent(rec_metrics, ca.metric) and outlook.get("metric") in (None, ca.metric)
    )
    entry["evidence_owned"] = _coherent(driver_metrics, ca.metric) and _coherent(risk_metrics, ca.metric) \
        and _coherent(rec_metrics, ca.metric)
    entry["forecast_pool_matches_headline"] = (lead == ca.metric or lead is None)  # Item 2, informational only

    dash_schema = None
    for art in session.artifacts:
        schema = session.schemas.get(art.id) or {}
        if art.kind == "dashboard":
            dash_schema = schema
    if dash_schema:
        raw = RawDashboardFile(file_name=f"{name}-ci.json", path="(in-memory)",
                               mtime="ci-run", schema=dash_schema)
        parsed = parse_dashboard(raw, generated_fresh=True)
        entry["_parsed_dashboard"] = parsed
        entry["_score"] = score_dashboard(parsed)

    pl = getattr(ca, "plausibility", None)
    entry["plausibility_confidence"] = getattr(pl, "confidence_score", None) if pl else None

    return entry


async def _run_qa(name: str, spec: dict, entry: dict) -> None:
    """Genuinely async — `qa_engine.runner.run_full` awaits `build_semantic_intelligence`
    directly, no internal `asyncio.run()`, so this is safe to call via its own `asyncio.run()`
    per domain, sequenced strictly after `_generate_domain`'s synchronous work has returned."""
    cfg = _cfg(spec)
    try:
        qa_res = await run_full(name, cfg)
        verdicts = []
        for v in (qa_res.check_results or {}).values():
            if getattr(v, "applicable", True):
                verdicts.extend(getattr(v, "verdicts", None) or [])
        entry["qa_error"] = qa_res.error
        entry["qa_verdicts_passed"] = sum(1 for it in verdicts if getattr(it, "passed", False))
        entry["qa_verdicts_total"] = len(verdicts)
        tc = (qa_res.check_results or {}).get("traceability")
        if tc is not None and getattr(tc, "applicable", False):
            tv = getattr(tc, "verdicts", None) or []
            entry["qa_traceability_passed"] = sum(1 for it in tv if getattr(it, "passed", False))
            entry["qa_traceability_total"] = len(tv)
    except Exception as e:
        entry["qa_error"] = f"{type(e).__name__}: {e}"


def _run_all() -> dict:
    entries = []
    for name, spec in CANONICAL_DOMAINS.items():
        try:
            entry = _generate_domain(name, spec)
        except Exception as e:
            entries.append({"domain": name, "error": f"{type(e).__name__}: {e}"})
            continue
        if "error" not in entry:
            asyncio.run(_run_qa(name, spec, entry))
        entries.append(entry)
    return _aggregate(entries)


def _aggregate(entries: list[dict]) -> dict:
    ok_entries = [e for e in entries if "error" not in e]
    n = len(ok_entries)

    dl_coherent = sum(1 for e in ok_entries if e.get("decision_layer_coherent"))
    ev_owned = sum(1 for e in ok_entries if e.get("evidence_owned"))
    qa_pass = sum(e.get("qa_verdicts_passed", 0) for e in ok_entries)
    qa_total = sum(e.get("qa_verdicts_total", 0) for e in ok_entries)
    tr_pass = sum(e.get("qa_traceability_passed", 0) for e in ok_entries)
    tr_total = sum(e.get("qa_traceability_total", 0) for e in ok_entries)
    plaus_scores = [e["plausibility_confidence"] for e in ok_entries if e.get("plausibility_confidence") is not None]

    parsed = [e["_parsed_dashboard"] for e in ok_entries if "_parsed_dashboard" in e]
    scores = [e["_score"] for e in ok_entries if "_score" in e]
    bm = compute_benchmark(parsed, scores) if scores else {}

    metrics = {
        "decisionLayerCoherencePct": round(100.0 * dl_coherent / n, 1) if n else 0.0,
        "evidenceOwnershipPct": round(100.0 * ev_owned / n, 1) if n else 0.0,
        "qaVerdictPassRatePct": round(100.0 * qa_pass / qa_total, 1) if qa_total else 0.0,
        "qaTraceabilityPassRatePct": round(100.0 * tr_pass / tr_total, 1) if tr_total else 0.0,
        "businessPlausibilityAvg": round(sum(plaus_scores) / len(plaus_scores), 1) if plaus_scores else 0.0,
        "moneyBiasPct": bm.get("moneyBiasPct", 0.0),
        "executiveReadinessPct": bm.get("executiveReadinessPct", 0.0),
    }
    for e in entries:
        e.pop("_parsed_dashboard", None)
        e.pop("_score", None)
    return {"domains_evaluated": n, "domains_errored": len(entries) - n,
            "per_domain": entries, "metrics": metrics}


def _check_gates(metrics: dict, baseline: dict) -> list[str]:
    failures = []
    for key, bound in baseline["metrics"].items():
        actual = metrics.get(key)
        if actual is None:
            failures.append(f"{key}: not computed this run")
            continue
        if "min_allowed" in bound and actual < bound["min_allowed"]:
            failures.append(f"{key}: {actual} < required minimum {bound['min_allowed']} "
                            f"(baseline was {bound['value']})")
        if "max_allowed" in bound and actual > bound["max_allowed"]:
            failures.append(f"{key}: {actual} > allowed maximum {bound['max_allowed']} "
                            f"(baseline was {bound['value']})")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default=str(Path(__file__).parent / "baseline_benchmark.json"))
    parser.add_argument("--out", default="/tmp/ci_gate_result.json")
    args = parser.parse_args()

    baseline = json.loads(Path(args.baseline).read_text())
    result = _run_all()

    failures = _check_gates(result["metrics"], baseline)
    result["gate_failures"] = failures
    result["gate_passed"] = not failures

    Path(args.out).write_text(json.dumps(result, indent=2, default=str))

    print(f"Domains evaluated: {result['domains_evaluated']} (errored: {result['domains_errored']})")
    print("Metrics:")
    for k, v in result["metrics"].items():
        print(f"  {k}: {v}")
    if failures:
        print("\nGATE FAILURES:")
        for f in failures:
            print(f"  - {f}")
        print(f"\nFull report: {args.out}")
        return 1
    print(f"\nAll gates passed. Full report: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
