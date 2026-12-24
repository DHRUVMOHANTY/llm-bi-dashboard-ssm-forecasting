"""
Traceability gate (requirement #6).

Every recommendation, outcome and execution step must trace back to a canonical fact — a metric
the package actually computed and rendered as a KPI. A legacy recommendation that talks about a
metric no surface measures ("Reduce churn …" when churn is nowhere in the data) is unsupported
and is suppressed.

The governed Phase 37/38/39 cards are canonical by construction (they cite the evidence chain),
so they are never touched; this gate only polices the LEGACY recommendation/insight lists.
"""
from __future__ import annotations

import re

# blocks that the legacy engines fill with un-traced prose
_LEGACY_REC_PATHS = ("recommendations",)


def _supported_metrics(schema: dict) -> set[str]:
    """Metric names the surface actually measures — harvested from its KPI tiles."""
    out: set[str] = set()

    def norm(s):
        return re.sub(r"[\s_]+", " ", str(s or "").strip().lower())

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") in ("kpi", "kpiGroup") or "kpis" in node:
                for it in (node.get("kpis") or node.get("items") or []):
                    if isinstance(it, dict) and (it.get("label") or it.get("title")):
                        out.add(norm(it.get("label") or it.get("title")))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return {m for m in out if m}


def _mentions_supported(text: str, supported: set[str]) -> bool:
    low = (text or "").lower()
    return any(m and m in low for m in supported)


def check_traceability(schema: dict, *, headline_metric: str = "") -> dict:
    """Suppress un-traceable legacy recommendation items; stamp a traceability report."""
    if not isinstance(schema, dict):
        return {"checked": 0, "supported": 0, "suppressed": 0}
    supported = _supported_metrics(schema)
    if headline_metric:
        supported.add(re.sub(r"[\s_]+", " ", headline_metric.strip().lower()))
    checked = supported_n = suppressed = 0

    def policed_lists(node):
        if isinstance(node, dict):
            for k, v in list(node.items()):
                if k in _LEGACY_REC_PATHS and isinstance(v, list):
                    yield node, k, v
                else:
                    yield from policed_lists(v)
        elif isinstance(node, list):
            for v in node:
                yield from policed_lists(v)

    for parent, key, lst in list(policed_lists(schema)):
        kept = []
        for it in lst:
            if not isinstance(it, dict):
                kept.append(it); continue
            text = " ".join(str(it.get(f, "")) for f in
                            ("title", "action", "detail", "rationale", "text"))
            checked += 1
            # an item with no metric language at all is generic guidance — allow it;
            # an item that names a metric must name a SUPPORTED one.
            names_a_metric = bool(re.search(r"\b(revenue|sales|profit|margin|growth|customer|"
                                            r"order|units?|freight|value|count|churn|cost)\b",
                                            text, re.I))
            if not names_a_metric or _mentions_supported(text, supported):
                supported_n += 1
                kept.append(it)
            else:
                suppressed += 1
        if len(kept) != len(lst):
            lst[:] = kept

    report = {"checked": checked, "supported": supported_n, "suppressed": suppressed,
              "traceabilityScore": round(100.0 * supported_n / checked) if checked else 100}
    return report
