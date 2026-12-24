"""
Phase 34.3 / 34.6 — Contradiction Detector V2 + Executive Trust Report.

Runs over a populated :class:`FactRegistry` (every number every surface rendered) and
finds the ways the same metric can disagree with itself. Critical contradictions BLOCK
output — a package that contradicts itself must never reach an executive.

Checks (spec 34.3):
  1. Same metric, conflicting SIGN in the same change context     → critical
  2. Same metric, same context, different magnitude                → major
  3. A share/contribution value rendered as a growth rate          → critical
  4. Forecast absolute value inconsistent with forecast %          → major
  5. Different surfaces using different totals for the same metric  → critical

This module is governance only. It does not compute analytics; it judges numbers that
other engines already produced.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from trust_layer.metric_context_registry import MetricContext

from .models import Fact, FactRegistry

# tolerances
_PCT_TOLERANCE = 0.5        # same-context % values within this are "the same number"
# The share-as-growth bug is ONE number reused in two roles (a 98% share rendered as "+98%
# growth") — so the share value and the change value are the SAME number, not merely close.
# A wide window here mis-fires at small magnitudes, where unrelated small percentages cluster:
# a genuine 6% segment share sitting 0.7pp from a genuine 5.3% YoY growth is two different facts,
# not a reuse. Require near-identity (rounding noise only) so only an actual reuse is flagged.
_SHARE_AS_GROWTH_TOL = 0.1  # a share reused as growth = the SAME number (within rounding)
_FORECAST_RECONCILE_TOL = 8.0   # pp: forecast level vs (current × (1+Δ)) reconciliation
_TOTAL_REL_TOL = 0.02       # 2% relative drift allowed between "same total" appearances

_CRITICAL, _MAJOR, _MINOR = "critical", "major", "minor"
_PENALTY = {_CRITICAL: 40, _MAJOR: 12, _MINOR: 4}


@dataclass
class Contradiction:
    severity: str           # critical | major | minor
    kind: str               # sign_conflict | value_mismatch | share_as_growth | …
    metric: str
    message: str
    facts: list[Fact] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "severity": self.severity, "kind": self.kind, "metric": self.metric,
            "message": self.message,
            "facts": [f.signature for f in self.facts],
        }


@dataclass
class TrustReport:
    fact_count: int
    fact_reuse_rate: float
    contradictions_found: int
    critical_contradictions: int
    suppressed_metrics: list[str]
    surface_consistency_score: int          # 0–100
    contradictions: list[Contradiction] = field(default_factory=list)
    # 51F: comparisons that were NOT made because the two facts are semantically incompatible
    # (e.g. a monthly forecast level vs an annual/total current). Each carries an explicit reason
    # so a suppressed comparison is traceable, never silent and never fabricated.
    suppressed_comparisons: list = field(default_factory=list)

    @property
    def blocks_output(self) -> bool:
        return self.critical_contradictions > 0

    @property
    def passed(self) -> bool:
        return self.critical_contradictions == 0 and self.surface_consistency_score >= 90

    def to_dict(self) -> dict:
        return {
            "fact_count": self.fact_count,
            "fact_reuse_rate": round(self.fact_reuse_rate, 3),
            "contradictions_found": self.contradictions_found,
            "critical_contradictions": self.critical_contradictions,
            "suppressed_metrics": self.suppressed_metrics,
            "surface_consistency_score": self.surface_consistency_score,
            "blocks_output": self.blocks_output,
            "passed": self.passed,
            "contradictions": [c.to_dict() for c in self.contradictions],
            "suppressed_comparisons": list(self.suppressed_comparisons),
        }


# ── individual checks ───────────────────────────────────────────────────────────

def _check_same_context(registry: FactRegistry) -> list[Contradiction]:
    """Checks 1 & 2: same (metric, change-context) → sign conflict (critical) or
    magnitude mismatch (major)."""
    out: list[Contradiction] = []
    for key, facts in registry.by_key().items():
        ctx = key[1]
        if ctx not in (MetricContext.YOY, MetricContext.QOQ, MetricContext.MOM,
                       MetricContext.FORECAST_DELTA):
            continue
        # compare every distinct value pair once
        for i in range(len(facts)):
            for j in range(i + 1, len(facts)):
                a, b = facts[i], facts[j]
                if abs(a.value - b.value) <= _PCT_TOLERANCE:
                    continue
                opp_sign = (a.value > 0) != (b.value > 0) and a.value != 0 and b.value != 0
                if opp_sign:
                    out.append(Contradiction(
                        _CRITICAL, "sign_conflict", a.metric,
                        f"{a.metric} {ctx.value} appears as {a.value:+.1f}% "
                        f"({a.source or 'surface A'}) and {b.value:+.1f}% "
                        f"({b.source or 'surface B'}) — opposite signs for the SAME "
                        f"comparison. One is wrong; pick a canonical value.",
                        [a, b]))
                else:
                    out.append(Contradiction(
                        _MAJOR, "value_mismatch", a.metric,
                        f"{a.metric} {ctx.value} differs by surface: {a.value:+.1f}% "
                        f"({a.source or 'A'}) vs {b.value:+.1f}% ({b.source or 'B'}). "
                        f"Same context must use one canonical value.",
                        [a, b]))
    return out


def _check_share_as_growth(registry: FactRegistry) -> list[Contradiction]:
    """Check 3: a SHARE/CONTRIBUTION value reused (≈ same number) in a change context."""
    out: list[Contradiction] = []
    by_metric: dict[str, list[Fact]] = {}
    for f in registry.appearances:
        by_metric.setdefault(f.metric.strip().lower(), []).append(f)
    for facts in by_metric.values():
        shares = [f for f in facts if f.is_share]
        changes = [f for f in facts if f.is_change]
        for s in shares:
            for c in changes:
                if abs(abs(s.value) - abs(c.value)) <= _SHARE_AS_GROWTH_TOL:
                    out.append(Contradiction(
                        _CRITICAL, "share_as_growth", s.metric,
                        f"{s.metric}: {s.value:.0f}% is a {s.context.value} (a fraction of "
                        f"total/change) but the same number appears as {c.context.value} "
                        f"growth. A share is NOT a growth rate (this is the 'Revenue +98%' "
                        f"class of bug).",
                        [s, c]))
    return out


# ── semantic-compatibility gate for LEVEL comparisons (Phase 51F) ─────────────────
# Canonical time-grain buckets. Two absolute LEVELS may only be compared for an implied delta
# when they sit at the same grain — a monthly level vs an annual/total level is not a valid
# comparison (its implied % is fabricated: the HPCL "monthly forecast vs annual total → −93%").
def _norm_grain(g: str) -> str:
    g = (g or "").strip().lower()
    if g in ("", "total", "all", "overall", "cumulative", "period", "life", "lifetime"):
        return "total"
    if g.startswith(("annual", "year", "fy", "yearly")) or g in ("yr", "y"):
        return "annual"
    if g.startswith(("quarter", "quarterly")) or g in ("q", "qtr"):
        return "quarter"
    if g.startswith(("month", "monthly")) or g in ("mo", "mth", "m"):
        return "month"
    if g.startswith("week"):
        return "week"
    if g.startswith("day") or g == "daily":
        return "day"
    return g


def _levels_comparable(a: Fact, b: Fact) -> bool:
    """Deterministic semantic-compatibility gate: two LEVEL facts may be compared for an implied
    delta only when they describe the SAME metric, unit and time grain. Comparing a monthly
    forecast level to an annual/total current fabricates a meaningless % and must be suppressed.
    Dataset-agnostic and free of heuristics — the single compatibility check every level
    comparison in the fact registry passes through."""
    return (a.metric.strip().lower() == b.metric.strip().lower()
            and (a.unit or "") == (b.unit or "")
            and _norm_grain(a.grain) == _norm_grain(b.grain))


def _check_forecast_reconciliation(registry: FactRegistry,
                                   suppressed: list | None = None) -> list[Contradiction]:
    """Check 4: forecast LEVEL vs forecast % must reconcile with the current level — but ONLY when
    the forecast level and the current level share a grain. A cross-grain pair (monthly forecast vs
    annual/total current) is not a valid comparison, so it is SUPPRESSED (recorded, never
    fabricated into an implied %) rather than reported as a contradiction (Phase 51F)."""
    out: list[Contradiction] = []
    by_metric: dict[str, list[Fact]] = {}
    for f in registry.appearances:
        by_metric.setdefault(f.metric.strip().lower(), []).append(f)
    for facts in by_metric.values():
        current = next((f for f in facts if f.context is MetricContext.CURRENT), None)
        fc_level = next((f for f in facts if f.context is MetricContext.FORECAST), None)
        fc_delta = next((f for f in facts if f.context is MetricContext.FORECAST_DELTA), None)
        if current is None or fc_level is None or fc_delta is None:
            continue
        if current.value == 0:
            continue
        # 51F: only reconcile like-for-like grains. A monthly forecast level against an annual /
        # total current cannot yield a valid implied % — suppress the comparison with a reason.
        if not _levels_comparable(current, fc_level):
            if suppressed is not None:
                suppressed.append({
                    "check": "forecast_reconcile",
                    "metric": fc_level.metric,
                    "reason": (f"incompatible time grain — current level is "
                               f"'{_norm_grain(current.grain)}', forecast level is "
                               f"'{_norm_grain(fc_level.grain)}'; a cross-grain level comparison "
                               f"cannot produce a valid implied % (comparison suppressed)."),
                    "currentGrain": current.grain,
                    "forecastGrain": fc_level.grain,
                })
            continue
        implied = (fc_level.value - current.value) / abs(current.value) * 100.0
        if abs(implied - fc_delta.value) > _FORECAST_RECONCILE_TOL:
            out.append(Contradiction(
                _MAJOR, "forecast_reconcile", fc_level.metric,
                f"{fc_level.metric}: forecast level {fc_level.value:.2f} ({fc_level.grain}) "
                f"vs current {current.value:.2f} implies {implied:+.1f}%, but the stated "
                f"forecast change is {fc_delta.value:+.1f}%. Likely a grain mismatch — "
                f"label the forecast grain so the level and % agree.",
                [current, fc_level, fc_delta]))
    return out


def _check_total_parity(registry: FactRegistry) -> list[Contradiction]:
    """Check 5: same metric CURRENT level must be one number across surfaces."""
    out: list[Contradiction] = []
    for key, facts in registry.by_key().items():
        if key[1] is not MetricContext.CURRENT:
            continue
        levels = [f for f in facts if f.unit != "%"]
        for i in range(len(levels)):
            for j in range(i + 1, len(levels)):
                a, b = levels[i], levels[j]
                denom = max(abs(a.value), abs(b.value), 1e-9)
                if abs(a.value - b.value) / denom > _TOTAL_REL_TOL:
                    out.append(Contradiction(
                        _CRITICAL, "total_mismatch", a.metric,
                        f"{a.metric} total differs across surfaces: {a.value:,.0f} "
                        f"({a.source or 'A'}) vs {b.value:,.0f} ({b.source or 'B'}). "
                        f"Every surface must show the same total.",
                        [a, b]))
    return out


# ── orchestrator ──────────────────────────────────────────────────────────────

def detect_contradictions(registry: FactRegistry,
                          suppressed: list | None = None) -> list[Contradiction]:
    out: list[Contradiction] = []
    out += _check_same_context(registry)
    out += _check_share_as_growth(registry)
    out += _check_forecast_reconciliation(registry, suppressed=suppressed)
    out += _check_total_parity(registry)
    return out


def _score(contradictions: list[Contradiction], reuse_rate: float) -> int:
    penalty = sum(_PENALTY.get(c.severity, 0) for c in contradictions)
    # A package whose surfaces never reused a shared fact is structurally fragile even
    # if no contradiction fired yet — apply a small reuse incentive (max 5pp).
    reuse_bonus = round(5 * max(0.0, min(1.0, reuse_rate)))
    return max(0, min(100, 100 - penalty - (5 - reuse_bonus)))


def build_trust_report(registry: FactRegistry,
                       suppressed_metrics: list[str] | None = None) -> TrustReport:
    """Run V2 detection and produce the executive TrustReport (spec 34.6)."""
    suppressed: list = []
    contradictions = detect_contradictions(registry, suppressed=suppressed)
    crit = sum(1 for c in contradictions if c.severity == _CRITICAL)
    score = _score(contradictions, registry.reuse_rate)
    return TrustReport(
        fact_count=registry.fact_count,
        fact_reuse_rate=registry.reuse_rate,
        contradictions_found=len(contradictions),
        critical_contradictions=crit,
        suppressed_metrics=list(suppressed_metrics or []),
        surface_consistency_score=score,
        contradictions=contradictions,
        suppressed_comparisons=suppressed,
    )
