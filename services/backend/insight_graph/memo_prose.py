"""
Phase 31.2 S6 — Executive Memo prose composer.
Phase 32 — Strategic Intelligence upgrades:
  - Risks section: compound risks appear first (higher strategic score)
  - Drivers section: durability label appended to each driver
  - New section 7: "Decision Required" — every memo ends with a binary decision
  - Executive Summary leads with dependency/compound framing (from summary.py)
Phase 33 — Trust & Data Quality Layer:
  - FactRegistry threads through all sections (no repeated sentences)
  - Recommendations validated before rendering (no circular/contradictory advice)

Turns the InsightGraph into a board-ready briefing. Pure composition over the graph —
no new analytics, no metric dumping, no fabricated urgency.

Phase 32 rule: if evidence does not exist for a section, state the absence.
Never manufacture urgency or generic advice.
"""
from __future__ import annotations

_SECTIONS = [
    "Executive Summary",
    "Key Drivers",
    "Emerging Risks",
    "Growth Opportunities",
    "Forecast Outlook",
    "Strategic Recommendations",
    "Decision Required",          # Phase 32 — always last
]


def compose_memo(graph) -> dict:
    """Return {sections: [{title, paragraphs[]}], wordCount}."""
    if graph is None:
        return {"sections": [], "wordCount": 0}

    # Phase 33.7: one FactRegistry per document — prevents cross-section repetition
    try:
        from trust_layer.fact_registry import FactRegistry
        registry = FactRegistry(suppress_mode="suppress")
    except ImportError:
        registry = None

    # Phase 33.8: validate recommendations before any section reads them
    _recs_raw = list(getattr(graph, "recommendations", None) or [])
    try:
        from trust_layer.recommendation_validator import validate_recommendation_set
        opps = list(getattr(graph, "opportunities", None) or [])
        drivers = list(getattr(graph, "drivers", None) or [])
        _recs_validated, _ = validate_recommendation_set(_recs_raw, opportunities=opps, drivers=drivers)
    except ImportError:
        _recs_validated = _recs_raw

    sections = [
        {"title": "Executive Summary",         "paragraphs": _executive_summary(graph, registry)},
        {"title": "Key Drivers",               "paragraphs": _drivers(graph, registry)},
        {"title": "Emerging Risks",            "paragraphs": _risks(graph, registry)},
        {"title": "Growth Opportunities",      "paragraphs": _opportunities(graph, registry)},
        {"title": "Forecast Outlook",          "paragraphs": _forecast(graph, registry)},
        {"title": "Strategic Recommendations", "paragraphs": _recommendations(graph, registry, _recs_validated)},
        {"title": "Decision Required",         "paragraphs": _decision(graph, registry)},
    ]
    words = sum(len(p.split()) for s in sections for p in s["paragraphs"])
    return {"sections": sections, "wordCount": words}


# ── 1. Executive Summary ──────────────────────────────────────────────────────────

def _executive_summary(graph, registry=None) -> list[str]:
    nar = getattr(graph, "executive_narrative", None)
    paras: list[str] = []
    if nar is not None and getattr(nar, "lead", ""):
        first = nar.lead
        if nar.paragraphs:
            first = f"{first} {nar.paragraphs[0]}"
        paras.append(first)
        paras.extend(nar.paragraphs[1:])
    rels = getattr(graph, "relationships", []) or []
    deps = getattr(graph, "dependencies", []) or []
    if not deps and rels:
        paras.append("Beneath the headline numbers, the relationships between metrics tell the real "
                     f"story. {rels[0].implication}")
    paras = _dedupe(paras)
    if registry is not None:
        paras = registry.register_para(paras, "Executive Summary")
    return paras


# ── 2. Key Drivers ─────────────────────────────────────────────────────────────────

def _drivers(graph, registry=None) -> list[str]:
    drivers = getattr(graph, "drivers", []) or []
    durability = getattr(graph, "driver_durability", []) or []
    dur_map = {d.get("metric"): d for d in durability}

    if not drivers:
        paras = ["Performance over the period was broad-based, with no single segment or lever "
                 "accounting for a disproportionate share of movement. Breadth of this kind signals "
                 "operational stability — no single point of failure — but it also means leadership "
                 "does not yet have a clear, repeatable growth engine to accelerate. The strategic "
                 "priority is to identify which lever is closest to becoming that engine."]
    else:
        paras = ["Performance over the period was shaped by a small number of identifiable forces rather "
                 "than broad, uniform movement."]
        for d in drivers[:3]:
            expl = _s(d, "explanation")
            dur_label = _durability_clause(dur_map.get(_s(d, "metric")))
            paras.append(f"{expl} {_driver_implication(d)}{dur_label}".strip())
        paras = _dedupe(paras)
    if registry is not None:
        paras = registry.register_para(paras, "Key Drivers")
    return paras


