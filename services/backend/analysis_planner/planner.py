"""
Phase 27 S1 — the Analysis Planner.

`build_analysis_plan(prompt, bundle, model)` is the deterministic reasoning step that
makes the platform behave like an analyst: it reads the prompt's intent, the evidence
already in the AnalyticsBundle, and what the SemanticModel can answer, then emits an
`AnalysisPlan` — an objective, prioritized business questions, hypotheses scored against
the findings, evidence requirements, and ordered investigation paths.

It computes NOTHING analytical of its own. Findings, forecasts, and insights come from the
bundle (Phases 20–26); model capability comes from the SemanticModel + optional
MetricRanking. The planner only *reasons over* them. This is the single investigation
brain every surface will consult before generating a chart (Slices 3–7 build on it).

Reuse, not duplication:
  - prompt themes        → dashboard_intelligence.parse_dashboard_intent (Phase 22.5)
  - measure importance   → metric_intelligence.MetricRanking (Phase 22)
  - findings / forecasts → enterprise_narrative.AnalyticsBundle (Phase 26)
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from dashboard_intelligence.intent import parse_dashboard_intent
from dashboard_intelligence.models import DashboardTheme

from .briefing import build_briefing
from .controls import _OPERATIONS_ALIASES, resolve_emphasis
from .models import (
    AnalysisObjective,
    AnalysisPlan,
    BusinessQuestion,
    EvidenceRequirement,
    Hypothesis,
    InvestigationPath,
)
from .prioritization import prioritize_insights
from .question_library import QuestionTemplate, all_templates, templates_for
from .recommendation import build_recommendations
from .visual_matching import assign_charts

# Human labels for themes (for objective statements & path titles).
_THEME_LABEL: dict[str, str] = {
    "revenue": "revenue", "growth": "growth", "profitability": "profitability",
    "customer": "customer", "product": "product", "inventory": "inventory",
    "forecast": "the forecast outlook", "risk": "downside risk",
    "opportunity": "growth opportunities",
}


# ── Model capability snapshot ─────────────────────────────────────────────────

@dataclass
class _Caps:
    has_measure: bool
    has_time: bool
    has_dim: bool
    has_geo: bool
    has_count: bool
    forecastable: bool
    headline_measure: str | None
    count_measure: str | None
    best_dim: str | None
    geo_dim: str | None


def _capabilities(model, ranking) -> _Caps:
    """What the SemanticModel can actually answer — the answerability gate's inputs."""
    measures = list(getattr(model, "all_measures", lambda: [])())
    dims = list(getattr(model, "all_dimensions", lambda: [])())
    time_dims = list(getattr(model, "all_time_dimensions", lambda: [])())

    # Sliceable dimensions: categorical / geographic, not high-cardinality identifiers.
    sliceable = [d for d in dims
                 if getattr(d, "kind", "") in ("categorical", "geographic")
                 and not getattr(d, "is_high_cardinality", False)]
    geo = [d for d in sliceable if getattr(d, "kind", "") == "geographic"]

    # Strategic headline measure: top tier-1 by importance if a ranking exists, else the
    # first additive/derived currency measure, else any measure.
    headline = _headline_measure(measures, ranking)
    count = _count_measure(measures, ranking)

    # best slicing dim: lowest cardinality first (most legible), stable by name.
    def _card(d):
        c = getattr(d, "cardinality", None)
        return (c if c is not None else 9_999, getattr(d, "name", ""))
    best_dim = sorted(sliceable, key=_card)[0].name if sliceable else None
    geo_dim = sorted(geo, key=_card)[0].name if geo else None

    has_measure = headline is not None
    has_time = bool(time_dims)
    return _Caps(
        has_measure=has_measure,
        has_time=has_time,
        has_dim=bool(sliceable),
        has_geo=bool(geo),
        has_count=count is not None,
        forecastable=has_time and has_measure,
        headline_measure=headline,
        count_measure=count,
        best_dim=best_dim,
        geo_dim=geo_dim,
    )


