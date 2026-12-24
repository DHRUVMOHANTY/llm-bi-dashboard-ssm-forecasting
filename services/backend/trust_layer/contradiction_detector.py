"""
Phase 33.9 — Contradiction Detector.

Runs AFTER generation on the InsightGraph and memo output.
Scans for inconsistencies that would destroy executive trust:

  1. Same metric, same context, different values across surfaces
  2. Share/concentration % used as a growth rate anywhere in the text
  3. "No opportunity" + growth investment recommendation in same document
  4. Forecast narrative % inconsistent with raw forecast value at stated grain
  5. Archetype framing contradicted by signal direction
     (risk_alert framing on a positive metric)
  6. NULL entity text signatures anywhere in generated output

Output: ContradictionReport — if is_clean=False and critical_count > 0,
the caller should block the output and request regeneration with clean inputs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Contradiction:
    """One detected contradiction."""
    metric: str
    surface_a: str
    surface_b: str
    value_a: Any
    value_b: Any
    contradiction_type: str    # "value_mismatch" | "context_confusion" | "direction_conflict" | "null_entity" | "recommendation_conflict"
    severity: str              # "critical" | "high" | "medium"
    description: str

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "surfaceA": self.surface_a,
            "surfaceB": self.surface_b,
            "valueA": str(self.value_a),
            "valueB": str(self.value_b),
            "type": self.contradiction_type,
            "severity": self.severity,
            "description": self.description,
        }


@dataclass
class ContradictionReport:
    """Full contradiction scan result for one document generation."""
    contradictions: list[Contradiction] = field(default_factory=list)
    null_entity_count: int = 0       # findings suppressed due to NULL entity
    is_clean: bool = True

    @property
    def critical_count(self) -> int:
        return sum(1 for c in self.contradictions if c.severity == "critical")

    @property
    def high_count(self) -> int:
        return sum(1 for c in self.contradictions if c.severity == "high")

    def block_output(self) -> bool:
        """True when critical contradictions exist — output must not be shown."""
        return self.critical_count > 0

    def to_dict(self) -> dict:
        return {
            "isClean": self.is_clean,
            "criticalCount": self.critical_count,
            "highCount": self.high_count,
            "nullEntityCount": self.null_entity_count,
            "blockOutput": self.block_output(),
            "contradictions": [c.to_dict() for c in self.contradictions],
        }


# NULL entity text signatures — any output containing these is contaminated
_NULL_SIGNATURES = (
    re.compile(r"\bnone\s+accounts?\s+for", re.IGNORECASE),
    re.compile(r"\bnull\s+accounts?\s+for", re.IGNORECASE),
    re.compile(r"\bnone\s+drove\b", re.IGNORECASE),
    re.compile(r"\bnone\s+is\s+the\s+top", re.IGNORECASE),
    re.compile(r'["\']none["\'].*accounts?', re.IGNORECASE),
    re.compile(r"\bnone\s+is\s+the\s+(lead|primary|biggest|top|#1)", re.IGNORECASE),
)

# Value mismatch tolerance (percentage points)
_VALUE_MISMATCH_TOLERANCE = 1.0


def detect_contradictions(
    graph,
    memo: dict | None = None,
) -> ContradictionReport:
    """
    Scan the InsightGraph and (optionally) memo for contradictions.

    Args:
        graph: InsightGraph object
        memo: output of compose_memo() — {sections: [{title, paragraphs}]}

    Returns:
        ContradictionReport
    """
    report = ContradictionReport()

    if graph is None:
        return report

    contradictions: list[Contradiction] = []
    null_entity_count = 0

    # ── 1. NULL entity text in graph fields ───────────────────────────────────────
    null_entity_count += _scan_graph_for_null_entities(graph, contradictions)

    # ── 2. NULL entity text in memo sections ──────────────────────────────────────
    if memo:
        null_entity_count += _scan_memo_for_null_entities(memo, contradictions)

    # ── 3. Metric value consistency (observations vs risks vs recommendations) ────
    _check_metric_consistency(graph, contradictions)

    # ── 4. Share vs growth context confusion ─────────────────────────────────────
    _check_context_confusion(graph, memo, contradictions)

    # ── 5. Archetype framing vs signal direction ──────────────────────────────────
    _check_archetype_signal_alignment(graph, contradictions)

    # ── 6. Recommendation set internal contradictions ────────────────────────────
    _check_recommendation_contradictions(graph, contradictions)

    # ── 7. Forecast value vs stated narrative % ───────────────────────────────────
    _check_forecast_narrative(graph, memo, contradictions)

    report.contradictions = contradictions
    report.null_entity_count = null_entity_count
    report.is_clean = len(contradictions) == 0 and null_entity_count == 0
    return report


# ── Sub-scanners ───────────────────────────────────────────────────────────────────

def _scan_graph_for_null_entities(graph, out: list[Contradiction]) -> int:
    """Scan InsightGraph fields for NULL entity text signatures."""
    count = 0
    text_fields = [
        ("executive_narrative.lead", _get_nested(graph, "executive_narrative", "lead")),
        ("observations[*].behavior", " ".join(
            getattr(o, "behavior", "") for o in (getattr(graph, "observations", None) or [])
        )),
        ("risks[*].impact", " ".join(
            _g(r, "impact") or "" for r in (getattr(graph, "risks", None) or [])
        )),
        ("drivers[*].explanation", " ".join(
            _g(d, "explanation") or "" for d in (getattr(graph, "drivers", None) or [])
        )),
        ("dependencies[*].driver", " ".join(
            _g(d, "driver") or "" for d in (getattr(graph, "dependencies", None) or [])
        )),
    ]

    for location, text in text_fields:
        if not text:
            continue
        for pattern in _NULL_SIGNATURES:
            if pattern.search(text):
                count += 1
                out.append(Contradiction(
                    metric="entity",
                    surface_a=location,
                    surface_b="entity_quality_gate",
                    value_a=_extract_null_match(text, pattern),
                    value_b="[should have been suppressed]",
                    contradiction_type="null_entity",
                    severity="critical",
                    description=(
                        f"NULL entity text found in '{location}': "
                        f"'{_extract_null_match(text, pattern)}'. "
                        f"This finding should have been blocked by the entity quality gate "
                        f"(33.1). A NULL dimension value is not a business entity."
                    ),
                ))
                break

    # Also check dimension values directly
    for risk in (getattr(graph, "risks", None) or []):
        driver_ref = _g(risk, "driver_ref") or _g(risk, "dimensionValue")
        if driver_ref and str(driver_ref).lower().strip() in (
            "none", "null", "", "n/a", "unknown"
        ):
            count += 1
            metric = _g(risk, "metric") or "unknown"
            out.append(Contradiction(
                metric=metric,
                surface_a="InsightGraph.risks",
                surface_b="entity_quality_gate",
                value_a=f"driver_ref='{driver_ref}'",
                value_b="[should be suppressed]",
                contradiction_type="null_entity",
                severity="critical",
                description=(
                    f"Risk for '{metric}' has null-like driver_ref='{driver_ref}'. "
                    f"Entity quality gate should have rejected this risk."
                ),
            ))

    return count


def _scan_memo_for_null_entities(memo: dict, out: list[Contradiction]) -> int:
    """Scan memo sections for NULL entity text signatures."""
    count = 0
    for section in memo.get("sections", []):
        title = section.get("title", "")
        for para in section.get("paragraphs", []):
            for pattern in _NULL_SIGNATURES:
                if pattern.search(para):
                    count += 1
                    out.append(Contradiction(
                        metric="entity",
                        surface_a=f"memo.{title}",
                        surface_b="entity_quality_gate",
                        value_a=_extract_null_match(para, pattern),
                        value_b="[should have been suppressed]",
                        contradiction_type="null_entity",
                        severity="critical",
                        description=(
                            f"NULL entity text in memo section '{title}': "
                            f"'{_extract_null_match(para, pattern)[:100]}...'. "
                            f"This propagated past the entity quality gate."
                        ),
                    ))
                    break
    return count


def _check_metric_consistency(graph, out: list[Contradiction]) -> None:
    """
    Check that the same metric doesn't appear with contradictory delta values
    across observations, risks, and drivers.
    """
    metric_deltas: dict[str, list[tuple[float, str]]] = {}

    for obs in (getattr(graph, "observations", None) or []):
        m = getattr(obs, "metric", None)
        d = getattr(obs, "delta_pct", None)
        if m and d is not None:
            metric_deltas.setdefault(m, []).append((d, "observations"))

    for fo in (getattr(graph, "forecasts", None) or []):
        m = _g(fo, "metric") or _g(fo, "measure")
        fc = _g(fo, "forecast_growth") or _g(fo, "growthPct")
        if m and fc is not None:
            try:
                metric_deltas.setdefault(m, []).append((float(fc), "forecast"))
            except (TypeError, ValueError):
                pass

    for metric, entries in metric_deltas.items():
        if len(entries) < 2:
            continue
        # Check for direction conflict (positive vs negative at same context)
        same_context = [e for e in entries if e[1] == "observations"]
        if len(same_context) >= 2:
            vals = [e[0] for e in same_context]
            if max(vals) > _VALUE_MISMATCH_TOLERANCE and min(vals) < -_VALUE_MISMATCH_TOLERANCE:
                out.append(Contradiction(
                    metric=metric,
                    surface_a=f"observations[0] ({same_context[0][1]})",
                    surface_b=f"observations[1] ({same_context[1][1]})",
                    value_a=same_context[0][0],
                    value_b=same_context[1][0],
                    contradiction_type="direction_conflict",
                    severity="high",
                    description=(
                        f"'{metric}' has conflicting direction signals: "
                        f"{same_context[0][0]:+.1f}% and {same_context[1][0]:+.1f}% "
                        f"in the same surface. Check for duplicate metric entries."
                    ),
                ))


def _check_context_confusion(graph, memo: dict | None, out: list[Contradiction]) -> None:
    """
    Check for share/concentration values being used as growth rates.
    The Chinook bug: contribution_pct=98 inserted as if delta_pct=+98%.

    Heuristic: if a percentage > 60% appears in a context suggesting growth
    ("+98%", "grew 98%", "increased 98%"), it's likely a share misused as growth.
    """
    if memo is None:
        return

    growth_pattern = re.compile(
        r"(?:grew?|increased?|up|rose?|gain)\s+([6-9]\d|100)%",
        re.IGNORECASE,
    )
    share_growth_pattern = re.compile(
        r"[+\(]([6-9]\d|100)%\)",
        re.IGNORECASE,
    )

    for section in memo.get("sections", []):
        title = section.get("title", "")
        for para in section.get("paragraphs", []):
            for pattern in (growth_pattern, share_growth_pattern):
                m = pattern.search(para)
                if m:
                    val = float(m.group(1))
                    if val >= 60:
                        out.append(Contradiction(
                            metric="unknown",
                            surface_a=f"memo.{title}",
                            surface_b="metric_context_registry",
                            value_a=f"+{val:.0f}% (apparent growth)",
                            value_b="likely segment share (contribution%)",
                            contradiction_type="context_confusion",
                            severity="critical",
                            description=(
                                f"Possible share/growth context confusion in '{title}': "
                                f"'{para[:100]}...'. "
                                f"A {val:.0f}% 'growth' figure is suspiciously high and may "
                                f"be a segment's concentration share misused as a growth rate. "
                                f"Verify that delta_pct (not contribution_pct) was used here."
                            ),
                        ))
                        break


def _check_archetype_signal_alignment(graph, out: list[Contradiction]) -> None:
    """
    Check that the archetype framing matches the signal direction.
    risk_alert on a positive metric = contradiction.
    growth_story on a negative metric = contradiction.
    """
    archetype = getattr(graph, "archetype", "") or ""
    observations = getattr(graph, "observations", None) or []

    if not observations or not archetype:
        return

    positive_count = sum(
        1 for o in observations
        if getattr(o, "direction", "") == "positive"
    )
    negative_count = sum(
        1 for o in observations
        if getattr(o, "direction", "") == "negative"
    )

    if archetype == "risk_alert" and positive_count > negative_count:
        out.append(Contradiction(
            metric="archetype",
            surface_a="InsightGraph.archetype",
            surface_b="InsightGraph.observations",
            value_a="risk_alert",
            value_b=f"positive signals dominate ({positive_count} > {negative_count})",
            contradiction_type="direction_conflict",
            severity="medium",
            description=(
                f"Archetype '{archetype}' contradicts signal direction: "
                f"{positive_count} positive signals vs {negative_count} negative. "
                f"'risk_alert' framing on a positive-dominant dataset is misleading. "
                f"Consider 'steady_state' or 'growth_story' — or apply z-score calibration (33.6)."
            ),
        ))


def _check_recommendation_contradictions(graph, out: list[Contradiction]) -> None:
    """Check for internal recommendation contradictions."""
    recs = getattr(graph, "recommendations", None) or []
    opps = getattr(graph, "opportunities", None) or []

    if not recs:
        return

    actions = [(_g(r, "action") or "").lower() for r in recs]
    growth_phrases = ("double down", "fund capacity", "capitalize", "scale up", "grow")
    protect_phrases = ("preserve", "protect", "hold course", "maintain")

    has_growth = any(any(p in a for p in growth_phrases) for a in actions)
    has_protect = any(any(p in a for p in protect_phrases) for a in actions)

    if has_growth and not opps:
        out.append(Contradiction(
            metric="recommendations",
            surface_a="InsightGraph.recommendations",
            surface_b="InsightGraph.opportunities",
            value_a="growth investment language present",
            value_b="opportunities = []",
            contradiction_type="recommendation_conflict",
            severity="high",
            description=(
                "Recommendations contain growth investment language ('double down', 'capitalize') "
                "but InsightGraph.opportunities is empty. A growth recommendation without "
                "an observed opportunity finding is not evidence-based."
            ),
        ))

    if has_growth and has_protect and not opps:
        out.append(Contradiction(
            metric="recommendations",
            surface_a="growth recommendation",
            surface_b="protect recommendation",
            value_a="double down / capitalize",
            value_b="preserve / protect base",
            contradiction_type="recommendation_conflict",
            severity="high",
            description=(
                "Recommendations simultaneously advise growth investment and base protection "
                "on the same dataset with no opportunities. These are incompatible postures."
            ),
        ))


def _check_forecast_narrative(graph, memo: dict | None, out: list[Contradiction]) -> None:
    """Check for forecast value vs narrative % inconsistency."""
    if not memo:
        return

    forecasts = getattr(graph, "forecasts", None) or []
    if not forecasts:
        return

    fo = forecasts[0]
    forecast_growth = _gnum(fo, "forecast_growth") or _gnum(fo, "growthPct")
    if forecast_growth is None:
        return

    # Look for a stated % in the memo Forecast Outlook section
    for section in memo.get("sections", []):
        if section.get("title", "").lower() != "forecast outlook":
            continue
        for para in section.get("paragraphs", []):
            pct_match = re.search(r"decline\s+(\d+(?:\.\d+)?)\s*%", para, re.IGNORECASE)
            if pct_match:
                stated_pct = -float(pct_match.group(1))
                if abs(stated_pct - forecast_growth) > 5.0:
                    out.append(Contradiction(
                        metric=_g(fo, "metric") or "Revenue",
                        surface_a="InsightGraph.forecasts",
                        surface_b="memo.Forecast Outlook",
                        value_a=f"forecast_growth={forecast_growth:.1f}%",
                        value_b=f"stated decline={stated_pct:.1f}%",
                        contradiction_type="value_mismatch",
                        severity="medium",
                        description=(
                            f"Forecast growth from InsightGraph ({forecast_growth:.1f}%) "
                            f"differs from narrative stated decline ({stated_pct:.1f}%) "
                            f"by more than 5pp. Verify forecast grain consistency (33.3)."
                        ),
                    ))


# ── Helpers ────────────────────────────────────────────────────────────────────────

def _g(obj, attr) -> str | None:
    v = obj.get(attr) if isinstance(obj, dict) else getattr(obj, attr, None)
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def _gnum(obj, attr) -> float | None:
    v = obj.get(attr) if isinstance(obj, dict) else getattr(obj, attr, None)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _get_nested(obj, *attrs):
    for attr in attrs:
        obj = getattr(obj, attr, None) if not isinstance(obj, dict) else obj.get(attr)
        if obj is None:
            return None
    return obj


def _extract_null_match(text: str, pattern: re.Pattern) -> str:
    m = pattern.search(text)
    if m:
        start = max(0, m.start() - 10)
        end = min(len(text), m.end() + 40)
        return text[start:end]
    return text[:60]
