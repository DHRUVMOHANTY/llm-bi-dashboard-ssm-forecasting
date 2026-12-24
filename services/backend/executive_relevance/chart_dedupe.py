"""
Phase 36.5.4 — Chart deduplication.

Two charts are duplicates when they make the same point about the same metric: same metric,
same message/conclusion. "Revenue Trend" and "Revenue Trend Again" → keep the higher-value
one. A trend and a forecast of the same metric are NOT duplicates (different conclusion).
"""
from __future__ import annotations

import re


def _metric_of(slide: dict) -> str:
    m = slide.get("metric")
    if m:
        return re.sub(r"[\s_]+", " ", str(m).strip().lower())
    title = str(slide.get("title", "")).lower()
    # strip the chart-kind words to get the metric
    return re.sub(r"\b(analysis|trend|chart|overview|forecast|summary|by .*)\b", "", title).strip()


def _conclusion(slide: dict) -> str:
    """A coarse signature of the slide's message — its so-what, normalized."""
    text = str(slide.get("text", "") or slide.get("subtitle", "")).lower()
    m = re.search(r"so what\s*[—:-]\s*(.*?)(?:action|$)", text)
    sig = (m.group(1) if m else text)[:80]
    return re.sub(r"[^a-z0-9 ]+", "", sig).strip()


def _kind(slide: dict) -> str:
    t = str(slide.get("type", "")).lower()
    if t == "forecast":
        return "forecast"
    title = str(slide.get("title", "")).lower()
    return "forecast" if "forecast" in title else "trend"


def dedupe_charts(slides: list[dict], score_fn=None) -> tuple[list[dict], list[str]]:
    """Return (kept_slides, removed_titles). Keeps the highest-value chart per
    (metric, kind, conclusion). `score_fn(slide)->float` ranks survivors; default = order."""
    removed: list[str] = []
    best: dict[tuple, tuple[int, float, dict]] = {}
    chart_idx = []
    for i, s in enumerate(slides):
        if not isinstance(s, dict) or s.get("type") not in ("chart", "forecast"):
            continue
        key = (_metric_of(s), _kind(s), _conclusion(s))
        val = score_fn(s) if score_fn else (len(slides) - i) / len(slides)
        chart_idx.append(i)
        cur = best.get(key)
        if cur is None or val > cur[1]:
            if cur is not None:
                removed.append(str(cur[2].get("title", "")))
            best[key] = (i, val, s)
        else:
            removed.append(str(s.get("title", "")))
    keep_charts = {id(v[2]) for v in best.values()}
    out = [s for i, s in enumerate(slides)
           if (i not in chart_idx) or id(s) in keep_charts]
    return out, removed