def _mtype(m) -> str:
    """Normalize a measure's metric_type to its lowercase value ('additive', 'derived', …),
    robust to both raw strings (test fakes) and MetricType enums (real models)."""
    mt = getattr(m, "metric_type", "")
    return str(getattr(mt, "value", mt)).lower()


def _headline_measure(measures, ranking) -> str | None:
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
        names = ranking.ranked_names()
        if names:
            return names[0]
    # No ranking → prefer additive/derived currency, else any additive, else first.
    currency = [m for m in measures
                if getattr(m, "format_hint", "") == "currency"
                and _mtype(m) in ("additive", "derived")]
    if currency:
        return currency[0].name
    additive = [m for m in measures if _mtype(m) in ("additive", "derived", "semi_additive")]
    if additive:
        return additive[0].name
    return measures[0].name if measures else None


def _count_measure(measures, ranking) -> str | None:
    if ranking is not None:
        from metric_intelligence.models import MetricRole
        counts = [p for p in ranking.profiles if p.role is MetricRole.COUNT]
        if counts:
            return sorted(counts, key=lambda p: (-p.importance_score, p.name))[0].name
    counts = [m for m in measures if str(getattr(m, "aggregation", "")).upper() == "COUNT"]
    return counts[0].name if counts else None


def _apply_focus(caps: _Caps, controls, model) -> _Caps:
    """Pin evidence binding to the Studio's focus columns when they exist in the model.

    A focus measure becomes the headline (and, if it's a count, the count measure); a focus
    dimension becomes the preferred slicing dim (geo if it is geographic). Unknown focus names
    are ignored — controls never invent columns the model can't supply."""
    if controls is None:
        return caps
    measures = {m.name for m in getattr(model, "all_measures", lambda: [])()}
    dims = {d.name: d for d in getattr(model, "all_dimensions", lambda: [])()}

    for fm in getattr(controls, "focus_measures", []) or []:
        if fm in measures:
            caps.headline_measure = fm
            caps.has_measure = True
            if _count_measure([m for m in getattr(model, "all_measures")() if m.name == fm], None):
                caps.count_measure = fm
                caps.has_count = True
            break
    for fd in getattr(controls, "focus_dimensions", []) or []:
        d = dims.get(fd)
        if d is not None:
            caps.best_dim = fd
            caps.has_dim = True
            if getattr(d, "kind", "") == "geographic":
                caps.geo_dim = fd
                caps.has_geo = True
            break
    return caps


def _operations_emphasis(prompt: str, controls) -> set:
    """'Operations' is not a DashboardTheme — recognize it in the prompt (or controls) and
    emphasize the operational/inventory line of inquiry, so the 12th intent is understood."""
    text = f" {prompt.lower()} "
    if any(f" {a} " in text or text.strip().startswith(a) for a in _OPERATIONS_ALIASES):
        return {DashboardTheme.INVENTORY}
    return set()


# ── Finding interpretation ────────────────────────────────────────────────────

def _finding_dir(f) -> str:
    sev = getattr(f, "severity", "")
    if sev == "positive":
        return "positive"
    if sev in ("negative", "warning"):
        return "negative"
    mp = getattr(f, "magnitude_pct", None)
    if mp is not None:
        if mp > 1:
            return "positive"
        if mp < -1:
            return "negative"
    return "neutral"


def _finding_themes(f, ranking) -> set[DashboardTheme]:
    """Which analytical themes a finding bears on — drives evidence boost & theme discovery."""
    themes: set[DashboardTheme] = set()
    kind = getattr(f, "kind", "kpi_move")
    col = getattr(f, "column", "") or ""
    low = col.lower()
    direction = _finding_dir(f)
    mp = abs(getattr(f, "magnitude_pct", 0) or 0)

    if kind == "forecast":
        themes.add(DashboardTheme.FORECAST)
    if kind in ("correlation", "seasonality"):
        themes.add(DashboardTheme.OPPORTUNITY)

    role = None
    if ranking is not None and col:
        prof = ranking.profile(col)
        role = getattr(prof, "role", None)
    role_val = getattr(role, "value", "") if role is not None else ""

    if role_val == "count":
        if "customer" in low or "client" in low or "account" in low:
            themes.add(DashboardTheme.CUSTOMER)
        elif "product" in low or "sku" in low or "item" in low:
            themes.add(DashboardTheme.PRODUCT)
        else:
            themes.add(DashboardTheme.GROWTH)
            themes.add(DashboardTheme.REVENUE)
    else:
        themes.add(DashboardTheme.REVENUE)
        themes.add(DashboardTheme.GROWTH)

    if "margin" in low or "profit" in low or "cost" in low:
        themes.add(DashboardTheme.PROFITABILITY)
    if "inventory" in low or "stock" in low:
        themes.add(DashboardTheme.INVENTORY)

    if direction == "negative":
        themes.add(DashboardTheme.RISK)
    if direction == "positive" and mp >= 10:
        themes.add(DashboardTheme.OPPORTUNITY)

    return themes


