"""
Derived-metric suggestion — deterministically proposes the calculated measures any
analyst defines first: Profit, Margin %, Average Order Value, Cost per Unit.

Pattern-based over the *names* of base measures (no LLM). Each rule fires only when
its required inputs exist and the output isn't already a base measure. This mirrors
the "calculated measures" / "derived tables" feature of Power BI & LookML, but kept
safe: derived metrics carry an explicit dependency list and an expression string —
the query planner evaluates them from validated parts, never as free SQL.
"""

from __future__ import annotations

from .models import Measure, MetricType


def suggest_derived_metrics(base: list[Measure],
                            owner_table: dict[str, str] | None = None) -> list[Measure]:
    """Propose derived measures from the additive/base measures available.

    ``owner_table`` maps each measure name → the table its owning entity is backed by (passed by
    the builder, which knows the entities). It is authoritative for CALCULATED measures (Revenue =
    SUM(price*qty) has no single ``ref`` but IS owned by the fact table); we fall back to ``ref``
    only when it's absent."""
    by_role = _index_by_role(base)
    existing = {m.name.lower() for m in base}
    out: list[Measure] = []

    # Table each base measure lives on — a derived ratio/difference MUST combine operands at the
    # SAME grain (same table). Pairing measures from unrelated tables (Olist order_items.price /
    # products.product_photos_qty) makes the planner emit `FROM a, b` with no join = a CARTESIAN
    # PRODUCT: a meaningless number AND a 3.7-billion-row query. Names alone can't catch this.
    owner_table = owner_table or {}
    table_of = {m.name: owner_table.get(m.name) or (m.ref.table if m.ref else None) for m in base}

    def _same_table(a: str | None, b: str | None) -> bool:
        ta, tb = table_of.get(a), table_of.get(b)
        # A calculated/derived input (Revenue = SUM(price*qty)) has no single ref table; trust it
        # (it was synthesized on the fact). Only BLOCK when both sides have a known, differing table.
        return not (ta and tb and ta != tb)

    def add(name, expr, deps, fmt, mtype=MetricType.DERIVED):
        if name.lower() in existing or any(o.name == name for o in out):
            return
        out.append(Measure(
            name=name, aggregation="EXPR", metric_type=mtype, format_hint=fmt,
            expression=expr, depends_on=deps,
            description=f"Derived: {expr}",
        ))

    revenue = by_role.get("revenue")
    cost = by_role.get("cost")
    profit = by_role.get("profit")
    quantity = by_role.get("quantity")
    # Same-grain guard: drop a cross-table quantity/cost so we never synthesize a cartesian ratio.
    if cost and not _same_table(revenue, cost):
        cost = None
    if quantity and not _same_table(revenue, quantity):
        quantity = None

    # FIX 5 (Phase 41): Profit/Margin require BOTH a real revenue source AND a real cost source.
    # "Real" = an extensive total (ADDITIVE) or a calculated measure — NOT a per-unit/averageable
    # cost. Without this, DVD Rental synthesized Profit = Σ(payment.amount) − Σ(replacement_cost),
    # a meaningless number across two different grains. If either side is missing, suppress and log.
    import logging
    log = logging.getLogger(__name__)

    # Profit = Revenue - Cost
    if revenue and cost and not profit:
        add("Profit", f"{revenue} - {cost}", [revenue, cost], "currency")
        profit = "Profit"
    elif (revenue and not cost) or (cost and not revenue):
        log.info("Phase 41: Profit/Margin suppressed — need both revenue AND cost "
                 "(revenue=%r, cost=%r); a per-unit cost is not a valid Profit basis.",
                 revenue, cost)

    # Margin % = Profit / Revenue   (non-additive ratio)
    if revenue and (profit):
        add("Margin %", f"{profit} / {revenue}", [profit, revenue], "percent",
            MetricType.NON_ADDITIVE)

    # Average Order Value = Revenue / Order count  (ratio)
    if revenue and quantity:
        add("Average Value per Unit", f"{revenue} / {quantity}", [revenue, quantity],
            "currency", MetricType.NON_ADDITIVE)

    return out


# ── Phase 44D — domain-specific derived KPIs (per-entity revenue ratios) ───────────────
# Runs AFTER count measures + enrichment are attached (unlike suggest_derived_metrics, which
# runs pre-count). Synthesizes the per-entity revenue ratio that IS the headline KPI for
# subscription-economics domains — ARPU for SaaS/telecom, Average Premium for insurance — using
# the same validated EXPR/ratio machinery as Margin/AOV (no new SQL path, computed from parts).
#
# Gated to domains where the per-entity ratio is canonical, so retail/marketplace decks (which
# lead with TOTAL revenue) are untouched. Honest boundary: outcome-RATE KPIs (Churn %, conversion)
# are a conditional share over an OUTCOME dimension — they need query-execution wiring into the
# dashboard layer (out of the semantic scope) and are deliberately NOT faked here.
_DOMAIN_RATIO_KPI = {
    "saas":    ("ARPU", "Average Revenue Per Account"),
    "telecom": ("ARPU", "Average Revenue Per Subscriber"),
    "insurance": ("Average Premium", "Average Premium Per Policyholder"),
}
# Entity-count name tokens, best-first — the denominator for the per-entity ratio.
_COUNT_PREFERENCE = ("subscriber", "customer", "account", "member", "policyholder",
                     "policy", "client", "user", "record")


