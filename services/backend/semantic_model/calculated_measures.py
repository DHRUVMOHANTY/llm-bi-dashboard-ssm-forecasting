"""
Calculated-measure synthesis (Phase 22, slice 1).

The keystone of grain-aware analytics: most transactional schemas don't store
Revenue as a column — it's implied by ``UnitPrice * Quantity * (1 - Discount)`` on the
order-line fact (Northwind is the canonical example). Without synthesizing it, no amount
of metric ranking can surface Revenue/Profit/Margin, because there is nothing to rank.

This module deterministically detects the per-unit-price + quantity (+ discount, + unit
cost) pattern on a line-item fact and attaches **calculated measures** whose value is a
row-level formula the metric engine aggregates correctly (SUM of the per-row product,
never product-of-sums). It mirrors the "calculated field" of Power BI / Looker / Tableau,
but stays safe: the formula is a typed :class:`RowExpr`, never free SQL.

Profit and Margin % are only created when a cost column actually exists — fabricating a
cost would produce confident-but-wrong numbers, which is worse than an absent metric.
"""

from __future__ import annotations

import re

from metric_engine.models import RowExpr

from .models import Entity, FieldRef, Measure, MetricType


def _norm(name: str) -> str:
    """camelCase/underscore → spaced lowercase, so 'UnitPrice' exposes 'unit price'."""
    s = re.sub(r"[_\-]+", " ", name)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.lower().strip()


# Column-role detection over a measure's *physical* column name (grain-faithful).
def _is_price(col: str, format_hint: str = "number") -> bool:
    if format_hint == "percent":
        # A percentage is a rate/ratio (attrition rate, retention rate, absenteeism rate…),
        # never a per-unit price — without this guard, any "*_rate" KPI column gets
        # mistaken for a billing rate (the intended match, e.g. "hourly_rate"/"day_rate")
        # and Revenue/Cost/Profit get fabricated from it (Phase 64B).
        return False
    n = _norm(col)
    return ("price" in n or "rate" in n) and "discount" not in n


def _is_quantity(col: str) -> bool:
    n = _norm(col)
    if any(bad in n for bad in ("in stock", "on order", "reorder", "stock", "on hand")):
        return False  # inventory levels are not transaction quantities
    return "quantity" in n or "qty" in n or n in ("units", "volume", "unit sold", "units sold")


def _is_return_quantity(col: str) -> bool:
    """A return/refund/cancellation quantity is not a sales quantity — it must never seed Revenue."""
    n = _norm(col)
    return any(bad in n for bad in ("return", "refund", "cancel", "void", "credit"))


def _is_discount(col: str) -> bool:
    return "discount" in _norm(col)


def _is_unit_cost(col: str, format_hint: str = "number") -> bool:
    if format_hint == "percent":
        return False  # a cost-of-X percentage (e.g. "cost variance rate") is not a unit cost basis
    n = _norm(col)
    return ("cost" in n or "cogs" in n) and "customer" not in n


_REVENUE_SYNONYMS = ("revenue", "sales", "gmv", "turnover", "net sales", "gross sales")


def synthesize_calculated_measures(entities: list[Entity],
                                   parent_tables: set[str] | None = None,
                                   relationships=None) -> list[Measure]:
    """Attach calculated measures (Revenue, Cost, …) to line-item facts, in place.

    ``parent_tables`` = tables referenced as the "one" side of a join (catalogs/dimensions like
    Film/Product). The no-quantity GMV = SUM(price) path is skipped on them so a per-unit price
    list (film.rental_rate, beside an audit ``last_update``) is never summed into a fabricated
    Revenue. Returns the list of measures created (also appended to their entity).

    ``relationships`` = the declared N:1 graph. Enables the **cross-table** recipe (Phase 43D):
    when the fact has a quantity but its per-unit price lives on an N:1 parent dimension (e.g.
    AdventureWorks Sales.OrderQuantity × Products.ProductPrice), Revenue is synthesized as a
    snowflake measure over the join. Safe because N:1 never fans out the fact rows; only ever
    applies to multi-table SQL sources (a flattened CSV keeps price+qty on one table)."""
    parent_tables = parent_tables or set()
    # Don't synthesize Revenue if the model already has a revenue-like measure anywhere.
    existing_names = {_norm(m.name) for e in entities for m in e.measures}
    has_revenue = any(any(s in n for s in _REVENUE_SYNONYMS) for n in existing_names)

    created: list[Measure] = []
    # Prefer facts, but a flat single-table source (a CSV with no keys/time) won't be
    # classified as a fact — the price×quantity pattern itself is the line-item evidence.
    ordered = sorted(entities, key=lambda e: 0 if e.role == "fact" else 1)

    # Phase 43D cross-table: a fact with a quantity but no own price, whose N:1 parent carries a
    # per-unit price → Revenue = SUM(qty × parent.price). Tried before the single-table loop so a
    # genuine fact (Sales) isn't skipped for lacking an own price column.
    if not has_revenue and relationships:
        xtab = _cross_table_revenue(ordered, relationships, parent_tables, entities)
        if xtab:
            created.extend(xtab)
            has_revenue = True

    for e in ordered:
        price = next((m for m in e.measures if m.ref and _is_price(m.ref.column, m.format_hint)), None)
        qty = next((m for m in e.measures if m.ref and _is_quantity(m.ref.column)), None)
        if price is None:
            continue  # no per-unit price to extend into a transaction total
        # FIX 4 (Phase 42): a transaction line-item fact may carry a price but NO explicit quantity
        # column — each row IS one line, so GMV/Revenue = SUM(price). Only do this on a genuine
        # transaction line-item: it has a time spine AND is NOT a catalog/parent table (whose PK is
        # referenced elsewhere). This rejects a Film catalog whose audit last_update looks like time.
        if qty is None and (e.time_dimension is None or (price.ref and price.ref.table in parent_tables)):
            continue

        tbl = price.ref.table
        ent = price.ref.entity
        discount = next((m for m in e.measures if m.ref and _is_discount(m.ref.column)), None)
        unit_cost = next((m for m in e.measures if m.ref and _is_unit_cost(m.ref.column, m.format_hint)), None)

        if not has_revenue:
            if qty is not None:
                rev_expr = RowExpr.binop("*", RowExpr.col(tbl, price.ref.column),
                                         RowExpr.col(tbl, qty.ref.column))
                if discount is not None:
                    rev_expr = RowExpr.binop(
                        "*", rev_expr,
                        RowExpr.binop("-", RowExpr.const(1.0), RowExpr.col(tbl, discount.ref.column)))
                desc = "UnitPrice × Quantity" + (" × (1 − Discount)" if discount is not None else "")
            else:
                rev_expr = RowExpr.col(tbl, price.ref.column)        # one line = one unit
                desc = "SUM of line-item price (GMV)"
            rev = _calc_measure("Revenue", ent, tbl, price.ref.column, rev_expr, "currency", desc)
            e.measures.append(rev)
            created.append(rev)

            # Cost = unit_cost (× qty when a quantity exists) → enables Profit / Margin % downstream.
            if unit_cost is not None:
                cost_expr = (RowExpr.binop("*", RowExpr.col(tbl, unit_cost.ref.column),
                                           RowExpr.col(tbl, qty.ref.column))
                             if qty is not None else RowExpr.col(tbl, unit_cost.ref.column))
                cost = _calc_measure("Cost", ent, tbl, unit_cost.ref.column, cost_expr,
                                     "currency", "Unit Cost" + (" × Quantity" if qty is not None else ""))
                e.measures.append(cost)
                created.append(cost)

        # Only synthesize on the first qualifying fact (the transactional grain).
        break

    return created


