"""
Phase 43B — column role annotation.

For every measure, dimension and time field in the semantic model, infer a
:class:`ConceptRole` (revenue / cost / quantity / rating / location / …) from the
business name plus the structural facts the pipeline already established (format hint,
metric type, calculated flag). Deterministic and domain-neutral: this is the conceptual
vocabulary that domain detection (43A) and the KPI library (43C) reason over.
"""

from __future__ import annotations

import re

from semantic_model.models import MetricType, SemanticModel

from .models import ColumnAnnotation, ConceptRole


def _norm(name: str) -> str:
    """camelCase/underscore → spaced lowercase ('OrderQuantity' → 'order quantity')."""
    s = re.sub(r"[_\-]+", " ", name or "")
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
    return re.sub(r"\s+", " ", s).lower().strip()


def _has(text: str, *tokens: str) -> bool:
    padded = f" {text} "
    return any(f" {t} " in padded for t in tokens)


# Concept vocab over the normalised name. Order matters: earlier wins.
_REVENUE = ("revenue", "sales", "gmv", "turnover", "amount", "income", "takings",
            "net sales", "gross sales", "billings", "proceeds")
# Billed amounts that are money IN to the business (telco MonthlyCharges, insurance premiums,
# SaaS recurring charges) — matched by substring so plurals/compounds are caught. NOT a cost:
# a freight/shipping/late charge is excluded so it still reads as COST below.
_BILLED_REVENUE = ("charge", "premium", "recurring", "mrr", "arr", "subscription fee", "billed")
_NOT_BILLED = ("freight", "shipping", "late", "penalty", "overage", "service charge")
# Phase 44 domain concepts.
_RETENTION = ("tenure", "lifetime", "longevity", "loyalty", "membership length", "subscription length")
_OUTCOME = ("churn", "churned", "conversion", "converted", "readmission", "readmit", "renewed",
            "attrition", "default", "survived", "outcome")
_UTILIZATION = ("utilization", "occupancy", "load factor", "capacity used", "oee", "uptime")
_THROUGHPUT = ("throughput", "units produced", "produced", "shipments", "processed", "output volume")
_DEMOGRAPHIC = ("bmi", "smoker", "gender", "dependents", "children", "marital", "ethnicity",
                "household size")
_PROFIT = ("profit", "gross profit", "net profit", "earnings", "ebitda", "contribution")
_COST = ("cost", "cogs", "expense", "expenses", "spend", "freight", "shipping", "fee",
         "charge", "overhead", "cogp")
_PRICE = ("price", "rate", "unit price", "list price", "msrp", "tariff")
_QUANTITY = ("quantity", "qty", "units", "volume", "count", "number sold", "unit sold",
             "units sold", "rentals", "bookings", "orders", "transactions", "shipments")
# Physical units of volume/mass. A 'sales'/'revenue'-named column carrying one of these is a
# VOLUME (quantity), not money — e.g. fuel "Sales Liters" dispensed, not rupees.
_VOLUME_UOM = ("liter", "liters", "litre", "litres", "kl", "kiloliter", "kilolitre",
               "gallon", "gallons", "barrel", "barrels", "bbl", "ton", "tons", "tonne", "tonnes")
_DISCOUNT = ("discount", "rebate", "markdown", "promo")
_RATING = ("rating", "review", "stars", "satisfaction", "csat", "nps", "score review",
           "review score", "feedback")
_PERFORMANCE = ("points", "wins", "win", "goals", "podium", "podiums", "position", "rank",
                "ranking", "standing", "medals", "titles", "championship", "laps", "grid")
_INVENTORY = ("stock", "in stock", "on order", "reorder", "on hand", "inventory",
              "balance", "level", "backlog", "outstanding", "headcount", "available")
_TENURE = ("tenure", "age", "duration", "elapsed", "days", "months", "years", "lifetime",
           "recency", "frequency")
_LOCATION = ("country", "region", "state", "province", "city", "zip", "postal", "address",
             "location", "territory", "continent", "district", "county", "geography",
             "latitude", "longitude", "market")
_STATUS = ("status", "stage", "state", "phase", "condition", "flag", "is ", "active",
           "type", "kind")
_CATEGORY = ("category", "genre", "segment", "class", "classification", "group", "family",
             "department", "division", "tier", "brand", "line")
_NAME = ("name", "title", "label", "description", "subject", "comment", "text", "note")


# ── measures ──────────────────────────────────────────────────────────────────────

