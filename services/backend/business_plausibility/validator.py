"""
Phase 66B — Business Plausibility & Domain Validation Engine: orchestration.

``validate()`` runs all 6 rule functions (Rulesets 1–6; Ruleset 7 is ``confidence.
derive_confidence``, folded in here) over an already-built canonical analysis and returns one
``PlausibilityReport``. ``sanitize()`` applies the two rulesets that have a defined "replace with
an honest placeholder" behaviour (Rulesets 1 and 2 — metric range and derived-KPI validity);
Rulesets 3/4/5 are DETECTION-only by design — a semantic overreach, an under-evidenced forecast,
or a duplicated bullet is a narrative-quality issue to report and (for a human/knowledge-pack
author) fix at the source, not a numeric value this layer can safely rewrite.

Both functions are non-fatal by construction (mirrors every additive Phase 54–66 consumer): a
failure in any single rule degrades that rule's contribution to an empty list, never raises.
"""

from __future__ import annotations

import logging

from .causality import check_causal_validity
from .confidence import derive_confidence
from .constraints import check_metric_ranges, sanitize_invalid_figures
from .derived_kpi import check_derived_kpis, sanitize_non_computable_figures
from .forecast_plausibility import check_forecast_plausibility
from .models import PlausibilityReport
from .narrative_dedup import check_circular_reasoning, check_duplicate_narrative
from .semantics import check_business_semantics

log = logging.getLogger(__name__)


def _safe(fn, *args, default=None):
    try:
        return fn(*args)
    except Exception as e:
        log.warning("business_plausibility: %s skipped: %s", fn.__name__, e)
        return default if default is not None else []


def validate(bundle, *, briefing=None, decision_pkg=None, adapter=None,
             metric: str = "", domain: str = "") -> PlausibilityReport:
    """Run every plausibility rule and return one report. Never raises."""
    issues = []
    issues += _safe(check_metric_ranges, bundle, adapter)
    issues += _safe(check_derived_kpis, bundle)
    issues += _safe(check_business_semantics, bundle, briefing, decision_pkg)
    issues += _safe(check_causal_validity, bundle, briefing, decision_pkg, adapter)
    issues += _safe(check_forecast_plausibility, bundle, decision_pkg)
    issues += _safe(check_duplicate_narrative, bundle, briefing)
    issues += _safe(check_circular_reasoning, bundle)

    score, reasons = 100.0, []
    try:
        score, reasons = derive_confidence(issues, decision_pkg)
    except Exception as e:
        log.warning("business_plausibility: confidence derivation skipped: %s", e)

    return PlausibilityReport(metric=metric, domain=domain, issues=issues,
                              confidence_score=score, confidence_reasons=reasons)


def sanitize(bundle, report: PlausibilityReport) -> int:
    """Apply Ruleset 1/2's replacement behaviour to the bundle's figures in place. Returns the
    total number of figures sanitized. Never raises."""
    n = 0
    try:
        n += sanitize_invalid_figures(bundle, report.issues)
    except Exception as e:
        log.warning("business_plausibility: sanitize_invalid_figures skipped: %s", e)
    try:
        n += sanitize_non_computable_figures(bundle, report.issues)
    except Exception as e:
        log.warning("business_plausibility: sanitize_non_computable_figures skipped: %s", e)
    return n
