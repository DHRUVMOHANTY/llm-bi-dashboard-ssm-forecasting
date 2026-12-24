"""
Phase 31 S5 — Executive Summary (meaning-first).
Phase 32 — Dependency-led and compound-risk-led framing.

Builds an Observation → Driver → Implication → Action narrative from the graph. Never opens with
a KPI value; leads with what it MEANS.

Phase 32 upgrade:
  If compound risks exist → open with structural fragility framing.
  If dependencies exist (no compound) → open with dependency framing.
  If neither → fall back to archetype-based lead (Phase 31 behaviour unchanged).

On a flat business it reports stability honestly with no fabricated urgency.
"""
from __future__ import annotations

from .models import ExecutiveNarrative

_ARCHETYPE_LEAD = {
    "growth_story": "Performance is strengthening, but the shape of that growth is what matters.",
    "risk_alert": "Performance is under pressure and needs leadership attention.",
    "turnaround": "The picture is mixed — real strength and real weakness coexist.",
    "opportunity": "Performance is stable, with an exploitable opening emerging in the data.",
    "steady_state": "Performance remains broadly stable.",
}


def build_executive_narrative(*, signals, relationships, drivers, risks, opportunities,
                              recommendations, forecasts, archetype,
                              dependencies=None, compound_risks=None) -> ExecutiveNarrative:
    """
    Build a meaning-first executive narrative.

    Phase 32 parameters
    -------------------
    dependencies   : list[dict] — Dependency.to_dict() objects (from strategic layer)
    compound_risks : list[dict] — CompoundRisk.to_dict() objects (from strategic layer)
    """
    nothing_material = not drivers and not risks and not recommendations
    deps = dependencies or []
    compounds = compound_risks or []

    # ── Phase 32: Choose the lead based on what matters most ──────────────────────
    lead = _strategic_lead(archetype, deps, compounds)

    paras: list[str] = []

    # 1 — Implication-first framing (Phase 32): compound/dependency before observation
    if compounds:
        # Lead with the structural fragility, not the surface metric
        top_compound = compounds[0]
        thesis = _cg(top_compound, "thesis") or _cg(top_compound, "impact") or ""
        if thesis:
            paras.append(thesis)
        # Then explain what the data shows
        top_sig = signals[0] if signals else None
        if top_sig:
            paras.append(f"Beneath this structural risk: {top_sig.behavior}")
    elif deps:
        # Lead with the dependency observation, then explain performance
        top_dep = deps[0]
        metric = top_dep.get("metric", "Performance")
        driver = top_dep.get("driver", "a key factor")
        kind = top_dep.get("kind", "dimension")
        strength_pct = int(top_dep.get("strength", 0.6) * 100)
        dep_lead = _dependency_sentence(metric, driver, kind, strength_pct)
        paras.append(dep_lead)
        top_sig = signals[0] if signals else None
        if top_sig and relationships:
            paras.append(relationships[0].implication)
    else:
        # Phase 31 behaviour — observation-led (no strategic signals)
        top_sig = signals[0] if signals else None
        obs = top_sig.behavior if top_sig else "The business is holding broadly flat."
        if relationships:
            obs = f"{obs} {relationships[0].implication}"
        paras.append(obs)

    # 2 — Driver: why it is happening (preserved from Phase 31)
    if drivers and not compounds:
        # If compound risk is present the driver explanation is implicit in the thesis
        paras.append(_text(drivers[0], "explanation"))
    elif not compounds:
        top_sig = signals[0] if signals else None
        if top_sig is not None and top_sig.momentum in ("slowing", "accelerating"):
            paras.append(f"The change is driven by {top_sig.metric} momentum "
                         f"{'fading' if top_sig.momentum == 'slowing' else 'building'} "
                         f"relative to recent periods.")

    # 3 — Implication: the forward risk / outlook
    fo = forecasts[0] if forecasts else None
    # Use the highest-priority risk (compound risks are already merged into `risks` sorted by score)
    top_risk = _top_non_compound_risk(risks) if compounds else (risks[0] if risks else None)
    if top_risk:
        impl = _text(top_risk, "impact")
        if fo and fo.get("statement"):
            impl = f"{impl} At the same time, {fo['statement'][0].lower()}{fo['statement'][1:]}"
        if impl:
            paras.append(impl)
    elif fo and fo.get("statement"):
        paras.append(f"Looking forward, {fo['statement'][0].lower()}{fo['statement'][1:]}")

    # 4 — Action: grounded in the above (preserved from Phase 31)
    if recommendations:
        paras.append(f"Leadership should {_lower_first(_text(recommendations[0], 'action'))}")
    elif opportunities:
        paras.append(f"The clearest opening is to {_lower_first(opportunities[0].title)}.")
    elif nothing_material and not deps and not compounds:
        paras.append("No material drivers, risks, or actions are evident; the priority is to hold "
                     "course and watch for the first signs of change.")

    return ExecutiveNarrative(lead=lead, paragraphs=[p.strip() for p in paras if p and p.strip()])