def _theme_evidence(findings, ranking) -> dict[DashboardTheme, list]:
    """theme → findings bearing on it, strongest first."""
    out: dict[DashboardTheme, list] = {}
    for f in findings:
        for th in _finding_themes(f, ranking):
            out.setdefault(th, []).append(f)
    for th in out:
        out[th].sort(key=lambda f: float(getattr(f, "score", 0.0)), reverse=True)
    return out


# ── Objective ─────────────────────────────────────────────────────────────────

_MODE_LEXICON: list[tuple[str, list[str]]] = [
    ("diagnose", ["why", "diagnose", "root cause", "root-cause", "driver", "cause",
                  "reason", "slowing", "declining", "drop", "falling", "underperform",
                  "what's wrong", "whats wrong", "explain why"]),
    ("forecast", ["forecast", "predict", "projection", "project", "outlook", "future",
                  "next quarter", "next year", "expected", "trajectory", "will "]),
    ("compare", ["compare", "comparison", "versus", " vs ", "benchmark", "against",
                 "between", "rank ", "ranking", "top and bottom", "best and worst"]),
    ("explain", ["explain", "understand", "tell me about", "overview of", "break down",
                 "breakdown", "deep dive", "deep-dive"]),
]


def _detect_mode(prompt: str, has_prompt: bool) -> tuple[str, str | None]:
    """Return (mode, matched_token). No prompt → 'explore' (autonomous senior-analyst review)."""
    if not has_prompt:
        return "explore", None
    text = f" {prompt.lower()} "
    for mode, kws in _MODE_LEXICON:
        for kw in kws:
            if kw in text:
                return mode, kw.strip()
    return "monitor", None


def _build_objective(prompt, has_prompt, intent, theme_ev, ranking,
                     *, mode_override=None, emphasis=None, top_finding=None) -> AnalysisObjective:
    matched: dict[str, str] = {}
    if mode_override:
        # An explicit Studio control wins over lexicon inference (S2 authority order).
        mode = mode_override
        matched["mode"] = "control"
    else:
        mode, mode_tok = _detect_mode(prompt, has_prompt)
        if mode_tok:
            matched["mode"] = mode_tok

    emphasis = emphasis or set()
    # Primary theme: an explicitly emphasized theme leads; else the prompt's lead theme;
    # else the theme of the strongest finding; else revenue.
    if emphasis:
        primary = _first_emphasis(emphasis, intent, theme_ev)
        matched["primary_theme"] = "control"
    elif intent.prompt_driven and intent.themes:
        primary = intent.themes[0]
    elif theme_ev:
        primary = max(theme_ev.items(),
                      key=lambda kv: float(getattr(kv[1][0], "score", 0.0)))[0]
    else:
        primary = DashboardTheme.REVENUE
    secondary = [t.value for t in (list(emphasis) + list(intent.themes)) if t != primary][:3]

    label = _THEME_LABEL.get(primary.value, primary.value)
    archetype = intent.archetype
    # Autonomous (explore) mode: ground the objective in what the data actually shows, so it
    # reads as a senior analyst's framing — not a generic "review the data" template (S7).
    if mode == "explore" and top_finding is not None:
        statement = _autonomous_statement(top_finding, label)
    else:
        statement = _objective_statement(mode, label, archetype)
    return AnalysisObjective(
        statement=statement,
        mode=mode,
        primary_theme=primary.value,
        secondary_themes=secondary,
        archetype_hint=archetype,
        prompt_driven=has_prompt,
        matched=matched,
    )


