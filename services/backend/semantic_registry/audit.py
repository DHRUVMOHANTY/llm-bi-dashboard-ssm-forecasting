"""
Semantic Metric Registry — cross-domain benchmark (Analytics Quality Sprint 1).

Regenerates a real dashboard for every canonical domain (the SAME generation path every
other mission this project has validated against — ``studio_session.create_session`` /
``apply_message``, unmodified) and scans its KPI widgets for the semantic fields Step 6 added
(``semanticType``/``validationState``/``semanticWarning``). Read-only: this script computes
no analytics itself, it only counts what the (now-fixed) KPI widget builder already stamped.

Run:  python semantic_registry/audit.py [--out semantic_benchmark_result.json]

Analytics-decision regression (Executive QA / Business Plausibility / Analytics Evaluation
pass rates) is NOT re-implemented here — ``ci/run_gates.py`` (Phase A) already measures those
exactly; this script is run alongside it, not instead of it. See SEMANTIC_INTEGRITY_BENCHMARK.md
and SPRINT1_REPORT.md for both results together.
"""
from __future__ import annotations

import argparse
import json
import sys

from analytics_evaluation.dashboard_loader import CANONICAL_DOMAINS
from data_connectors.models import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session


def _cfg(spec: dict) -> ConnectionConfig:
    if spec["kind"] == "csv":
        return ConnectionConfig(kind=SourceKind.CSV, file_path=spec["path"], display_name=spec["label"])
    return ConnectionConfig(kind=SourceKind.SQLITE, database=spec["path"], display_name=spec["label"])


def _kpi_widgets(schema: dict) -> list[dict]:
    return [w for w in (schema.get("widgets") or []) if w.get("type") == "kpi"]


_WARNING_LABELS = {
    "impossible_range": "impossible percentage / out-of-range value",
    "incorrect_unit": "incorrect unit",
    "format_mismatch": "formatting error",
}


def _score_widget(w: dict) -> float:
    """A quick per-widget integrity re-derivation from the fields the widget already carries
    (semantic_registry.integrity's own logic, applied to the JSON a real generation produced —
    not a second, independent scoring model)."""
    if w.get("semanticType") in (None, "unknown"):
        correct_type = False
    else:
        correct_type = True
    warning_code = None
    sw = w.get("semanticWarning")
    if sw and w.get("validationState") == "warning":
        # The widget only carries the message, not the code — infer it back from the label
        # table above (the same fixed vocabulary validation.py emits).
        for code, label in _WARNING_LABELS.items():
            if label.split(" / ")[0] in sw.lower() or label in sw.lower():
                warning_code = code
                break
        if warning_code is None:
            warning_code = "impossible_range" if "impossible" in sw.lower() else (
                "incorrect_unit" if "incorrect unit" in sw.lower() else "format_mismatch")
    correct_unit = warning_code != "incorrect_unit"
    valid_range = warning_code != "impossible_range"
    correct_formatting = warning_code != "format_mismatch"
    return sum(25.0 for ok in (correct_unit, correct_type, valid_range, correct_formatting) if ok)


def audit_domain(name: str, spec: dict) -> dict:
    cfg = _cfg(spec)
    entry: dict = {"domain": name}
    try:
        session = create_session(cfg)
        apply_message(session, "build the full package on the key business story")
    except Exception as e:
        entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    dash = session.latest_of_kind("dashboard")
    if dash is None:
        entry["error"] = "no dashboard produced"
        return entry
    schema = session.schemas.get(dash.id) or {}
    widgets = _kpi_widgets(schema)

    metrics: list[dict] = []
    counts = {"impossible_range": 0, "incorrect_unit": 0, "format_mismatch": 0}
    scores: list[float] = []
    for w in widgets:
        metric = w.get("metric") or w.get("title")
        state = w.get("validationState", "unverifiable")
        sw = w.get("semanticWarning")
        score = _score_widget(w)
        scores.append(score)
        metrics.append({
            "metric": metric, "semanticType": w.get("semanticType"), "unit": w.get("unit"),
            "value": (w.get("computedData") or {}).get("value"), "format": w.get("format"),
            "validationState": state, "warning": sw, "integrityScore": score,
        })
        if sw:
            for code, label in _WARNING_LABELS.items():
                key = label.split(" / ")[0]
                if key in sw.lower() or ("impossible" in sw.lower() and code == "impossible_range") \
                        or ("incorrect unit" in sw.lower() and code == "incorrect_unit") \
                        or ("should not use percentage" in sw.lower() and code == "format_mismatch"):
                    counts[code] = counts.get(code, 0) + 1
                    break

    entry["metricCount"] = len(widgets)
    entry["metrics"] = metrics
    entry["impossiblePercentages"] = counts["impossible_range"]
    entry["incorrectUnits"] = counts["incorrect_unit"]
    entry["formattingErrors"] = counts["format_mismatch"]
    entry["domainIntegrityScore"] = round(sum(scores) / len(scores), 1) if scores else 100.0
    return entry


def run_all() -> dict:
    entries = [audit_domain(name, spec) for name, spec in CANONICAL_DOMAINS.items()]
    scored = [e for e in entries if "error" not in e]
    total_metrics = sum(e["metricCount"] for e in scored)
    total_impossible = sum(e["impossiblePercentages"] for e in scored)
    total_incorrect = sum(e["incorrectUnits"] for e in scored)
    total_format = sum(e["formattingErrors"] for e in scored)
    overall_integrity = (round(sum(e["domainIntegrityScore"] for e in scored) / len(scored), 1)
                        if scored else 100.0)
    return {
        "domainsEvaluated": len(entries), "domainsErrored": len(entries) - len(scored),
        "totalMetricsScanned": total_metrics,
        "impossiblePercentages": total_impossible, "incorrectUnits": total_incorrect,
        "formattingErrors": total_format, "overallSemanticIntegrityScore": overall_integrity,
        "domains": entries,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    result = run_all()
    text = json.dumps(result, indent=2, default=str)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"Domains evaluated: {result['domainsEvaluated']} (errored: {result['domainsErrored']})")
    print(f"Metrics scanned: {result['totalMetricsScanned']}")
    print(f"Impossible percentages: {result['impossiblePercentages']}")
    print(f"Incorrect units: {result['incorrectUnits']}")
    print(f"Formatting errors: {result['formattingErrors']}")
    print(f"Overall Semantic Integrity: {result['overallSemanticIntegrityScore']}%")
    if not args.out:
        print(text)


if __name__ == "__main__":
    sys.exit(main())