# ── Lead generators ────────────────────────────────────────────────────────────────

def _strategic_lead(archetype: str, deps: list[dict], compounds: list[dict]) -> str:
    """
    Phase 32 upgrade: choose the opening lead sentence based on strategic signals.

    Priority:
      1. Compound risk exists → structural fragility framing
      2. Strong dependency exists (strength > 0.6) → dependency framing
      3. Fall back to archetype-based lead (Phase 31)
    """
    if compounds:
        metric = _cg(compounds[0], "metric") or "the business"
        driver = _cg(compounds[0], "dependencyDriver") or _cg(compounds[0], "dependency_driver") or "a key driver"
        return (f"The business is becoming structurally dependent on a small number of performance "
                f"drivers, and the durability of those drivers is now in question.")

    if deps:
        strong_dep = next((d for d in deps if d.get("strength", 0) > 0.6), None)
        if strong_dep:
            metric = strong_dep.get("metric", "Performance")
            driver = strong_dep.get("driver", "a dominant factor")
            kind = strong_dep.get("kind", "dimension")
            return _dependency_lead(metric, driver, kind)

    return _ARCHETYPE_LEAD.get(archetype or "steady_state", _ARCHETYPE_LEAD["steady_state"])


def _dependency_lead(metric: str, driver: str, kind: str) -> str:
    if kind == "volume":
        return (f"{metric} growth is contingent on volume — a lever that can shift quickly "
                f"and provides no natural hedge if demand softens.")
    if kind == "rate":
        return (f"{metric} is being carried by rate effects whose sustainability depends on "
                f"pricing decisions not visible in the current data.")
    if kind == "cross_metric":
        return (f"The relationship between key metrics reveals a structural dependency: "
                f"performance in one area is financing, or being obscured by, movement in another.")
    # dimension dependency
    return (f"{metric} performance is disproportionately reliant on {driver}. "
            f"This concentration is a structural fragility, not just a current observation.")


def _dependency_sentence(metric: str, driver: str, kind: str, strength_pct: int) -> str:
    if kind in ("volume", "rate"):
        return (f"{metric} growth is driven {strength_pct}% by a single operational lever ({driver}). "
                f"This makes future performance highly sensitive to that one factor's continuation.")
    if kind == "cross_metric":
        return (f"The metrics reveal a structural dependency: {metric} and {driver} are moving "
                f"in ways that mask risk in one while the other grows.")
    return (f"Approximately {strength_pct}% of {metric} movement is attributable to {driver}. "
            f"This concentration means business trajectory is, in effect, {driver}'s trajectory.")


def _top_non_compound_risk(risks: list[dict]) -> dict | None:
    for r in risks:
        if _g(r, "type") != "compound":
            return r
    return None


# ── Helpers ────────────────────────────────────────────────────────────────────────

def _text(obj, attr) -> str:
    if isinstance(obj, dict):
        return obj.get(attr, "") or ""
    return getattr(obj, attr, "") or ""


def _lower_first(s: str) -> str:
    s = (s or "").strip()
    return (s[0].lower() + s[1:]) if s else s


def _cg(d: dict, attr: str) -> str:
    return str(d.get(attr) or "")


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)


def _text(obj, attr) -> str:
    if isinstance(obj, dict):
        return obj.get(attr, "") or ""
    return getattr(obj, attr, "") or ""


def _lower_first(s: str) -> str:
    s = (s or "").strip()
    return (s[0].lower() + s[1:]) if s else s