def _first_emphasis(emphasis: set, intent, theme_ev) -> DashboardTheme:
    """Pick the lead emphasized theme: the strongest by finding evidence, else the one the
    prompt also named, else any (stable by theme value for determinism)."""
    ranked = sorted(
        emphasis,
        key=lambda th: (
            -float(getattr(theme_ev.get(th, [None])[0], "score", 0.0)) if theme_ev.get(th) else 0.0,
            0 if th in set(intent.themes) else 1,
            th.value,
        ),
    )
    return ranked[0]


def _objective_statement(mode: str, label: str, archetype: str | None) -> str:
    if mode == "diagnose":
        return f"Diagnose what is driving {label} and isolate the most material causes."
    if mode == "forecast":
        return f"Project the {label} outlook and quantify the planning implications."
    if mode == "compare":
        return f"Compare {label} across segments to find where performance diverges."
    if mode == "explain":
        return f"Explain the {label} picture and the forces shaping it."
    if mode == "explore":
        return f"Review the data as a senior analyst and surface the highest-value {label} story."
    return f"Monitor {label} performance and flag what leadership must act on."


def _autonomous_statement(top_finding, label: str) -> str:
    """A data-grounded objective for no-prompt mode: lead with the dominant movement."""
    metric = getattr(top_finding, "column", None) or label
    mp = getattr(top_finding, "magnitude_pct", None)
    direction = _finding_dir(top_finding)
    if isinstance(mp, (int, float)) and abs(mp) >= 1:
        verb = "growth" if mp >= 0 else "decline"
        return (f"{metric} is the period's defining movement ({abs(mp):.1f}% {verb}) — "
                f"assess what is driving it, whether it holds, and where leadership should act.")
    if direction == "negative":
        return (f"{metric} is under pressure — diagnose the cause and define the response "
                f"leadership should take.")
    if direction == "positive":
        return (f"{metric} is the standout strength — confirm its durability and identify where "
                f"to reinforce it.")
    return f"Review the data as a senior analyst and surface the highest-value {label} story."


# ── Questions ─────────────────────────────────────────────────────────────────

def _answerable(needs: str, caps: _Caps) -> bool:
    return {
        "measure": caps.has_measure,
        "measure+time": caps.has_measure and caps.has_time,
        "measure+dim": caps.has_measure and caps.has_dim,
        "measure+geo": caps.has_measure and caps.has_geo,
        "count+time": caps.has_count and caps.has_time,
        "count+dim": caps.has_count and caps.has_dim,
        "forecastable": caps.forecastable,
    }.get(needs, False)


def _theme_supported(theme: DashboardTheme, ranking, model) -> bool:
    """Theme-specific data gate (Phase 28 S6): generic measure+dim answerability is not enough
    for every theme. Profitability needs a profit/margin/cost signal; inventory needs a stock
    level. Without them the theme is honestly UNAVAILABLE rather than answered with an
    unrelated metric."""
    if theme is DashboardTheme.PROFITABILITY:
        # Name-based ONLY — a generic ratio (e.g. Average Value per Unit) is not profitability.
        return _has_signal(model, ranking,
                           keywords=("profit", "margin", "cogs", "cost", "gross", "net income", "ebitda"),
                           roles=())
    if theme is DashboardTheme.INVENTORY:
        return _has_signal(model, ranking,
                           keywords=("stock", "inventory", "reorder", "on hand", "on-hand"),
                           roles=("inventory_level",))
    return True


def _has_signal(model, ranking, *, keywords: tuple, roles: tuple) -> bool:
    names = [getattr(m, "name", "").lower() for m in getattr(model, "all_measures", lambda: [])()]
    if any(kw in n for n in names for kw in keywords):
        return True
    if ranking is not None:
        for p in getattr(ranking, "profiles", []):
            if getattr(getattr(p, "role", None), "value", "") in roles:
                return True
    return False


