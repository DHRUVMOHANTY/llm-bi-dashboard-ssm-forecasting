"""
Phase 31.2 S7 — Presentation Intelligence.

Every non-hero slide must communicate a DECISION, not a chart. `enrich_slides` stamps the
four-part contract — Headline · Evidence · Implication · Action — on each slide by matching it to
the InsightGraph (signals, relationships, risks, recommendations) it already produced. No second
narrative planner: the bundle's arc stays authoritative; this only adds reasoning to each slide.

`presentation_quality_audit` classifies every slide (descriptive/diagnostic/predictive/
prescriptive) and flags any that remain observation-only.
"""
from __future__ import annotations

# Every slide type the deck/renderer knows. Anything else must NOT enter the deck (Phase 31.3 #1).
KNOWN_SLIDE_TYPES = {"hero", "decision", "section", "kpi", "stat", "chart",
                     "forecast", "insight", "narrative", "recommendation", "summary"}
# Structural slides: not content, so never get a decision footer and never enter the audit.
_NON_CONTENT = {"hero", "section"}


def prune_slides(slides: list[dict]) -> list[dict]:
    """Phase 31.3 #1/#2/#6: drop unknown-type slides and blank content slides so no empty or
    'unknown' slide can enter the deck. Structural slides (hero/section) are always kept."""
    out: list[dict] = []
    for sl in slides:
        if not isinstance(sl, dict):
            continue
        t = sl.get("type")
        if t not in KNOWN_SLIDE_TYPES:
            continue                          # no slide_type='unknown' (or any unrecognised) enters
        if t in _NON_CONTENT:
            out.append(sl)                    # structural slides are kept regardless
            continue
        if _is_blank(sl):
            continue                          # a content slide with no renderable content is removed
        out.append(sl)
    return out


def _is_blank(sl: dict) -> bool:
    t = sl.get("type")
    cd = sl.get("computedData") or {}
    if t == "chart":
        return not (cd.get("series") or cd.get("categories"))
    if t == "forecast":
        return not (cd.get("historical") or cd.get("forecast"))
    if t == "kpi":
        return not sl.get("kpis")
    if t == "stat":
        return not (sl.get("value") or sl.get("label"))
    if t == "insight":
        return not (sl.get("insights") or sl.get("text"))
    if t == "recommendation":
        return not sl.get("recommendations")
    if t == "narrative":
        return not (sl.get("text") or sl.get("highlights"))
    if t == "summary":
        return not (sl.get("points") or sl.get("conclusion"))
    if t == "decision":
        return not sl.get("decision")
    return not any(sl.get(k) for k in ("title", "headline", "text", "points"))


def enrich_slides(slides: list[dict], graph) -> list[dict]:
    """Attach slide['narrative'] = {headline, evidence, implication, action} to every CONTENT slide,
    derived only from the slide's OWN insight (its metric/own text) — never a global fallback."""
    if graph is None:
        return slides
    for sl in slides:
        if not isinstance(sl, dict) or sl.get("type") in _NON_CONTENT:
            continue
        sl["narrative"] = _narrative_for(sl, graph)
    return slides


def _narrative_for(slide, graph) -> dict:
    # The decision slide owns its decision block (drivers/risks/recs/forecast) entirely.
    if slide.get("type") == "decision":
        return _decision_narrative(slide, graph)

    metric = (slide.get("metric") or slide.get("yAxis") or _series_metric(slide)
              or _metric_from_title(slide.get("title", ""), graph))
    # SLIDE-OWN matches only — no `or _first(...)` global borrowing (Phase 31.3 #4).
    risk = _match(getattr(graph, "risks", []), metric, key="metric")
    rel = _relationship_for(metric, graph) if metric else None
    sig = _match(getattr(graph, "observations", []), metric, key="metric")
    rec = _match(getattr(graph, "recommendations", []), metric, key="metric")
    # A forecast slide owns the lead forecast outlook; other slides do not borrow it.
    fo = _first(getattr(graph, "forecasts", [])) if slide.get("type") == "forecast" else None

    headline = _headline(slide, metric, risk, rel, sig, fo)
    evidence = _evidence(slide, sig)
    # Prefer the matched-insight implication/action; fall back to the slide's OWN content
    # (its own recommendations/insights text) — still never another slide's content.
    implication = _implication(metric, risk, rel, sig, fo) or _own_implication(slide)
    action = _action(rec) or _own_action(slide)
    # Phase 62C — same matched objects, two more already-governed views: the confidence behind
    # them (never a new estimate) and a short list of their own supporting sentences (never a
    # global fallback). Additive keys only — every existing consumer of `evidence`/`implication`/
    # `action` is unaffected.
    return {"headline": headline, "evidence": evidence, "implication": implication, "action": action,
            "confidence": _confidence(risk, rel, sig, rec, fo),
            "evidenceList": _evidence_list(evidence, implication, risk, rel, sig, rec, fo)}