def _measure_concept(name: str, fmt: str, mtype: MetricType, is_calc: bool) -> tuple[ConceptRole, float, str]:
    n = _norm(name)
    currency = fmt == "currency"
    percent = fmt == "percent"

    if percent and (_has(n, *("margin",)) or "margin" in n):
        return ConceptRole.MARGIN, 0.9, "percent + 'margin'"
    if _has(n, *_PROFIT) or "profit" in n:
        return ConceptRole.PROFIT, 0.85, "name=profit"
    if _has(n, *_DISCOUNT) or "discount" in n:
        return ConceptRole.DISCOUNT, 0.8, "name=discount"
    # Price is a per-unit attribute: only when not also a quantity/total word.
    if (_has(n, *_PRICE) or "price" in n or n.endswith(" rate")) and not _has(n, *_QUANTITY):
        # An additive 'Revenue'-style calc named with 'price' (GMV=SUM price) is still revenue.
        if is_calc and (_has(n, *_REVENUE) or "gmv" in n or "revenue" in n):
            return ConceptRole.REVENUE, 0.85, "calculated revenue"
        return ConceptRole.PRICE, 0.75, "name=price/rate (per-unit)"
    # A money-named column measured in a physical volume unit (litres, tonnes, gallons) is a
    # VOLUME, not revenue — e.g. fuel "Sales Liters". A physical unit is never money, so this
    # overrides even a mis-detected currency format; a per-unit rate ("Revenue per Tonne") is
    # excluded so it stays a price. Plain "Sales"/"Revenue INR" (no UoM) are unaffected.
    if (_has(n, *_REVENUE) or "sales" in n) and _has(n, *_VOLUME_UOM) and "per " not in n:
        return ConceptRole.QUANTITY, 0.8, "name=sales in physical volume unit → quantity"
    if _has(n, *_REVENUE) or "revenue" in n or "gmv" in n or "sales" in n:
        return ConceptRole.REVENUE, 0.9 if currency else 0.7, "name=revenue/sales/gmv"
    # Phase 44 — a billed amount (MonthlyCharges, premium, recurring charge) is money IN, not a
    # cost. Substring-matched (so 'charges' is caught) and excludes freight/late/penalty charges.
    if any(b in n for b in _BILLED_REVENUE) and not any(x in n for x in _NOT_BILLED):
        return ConceptRole.REVENUE, 0.8 if currency else 0.65, "name=billed charge/premium → revenue"
    if any(t in n for t in _THROUGHPUT):
        return ConceptRole.THROUGHPUT, 0.7, "name=throughput/produced/shipments"
    if any(t in n for t in _UTILIZATION) or percent and any(t in n for t in ("occupancy", "load")):
        return ConceptRole.UTILIZATION, 0.7, "name=utilization/occupancy/OEE"
    if _has(n, *_RETENTION) or any(t in n for t in _RETENTION):
        return ConceptRole.RETENTION, 0.7, "name=tenure/lifetime → retention"
    if _has(n, *_COST) or "cost" in n:
        return ConceptRole.COST, 0.8, "name=cost/freight/expense"
    if _has(n, *_PERFORMANCE):
        return ConceptRole.PERFORMANCE, 0.8, "name=points/wins/position"
    if _has(n, *_RATING) or "rating" in n:
        return ConceptRole.RATING, 0.8, "name=rating/review"
    if _has(n, *_INVENTORY) or mtype is MetricType.SEMI_ADDITIVE:
        if _has(n, *_INVENTORY):
            return ConceptRole.INVENTORY, 0.75, "name=stock/inventory/level"
    if _has(n, *_QUANTITY) or "qty" in n:
        return ConceptRole.QUANTITY, 0.8, "name=quantity/units/volume"
    if currency:
        return ConceptRole.REVENUE, 0.45, "currency, unnamed → assume value"
    return ConceptRole.OTHER, 0.3, "no concept token"


# ── dimensions ──────────────────────────────────────────────────────────────────────

def _dimension_concept(name: str, kind: str, cardinality: int | None) -> tuple[ConceptRole, float, str]:
    n = _norm(name)
    if kind == "geographic" or _has(n, *_LOCATION):
        return ConceptRole.LOCATION, 0.85, "geographic"
    # Phase 44 — a low-cardinality result flag (Churn, Converted, Default) is the OUTCOME the
    # analysis exists to explain; a population attribute (smoker, gender) is DEMOGRAPHIC.
    if any(t in n for t in _OUTCOME) and (cardinality is None or cardinality <= 6):
        return ConceptRole.OUTCOME, 0.75, "low-cardinality result flag → outcome"
    if any(t in n for t in _DEMOGRAPHIC):
        return ConceptRole.DEMOGRAPHIC, 0.7, "population attribute → demographic"
    if _has(n, *_RATING):
        return ConceptRole.RATING, 0.7, "rating dimension"
    if _has(n, *_CATEGORY):
        return ConceptRole.CATEGORY, 0.75, "name=category/segment/genre"
    # Status = low-cardinality lifecycle state.
    if _has(n, *_STATUS) and (cardinality is None or cardinality <= 12):
        return ConceptRole.STATUS, 0.7, "low-cardinality status/state"
    if _has(n, *_NAME) or kind == "descriptive":
        return ConceptRole.ENTITY_NAME, 0.6, "descriptive label"
    return ConceptRole.CATEGORY, 0.4, "generic categorical"


def annotate_columns(model: SemanticModel) -> list[ColumnAnnotation]:
    """Annotate every measure, dimension and time field with a ConceptRole."""
    out: list[ColumnAnnotation] = []
    for e in model.entities:
        for m in e.measures:
            concept, conf, why = _measure_concept(
                m.name, m.format_hint, m.metric_type, m.is_calculated)
            col = m.ref.column if m.ref else m.name
            out.append(ColumnAnnotation(
                entity=e.name, table=e.table, column=col, field_kind="measure",
                concept=concept, confidence=conf, evidence=why, measure_name=m.name))
        for d in e.dimensions:
            concept, conf, why = _dimension_concept(d.name, d.kind, d.cardinality)
            out.append(ColumnAnnotation(
                entity=e.name, table=e.table, column=d.ref.column, field_kind="dimension",
                concept=concept, confidence=conf, evidence=why))
        for t in (e.time_dimensions or ([e.time_dimension] if e.time_dimension else [])):
            out.append(ColumnAnnotation(
                entity=e.name, table=e.table, column=t.ref.column, field_kind="time",
                concept=ConceptRole.TIMESTAMP, confidence=0.95, evidence="time dimension"))
    # Derived metrics (Profit, Margin %) live on the model, not an entity.
    for m in model.derived_metrics:
        concept, conf, why = _measure_concept(m.name, m.format_hint, m.metric_type, True)
        out.append(ColumnAnnotation(
            entity="(derived)", table="(derived)", column=m.name, field_kind="measure",
            concept=concept, confidence=conf, evidence=why, measure_name=m.name))
    return out
