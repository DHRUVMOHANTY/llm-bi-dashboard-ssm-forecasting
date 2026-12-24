"""
Phase 26 S7 — Artifact Consistency Gate.

After a PACKAGE build produces three surface schemas (dashboard, presentation, memo),
the gate validates that every surface's archetype agrees with the session AnalyticsBundle.
If they diverge, `enforce_alignment` patches each misaligned schema so the frontend,
exports, and narrative consumers all see one coherent story.

Single source of truth: `bundle.archetype_id`.

No bundle → gate is a no-op (returns consistent=True). Missing schema for an artifact
→ skipped (artifact may not yet be generated).

Usage:
    from enterprise_narrative.artifact_consistency import enforce_alignment

    # After PACKAGE generation:
    report = enforce_alignment(session)
    if report.patched_ids:
        logger.info("Aligned %d surfaces to archetype %s", len(report.patched_ids),
                    report.bundle_archetype)
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from studio_session.models import StudioSession


# ── Report models ─────────────────────────────────────────────────────────────

class ConsistencyViolation(BaseModel):
    """One surface that disagreed with the bundle's archetype."""
    artifact_id: str
    artifact_kind: str          # dashboard | presentation | memo
    surface_archetype: str | None   # what the schema actually held
    expected_archetype: str     # what the bundle dictates


class ConsistencyReport(BaseModel):
    """Result of a consistency check or enforcement run.

    After enforce_alignment():
    - `consistent` is always True (post-enforcement the gate is satisfied)
    - `violations` is preserved for audit (what was wrong before patching)
    - `patched_ids` lists the artifact ids whose schemas were corrected
    """
    consistent: bool
    bundle_archetype: str | None    # None when no bundle was present
    violations: list[ConsistencyViolation] = Field(default_factory=list)
    patched_ids: list[str] = Field(default_factory=list)


# ── Core functions ────────────────────────────────────────────────────────────

def check_consistency(session: "StudioSession") -> ConsistencyReport:
    """Read-only archetype consistency check across all session artifacts.

    Compares each artifact's ``schema["archetype"]`` against
    ``session.analytics_bundle.archetype_id``. Returns a report listing
    every artifact that diverges.

    Side effects: none.
    """
    bundle = session.analytics_bundle
    if bundle is None:
        return ConsistencyReport(consistent=True, bundle_archetype=None)

    expected: str = bundle.archetype_id
    violations: list[ConsistencyViolation] = []

    for artifact in session.artifacts:
        schema: dict[str, Any] | None = session.schemas.get(artifact.id)
        if schema is None:
            continue
        surface_archetype: str | None = schema.get("archetype")
        if surface_archetype != expected:
            violations.append(ConsistencyViolation(
                artifact_id=artifact.id,
                artifact_kind=artifact.kind,
                surface_archetype=surface_archetype,
                expected_archetype=expected,
            ))

    return ConsistencyReport(
        consistent=len(violations) == 0,
        bundle_archetype=expected,
        violations=violations,
    )


def enforce_alignment(session: "StudioSession") -> ConsistencyReport:
    """Patch any misaligned surface schemas to agree with bundle.archetype_id.

    Strategy: overwrites ``schema["archetype"]`` in ``session.schemas`` for each
    violating artifact.  The patch is lightweight and reversible — the bundle's
    archetype_id is the canonical value, and the schema dict in session.schemas
    is the pristine base (the override stack is separate).

    Returns a ConsistencyReport with:
    - ``consistent=True`` (post-enforcement)
    - ``violations`` preserving the pre-patch discrepancies for audit
    - ``patched_ids`` listing every artifact id that was corrected
    """
    report = check_consistency(session)
    if report.consistent:
        return report

    patched: list[str] = []
    for violation in report.violations:
        schema = session.schemas.get(violation.artifact_id)
        if schema is not None:
            schema["archetype"] = violation.expected_archetype
            patched.append(violation.artifact_id)

    return ConsistencyReport(
        consistent=True,
        bundle_archetype=report.bundle_archetype,
        violations=report.violations,   # audit trail of what was corrected
        patched_ids=patched,
    )


# ════════════════════════════════════════════════════════════════════════════════
# Phase 28 P8 — Full artifact consistency (archetype + insights + recommendations +
# forecast + narrative). The AnalyticsBundle (+ the AnalysisPlan for recommendations) is
# the single source of truth; no surface may independently reinterpret it. Divergence is
# realigned from the bundle, and a {passed, mismatches, repaired} diagnostic is produced.
# ════════════════════════════════════════════════════════════════════════════════

