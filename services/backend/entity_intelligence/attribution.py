"""
Phase 35.3 — Contribution attribution + the STABILITY GUARD.

This is the anti-fabrication core. Given a metric's per-member value in two periods, it
computes each member's delta and its share — and, critically, decides whether the data
supports naming entities as *causes* at all.

The Chinook trap, in numbers: net Revenue Δ = -$27, but USA alone moved -$43 (offset by
gains elsewhere). "USA = 159% of the decline" is mathematically real and executively
useless. The guard classifies this as `offsetting`/`below_noise` and REFUSES to report
shares-of-net as causes. It reports gross movers as *facts*, never as *the cause*.

Pure functions only — no DB, fully testable.
"""
from __future__ import annotations

from .models import AttributionResult, MemberChange

# thresholds (deterministic, documented)
_NOISE_FRACTION = 0.06        # |net| < 6% of base → within normal variation
_OFFSET_RATIO_UNSTABLE = 2.5  # gross movement > 2.5× |net| → offsetting churn dominates
_CONCENTRATION_MIN = 0.40     # top mover ≥ 40% of gross movement → genuinely concentrated
_MIN_MEMBERS_FOR_DIFFUSE = 4  # below this, "diffuse" isn't meaningful


def _direction(prev: float, cur: float, delta: float, base_unit: float) -> str:
    if prev == 0 and cur != 0:
        return "new"
    if cur == 0 and prev != 0:
        return "lost"
    if abs(delta) < 0.5 * base_unit:      # within half a "typical member step" → stable
        return "stable"
    return "improving" if delta > 0 else "deteriorating"


def attribute(metric: str, dimension: str,
              prev: dict[str, float], current: dict[str, float]) -> AttributionResult:
    """Compute entity attribution with an explicit stability verdict.

    Args:
        prev / current: member → metric value for the prior / current period.
    """
    members_keys = set(prev) | set(current)
    prev_total = sum(prev.values())
    cur_total = sum(current.values())
    net = cur_total - prev_total

    raw = []
    for k in members_keys:
        a, b = prev.get(k, 0.0), current.get(k, 0.0)
        raw.append((k, a, b, b - a))
    gross = sum(abs(d) for _, _, _, d in raw) or 1e-9
    base = max(abs(prev_total), abs(cur_total), 1e-9)
    typical_step = gross / max(len(raw), 1)

    members: list[MemberChange] = []
    for k, a, b, d in raw:
        pct = ((b - a) / abs(a) * 100.0) if a else None
        members.append(MemberChange(
            member=str(k), prev=a, current=b, delta=d, pct_change=pct,
            share_of_gross=abs(d) / gross,
            share_of_net=(d / net if abs(net) > 1e-9 else None),
            direction=_direction(a, b, d, typical_step),
        ))
    members.sort(key=lambda m: abs(m.delta), reverse=True)

    # ── stability classification (the guard) ───────────────────────────────────────
    offset_ratio = gross / abs(net) if abs(net) > 1e-9 else float("inf")
    net_fraction = abs(net) / base
    top_gross = members[0].share_of_gross if members else 0.0

    if net_fraction < _NOISE_FRACTION:
        stability = "below_noise"
        conf = 0.2
        note = (f"Net {metric} change ({net:+,.2f}) is {net_fraction:.0%} of the base — within "
                f"normal period-to-period variation. No entity is reported as a cause; the "
                f"movement is churn, not a concentrated, addressable shift.")
    elif offset_ratio > _OFFSET_RATIO_UNSTABLE:
        stability = "offsetting"
        conf = 0.35
        note = (f"Gross member movement ({gross:,.2f}) is {offset_ratio:.1f}× the net change "
                f"({net:+,.2f}) — large offsetting swings. Share-of-net-change is unstable here "
                f"and is NOT reported; only the largest gross movers are named, as facts.")
    elif top_gross >= _CONCENTRATION_MIN:
        stability = "concentrated"
        conf = min(0.9, 0.55 + top_gross / 2)
        note = (f"{members[0].member} accounts for {top_gross:.0%} of gross {metric} movement "
                f"across {dimension} — a genuine concentration.")
    else:
        stability = "diffuse"
        conf = 0.4
        note = (f"{metric} movement is spread across {len([m for m in members if m.is_material])} "
                f"{dimension} members with no dominant driver (largest {top_gross:.0%} of gross). "
                f"The shift is broad-based, not concentrated.")

    return AttributionResult(
        metric=metric, dimension=dimension, prev_total=prev_total, current_total=cur_total,
        net_delta=net, gross_movement=gross, stability=stability, confidence=conf,
        members=members, note=note,
    )