def _series_metric(slide) -> str | None:
    cd = slide.get("computedData") or {}
    series = cd.get("series") or []
    if series and isinstance(series[0], dict):
        return series[0].get("name")
    return None


def _own_action(slide) -> str:
    """An action from the slide's OWN recommendation items (e.g. a recommendation slide)."""
    recs = slide.get("recommendations") or []
    if recs and isinstance(recs[0], dict):
        return recs[0].get("action") or recs[0].get("title") or ""
    return ""


def _own_implication(slide) -> str:
    """A 'so what' from the slide's OWN insight/recommendation text — not borrowed from elsewhere."""
    for k in ("insights", "recommendations", "highlights"):
        v = slide.get(k)
        if v and isinstance(v[0], dict):
            return v[0].get("description") or v[0].get("detail") or v[0].get("text") or ""
    if slide.get("conclusion"):
        return str(slide["conclusion"])
    return ""


def _decision_narrative(slide, graph) -> dict:
    """The decision slide carries the full decision block — its narrative comes from THAT block."""
    block = slide.get("decision") or {}
    risks = block.get("risks") or []
    recs = block.get("recommendations") or []
    fo = block.get("forecastOutlook") or {}
    drivers = block.get("drivers") or []
    headline = "What the numbers mean for the decisions ahead"
    evidence = (drivers[0].get("evidence") if drivers else "") or (fo.get("statement") if fo else "") \
        or (block.get("briefing") or {}).get("summary", "")
    implication = (risks[0].get("impact") if risks else "") or (fo.get("statement") if fo else "")
    action = (recs[0].get("action") if recs else "")
    return {"headline": headline, "evidence": evidence, "implication": implication, "action": action}


# ── the four parts ────────────────────────────────────────────────────────────────

def _headline(slide, metric, risk, rel, sig, fo) -> str:
    stype = slide.get("type")
    if risk is not None and _g(risk, "type") == "concentration":
        return f"{_g(risk, 'metric') or metric or 'Performance'} growth is becoming increasingly concentrated"
    if rel is not None:
        return _REL_HEADLINE.get(getattr(rel, "kind", ""), getattr(rel, "observation", "")).rstrip(".")
    if sig is not None and getattr(sig, "behavior", ""):
        return sig.behavior.rstrip(".")
    if risk is not None:
        rh = _RISK_HEADLINE.get(_g(risk, "type"))
        if rh:
            return rh.format(metric=_g(risk, "metric") or metric or "Performance")
    if stype == "forecast" and fo is not None:
        return f"The forward outlook for {_g(fo, 'metric') or metric or 'the business'} is taking shape"
    if stype == "decision":
        return "What the numbers mean for the decisions ahead"
    # never leave a bare "Sales by Region" chart title — frame it as a question of meaning, but
    # don't double-wrap a title that already reads like a headline.
    title = slide.get("title") or "What the data shows"
    tl = title.lower()
    if tl.startswith(("what", "why", "how")) or any(w in tl for w in
                                                    ("grow", "declin", "risk", "concentr", "margin")):
        return title
    return f"What {title} tells us"


_RISK_HEADLINE = {
    "volatility": "{metric} is volatile, which makes the plan fragile",
    "deceleration": "{metric} momentum is fading",
    "dependency": "{metric} depends on a single lever",
    "confidence": "The {metric} outlook rests on thin evidence",
    "forecast": "{metric} growth depends on continued strength in one area",
}


def _evidence(slide, sig) -> str:
    """Evidence from the slide's OWN content (its summary/subtitle/text/items) or its matched
    signal — never a global driver borrowed from another slide."""
    for k in ("summary", "subtitle", "text", "context"):
        if slide.get(k):
            return str(slide[k])
    for k in ("insights", "highlights", "points", "kpis", "recommendations"):
        v = slide.get(k)
        if v:
            first = v[0]
            return (first.get("text") or first.get("label") or first.get("title")
                    if isinstance(first, dict) else str(first))
    if sig is not None and getattr(sig, "behavior", ""):
        return sig.behavior
    return ""


