"""
Phase 36.5.1 — Executive Relevance Scoring.

Scores how much a metric / KPI / slide deserves executive attention, by COMBINING signals
the platform already computes — it runs no analytics of its own:

  impact            ← metric_intelligence importance (Revenue ≫ Unit Price ≫ a row count)
  actionability     ← can leadership act on it (currency/forecast yes; a catalog count no)
  narrative_align   ← does it support the Narrative Authority archetype / root cause
  novelty           ← is it new vs. already-stated content (dedup-aware)
  trust             ← from the trust report (default 1.0)

The point is judgment, not correctness: a valid metric (Track Count) can be perfectly correct
and still not belong on an executive surface.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

W_IMPACT, W_ACTION, W_ALIGN, W_NOVELTY, W_TRUST = 0.30, 0.25, 0.20, 0.15, 0.10

# vanity = a COUNT of a catalog/technical/row entity (not a business outcome or a base).
_VANITY_ENTITIES = ("track", "album", "artist", "playlist", "genre", "record", "row",
                    "catalog", "media", "tag", "file")
# counts of these ARE business-relevant (the customer/order base)
_BASE_ENTITIES = ("customer", "order", "invoice", "account", "subscriber", "user", "member",
                  "deal", "opportunity", "patient", "shipment")


@dataclass
class RelevanceScore:
    impact: float
    actionability: float
    narrative_alignment: float
    novelty: float
    trust_score: float
    final_score: float
    reason: str = ""

    def to_dict(self) -> dict:
        return {"impact": round(self.impact, 2), "actionability": round(self.actionability, 2),
                "narrative_alignment": round(self.narrative_alignment, 2),
                "novelty": round(self.novelty, 2), "trust": round(self.trust_score, 2),
                "final": round(self.final_score, 2), "reason": self.reason}


def _norm(name: str) -> str:
    return re.sub(r"[\s_]+", " ", (name or "").strip().lower())


def is_technical(name: str) -> bool:
    try:
        from trust_layer.column_role_filter import is_technical_column
        return is_technical_column(name or "")
    except ImportError:
        return False


def is_vanity_count(name: str) -> bool:
    """A count of a catalog/technical/row entity — correct but not executive."""
    n = _norm(name)
    looks_count = ("count" in n or n.endswith(" count") or n.startswith("number of")
                   or n in ("records", "rows"))
    if not looks_count:
        return False
    if any(b in n for b in _BASE_ENTITIES):
        return False                                  # customer/order counts are a base, keep
    return any(v in n for v in _VANITY_ENTITIES) or n in ("record count", "row count", "records")


def _impact(name: str, fmt: str, ranking) -> float:
    if ranking is not None:
        try:
            s = ranking.score(name)              # metric_intelligence importance 0–100
            if s:
                return max(0.0, min(1.0, s / 100.0))
        except Exception:
            pass
    fmt = (fmt or "").lower()
    if fmt == "currency":
        return 0.7
    if fmt == "percent":
        return 0.5
    return 0.3


def _actionability(name: str, fmt: str) -> float:
    n = _norm(name)
    if is_vanity_count(name) or is_technical(name):
        return 0.1
    fmt = (fmt or "").lower()
    if fmt == "currency" or "revenue" in n or "profit" in n or "forecast" in n:
        return 0.85
    if fmt == "percent" or "margin" in n or "growth" in n or "concentration" in n:
        return 0.6
    if any(b in n for b in _BASE_ENTITIES):
        return 0.55                                  # customer/order base is actionable
    return 0.3


def _alignment(name: str, narrative_metrics: set[str]) -> float:
    n = _norm(name)
    if is_vanity_count(name) or is_technical(name):
        return 0.1
    if any(nm and nm in n for nm in narrative_metrics):
        return 0.9
    if "revenue" in n or "profit" in n or "forecast" in n or "customer" in n:
        return 0.7
    return 0.35


def score_kpi(name: str, fmt: str = "number", *, ranking=None,
              narrative_metrics: set[str] | None = None, novelty: float = 0.7,
              trust: float = 1.0) -> RelevanceScore:
    nm = {(_norm(x)) for x in (narrative_metrics or set())}
    if is_technical(name):
        return RelevanceScore(0.0, 0.1, 0.1, novelty, trust, 0.0,
                              reason=f"'{name}' is a technical metadata column.")
    impact = _impact(name, fmt, ranking)
    action = _actionability(name, fmt)
    align = _alignment(name, nm)
    final = (W_IMPACT * impact + W_ACTION * action + W_ALIGN * align
             + W_NOVELTY * novelty + W_TRUST * trust)
    if is_vanity_count(name):
        final = min(final, 0.40)                     # cap vanity counts below the keep threshold
        reason = f"'{name}' is a catalog/row count — correct but not executive."
    else:
        reason = f"impact {impact:.2f}, actionability {action:.2f}, alignment {align:.2f}"
    return RelevanceScore(impact, action, align, novelty, trust, round(final, 3), reason=reason)


_SLIDE_BASE = {"hero": 0.9, "decision": 0.9, "forecast": 0.85, "stat": 0.8, "chart": 0.6,
               "kpi": 0.6, "insight": 0.55, "table": 0.6, "narrative": 0.4, "section": 0.15}


def score_slide(slide: dict, *, ranking=None, narrative_metrics: set[str] | None = None) -> float:
    """Relevance of a whole slide — its type purpose blended with its metric's relevance."""
    from .filler_detector import is_filler
    if is_filler(slide):
        return 0.1
    base = _SLIDE_BASE.get(str(slide.get("type", "")).lower(), 0.4)
    metric = str(slide.get("metric") or slide.get("title") or "")
    msc = score_kpi(metric, ranking=ranking, narrative_metrics=narrative_metrics).final_score
    return round(0.55 * base + 0.45 * msc, 3)