def _driver_implication(d) -> str:
    t = _s(d, "type")
    val = _s(d, "dimensionValue") or _s(d, "dimension_value")
    metric = _s(d, "metric") or "performance"
    if t == "concentration":
        return (f"This concentration means the trajectory now depends heavily on {val}; its momentum "
                f"is, in effect, the business's momentum.")
    if t in ("volume", "rate"):
        return (f"Because the movement is driven by {t}, the durability of {metric} hinges on whether "
                f"that {t} effect is repeatable rather than a one-off.")
    return (f"This is a genuine engine of {metric} worth protecting and, where possible, replicating "
            f"across other segments.")


def _durability_clause(dur: dict | None) -> str:
    """Append a durability assessment label to the driver sentence."""
    if dur is None:
        return ""
    label = dur.get("durability", "unknown")
    rationale = dur.get("rationale", "")
    if label == "structural":
        return f" This driver appears structural — repeatable over multiple periods."
    if label == "cyclical":
        return f" This driver is likely cyclical — it repeats on a seasonal or economic cycle."
    if label == "temporary":
        return f" Evidence suggests this driver may be temporary rather than structural: {rationale[:120]}."
    return ""   # unknown — say nothing rather than hedge endlessly


# ── 3. Emerging Risks ──────────────────────────────────────────────────────────────

def _risks(graph, registry=None) -> list[str]:
    risks = getattr(graph, "risks", []) or []
    if not risks:
        paras = ["The data surfaces no concentration, deceleration, or volatility signals of "
                 "sufficient magnitude to threaten the near-term outlook. The absence of a flagged "
                 "risk is itself a data point: it reflects operational breadth and a lack of "
                 "dangerous dependency on any single segment. This position of resilience should be "
                 "actively maintained — not treated as a permanent condition — through disciplined "
                 "monitoring of the leading indicators identified in the Drivers section."]
        if registry is not None:
            paras = registry.register_para(paras, "Emerging Risks")
        return paras

    compounds = [r for r in risks if _s(r, "type") == "compound"]
    base_risks = [r for r in risks if _s(r, "type") != "compound"]
    paras: list[str] = []

    if compounds:
        paras.append("The analysis reveals compound risks — signals that are individually "
                     "concerning but, taken together, represent a structural fragility "
                     "greater than either alone.")
        for cr in compounds[:2]:
            thesis = _s(cr, "thesis") or _s(cr, "impact")
            sev = _s(cr, "severity_label") or "moderate"
            paras.append(f"{thesis} This is a {sev}-severity compound exposure.")

    if base_risks:
        if compounds:
            paras.append("Beyond the compound signals, individual risk factors also warrant monitoring:")
        else:
            paras.append("Several forward-looking risks temper an otherwise constructive picture "
                         "and warrant monitoring before they affect results.")
        for r in base_risks[:3]:
            impact = _s(r, "impact") or _s(r, "title")
            sev = _s(r, "severity") or "moderate"
            tf = _s(r, "timeframe")
            tail = f" This is a {sev}-severity exposure{(' ' + tf) if tf else ''}." if sev else ""
            paras.append(f"{impact}{tail}".strip())

    paras = _dedupe(paras)
    if registry is not None:
        paras = registry.register_para(paras, "Emerging Risks")
    return paras


# ── 4. Growth Opportunities ────────────────────────────────────────────────────────

def _opportunities(graph, registry=None) -> list[str]:
    opps = getattr(graph, "opportunities", []) or []
    if not opps:
        paras = ["The current data does not surface an evidence-backed, high-conviction growth "
                 "opening. Attempting to pursue an opportunity without a clear signal typically "
                 "destroys more value than it creates. The recommended posture is to strengthen "
                 "existing performance drivers, preserve optionality, and establish the monitoring "
                 "conditions that will make the next genuine opportunity visible early."]
    else:
        paras = ["The analysis surfaces concrete, evidence-backed openings rather than generic ambition."]
        for o in opps[:3]:
            title = getattr(o, "title", "")
            rationale = getattr(o, "rationale", "")
            impact = getattr(o, "expected_impact", "")
            paras.append(f"{title}. {rationale} {impact}".strip())
        paras = _dedupe(paras)
    if registry is not None:
        paras = registry.register_para(paras, "Growth Opportunities")
    return paras


# ── 5. Forecast Outlook ────────────────────────────────────────────────────────────

def _forecast(graph, registry=None) -> list[str]:
    fos = getattr(graph, "forecasts", []) or []
    sigs = getattr(graph, "observations", []) or []
    if not fos:
        paras = ["The data history available does not yet meet the threshold required for a "
                 "statistically reliable projection. The prudent position is to treat the "
                 "near-term as directionally open, track the leading indicators identified in "
                 "the Drivers section, and commission a formal projection once the series "
                 "reaches sufficient maturity — typically 12 or more comparable periods."]
        if registry is not None:
            paras = registry.register_para(paras, "Forecast Outlook")
        return paras
    fo = fos[0]
    statement = _s(fo, "statement")
    conf = _s(fo, "confidenceLabel") or "moderate"
    why = ""
    lead = next((s for s in sigs if getattr(s, "forecast_growth", None) is not None), None)
    if lead is not None:
        mo = getattr(lead, "momentum", None)
        if mo == "accelerating":
            why = ("The projection reflects momentum that is building rather than fading, "
                   "which gives the forward path credibility.")
        elif mo == "slowing":
            why = ("The projection should be read with caution: realised momentum is slowing "
                   "even as the model points higher.")
        else:
            why = ("The projection extends a steady recent trajectory rather than assuming "
                   "a step-change.")
    scen = _s(fo, "scenarioRange")
    scen_txt = (scen.get("text") if isinstance(scen, dict) else None) if scen else None
    para = " ".join(p for p in [statement, why, scen_txt,
                                f"Confidence in this outlook is {conf}."] if p)
    paras = [para] if para else []
    if registry is not None:
        paras = registry.register_para(paras, "Forecast Outlook")
    return paras