_TOP = 3  # how many top insights / recommendations define the shared identity


class ConsistencyMismatch(BaseModel):
    """One artifact diverging from the bundle on one dimension."""
    artifact_id: str
    artifact_kind: str
    dimension: str              # archetype | insights | recommendations | forecast | narrative
    expected: Any
    actual: Any
    repaired: bool = False


class FullConsistencyReport(BaseModel):
    """Diagnostics for the full cross-surface consistency run (P8)."""
    passed: bool
    bundle_archetype: str | None = None
    canonical: dict = Field(default_factory=dict)        # the single-source-of-truth fingerprint
    mismatches: list[ConsistencyMismatch] = Field(default_factory=list)
    repaired: list[ConsistencyMismatch] = Field(default_factory=list)
    checked_ids: list[str] = Field(default_factory=list)


# ── Canonical fingerprint (from the bundle + plan) ─────────────────────────────

def _canonical_forecast(bundle) -> dict | None:
    fcs = getattr(bundle, "forecasts", None) or {}
    if not fcs:
        return None
    insights = getattr(bundle, "insights", None) or []
    lead = insights[0].metric if insights and hasattr(insights[0], "metric") else None
    key = lead if lead in fcs else next(iter(fcs))
    f = fcs[key]
    g = getattr(f, "projected_growth_pct", None)
    return {
        "metric": key,
        "growthPct": round(g, 1) if isinstance(g, (int, float)) else None,
        "horizon": getattr(f, "horizon", None),
    }


def _canonical_fingerprint(bundle, plan) -> dict:
    insights = list(getattr(bundle, "insights", None) or [])
    recs = list(getattr(plan, "recommendations", None) or []) if plan is not None else []
    arc = getattr(bundle, "arc", None)
    return {
        "archetype": getattr(bundle, "archetype_id", None),
        "insightMetrics": [i.metric for i in insights[:_TOP]],
        "recommendationMetrics": [r.metric for r in recs[:_TOP]],
        "forecast": _canonical_forecast(bundle),
        "narrative": getattr(arc, "title", None),
    }


# ── Per-surface extraction (tolerant; None ⇒ not present, not a mismatch) ──────

def _mentioned(texts: list[str], canonical_metrics: list[str]) -> list[str]:
    """Which canonical metrics a set of prose strings (memo highlights/outlook) names."""
    low = [(t or "").lower() for t in texts]
    return [m for m in canonical_metrics if any(m.lower() in t for t in low)]


def _surface_insight_metrics(schema: dict, canonical: dict) -> list[str] | None:
    ei = schema.get("executiveInsights")
    if ei:
        return [i.get("metric") for i in ei][:_TOP]
    hi = schema.get("highlights")           # memo
    if hi:
        return _mentioned([h.get("title", "") for h in hi], canonical["insightMetrics"])
    return None


def _surface_rec_metrics(schema: dict, canonical: dict) -> list[str] | None:
    rec = schema.get("recommendations")
    if not rec:
        return None
    if isinstance(rec[0], dict) and rec[0].get("metric"):
        return [r.get("metric") for r in rec][:_TOP]
    # memo recommendations: {title, detail} — match canonical metrics by mention
    return _mentioned([r.get("title", "") + " " + r.get("detail", "") for r in rec],
                      canonical["recommendationMetrics"])


def _surface_forecast_metric(schema: dict, canonical: dict) -> str | None:
    fn = schema.get("forecastNarrative")
    if isinstance(fn, dict) and fn.get("metric"):
        return fn["metric"]
    if schema.get("outlook"):               # memo prose
        m = _mentioned([schema["outlook"]], [(canonical.get("forecast") or {}).get("metric") or ""])
        return m[0] if m else None
    # presentation: the resolution section's forecast outlook
    for s in schema.get("slides", []) or []:
        if s.get("id") == "section_resolution" and s.get("forecastOutlook"):
            m = _mentioned([s["forecastOutlook"]], [(canonical.get("forecast") or {}).get("metric") or ""])
            return m[0] if m else None
    return None


def _surface_narrative(schema: dict) -> str | None:
    na = schema.get("narrativeArc")
    return na.get("title") if isinstance(na, dict) else None


# ── Verification + realignment ─────────────────────────────────────────────────

def _set_eq(a, b) -> bool:
    return a is None or set(a) == set(b)