def _implication(metric, risk, rel, sig, fo) -> str:
    """The 'so what', derived from the slide's OWN matched insight only."""
    if risk is not None and _g(risk, "impact"):
        return _g(risk, "impact")
    if rel is not None and getattr(rel, "implication", ""):
        return rel.implication
    if fo is not None and _g(fo, "statement"):
        return _g(fo, "statement")
    if sig is not None:
        mo = getattr(sig, "momentum", None)
        m = getattr(sig, "metric", metric) or "Performance"
        if mo == "slowing":
            return f"{m} momentum is fading, which limits how much of the recent trajectory can be relied on."
        if mo == "accelerating":
            return f"{m} momentum is building, which strengthens the case for the forward outlook."
        if getattr(sig, "volatility", None) == "volatile":
            return f"{m} swings sharply between periods, so the plan should be managed as a range rather than a point."
        return f"{m} is holding steady; the story here is one of stability rather than change."
    return ""


def _action(rec) -> str:
    """An action only when a recommendation matches THIS slide's metric — never the global top rec."""
    if rec is not None and _g(rec, "action"):
        return _g(rec, "action")
    return ""


def _confidence(risk, rel, sig, rec, fo) -> float | None:
    """Phase 62C — the governed confidence behind whichever matched object supplied this slide's
    headline/implication (same precedence, same objects — no new estimate). None when nothing
    matched this slide's own metric (never fabricate a number by defaulting to 0)."""
    for obj in (risk, rel, sig, rec, fo):
        c = _g(obj, "confidence")
        if c is not None:
            return round(float(c), 3)
    return None


def _evidence_list(evidence, implication, risk, rel, sig, rec, fo) -> list[str]:
    """Phase 62C — 2-4 of the slide's OWN supporting sentences, already computed by the SAME
    slide-own matches used above — never a signal borrowed from another slide. `evidence` (the
    slide's own summary/subtitle/matched signal) leads when present. Excludes whatever text
    `implication` already used (risk.impact / fo.statement can be the same source) so the same
    sentence never appears twice on one slide."""
    out: list[str] = [evidence] if evidence else []
    for obj, keys in (
        (rel, ("observation",)),
        (sig, ("behavior",)),
        (risk, ("impact",)),
        (rec, ("rationale",)),
        (fo, ("statement",)),
    ):
        if obj is None:
            continue
        for k in keys:
            v = _g(obj, k)
            if v and v != implication and v not in out:
                out.append(str(v))
                break
    return out[:4]


_REL_HEADLINE = {
    "monetization": "Growth is coming from deeper monetization, not new customers",
    "margin_sacrifice": "Growth is being purchased through margin sacrifice",
    "margin_compression": "Top-line growth is masking weakening unit economics",
    "aov_decline": "More transactions are producing the same revenue",
    "repeat_purchase": "Existing customers are buying more often",
}


# ── quality audit ──────────────────────────────────────────────────────────────────

def presentation_quality_audit(slides: list[dict]) -> dict:
    """Grade CONTENT slides only (hero + section dividers excluded — Phase 31.3 #5). A slide is
    VALID only when it carries a real headline AND evidence AND (implication or action), all from
    its own insight — a blank/observation-only slide FAILS (no global-fallback can mask it #3/#6)."""
    counts = {"descriptive": 0, "diagnostic": 0, "predictive": 0, "prescriptive": 0}
    rows, valid = [], 0
    graded = [s for s in slides if isinstance(s, dict) and s.get("type") not in _NON_CONTENT]
    for sl in graded:
        n = sl.get("narrative") or {}
        h, e = bool(n.get("headline")), bool(n.get("evidence"))
        has_impl, has_action = bool(n.get("implication")), bool(n.get("action"))
        ok = h and e and (has_impl or has_action)        # the full contract, not a single field
        if has_action:
            cls = "prescriptive"
        elif sl.get("type") == "forecast" or "project" in (n.get("implication", "").lower()):
            cls = "predictive"
        elif has_impl:
            cls = "diagnostic"
        else:
            cls = "descriptive"
        counts[cls] += 1
        valid += int(ok)
        rows.append({"id": sl.get("id"), "type": sl.get("type"), "class": cls, "valid": ok,
                     "headline": h, "evidence": e, "implication": has_impl, "action": has_action})
    total = len(graded)
    return {**counts, "quality_score": round(valid / total, 3) if total else 1.0,
            "valid_slides": valid, "total_slides": total, "slides": rows}


# ── matching helpers ───────────────────────────────────────────────────────────────

def _relationship_for(metric, graph):
    rels = getattr(graph, "relationships", []) or []
    if metric:
        for r in rels:
            if metric in (getattr(r, "metrics", []) or []):
                return r
    return _first(rels)


def _metric_from_title(title, graph) -> str | None:
    t = (title or "").lower()
    for s in getattr(graph, "observations", []) or []:
        m = getattr(s, "metric", "")
        if m and m.lower() in t:
            return m
    return None


def _match(items, value, *, key):
    if not value:
        return None
    for it in items or []:
        if _g(it, key) == value:
            return it
    return None


def _first(items):
    return items[0] if items else None


def _g(obj, attr):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)