# ── 6. Strategic Recommendations ───────────────────────────────────────────────────

def _recommendations(graph, registry=None, validated_recs=None) -> list[str]:
    # Use pre-validated recs if provided (Phase 33.8), else fall back to raw graph recs
    recs = validated_recs if validated_recs is not None else (getattr(graph, "recommendations", []) or [])
    if not recs:
        paras = ["The evidence does not yet cross the threshold required to justify a major "
                 "strategic reallocation. Premature intervention on ambiguous signals tends to "
                 "introduce disruption without proportionate return. Leadership should protect "
                 "the existing performance base, maintain the risk monitoring discipline outlined "
                 "above, and revisit the strategic agenda once the data produces a clearer signal."]
        if registry is not None:
            paras = registry.register_para(paras, "Strategic Recommendations")
        return paras
    paras = ["The following actions follow directly from the drivers, risks, and forecast above — "
             "each is grounded in observed evidence, not generic best practice."]
    for r in recs[:4]:
        action = _s(r, "action")
        rationale = _s(r, "rationale")
        cite = _citation(r)
        paras.append(f"{action} {rationale}{cite}".strip())
    paras = _dedupe(paras)
    if registry is not None:
        paras = registry.register_para(paras, "Strategic Recommendations")
    return paras


def _citation(r) -> str:
    drivers = _list(r, "supportingDrivers")
    risks = _list(r, "supportingRisks")
    fcasts = _list(r, "supportingForecasts")
    bits = []
    if drivers:
        bits.append("the underlying drivers")
    if risks:
        bits.append(f"the risk it addresses ({risks[0]})")
    if fcasts:
        bits.append("the forecast outlook")
    if not bits:
        return ""
    return " This recommendation is anchored in " + _join(bits) + "."


# ── 7. Decision Required (Phase 32) ────────────────────────────────────────────────

def _decision(graph, registry=None) -> list[str]:
    """
    Every memo ends with a Decision Required block.

    Reads graph.decision (a DecisionRequired.to_dict() dict).
    If no decision was computed (empty graph), returns an honest absence statement.
    """
    dec = getattr(graph, "decision", None)
    if dec is None:
        return ["The available evidence does not yet support framing a material strategic decision. "
                "Leadership should maintain the current course, intensify monitoring of the leading "
                "indicators identified above, and reconvene this decision once the data produces "
                "a signal strong enough to distinguish between the available options with confidence."]

    summary = dec.get("summary", "")
    option_a = dec.get("optionA", "")
    option_b = dec.get("optionB", "")
    favors = dec.get("evidenceFavors", "insufficient_evidence")
    reason = dec.get("reason", "")
    chain = dec.get("evidenceChain", []) or []

    paras: list[str] = []
    if summary:
        paras.append(f"Current evidence indicates: {summary}")

    if option_a and option_b:
        paras.append("Two strategic paths are available to leadership:")
        paras.append(f"Option A: {option_a}")
        paras.append(f"Option B: {option_b}")

    if favors == "insufficient_evidence":
        paras.append("Current evidence does not conclusively favour either option. Leadership "
                     "judgement and contextual knowledge are required to resolve this decision.")
    elif favors == "option_a":
        paras.append(f"Current evidence favours Option A. Reason: {reason}")
    elif favors == "option_b":
        paras.append(f"Current evidence favours Option B. Reason: {reason}")

    if chain:
        evidence_list = "; ".join(c for c in chain if c)
        if evidence_list:
            paras.append(f"Evidence chain: {evidence_list}")

    paras = _dedupe(paras) if paras else [
        "A binary decision cannot be framed on the available evidence. The recommended "
        "posture is to continue monitoring the key drivers and return to this section "
        "once the data produces a signal clear enough to support a considered choice."
    ]
    if registry is not None:
        paras = registry.register_para(paras, "Decision Required")
    return paras


# ── helpers ──────────────────────────────────────────────────────────────────────

def _s(obj, attr) -> str:
    if isinstance(obj, dict):
        v = obj.get(attr)
    else:
        v = getattr(obj, attr, None)
    return str(v).strip() if v not in (None, "") else ""


def _list(obj, attr) -> list:
    v = obj.get(attr) if isinstance(obj, dict) else getattr(obj, attr, None)
    return list(v) if v else []


def _join(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _dedupe(paras: list[str]) -> list[str]:
    seen, out = set(), []
    for p in paras:
        key = p.strip().lower()[:80]
        if p.strip() and key not in seen:
            seen.add(key)
            out.append(p.strip())
    return out
