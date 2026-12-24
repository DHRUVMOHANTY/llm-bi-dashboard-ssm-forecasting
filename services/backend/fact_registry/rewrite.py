"""
Phase 34.5.2 / 34.5.3 — Surface rewrite engine.

Rewrites a generated surface schema IN PLACE so every number it shows agrees with the
canonical Resolution, BEFORE it renders. Three tiers, in order of safety:

  TIER 1 — structured overwrite   (reliable): KPI changePercent, memo metrics[].change.
  TIER 2 — prose figure rewrite   (reliable): "rose 22.5% YoY" → "declined 3.7% YoY"
                                              (the verb is corrected with the sign).
  TIER 3 — dependent-claim suppress (honest): a sentence whose PREMISE flipped — e.g.
           "double down on the 22.5% gain" when the metric actually declined — is dropped,
           not fabricated into a fake corrected recommendation.

Plus HERO enforcement (34.5.3): a stat slide's headline `change`/`trend` is forced to agree
with the signed figure in its own caption — no more "+60%" headline over a "-60%" caption.

This module rewrites SURFACES (schemas). It does not touch any analytics engine.
"""
from __future__ import annotations

import re

from trust_layer.metric_context_registry import MetricContext

from .resolution import Resolution

_GROWTH_VERBS = ("rose", "grew", "increased", "gained", "climbed", "expanded", "up")
_DECLINE_VERBS = ("declined", "fell", "dropped", "decreased", "slipped", "down")


def _verb_for(value: float) -> str:
    return "grew" if value > 0 else ("declined" if value < 0 else "was unchanged")


def _noun_for(value: float) -> str:
    return "gain" if value > 0 else ("decline" if value < 0 else "change")


# ── tier 1: structured fields ──────────────────────────────────────────────────────

def _rewrite_structured(schema: dict, res: Resolution, changes: list[str]) -> None:
    for m in (schema or {}).get("metrics", []) or []:
        metric = m.get("label") or ""
        canon = res.value_for(metric, MetricContext.YOY)
        if canon is not None and m.get("change") is not None and abs(m["change"] - canon) > 0.5:
            changes.append(f"metric '{metric}' change {m['change']:+.1f}%→{canon:+.1f}%")
            m["change"] = round(canon, 1)
    for w in (schema or {}).get("widgets", []) or []:
        if w.get("type") != "kpi":
            continue
        metric = w.get("metric") or w.get("title") or ""
        is_fc = str(w.get("title", "")).lower().startswith("projected") or w.get("grainLabel")
        ctx = MetricContext.FORECAST_DELTA if is_fc else MetricContext.YOY
        canon = res.value_for(metric, ctx)
        cd = w.get("computedData") or {}
        if canon is not None and cd.get("changePercent") is not None \
                and abs(cd["changePercent"] - canon) > 0.5:
            changes.append(f"kpi '{metric}' change {cd['changePercent']:+.1f}%→{canon:+.1f}%")
            cd["changePercent"] = round(canon, 1)
            if (w.get("comparison") or {}).get("changePercent") is not None:
                w["comparison"]["changePercent"] = round(canon, 1)


# ── tier 2 + 3: prose ──────────────────────────────────────────────────────────────

def _canonical_yoy_metrics(res: Resolution) -> dict[str, float]:
    """metric(lower) → canonical YoY value, for prose correction."""
    return {m: f.value for (m, c), f in res.canonical.items() if c is MetricContext.YOY}