def suggest_domain_kpis(model) -> list:
    """Append per-entity revenue-ratio KPIs (ARPU / Average Premium) for the domains where they
    are the canonical headline metric. Pure function of the assembled model + its enrichment;
    returns the new Measures (also appended to ``model.derived_metrics``). No-op otherwise."""
    enr = getattr(model, "enrichment", None)
    if not enr or not enr.get("isConfident"):
        return []
    spec = _DOMAIN_RATIO_KPI.get(enr.get("domain"))
    if not spec:
        return []
    name, label = spec

    measures = list(model.all_measures())
    existing = {m.name.lower() for m in measures}
    if name.lower() in existing:
        return []

    # Numerator: a confident REVENUE-concept measure that is an extensive total (not a per-unit
    # average/ratio) — the same money the deck already leads with (Monthly Charges, Charges).
    concepts = enr.get("measureConcepts") or {}
    revenue = next((m.name for m in measures
                    if concepts.get(m.name) == "revenue"
                    and m.metric_type in (MetricType.ADDITIVE, MetricType.DERIVED)), None)
    if not revenue:
        return []

    # Denominator: the best available entity count (COUNT measure), preferring a real entity
    # count over the fact-grain Record Count.
    counts = [m.name for m in measures if (m.aggregation or "").upper() in ("COUNT", "COUNT_DISTINCT")]
    if not counts:
        return []
    def _count_rank(n: str) -> int:
        low = n.lower()
        for i, tok in enumerate(_COUNT_PREFERENCE):
            if tok in low:
                return i
        return len(_COUNT_PREFERENCE)
    count = sorted(counts, key=_count_rank)[0]

    kpi = Measure(
        name=name, aggregation="EXPR", metric_type=MetricType.NON_ADDITIVE,
        format_hint="currency", expression=f"{revenue} / {count}",
        depends_on=[revenue, count], description=f"{label}: {revenue} / {count}")
    model.derived_metrics.append(kpi)
    return [kpi]


# ── role inference over measure names ────────────────────────────────────────────

_ROLE_KEYWORDS = {
    "revenue": ("revenue", "sales", "gmv", "income", "amount", "turnover"),
    "cost": ("cost", "expense", "cogs", "spend"),
    "profit": ("profit", "margin_value", "earnings", "net"),
    "quantity": ("quantity", "qty", "units", "volume", "count"),
}
# A physical unit of volume/mass — a 'sales'-named measure carrying one of these words is a
# VOLUME (quantity), never revenue, so Profit is not bound to it (e.g. fuel "Sales Liters").
_VOLUME_UOM = {"liter", "liters", "litre", "litres", "kl", "gallon", "gallons",
               "barrel", "barrels", "bbl", "ton", "tons", "tonne", "tonnes"}
# Demand-generation spend is opex, not a cost-of-goods basis for GROSS profit; binding it as the
# 'cost' side fabricates a meaningless Profit = Revenue − Marketing. Phase 41: Profit needs a real cost.
_NON_COGS_SPEND = ("marketing", "advertis", "promo", "campaign", "publicity")


def _index_by_role(measures: list[Measure]) -> dict[str, str]:
    """Map a canonical role → the best matching measure NAME.

    Prefers a *calculated/additive total* (synthesized Revenue, Cost) over a per-unit
    column (Unit Price, Unit Cost): summing a per-unit intensive quantity is meaningless,
    so Profit = Revenue − Cost must bind to the extensive totals, never SUM(unit cost)."""
    def _priority(m: Measure) -> tuple:
        is_calc = 0 if getattr(m, "is_calculated", False) else 1
        is_additive = 0 if m.metric_type is MetricType.ADDITIVE else 1
        return (is_calc, is_additive)

    # Roles that feed Profit/Margin must bind to an EXTENSIVE total (ADDITIVE) or a calculated
    # measure — never a per-unit/averageable column. (FIX 5: replacement_cost is SEMI_ADDITIVE
    # after Phase 41, so it no longer qualifies as the 'cost' basis for Profit.)
    _extensive_roles = {"revenue", "cost", "profit"}

    def _is_extensive(m: Measure) -> bool:
        return m.metric_type is MetricType.ADDITIVE or getattr(m, "is_calculated", False) \
            or m.metric_type is MetricType.DERIVED

    index: dict[str, str] = {}
    for m in sorted(measures, key=_priority):
        low = m.name.lower()
        col = (m.ref.column.lower() if m.ref else "")
        words = set(low.split()) | set(col.split())
        for role, kws in _ROLE_KEYWORDS.items():
            if role in index:
                continue
            if role in _extensive_roles and not _is_extensive(m):
                continue
            if not any(k in low or k in col for k in kws):
                continue
            # A 'sales'-named physical volume (litres/tonnes) is a quantity, not revenue.
            if role == "revenue" and words & _VOLUME_UOM:
                continue
            # Marketing/promo/ad spend is opex — not a valid cost basis for gross Profit.
            if role == "cost" and any(t in low for t in _NON_COGS_SPEND):
                continue
            index[role] = m.name
    return index
