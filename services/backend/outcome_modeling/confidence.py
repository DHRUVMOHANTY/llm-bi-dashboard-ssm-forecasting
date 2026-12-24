"""
Phase 38 — outcome confidence + uncertainty gating.

Reuses the DecisionPackage's already-computed DecisionConfidence (no new confidence math). Its
only job is to decide how to FRAME the scenarios: a high-confidence decision gets a likely base
case; a low-confidence or insufficient one is gated to "uncertain" so the simulator never
fabricates an upside (38.11).
"""
from __future__ import annotations


def outcome_confidence(pkg) -> tuple[str, float, bool]:
    """(label, score 0–100, uncertain). Uncertain when the decision is insufficient or Low."""
    if not getattr(pkg, "sufficient", True):
        return "Low", 0.0, True
    dc = getattr(pkg, "decision_confidence", None)
    if dc is None:
        return "Low", 0.0, True
    label = getattr(dc, "label", "Low")
    score = float(getattr(dc, "score", 0.0) or 0.0)
    uncertain = label == "Low"
    return label, score, uncertain


def case_likelihoods(label: str, uncertain: bool) -> dict[str, str]:
    """Qualitative likelihood per case — never a fabricated probability."""
    if uncertain:
        return {"best": "uncertain", "base": "uncertain", "worst": "uncertain"}
    if label == "High":
        return {"best": "plausible", "base": "likely", "worst": "unlikely"}
    # Moderate
    return {"best": "plausible", "base": "plausible", "worst": "plausible"}


# Typical time-to-effect by action shape. A coarse RANGE keyed to the kind of action — not a
# fabricated point estimate (38.4). Documented heuristic.
_HORIZON = [
    (("monitor", "hold", "watch"), "Ongoing"),
    (("optimis", "optimize", "rebalance"), "3–9 months"),
    (("diversif", "broaden"), "6–18 months"),
    (("stabil",), "3–12 months"),
    (("double", "accelerate", "scale"), "6–18 months"),
    (("build", "invest", "restructure", "growth engine"), "12–24 months"),
]


def time_horizon(action: str) -> str:
    low = (action or "").lower()
    for keys, horizon in _HORIZON:
        if any(k in low for k in keys):
            return horizon
    return "6–18 months"