def verify_consistency(session: "StudioSession") -> FullConsistencyReport:
    """Full P8 gate: verify every surface against the bundle (archetype, top insights,
    recommendations, forecast metric, narrative) and realign any divergence from the bundle.

    Source of truth: ``session.analytics_bundle`` (+ ``session.analysis_plan`` for
    recommendations). Patches only intelligence FIELDS (never widget/slide layout): archetype,
    executiveInsights, recommendations (on surfaces that carry them in metric shape), and stamps
    every surface with a canonical ``consistency`` block. Returns {passed, mismatches, repaired}.
    """
    bundle = getattr(session, "analytics_bundle", None)
    if bundle is None:
        return FullConsistencyReport(passed=True)

    plan = getattr(session, "analysis_plan", None)
    canonical = _canonical_fingerprint(bundle, plan)
    insight_dumps = [i.model_dump() for i in (getattr(bundle, "insights", None) or [])[:_TOP]]
    rec_dumps = [r.model_dump() for r in (getattr(plan, "recommendations", None) or [])[:_TOP]] \
        if plan is not None else []

    mismatches: list[ConsistencyMismatch] = []
    repaired: list[ConsistencyMismatch] = []
    checked: list[str] = []

    for artifact in session.artifacts:
        schema = session.schemas.get(artifact.id)
        if schema is None:
            continue
        checked.append(artifact.id)
        kind = artifact.kind

        def _flag(dim, expected, actual, repair_fn):
            mm = ConsistencyMismatch(artifact_id=artifact.id, artifact_kind=kind,
                                     dimension=dim, expected=expected, actual=actual)
            mismatches.append(mm)
            if repair_fn is not None:
                repair_fn()
                mm.repaired = True
                repaired.append(mm)

        # archetype
        if schema.get("archetype") != canonical["archetype"]:
            _flag("archetype", canonical["archetype"], schema.get("archetype"),
                  lambda: schema.__setitem__("archetype", canonical["archetype"]))

        # top insights
        actual_ins = _surface_insight_metrics(schema, canonical)
        if not _set_eq(actual_ins, canonical["insightMetrics"]):
            _flag("insights", canonical["insightMetrics"], actual_ins,
                  (lambda: schema.__setitem__("executiveInsights", insight_dumps)) if insight_dumps else None)

        # recommendations (realign only the metric-shaped field; never reshape memo layout)
        actual_rec = _surface_rec_metrics(schema, canonical)
        if not _set_eq(actual_rec, canonical["recommendationMetrics"]):
            can_repair = bool(rec_dumps) and (
                kind != "memo" or not schema.get("recommendations"))
            _flag("recommendations", canonical["recommendationMetrics"], actual_rec,
                  (lambda: schema.__setitem__("recommendations", rec_dumps)) if can_repair else None)

        # forecast metric
        can_fc = (canonical.get("forecast") or {}).get("metric")
        actual_fc = _surface_forecast_metric(schema, canonical)
        if can_fc and actual_fc is not None and actual_fc != can_fc:
            _flag("forecast", can_fc, actual_fc, None)   # realigned via the canonical stamp below

        # narrative identity (arc title — present on the presentation)
        actual_narr = _surface_narrative(schema)
        if canonical["narrative"] and actual_narr is not None and actual_narr != canonical["narrative"]:
            _flag("narrative", canonical["narrative"], actual_narr, None)

        # Stamp every surface with the canonical identity — the realigned shared story.
        schema["consistency"] = {
            "alignedToBundle": True,
            "archetype": canonical["archetype"],
            "insightMetrics": canonical["insightMetrics"],
            "recommendationMetrics": canonical["recommendationMetrics"],
            "forecast": canonical["forecast"],
            "narrative": canonical["narrative"],
        }

    unrepaired = [m for m in mismatches if not m.repaired]
    return FullConsistencyReport(
        passed=not unrepaired,
        bundle_archetype=canonical["archetype"],
        canonical=canonical,
        mismatches=mismatches,
        repaired=repaired,
        checked_ids=checked,
    )


# ════════════════════════════════════════════════════════════════════════════════
# Phase 29A.3 — Fail-Closed Rendered Consistency Gate.
# Compares each surface's RENDERED-figure manifest (schema["renderedFigures"]) against the
# canonical Figure Registry (bundle.figures). Value drift → repaired from the registry.
# Structural drift (figure identity, forecast subject, horizon) → FAILS (reject). No prose,
# no narrative, no recommendations — only canonical board figures.
# ════════════════════════════════════════════════════════════════════════════════

