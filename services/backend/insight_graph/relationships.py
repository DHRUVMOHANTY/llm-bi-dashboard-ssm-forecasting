"""
Phase 31 S2 — Relationship Intelligence.

Cross-metric reasoning derived from the figures already in the bundle. Each rule reads the YoY
moves of two role-identified metrics and states what their COMBINATION means — monetization,
AOV decline, margin sacrifice, etc. Data-derived only; a rule fires solely when both metrics'
moves support it. Connector-agnostic: metrics are identified by MetricRole + name fallback.
"""
from __future__ import annotations

from .models import RelationshipObservation

_MATERIAL = 3.0        # |YoY %| above this is a real move
_FLAT = 3.0            # |YoY %| at or below this is "flat"


def build_relationships(bundle, ranking=None, *, max_obs: int = 4) -> list[RelationshipObservation]:
    figures = getattr(bundle, "figures", None)
    if figures is None:
        return []
    roles = _role_map(figures, ranking)
    d = {m: getattr(figures.get(m), "delta_pct", None) for m in getattr(figures, "figures", {})}

    value = roles.get("value")        # Revenue / Sales (strategic currency)
    profit = roles.get("profit")
    margin = roles.get("margin")
    customers = roles.get("customers")
    orders = roles.get("orders")

    obs: list[RelationshipObservation] = []

    # Revenue ↑ + Profit ↓ → margin sacrifice
    if _up(d.get(value)) and _down(d.get(profit)):
        obs.append(_mk([value, profit], "margin_sacrifice",
            f"{value} is rising while {profit} is falling",
            f"Growth is being purchased through margin sacrifice — each incremental unit of "
            f"{value} is converting to less {profit}.", d, [value, profit]))

    # Revenue ↑ + Margin ↓ → margin compression
    if _up(d.get(value)) and _down(d.get(margin)):
        obs.append(_mk([value, margin], "margin_compression",
            f"{value} is growing but {margin} is compressing",
            f"Top-line growth is masking weakening unit economics; profitability per unit of "
            f"{value} is eroding.", d, [value, margin]))

    # Revenue ↑ + Customers flat/down → monetization (spend per customer up)
    if _up(d.get(value)) and _flat_or_down(d.get(customers)):
        obs.append(_mk([value, customers], "monetization",
            f"{value} is rising while {customers} is broadly flat",
            f"Growth is coming from deeper monetization of existing relationships — customers are "
            f"spending more — rather than from new-customer acquisition.", d, [value, customers]))

    # Revenue flat + Orders ↑ → AOV declining
    if _flat(d.get(value)) and _up(d.get(orders)):
        obs.append(_mk([value, orders], "aov_decline",
            f"{value} is flat while {orders} is rising",
            f"Average order value is declining — more transactions are producing the same "
            f"{value}, signalling smaller baskets or discounting.", d, [value, orders]))

    # Orders ↑ + Customers flat → repeat-purchase intensity
    if _up(d.get(orders)) and _flat(d.get(customers)):
        obs.append(_mk([orders, customers], "repeat_purchase",
            f"{orders} is rising while {customers} is flat",
            f"Existing customers are purchasing more frequently — repeat-purchase intensity is "
            f"increasing without a wider customer base.", d, [orders, customers]))

    return obs[:max_obs]


# ── helpers ──────────────────────────────────────────────────────────────────────

def _mk(metrics, kind, observation, implication, deltas, used) -> RelationshipObservation:
    mags = [abs(deltas.get(m) or 0.0) for m in used]
    conf = round(min(0.9, 0.55 + sum(mags) / 200.0), 3)
    return RelationshipObservation(metrics=[m for m in metrics if m], kind=kind,
                                   observation=observation + ".", implication=implication,
                                   confidence=conf)


def _up(v):   return v is not None and v >= _MATERIAL
def _down(v): return v is not None and v <= -_MATERIAL
def _flat(v): return v is not None and abs(v) <= _FLAT
def _flat_or_down(v): return v is not None and v <= _FLAT


def _role_map(figures, ranking) -> dict[str, str]:
    """Pick one metric per business role from the figures, by MetricRole then name fallback."""
    metrics = list(getattr(figures, "figures", {}).keys())
    roles: dict[str, str] = {}

    def role_of(m):
        if ranking is None or not hasattr(ranking, "profile"):
            return None
        p = ranking.profile(m)
        r = getattr(getattr(p, "role", None), "value", None) if p else None
        return r

    def importance(m):
        if ranking is None or not hasattr(ranking, "profile"):
            return 0.0
        p = ranking.profile(m)
        return getattr(p, "importance_score", 0.0) if p else 0.0

    # value = the most important currency/strategic metric whose name isn't profit/margin
    strat = sorted((m for m in metrics if role_of(m) in ("derived_strategic", "strategic")),
                   key=lambda m: -importance(m))
    for m in strat:
        if not _name_is(m, "profit", "margin", "cost"):
            roles["value"] = m
            break
    if "value" not in roles:
        roles["value"] = _first_by_name(metrics, "revenue", "sales") or (strat[0] if strat else None)

    roles["profit"] = _first_by_name(metrics, "profit", "margin $", "gross") \
        or next((m for m in strat if _name_is(m, "profit")), None)
    roles["margin"] = next((m for m in metrics if role_of(m) == "ratio" and _name_is(m, "margin")), None) \
        or _first_by_name(metrics, "margin")
    roles["customers"] = next((m for m in metrics if role_of(m) == "count" and _name_is(m, "customer")), None) \
        or _first_by_name(metrics, "customer")
    roles["orders"] = next((m for m in metrics if role_of(m) == "count" and _name_is(m, "order")), None) \
        or _first_by_name(metrics, "order")
    return {k: v for k, v in roles.items() if v}


def _name_is(metric: str, *needles: str) -> bool:
    n = (metric or "").lower()
    return any(x in n for x in needles)


def _first_by_name(metrics, *needles):
    for m in metrics:
        if _name_is(m, *needles):
            return m
    return None