def _cross_table_revenue(ordered_entities, relationships, parent_tables, entities) -> list[Measure]:
    """Phase 43D — Revenue = SUM(fact.qty × parent.price) for a snowflake price.

    Fires only when a fact (with a time spine and a quantity but NO own price column) has a
    declared N:1 parent that carries a per-unit price. The measure is attributed to the FACT
    (so it ranks as a transaction total), but its row_expr spans both tables — the SQL planner
    resolves the N:1 join and the compiler evaluates the per-row product. N:1 is fan-safe."""
    by_table = {e.table: e for e in entities}

    def _price_parent(fact):
        """The N:1 parent of ``fact`` that carries a per-unit price (and maybe unit cost)."""
        for rel in relationships:
            if getattr(rel, "from_table", None) != fact.table:
                continue
            card = getattr(getattr(rel, "cardinality", None), "value", None)
            if card is not None and card != "N:1":
                continue  # never join a one-to-many — it would fan out the fact rows
            parent = by_table.get(getattr(rel, "to_table", None))
            if parent is None:
                continue
            price = next((m for m in parent.measures if m.ref and _is_price(m.ref.column, m.format_hint)), None)
            if price is not None:
                cost = next((m for m in parent.measures if m.ref and _is_unit_cost(m.ref.column, m.format_hint)), None)
                return parent, price, cost
        return None

    # Collect every fact that could seed a cross-table Revenue: a transaction grain (own event
    # time, no own price) with a SALES quantity (never a return/refund) and a price-bearing N:1
    # parent. Pick the LARGEST such fact — the main sales ledger (Sales 56k), never Returns (1.8k).
    candidates = []
    for fact in ordered_entities:
        if fact.time_dimension is None or fact.table in parent_tables:
            continue
        if any(m.ref and _is_price(m.ref.column, m.format_hint) for m in fact.measures):
            continue
        qty = next((m for m in fact.measures
                    if m.ref and _is_quantity(m.ref.column) and not _is_return_quantity(m.ref.column)),
                   None)
        if qty is None:
            continue
        pp = _price_parent(fact)
        if pp is None:
            continue
        candidates.append((fact, qty, pp))

    if not candidates:
        return []
    candidates.sort(key=lambda c: (c[0].row_count or 0), reverse=True)
    fact, qty, (parent, price, unit_cost) = candidates[0]

    rev_expr = RowExpr.binop("*", RowExpr.col(fact.table, qty.ref.column),
                             RowExpr.col(parent.table, price.ref.column))
    rev = _calc_measure("Revenue", fact.name, fact.table, qty.ref.column, rev_expr,
                        "currency", f"Quantity × {parent.name} unit price (cross-table)")
    out = [rev]
    fact.measures.append(rev)
    if unit_cost is not None:
        cost_expr = RowExpr.binop("*", RowExpr.col(fact.table, qty.ref.column),
                                  RowExpr.col(parent.table, unit_cost.ref.column))
        cost = _calc_measure("Cost", fact.name, fact.table, qty.ref.column, cost_expr,
                             "currency", f"Quantity × {parent.name} unit cost (cross-table)")
        fact.measures.append(cost)
        out.append(cost)
    return out


def _calc_measure(name, entity, table, rep_column, row_expr, fmt, desc) -> Measure:
    """A calculated measure: additive, currency, valued by a per-row formula."""
    return Measure(
        name=name,
        ref=FieldRef(entity=entity, table=table, column=rep_column),  # representative (for grain/joins)
        aggregation="SUM",
        metric_type=MetricType.ADDITIVE,
        format_hint=fmt,
        row_expr=row_expr,
        is_calculated=True,
        description=f"Calculated: {desc}",
    )