_VALUE_DIMS = ("value", "forecast")          # repairable
_STRUCTURAL_DIMS = ("figure_identity", "metric", "horizon")  # reject


class RenderedMismatch(BaseModel):
    artifact_id: str
    artifact_kind: str
    figure_id: str
    type: str                    # value | forecast | metric | horizon | figure_identity
    expected: Any
    actual: Any
    action: str = "repaired"     # repaired | failed


class RenderedConsistencyReport(BaseModel):
    """Diagnostics for the fail-closed rendered gate (P29A.3)."""
    passed: bool
    mismatches: list[RenderedMismatch] = Field(default_factory=list)
    repaired: list[RenderedMismatch] = Field(default_factory=list)
    failed: list[RenderedMismatch] = Field(default_factory=list)
    checked_ids: list[str] = Field(default_factory=list)


def _num_mismatch(a, b) -> bool:
    """True when two numbers genuinely differ (both present, beyond float noise)."""
    if a is None or b is None:
        return False
    try:
        return abs(float(a) - float(b)) > max(1e-6, 1e-6 * abs(float(b)))
    except (TypeError, ValueError):
        return a != b


def verify_rendered_consistency(session: "StudioSession") -> RenderedConsistencyReport:
    """Compare every surface's rendered-figure manifest to the Figure Registry.

    Value / forecast-value mismatch  → repair the manifest entry from the registry (log).
    figure identity / forecast subject / horizon mismatch → FAIL (reject the generation).
    Source of truth: ``session.analytics_bundle.figures``. No bundle/registry → no-op pass.
    """
    bundle = getattr(session, "analytics_bundle", None)
    registry = getattr(bundle, "figures", None) if bundle is not None else None
    if registry is None:
        return RenderedConsistencyReport(passed=True)

    mismatches: list[RenderedMismatch] = []
    repaired: list[RenderedMismatch] = []
    failed: list[RenderedMismatch] = []
    checked: list[str] = []

    for artifact in session.artifacts:
        schema = session.schemas.get(artifact.id)
        if schema is None:
            continue
        checked.append(artifact.id)
        for entry in schema.get("renderedFigures", []) or []:
            _check_entry(entry, registry, artifact, mismatches, repaired, failed)

    return RenderedConsistencyReport(
        passed=not failed, mismatches=mismatches, repaired=repaired,
        failed=failed, checked_ids=checked,
    )


def _check_entry(entry, registry, artifact, mismatches, repaired, failed) -> None:
    fid = entry.get("figure_id")
    metric = entry.get("metric")
    role = entry.get("role", "value")

    def _record(mtype, expected, actual, action, repair=None):
        mm = RenderedMismatch(artifact_id=artifact.id, artifact_kind=artifact.kind,
                              figure_id=fid or "", type=mtype, expected=expected,
                              actual=actual, action=action)
        mismatches.append(mm)
        if action == "repaired":
            if repair is not None:
                repair()
            repaired.append(mm)
        else:
            failed.append(mm)

    fig = registry.by_id(fid) if fid else None
    if fig is None:
        fig = registry.get(metric)
    # Structural: the figure must exist and the entry's metric must match it.
    if fig is None or fig.metric != metric:
        _record("figure_identity", getattr(fig, "metric", None), metric, "failed")
        return

    if role == "forecast":
        # Structural: a forecast entry must be the canonical lead forecast subject + horizon.
        if metric != registry.lead_forecast_metric:
            _record("metric", registry.lead_forecast_metric, metric, "failed")
            return
        if _num_mismatch(entry.get("forecast_horizon"), fig.forecast_horizon):
            _record("horizon", fig.forecast_horizon, entry.get("forecast_horizon"), "failed")
            return
        for field in ("forecast_value", "forecast_growth"):
            if _num_mismatch(entry.get(field), getattr(fig, field)):
                _record("forecast", getattr(fig, field), entry.get(field), "repaired",
                        repair=lambda f=field: entry.__setitem__(f, getattr(fig, f)))
    else:
        if _num_mismatch(entry.get("value"), fig.value):
            _record("value", fig.value, entry.get("value"), "repaired",
                    repair=lambda: entry.__setitem__("value", fig.value))
        if _num_mismatch(entry.get("delta_pct"), fig.delta_pct):
            _record("value", fig.delta_pct, entry.get("delta_pct"), "repaired",
                    repair=lambda: entry.__setitem__("delta_pct", fig.delta_pct))