def _rewrite_prose_string(text: str, yoy: dict[str, float], changes: list[str]) -> str:
    if not text or "%" not in text:
        return text
    for metric_lower, cval in yoy.items():
        metric_re = re.escape(metric_lower)
        verb = _verb_for(cval)
        mag = abs(cval)

        # (2) "<metric> rose/declined 22.5% year-over-year"  → corrected verb + magnitude
        pat = re.compile(
            rf"({metric_lower})\s+(?:{'|'.join(_GROWTH_VERBS + _DECLINE_VERBS)})\s+(?:by\s+)?"
            rf"[+-]?\d+(?:\.\d+)?%\s*(year-over-year|yoy|vs\.?\s+prior\s+year)",
            re.IGNORECASE)

        def _fix(m):
            changes.append(f"prose: '{m.group(0)}' → '{m.group(1)} {verb} {mag:.1f}% {m.group(2)}'")
            return f"{m.group(1)} {verb} {mag:.1f}% {m.group(2)}"
        new = pat.sub(_fix, text)
        if new != text:
            text = new

        # (2b) "<metric>'s 22.5% gain"  /  "the 22.5% gain" near the metric
        noun = _noun_for(cval)
        pat2 = re.compile(rf"({metric_lower}'s|the)\s+[+-]?\d+(?:\.\d+)?%\s+(gain|decline|growth|drop)",
                          re.IGNORECASE)
        text = pat2.sub(lambda m: f"{m.group(1)} {mag:.1f}% {noun}", text)

    return text


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _suppress_dependent_claims(text: str, yoy: dict[str, float], changes: list[str]) -> str:
    """(3) Drop a sentence whose premise flipped — a growth/double-down claim on a metric
    whose canonical value is a decline. Suppress rather than fabricate."""
    if not text:
        return text
    declining = {m for m, v in yoy.items() if v < 0}
    if not declining:
        return text
    kept: list[str] = []
    for sent in _SENTENCE_SPLIT.split(text):
        low = sent.lower()
        names_declining_metric = any(m in low for m in declining)
        asserts_growth = ("double down" in low or "capitaliz" in low or "capitalis" in low
                          or any(f" {v} " in f" {low} " for v in _GROWTH_VERBS)
                          or "gain" in low or "momentum now" in low)
        if names_declining_metric and asserts_growth:
            changes.append(f"suppressed claim (premise flipped): '{sent.strip()[:70]}…'")
            continue
        kept.append(sent)
    return " ".join(kept).strip()


def _walk_strings(node, fn):
    """Apply fn to every string in a nested dict/list, in place."""
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str):
                node[k] = fn(v)
            else:
                _walk_strings(v, fn)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str):
                node[i] = fn(v)
            else:
                _walk_strings(v, fn)


def _rewrite_prose(schema: dict, res: Resolution, changes: list[str]) -> None:
    yoy = {m: v for m, v in _canonical_yoy_metrics(res).items()}
    if not yoy:
        return

    def _fn(s: str) -> str:
        s = _rewrite_prose_string(s, yoy, changes)
        s = _suppress_dependent_claims(s, yoy, changes)
        return s
    _walk_strings(schema, _fn)


# ── hero enforcement (34.5.3) ──────────────────────────────────────────────────────

_SIGNED_PCT = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")


def _enforce_hero(schema: dict, res: Resolution, changes: list[str]) -> None:
    """A stat slide's headline change/trend must agree with the signed figure in its caption.
    The caption prose carries the computed sign; the headline must not drop it."""
    slides = (schema or {}).get("slides", [])
    if not isinstance(slides, list):
        return
    for s in slides:
        if not isinstance(s, dict) or s.get("type") != "stat":
            continue
        change = s.get("change")
        context = s.get("context") or ""
        m = _SIGNED_PCT.search(context)
        caption_signed = None
        if m:
            raw = float(m.group(1))
            # caption text like "moved -60.0%": the explicit minus is the sign of record.
            caption_signed = raw if "-" in m.group(1) else (
                -raw if re.search(r"declin|fell|drop|decreas|down|-", context, re.IGNORECASE) else raw)
        if change is not None and caption_signed is not None \
                and (change > 0) != (caption_signed > 0) and caption_signed != 0:
            changes.append(f"hero '{s.get('label','')}' change {change:+.1f}%→{caption_signed:+.1f}% "
                           f"(headline disagreed with caption)")
            s["change"] = round(caption_signed, 1)
            s["trend"] = "positive" if caption_signed > 0 else "negative"
            s["title"] = "The Standout Number" if caption_signed > 0 else "The Number to Watch"


# ── entry point ────────────────────────────────────────────────────────────────────

def rewrite_surface(schema: dict, resolution: Resolution) -> tuple[dict, list[str]]:
    """Rewrite one surface schema in place to agree with the canonical resolution.
    Returns (schema, list-of-changes-made) for the audit trail."""
    changes: list[str] = []
    if not schema:
        return schema, changes
    _rewrite_structured(schema, resolution, changes)
    _rewrite_prose(schema, resolution, changes)
    _enforce_hero(schema, resolution, changes)
    return schema, changes


def rewrite_package(schemas: dict[str, dict], resolution: Resolution) -> dict[str, list[str]]:
    """Rewrite every surface schema in a package. `schemas` maps surface→schema dict.
    Returns surface→changes."""
    out: dict[str, list[str]] = {}
    for surface, schema in schemas.items():
        _, changes = rewrite_surface(schema, resolution)
        out[surface] = changes
    return out
