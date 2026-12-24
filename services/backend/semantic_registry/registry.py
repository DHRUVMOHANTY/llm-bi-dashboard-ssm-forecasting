"""
The Semantic Metric Registry (Step 1) — one entry per detected measure, built once per
connected source and reused by every KPI render, exactly the "one canonical registry, many
readers" shape ``metric_intelligence.MetricRanking`` and ``evidence_coverage.EvidenceCoverage``
already established elsewhere in this platform.
"""
from __future__ import annotations

from .classifier import classify_semantic_type
from .integrity import semantic_integrity_score
from .models import RenderedMetric, SemanticMetricEntry, SemanticRegistry, ValidationState
from .rendering import render_display_value, render_rule_for
from .validation import expected_range_for, validate


def _ekl_unit_for(name: str, adapter) -> str | None:
    try:
        from business_plausibility.constraints import find_authored_kpi
        kpi = find_authored_kpi(name, adapter)
        return getattr(kpi, "expected_units", None) if kpi is not None else None
    except Exception:
        return None


def build_semantic_registry(model, catalog, *, ranking=None, adapter=None) -> SemanticRegistry:
    """Step 1 — every measure in ``model`` gets exactly one entry. Pure metadata: no query is
    run, no value is read. ``ranking`` (optional, ``metric_intelligence.MetricRanking``) supplies
    each measure's ``MetricProfile`` for classifier tier 2; ``adapter`` (optional, Phase 54B
    Narrative Adapter) supplies EKL authoring for classifier tier 1 — both degrade gracefully
    (tiers 3/4) when absent."""
    entries: dict[str, SemanticMetricEntry] = {}
    for m in model.all_measures():
        name = m.name
        mdef = catalog.get(name) if catalog is not None else None
        format_hint = getattr(mdef, "format_hint", None) if mdef is not None else None
        profile = ranking.profile(name) if ranking is not None else None

        classification = classify_semantic_type(name, profile=profile, format_hint=format_hint,
                                                 adapter=adapter)
        ekl_unit = _ekl_unit_for(name, adapter)
        rule = render_rule_for(classification.semantic_type, ekl_unit=ekl_unit)
        vrange = expected_range_for(name, classification.semantic_type, adapter=adapter,
                                    legacy_format=rule.legacy_format)
        entries[name] = SemanticMetricEntry(name=name, classification=classification,
                                            render_rule=rule, validation_range=vrange)
    return SemanticRegistry(entries=entries)


def render_metric(entry: SemanticMetricEntry, raw_value: float | None) -> RenderedMetric:
    """Step 6 — a live value through this metric's rule + validation. ``raw_value`` is exactly
    what the underlying query returned, BEFORE any scaling — the same value ``query_dashboard.
    builder._kpi_widget`` already has in hand before its (now-removed) ad-hoc scaling."""
    rule = entry.render_rule
    if raw_value is None:
        return RenderedMetric(name=entry.name, raw_value=0.0, display_value=0.0,
                              legacy_format=rule.legacy_format,
                              semantic_type=entry.classification.semantic_type,
                              unit_label=rule.unit_label,
                              validation_state=ValidationState.UNVERIFIABLE, warning=None)
    display = render_display_value(raw_value, rule)
    warning = validate(entry.name, entry.classification.semantic_type, rule.legacy_format,
                       display, entry.validation_range)
    state = ValidationState.WARNING if warning is not None else ValidationState.VALIDATED
    return RenderedMetric(name=entry.name, raw_value=raw_value, display_value=display,
                          legacy_format=rule.legacy_format,
                          semantic_type=entry.classification.semantic_type,
                          unit_label=rule.unit_label, validation_state=state, warning=warning)


def render_named_metric(registry: SemanticRegistry, name: str, raw_value: float | None,
                        *, fallback_format: str = "number") -> RenderedMetric:
    """Convenience for a caller that only has a registry + a metric name (``query_dashboard.
    builder``'s call site) — falls back to a permissive, unscaled UNKNOWN entry when the
    registry has no row for this name (never blocks rendering for an unregistered metric)."""
    entry = registry.get(name)
    if entry is None:
        from .classifier import classify_semantic_type as _classify
        from .models import RenderRule, SemanticMetricEntry as _Entry, SemanticType, ValidationRange
        classification = _classify(name, format_hint=fallback_format)
        rule = RenderRule(SemanticType.UNKNOWN, fallback_format, scale_factor=1.0, decimals=1)
        vrange = ValidationRange(SemanticType.UNKNOWN, None, None, source="type_default",
                                 description="unregistered metric")
        entry = _Entry(name=name, classification=classification, render_rule=rule,
                       validation_range=vrange)
    return render_metric(entry, raw_value)


def integrity_for(entry: SemanticMetricEntry, rendered: RenderedMetric):
    """Step 7 for one metric — combines the STATIC classification with the LIVE render's
    warning (a value can only be confirmed in/out of range once you have a value)."""
    return semantic_integrity_score(entry.classification, rendered.warning,
                                    has_value=rendered.validation_state != ValidationState.UNVERIFIABLE)