def _question_priority(
    tmpl: QuestionTemplate, *, intent, primary_theme, mode: str,
    archetype: str | None, evidence_score: float,
    emphasized: bool = False, lean: str | None = None,
) -> float:
    p = tmpl.base_priority
    requested = intent.prompt_driven and tmpl.theme in intent.themes
    if requested:
        p += 18
    if tmpl.theme.value == primary_theme:
        p += 10
    # Studio control emphasis: an explicit user selection outranks lexicon inference.
    if emphasized:
        p += 25
    # Risk/growth lean from a control: lift the matching line of inquiry.
    p += _lean_boost(lean, tmpl)
    # Archetype alignment: a growth deck favours positive lines, a risk deck negative ones.
    if archetype == "growth_story" and tmpl.direction == "positive":
        p += 6
    elif archetype in ("risk_alert", "turnaround") and tmpl.direction == "negative":
        p += 6
    # Mode alignment: the objective's posture lifts the matching evidence shape.
    if mode == "forecast" and tmpl.evidence_kind == "forecast":
        p += 12
    elif mode == "diagnose" and tmpl.evidence_kind in ("trend", "variance", "contribution"):
        p += 8
    elif mode == "compare" and tmpl.evidence_kind in ("comparison", "contribution"):
        p += 8
    # Evidence boost: a strong finding bearing on this theme makes the question urgent.
    p += min(evidence_score, 100.0) * 0.25
    return round(max(0.0, min(p, 100.0)), 1)


def _lean_boost(lean: str | None, tmpl: QuestionTemplate) -> float:
    """A risk lean foregrounds downside/variance lines; a growth lean foregrounds
    momentum/upside lines. Returns the additive boost for one template."""
    if lean == "risk":
        if tmpl.theme is DashboardTheme.RISK:
            return 12
        if tmpl.evidence_kind in ("variance", "forecast") and tmpl.direction == "negative":
            return 8
    elif lean == "growth":
        if tmpl.theme in (DashboardTheme.GROWTH, DashboardTheme.OPPORTUNITY):
            return 12
        if tmpl.evidence_kind in ("trend", "contribution") and tmpl.direction == "positive":
            return 8
    return 0.0


def _question_rationale(tmpl, answerable, requested, evidence_findings) -> str:
    if not answerable:
        return (f"Requested line of inquiry, but the model cannot supply the "
                f"'{tmpl.needs}' evidence needed to answer it.")
    if evidence_findings:
        f = evidence_findings[0]
        col = getattr(f, "column", "the metric")
        mp = getattr(f, "magnitude_pct", None)
        move = f" ({mp:+.1f}%)" if isinstance(mp, (int, float)) else ""
        return f"A finding on {col}{move} bears directly on this question — investigate it."
    if requested:
        return "Explicitly requested by the prompt; the model supports the evidence."
    return f"Standard analytical check for {_THEME_LABEL.get(tmpl.theme.value, tmpl.theme.value)}."


def _selected_themes(intent, theme_ev, emphasis: set | None = None) -> list[DashboardTheme]:
    """Themes to investigate. Studio-emphasized themes lead (an explicit selection MUST
    appear), then the prompt's themes (which fall back to a credible default), then any
    theme the findings strongly implicate — so we never miss a decline the prompt didn't
    name and never emit a generic dump (Slice 7 foundation)."""
    emphasis = emphasis or set()
    themes: list[DashboardTheme] = list(emphasis) + list(intent.themes)
    if not intent.prompt_driven:
        # Autonomous / default: let the data add themes it strongly implicates.
        for th, fs in sorted(theme_ev.items(),
                             key=lambda kv: float(getattr(kv[1][0], "score", 0.0)),
                             reverse=True):
            if th not in themes and float(getattr(fs[0], "score", 0.0)) >= 40:
                themes.append(th)
    # Stable de-dup preserving order.
    seen: set = set()
    return [t for t in themes if not (t in seen or seen.add(t))]


# ── Plan assembly ─────────────────────────────────────────────────────────────

