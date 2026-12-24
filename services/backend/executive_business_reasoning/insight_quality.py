"""
Phase 69, Module 11 — Insight Quality Scoring.

Every generated insight (an EBRE recommendation, driver explanation, or cross-KPI pattern) is
scored across the 8 named dimensions, each a deterministic function of a concrete, already-known
signal — never a subjective LLM judgement. ``non_repetition`` catches an EXACT duplicate sentence
(the mission's own "IT Payroll Driver / IT Payroll Driver" example — same evidence, byte-identical
wording); ``novelty`` catches a PARAPHRASED duplicate via token-overlap similarity against every
insight already scored in this batch (the mission's "same evidence, different wording" case) — a
simple, deterministic Jaccard measure, not a semantic/embedding model. Insights scoring below the
floor are flagged ``discarded`` for the caller to drop.
"""
from __future__ import annotations

import re
import statistics

from .models import DriverExplanation, EBRERecommendation, CrossKPIPattern, InsightScore

_QUALITY_FLOOR = 0.35
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall((text or "").lower()))


def _max_similarity(tokens: set[str], seen: list[set[str]]) -> float:
    if not tokens or not seen:
        return 0.0
    best = 0.0
    for other in seen:
        if not other:
            continue
        union = tokens | other
        if not union:
            continue
        best = max(best, len(tokens & other) / len(union))
    return best


def _score(subject: str, text: str, *, cross_kpi_reasoning: float, business_causality: float,
           evidence_quality: float, actionability: float, strategic_value: float,
           domain_specificity: float, seen_texts: list[str], seen_tokens: list[set[str]]) -> InsightScore:
    norm = (text or "").strip().lower()
    non_repetition = 0.0 if norm and norm in seen_texts else 1.0
    tokens = _tokens(text)
    novelty = 1.0 - _max_similarity(tokens, seen_tokens)
    if norm:
        seen_texts.append(norm)
    if tokens:
        seen_tokens.append(tokens)

    dims = [cross_kpi_reasoning, business_causality, evidence_quality, actionability,
            strategic_value, domain_specificity, novelty, non_repetition]
    total = statistics.fmean(dims)
    return InsightScore(
        subject=subject, cross_kpi_reasoning=cross_kpi_reasoning,
        business_causality=business_causality, evidence_quality=evidence_quality,
        actionability=actionability, strategic_value=strategic_value,
        domain_specificity=domain_specificity, novelty=novelty, non_repetition=non_repetition,
        total=total, discarded=total < _QUALITY_FLOOR)


def score_insights(recommendations: list[EBRERecommendation],
                    driver_explanations: list[DriverExplanation],
                    patterns: list[CrossKPIPattern]) -> list[InsightScore]:
    """One :class:`InsightScore` per recommendation, driver explanation, and cross-KPI pattern —
    scored in that order so later, more-generic insights are checked for repetition against the
    earlier, more-specific ones."""
    seen_texts: list[str] = []
    seen_tokens: list[set[str]] = []
    out: list[InsightScore] = []

    for rec in recommendations:
        text = f"{rec.action} {rec.expected_outcome}"
        out.append(_score(
            f"recommendation:{rec.problem}", text,
            cross_kpi_reasoning=0.5, business_causality=1.0 if rec.root_cause else 0.3,
            evidence_quality=min(1.0, rec.confidence), actionability=1.0 if rec.action else 0.0,
            strategic_value=rec.confidence, domain_specificity=1.0 if rec.business_lever else 0.4,
            seen_texts=seen_texts, seen_tokens=seen_tokens))

    for drv in driver_explanations:
        text = f"{drv.mechanism} {drv.explanation}"
        out.append(_score(
            f"driver:{drv.metric}:{drv.dimension_value or ''}", text,
            cross_kpi_reasoning=0.3, business_causality=1.0 if drv.mechanism else 0.0,
            evidence_quality=min(1.0, len(drv.evidence) / 3.0), actionability=0.4,
            strategic_value=drv.confidence, domain_specificity=1.0 if drv.mechanism else 0.3,
            seen_texts=seen_texts, seen_tokens=seen_tokens))

    for pat in patterns:
        out.append(_score(
            f"pattern:{pat.label}:{'|'.join(pat.kpis)}", pat.narrative,
            cross_kpi_reasoning=1.0, business_causality=1.0, evidence_quality=pat.confidence,
            actionability=0.3, strategic_value=pat.confidence, domain_specificity=0.8,
            seen_texts=seen_texts, seen_tokens=seen_tokens))

    return out