def build_analysis_plan(
    prompt: str | None,
    bundle,
    model,
    *,
    ranking=None,
    intent=None,
    controls=None,
    adapter=None,
) -> AnalysisPlan:
    """Build an AnalysisPlan from a prompt, an AnalyticsBundle, and a SemanticModel.

    Args:
        prompt:   the user's free-text generation prompt (may be empty/None → autonomous).
        bundle:   an AnalyticsBundle (duck-typed: .findings, .archetype_id, .forecasts).
                  May be None — the plan still forms from model capability + templates.
        model:    the SemanticModel (answerability source). Required.
        ranking:  optional MetricRanking — sharpens measure selection & finding→theme mapping.
        intent:   optional pre-parsed DashboardIntent; defaults to parse_dashboard_intent(prompt).
        controls: optional PlanControls (Phase 27 S2) — explicit AI Studio selections that
                  MATERIALLY reweight the plan: emphasized themes are injected and sorted to
                  the front, the mode/lean override inference, and focus columns pin evidence.
        adapter:  optional Phase 54B Narrative Adapter (default None; Phase 65B), forwarded only
                  to the executive briefing for additive, read-only business-context enrichment —
                  it does not affect questions, hypotheses, evidence, recommendations or ranking.

    Returns:
        AnalysisPlan with objective, prioritized questions, hypotheses, evidence
        requirements, and investigation paths.
    """
    raw = (prompt or "").strip()
    has_prompt = bool(raw)
    intent = intent if intent is not None else parse_dashboard_intent(raw)

    findings = list(getattr(bundle, "findings", []) or []) if bundle is not None else []
    source_name = getattr(bundle, "source_name", "") if bundle is not None else getattr(model, "name", "")

    # S2: resolve explicit Studio controls into emphasis themes + lean + focus.
    emphasis = resolve_emphasis(controls) | _operations_emphasis(raw, controls)
    lean = getattr(controls, "risk_growth", None) if controls is not None else None
    mode_override = getattr(controls, "mode", None) if controls is not None else None

    caps = _capabilities(model, ranking)
    caps = _apply_focus(caps, controls, model)   # pin evidence to focus columns
    theme_ev = _theme_evidence(findings, ranking)
    top_finding = max(findings, key=lambda f: float(getattr(f, "score", 0.0)), default=None)
    objective = _build_objective(raw, has_prompt, intent, theme_ev, ranking,
                                 mode_override=mode_override, emphasis=emphasis,
                                 top_finding=top_finding)
    archetype = getattr(bundle, "archetype_id", None) if bundle is not None else intent.archetype

    themes = _selected_themes(intent, theme_ev, emphasis)

    questions: list[BusinessQuestion] = []
    for theme in themes:
        ev_findings = theme_ev.get(theme, [])
        ev_score = float(getattr(ev_findings[0], "score", 0.0)) if ev_findings else 0.0
        is_emphasized = theme in emphasis
        theme_ok = _theme_supported(theme, ranking, model)
        for tmpl in templates_for(theme):
            answerable = _answerable(tmpl.needs, caps) and theme_ok
            requested = intent.prompt_driven and tmpl.theme in intent.themes
            prio = _question_priority(
                tmpl, intent=intent, primary_theme=objective.primary_theme,
                mode=objective.mode, archetype=archetype, evidence_score=ev_score,
                emphasized=is_emphasized, lean=lean,
            )
            questions.append(BusinessQuestion(
                id=f"q-{theme.value}-{tmpl.key}",
                text=tmpl.text,
                theme=theme.value,
                evidence_kind=tmpl.evidence_kind,
                priority=prio,
                rationale=_question_rationale(tmpl, answerable, requested, ev_findings),
                answerable=answerable,
                intent_requested=requested,
                emphasized=is_emphasized,
                impact=round(ev_score, 1),
                finding_columns=[getattr(f, "column", "") for f in ev_findings[:3]
                                 if getattr(f, "column", "")],
            ))

    # Answerable first, then Studio-emphasized, then by priority desc; break ties on data-driven
    # impact (strongest finding) before the stable id — so saturated 100s order by evidence (S4).
    questions.sort(key=lambda q: (not q.answerable, not q.emphasized, -q.priority, -q.impact, q.id))

    hypotheses = _build_hypotheses(questions, themes, theme_ev, caps)
    evidence = _build_evidence(questions, caps)
    assign_charts(evidence)                 # S6: choose the chart that proves each piece of evidence
    paths = _build_paths(questions, objective)

    # S4: rank the bundle's ExecutiveInsights by the four-factor blend (business impact,
    # strategic importance, confidence, forecast effect) — never by metric availability.
    bundle_insights = list(getattr(bundle, "insights", []) or []) if bundle is not None else []
    forecasts = getattr(bundle, "forecasts", {}) if bundle is not None else {}
    prioritized_insights = prioritize_insights(bundle_insights, ranking=ranking, forecasts=forecasts)

    # S5: structured, evidence-backed recommendations in rank order (most important first).
    polarity_assessment = getattr(bundle, "polarity", None) if bundle is not None else None
    recommendations = build_recommendations(
        prioritized_insights, forecasts=forecasts, polarity_assessment=polarity_assessment)

    # S7: the executive briefing — the senior-analyst narrative. Always composed; it is the spine
    # of the autonomous (no-prompt) review, and a useful summary for prompted plans too.
    briefing = build_briefing(objective, prioritized_insights, recommendations,
                              polarity=polarity_assessment, autonomous=not has_prompt,
                              adapter=adapter)

    answerable_q = [q for q in questions if q.answerable]
    priority_score = answerable_q[0].priority if answerable_q else (
        questions[0].priority if questions else 0.0)

    return AnalysisPlan(
        objective=objective,
        business_questions=questions,
        hypotheses=hypotheses,
        investigation_paths=paths,
        required_evidence=evidence,
        prioritized_insights=prioritized_insights,
        recommendations=recommendations,
        briefing=briefing,
        priority_score=priority_score,
        source_name=source_name,
        prompt=raw,
        prompt_driven=has_prompt,
        autonomous=not has_prompt,
    )


def autonomous_plan(bundle, model, *, ranking=None, adapter=None) -> AnalysisPlan:
    """Phase 27 S7 — produce a full senior-analyst review from the data ALONE (no prompt).

    Convenience entry point: the result has a data-driven objective, the highest-value
    investigation, ranked insights, evidence-backed recommendations, intent-matched charts,
    and an executive briefing — everything leadership needs without being told what to ask.
    """
    return build_analysis_plan(None, bundle, model, ranking=ranking, adapter=adapter)


def _build_hypotheses(questions, themes, theme_ev, caps) -> list[Hypothesis]:
    """One hypothesis per answerable question, scored against the findings that bear on it."""
    # Re-index templates by (theme, key) to recover the claim + direction.
    tmpl_by_id = {f"q-{t.theme.value}-{t.key}": t
                  for th in themes for t in templates_for(th)}
    hyps: list[Hypothesis] = []
    for q in questions:
        if not q.answerable:
            continue
        tmpl = tmpl_by_id.get(q.id)
        if tmpl is None:
            continue
        from dashboard_intelligence.models import DashboardTheme as _DT
        ev = theme_ev.get(_DT(q.theme), [])
        status, supporting = _hypothesis_status(tmpl.direction, ev)
        hyps.append(Hypothesis(
            id=f"h-{q.id[2:]}",
            question_id=q.id,
            statement=tmpl.hypothesis,
            direction=tmpl.direction,
            status=status,
            supported_by=supporting,
        ))
    return hyps


def _hypothesis_status(direction: str, ev_findings) -> tuple[str, list[str]]:
    if not ev_findings:
        return "untested", []
    cols = [getattr(f, "column", "") for f in ev_findings[:3] if getattr(f, "column", "")]
    if direction == "neutral":
        # A neutral claim ("varies across segments") is considered observed if any
        # finding bears on the theme at all.
        return "supported", cols
    dirs = {_finding_dir(f) for f in ev_findings}
    if direction in dirs:
        return "supported", cols
    opposite = "positive" if direction == "negative" else "negative"
    if opposite in dirs:
        return "refuted", cols
    return "untested", cols


def _bind(needs: str, caps: _Caps) -> tuple[str | None, str | None, bool]:
    """Bind an evidence spec's `needs` to a concrete (measure, dimension, time_based)."""
    measure = caps.count_measure if needs.startswith("count") else caps.headline_measure
    if needs.endswith("+geo"):
        dimension = caps.geo_dim
    elif needs.endswith("+dim"):
        dimension = caps.best_dim
    else:
        dimension = None
    time_based = ("time" in needs) or needs == "forecastable"
    return measure, dimension, time_based


def _build_evidence(questions, caps: _Caps) -> list[EvidenceRequirement]:
    """Expand each answerable question into its full evidence set (Slice 3).

    Per question: the primary evidence (its own shape) plus every supporting spec the model
    can ALSO answer — an unanswerable supporting piece is silently dropped (never fabricate a
    chart with no data). Duplicate evidence within a single question is collapsed. Each
    requirement carries `role` (primary/supporting) and traces to its question.
    """
    tmpl_by_id = {f"q-{t.theme.value}-{t.key}": t for t in all_templates()}

    out: list[EvidenceRequirement] = []
    for q in questions:
        if not q.answerable:
            continue
        tmpl = tmpl_by_id.get(q.id)
        if tmpl is None:
            continue

        # primary spec = the question's own evidence shape; then its supporting specs.
        specs: list[tuple[str, str, str, str]] = [
            ("primary", tmpl.evidence_kind, tmpl.needs, "")
        ]
        for s in tmpl.supporting:
            specs.append(("supporting", s.evidence_kind, s.needs, s.label))

        seen_sigs: set = set()
        for idx, (role, kind, needs, label) in enumerate(specs):
            if not _answerable(needs, caps):
                continue                       # model can't supply this evidence — drop it
            measure, dimension, time_based = _bind(needs, caps)
            if kind in ("trend", "forecast"):
                time_based = True
            sig = (kind, measure, dimension, time_based)
            if sig in seen_sigs:
                continue                       # don't repeat the same chart within a question
            seen_sigs.add(sig)
            out.append(EvidenceRequirement(
                id=f"e-{q.id[2:]}-{idx}",
                question_id=q.id,
                description=label.capitalize() if label else
                            _evidence_description(kind, measure, dimension, time_based),
                evidence_kind=kind,
                role=role,
                measure=measure,
                dimension=dimension,
                time_based=time_based,
                priority=q.priority,
            ))
    return out


def _evidence_description(kind, measure, dimension, time_based) -> str:
    m = measure or "the headline metric"
    if kind == "forecast":
        return f"Forecast of {m} over the projection horizon"
    if kind == "trend":
        return f"{m} trend over time"
    if dimension:
        verb = {"contribution": "by", "concentration": "concentration across",
                "comparison": "ranked across", "composition": "mix across",
                "variance": "variance across"}.get(kind, "by")
        return f"{m} {verb} {dimension}"
    return f"{m} {kind}"


def _build_paths(questions, objective) -> list[InvestigationPath]:
    """Group answerable questions into per-theme investigation paths, primary theme first."""
    by_theme: dict[str, list[BusinessQuestion]] = {}
    for q in questions:
        if q.answerable:
            by_theme.setdefault(q.theme, []).append(q)

    paths: list[InvestigationPath] = []
    for theme, qs in by_theme.items():
        qs_sorted = sorted(qs, key=lambda q: -q.priority)
        label = _THEME_LABEL.get(theme, theme)
        paths.append(InvestigationPath(
            id=f"path-{theme}",
            theme=theme,
            title=f"{label.title()} investigation",
            question_ids=[q.id for q in qs_sorted],
            steps=[q.text for q in qs_sorted],
        ))

    # Primary theme path first, then by the strongest question in each path.
    def _path_key(p: InvestigationPath):
        is_primary = p.theme != objective.primary_theme
        top = max((q.priority for q in by_theme[p.theme]), default=0.0)
        return (is_primary, -top, p.theme)

    return sorted(paths, key=_path_key)
