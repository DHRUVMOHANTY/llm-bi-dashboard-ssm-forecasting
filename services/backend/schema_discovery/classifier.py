"""
Schema discovery engine — classifies each connector column into an analytical
role and infers the table's place in a star/snowflake schema.

100% deterministic: identical structure → identical profile. No LLM, no sampling
randomness beyond what the connector already fixed. Decisions are layered so the
most certain signals (declared keys, types) win over name heuristics.
"""

from __future__ import annotations

import re

from data_connectors.models import (
    NUMERIC_TYPES,
    TEMPORAL_TYPES,
    NormalizedType,
    TableDescriptor,
)

from . import keywords as kw
from .models import (
    NumericSemantic,
    SemanticField,
    SemanticRole,
    SemanticTableProfile,
)

# A dimension column with more distinct values than this (in-sample) reads as
# free-text/descriptive rather than a slice-able category.
_HIGH_CARDINALITY = 30


def discover_table(table: TableDescriptor) -> SemanticTableProfile:
    """Classify every column of ``table`` and infer the table's analytical shape."""
    fk_columns = {fk.column for fk in table.foreign_keys}
    fk_targets = {fk.column: fk.ref_table for fk in table.foreign_keys}

    fields = [
        _classify_column(col, table, fk_columns, fk_targets)
        for col in table.columns
    ]

    measures = [f.column for f in fields if f.role is SemanticRole.MEASURE]
    dimensions = [f.column for f in fields if f.role is SemanticRole.DIMENSION]
    identifiers = [f.column for f in fields if f.role is SemanticRole.IDENTIFIER]
    time_fields = [f for f in fields if f.role is SemanticRole.TIME]
    time_field = time_fields[0].column if time_fields else None

    profile = SemanticTableProfile(
        table=table.name,
        schema_name=table.schema_name,
        row_count=table.row_count,
        is_view=table.kind == "view",
        fields=fields,
        measures=measures,
        dimensions=dimensions,
        identifiers=identifiers,
        time_field=time_field,
    )
    profile.table_role = _infer_table_role(fields, table)
    profile.entity_hint = _entity_hint(table.name)
    profile.grain_hint = time_fields[0].time_grain if time_fields else None
    return profile


# ── per-column classification ───────────────────────────────────────────────────

def _classify_column(col, table: TableDescriptor, fk_columns, fk_targets) -> SemanticField:
    name = col.name
    ntype = col.normalized_type
    # FIX 1 (Phase 41): match every keyword lexicon on the NORMALIZED name so
    # camelCase/PascalCase keys (CustomerKey, SalesTerritoryKey, ProductID) expose their
    # 'key'/'id' tokens. Previously the word-boundary matcher saw "customerkey" as one token
    # and the 'key' identifier hint never fired → the column was summed as a measure.
    norm = _normalize_match(name)
    is_pk = col.primary_key or name in table.primary_keys
    is_fk = name in fk_columns

    # 1) Declared/obvious identifiers win first — keys are joins, never measures.
    id_suffix = kw.ends_with_id(name) or kw.ends_with_id(norm.replace(" ", "_"))
    id_kw = kw.matches(norm, kw.IDENTIFIER_KEYWORDS)
    if is_pk or is_fk or id_suffix or id_kw:
        return _identifier_field(col, is_pk, is_fk, id_suffix or id_kw, fk_targets)

    # 2) Time spine — by type, or by name when stored as string. Name match runs on the
    # NORMALIZED name so a camelCase string date ("OrderDate" stored as TEXT in a CSV load) is
    # still recognized as the time spine — without it no fact has time and primary-fact
    # selection collapses to raw metric weight (AdventureWorks picked Products over Sales).
    if ntype in TEMPORAL_TYPES or (
        kw.matches(norm, kw.TIME_KEYWORDS) and ntype in (NormalizedType.STRING, NormalizedType.UNKNOWN)
    ):
        return _time_field(col)

    # 3) Booleans → flags. Also catch the integer 0/1 flag (SeniorCitizen, is_active stored as
    # 0/1) BEFORE the numeric branch — otherwise the [0,1] ratio rule turns a demographic flag
    # into a (junk) averaged "measure".
    if ntype is NormalizedType.BOOLEAN or _looks_like_binary_flag(col, ntype):
        return SemanticField(
            column=name, role=SemanticRole.BOOLEAN_FLAG,
            normalized_type=ntype.value, confidence=0.9,
            reason="boolean type → flag dimension" if ntype is NormalizedType.BOOLEAN
            else "binary 0/1 integer → flag dimension",
            cardinality=col.distinct_in_sample, suggested_label=_titleize(name),
        )

    # 4) Numerics. FIX 3: a numeric is a MEASURE only with positive evidence (a measure/ratio
    # keyword or a [0,1] ratio sample). FIX 2: a keyword-less numeric that looks like a surrogate
    # key statistically (near-unique / monotonic integers) is an IDENTIFIER. This is what stops
    # CustomerKey/raceId/invoice_number from becoming billion-value KPIs.
    #
    # Phase 44 (generalization): if a keyword-less numeric is NEITHER an identifier (by name or by
    # statistics) NOR a code/year/zip by name, it is a genuine *continuous business measure* the
    # revenue-centric keyword lexicon simply doesn't have a word for (MonthlyCharges, charges, bmi,
    # tenure, kWh, throughput). We rescue it as a measure with a statistically-chosen aggregation
    # instead of dropping it to UNKNOWN — which is why out-of-domain datasets surfaced only
    # "Record Count" before. The two identifier guards stay IN FRONT, so no key is rescued.
    if ntype in NUMERIC_TYPES:
        ev = _measure_semantic(col, norm)
        if ev is not None:
            return _measure_field(col, norm, ev)
        sample_n = len(table.sample_rows or []) or len(col.sample_values or [])
        if _looks_like_identifier_stat(col, sample_n):
            return _identifier_field(col, is_pk, is_fk, None, fk_targets,
                                     statistical=True, sample_n=sample_n)
        if not is_identifier_like_name(name):
            return _rescue_numeric_measure(col, norm)
        return _ambiguous_numeric_field(col)

    # 5) Strings → dimension vs descriptive by cardinality + keyword.
    if ntype is NormalizedType.STRING:
        return _string_field(col)

    return SemanticField(
        column=name, role=SemanticRole.UNKNOWN,
        normalized_type=ntype.value, confidence=0.3,
        reason=f"unrecognized type {ntype.value}",
    )


def _identifier_field(col, is_pk, is_fk, id_match, fk_targets, *, statistical: bool = False,
                      sample_n: int = 0) -> SemanticField:
    basis = (
        "declared primary key" if is_pk else
        "declared foreign key" if is_fk else
        _stat_id_reason(col, sample_n) if statistical else
        f"name token {id_match!r}" if id_match else
        "identifier keyword"
    )
    return SemanticField(
        column=col.name, role=SemanticRole.IDENTIFIER,
        normalized_type=col.normalized_type.value,
        confidence=0.98 if (is_pk or is_fk) else (0.75 if statistical else 0.8),
        reason=f"identifier ({basis})",
        numeric_semantic=NumericSemantic.IDENTIFIER_LIKE if col.normalized_type in NUMERIC_TYPES else None,
        cardinality=col.distinct_in_sample,
        is_primary_key=is_pk,
        is_foreign_key=is_fk,
        suggested_label=_titleize(col.name),
        keyword_match=id_match if isinstance(id_match, str) else None,
    )


def _ambiguous_numeric_field(col) -> SemanticField:
    """FIX 3: a numeric column with no measure evidence and no identifier signal is left
    UNKNOWN — it is neither summed nor ranked. Defaulting it to an additive measure is the
    single most dangerous assumption in the pipeline (it is how surrogate keys became KPIs)."""
    return SemanticField(
        column=col.name, role=SemanticRole.UNKNOWN,
        normalized_type=col.normalized_type.value, confidence=0.45,
        reason="numeric without measure evidence → not aggregated (Phase 41 safety)",
        cardinality=col.distinct_in_sample,
        suggested_label=_titleize(col.name),
    )


# Substring (stem-tolerant) hints used only by the Phase 44 rescue path — chosen so plurals and
# compounds match ("monthly charges"→"charge", "total_charges"→"charge"), which the word-boundary
# matcher misses. EXTENSIVE = sums meaningfully (money/volume); INTENSIVE = average-only (a rate,
# score, or per-entity attribute that must never be summed across rows).
_EXTENSIVE_HINTS = ("charge", "amount", "revenue", "sales", "spend", "cost", "value", "payment",
                    "fee", "premium", "claim", "billing", "balance", "freight", "total", "gmv",
                    "consumption", "generation", "usage", "volume", "throughput", "shipment",
                    "quantity", "units")
_INTENSIVE_HINTS = ("bmi", "tenure", "age", "rate", "ratio", "percent", "score", "rating", "index",
                    "weight", "height", "temperature", "duration", "latency", "speed", "mileage",
                    "utilization", "occupancy", "efficiency", "density", "average", "avg", "median",
                    "per ", "yield")


def _looks_like_binary_flag(col, ntype) -> bool:
    """A 2-distinct integer column whose sample values are all in {0,1} is a flag, not a measure.
    Stops SeniorCitizen / is_churned(0/1) from being averaged into a vanity 'measure'."""
    if ntype not in NUMERIC_TYPES:
        return False
    nums = _int_sample(col)
    if nums is None or not nums:
        return False
    if (col.distinct_in_sample or len(set(nums))) > 2:
        return False
    return set(nums) <= {0, 1}


def _rescue_numeric_measure(col, norm: str) -> SemanticField:
    """Phase 44 — surface a keyword-less continuous numeric as a real measure (it cleared both
    identifier guards). Aggregation is chosen conservatively: AVERAGEABLE by default (never
    fabricates an inflated SUM), ADDITIVE only when the name carries an extensive money/volume
    stem. Lower confidence than a keyword measure so ranking still prefers named metrics."""
    extensive = any(h in norm for h in _EXTENSIVE_HINTS)
    intensive = any(h in norm for h in _INTENSIVE_HINTS)
    if extensive and not intensive:
        semantic, agg, why = NumericSemantic.ADDITIVE, "SUM", "extensive money/volume name → SUM"
    else:
        semantic, agg, why = (NumericSemantic.AVERAGEABLE, "AVG",
                              "continuous numeric, no additive evidence → average-only")
    return SemanticField(
        column=col.name, role=SemanticRole.MEASURE,
        normalized_type=col.normalized_type.value, confidence=0.6,
        reason=f"rescued numeric measure ({why})",
        numeric_semantic=semantic, aggregation=agg,
        cardinality=col.distinct_in_sample, suggested_label=_titleize(col.name),
    )


# ── statistical identifier detection (FIX 2) ─────────────────────────────────────
_STAT_ID_MIN_SAMPLE = 8       # need enough rows for the ratio/monotonic signal to mean anything
_STAT_ID_DISTINCT_RATIO = 0.9  # near-unique integer column → surrogate / natural key


def _int_sample(col) -> list[int] | None:
    """Integer-valued sample (keys are integers; continuous measures are floats). Returns None
    if the column carries any non-integer numeric value."""
    nums = [v for v in (col.sample_values or [])
            if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not nums:
        return None
    if any(isinstance(v, float) and not float(v).is_integer() for v in nums):
        return None
    return [int(v) for v in nums]


def _distinct_ratio(col, sample_n: int) -> float:
    """distinct / sampled-rows, correctly bounded to [0,1]. ``distinct_in_sample`` is counted over
    the sampled ROWS, so the denominator must be the sample-row count — not len(sample_values),
    which the connector may truncate (that gave impossible ratios > 1 and false-positive keys)."""
    n = sample_n or len(col.sample_values or [])
    distinct = col.distinct_in_sample or 0
    if not n:
        return 0.0
    return min(distinct / n, 1.0)


def _looks_like_identifier_stat(col, sample_n: int) -> bool:
    nums = _int_sample(col)
    if not nums or len(nums) < _STAT_ID_MIN_SAMPLE:
        return False
    # near-unique integer column (row_count ≈ distinct_count) → surrogate / natural key
    if _distinct_ratio(col, sample_n) >= _STAT_ID_DISTINCT_RATIO:
        return True
    # strictly monotonic increasing integers → autoincrement id / sequence
    if all(nums[i] < nums[i + 1] for i in range(len(nums) - 1)):
        return True
    return False


def _stat_id_reason(col, sample_n: int) -> str:
    ratio = _distinct_ratio(col, sample_n)
    if ratio >= _STAT_ID_DISTINCT_RATIO:
        return f"statistical: integer distinct_ratio {ratio:.2f} ≥ {_STAT_ID_DISTINCT_RATIO}"
    return "statistical: monotonic increasing integers (surrogate key)"


def _time_field(col) -> SemanticField:
    return SemanticField(
        column=col.name, role=SemanticRole.TIME,
        normalized_type=col.normalized_type.value,
        confidence=0.95 if col.normalized_type in TEMPORAL_TYPES else 0.7,
        reason="temporal type" if col.normalized_type in TEMPORAL_TYPES else "date-like name",
        time_grain=_infer_grain(col),
        suggested_label=_titleize(col.name),
        keyword_match=kw.matches(col.name, kw.TIME_KEYWORDS),
    )


def _measure_field(col, norm: str, ev: tuple[NumericSemantic, str, str]) -> SemanticField:
    semantic, agg, reason = ev
    return SemanticField(
        column=col.name, role=SemanticRole.MEASURE,
        normalized_type=col.normalized_type.value,
        confidence=0.9,
        reason=reason,
        numeric_semantic=semantic,
        aggregation=agg,
        suggested_label=_titleize(col.name),
        keyword_match=kw.matches(norm, kw.MEASURE_KEYWORDS),
    )


def _measure_semantic(col, norm: str) -> tuple[NumericSemantic, str, str] | None:
    """Return the measure reading for a numeric column ONLY if there is positive evidence
    (a ratio/averageable/measure keyword, or a [0,1] ratio sample). Returns None otherwise so
    the caller leaves the column UNKNOWN instead of defaulting it to an additive SUM (FIX 3)."""
    if kw.matches(norm, kw.RATIO_KEYWORDS):
        return NumericSemantic.RATIO, "AVG", "ratio/percent keyword → weighted-average, never SUM"
    # FIX 5 support: a PER-UNIT cost/price (replacement/unit/standard/list cost) is intensive —
    # summing it is meaningless, and it must never seed a Profit = Revenue − Cost calc.
    if _is_per_unit_intensive(norm):
        return NumericSemantic.AVERAGEABLE, "AVG", "per-unit/intensive cost or price → average-only"
    if kw.matches(norm, kw.AVERAGEABLE_KEYWORDS):
        return NumericSemantic.AVERAGEABLE, "AVG", "intensive quantity keyword → average-only"
    if kw.matches(norm, kw.MEASURE_KEYWORDS):
        return NumericSemantic.ADDITIVE, "SUM", "additive business measure keyword → SUM"
    # Sample values in [0,1] strongly suggest a ratio (safe: averaged, never summed).
    vals = [v for v in (col.sample_values or []) if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if vals and all(0.0 <= float(v) <= 1.0 for v in vals):
        return NumericSemantic.RATIO, "AVG", "sample values in [0,1] → ratio, average-only"
    return None  # FIX 3: no measure evidence


def _is_per_unit_intensive(norm: str) -> bool:
    """A cost/price qualified as per-unit (replacement/unit/standard/list/per/each) is intensive
    and must be averaged, never summed across rows."""
    if "cost" in norm and any(u in norm for u in (
            "replacement", "unit", "standard", "list", "per ", "each", "avg", "average")):
        return True
    if "price" in norm and any(u in norm for u in ("unit", "list", "per ", "each")):
        return True
    return False


def _string_field(col) -> SemanticField:
    # NOTE: string/dimension classification deliberately matches on the RAW column name (not the
    # camelCase-normalized form). Phase 41 normalizes names for IDENTIFIER + MEASURE detection
    # (numeric columns), but widening descriptive/name matching to camelCase reclassifies every
    # *Name column and cascades into drill/filter/finding behavior — out of scope here.
    distinct = col.distinct_in_sample or 0
    geo = kw.matches(col.name, kw.GEO_KEYWORDS)
    descriptive_kw = kw.matches(col.name, kw.DESCRIPTIVE_KEYWORDS)
    high_card = distinct > _HIGH_CARDINALITY
    if descriptive_kw and not geo:
        return SemanticField(
            column=col.name, role=SemanticRole.DESCRIPTIVE,
            normalized_type=col.normalized_type.value, confidence=0.8,
            reason=f"descriptive keyword {descriptive_kw!r}",
            cardinality=distinct, is_high_cardinality=high_card,
            suggested_label=_titleize(col.name), keyword_match=descriptive_kw,
        )
    if high_card and not geo:
        return SemanticField(
            column=col.name, role=SemanticRole.DESCRIPTIVE,
            normalized_type=col.normalized_type.value, confidence=0.6,
            reason=f"high cardinality ({distinct} distinct in sample) → free text",
            cardinality=distinct, is_high_cardinality=True,
            suggested_label=_titleize(col.name),
        )
    return SemanticField(
        column=col.name, role=SemanticRole.DIMENSION,
        normalized_type=col.normalized_type.value, confidence=0.85,
        reason="categorical/geographic" if geo else "low-cardinality categorical",
        cardinality=distinct, is_high_cardinality=False,
        suggested_label=_titleize(col.name), keyword_match=geo,
    )


# ── table-level inference ────────────────────────────────────────────────────────

def _infer_table_role(fields: list[SemanticField], table: TableDescriptor) -> str:
    n_measures = sum(1 for f in fields if f.role is SemanticRole.MEASURE)
    n_fk = sum(1 for f in fields if f.is_foreign_key)
    n_id = sum(1 for f in fields if f.role is SemanticRole.IDENTIFIER)
    n_desc = sum(1 for f in fields if f.role is SemanticRole.DESCRIPTIVE)
    has_time = any(f.role is SemanticRole.TIME for f in fields)

    # Bridge: almost all identifiers, ≥2 FKs, no measures (pure junction table).
    if n_fk >= 2 and n_measures == 0:
        return "bridge"
    # Fact: measures present and at least one key or a time spine to grain by.
    if n_measures >= 1 and (n_fk >= 1 or has_time or n_id >= 1):
        return "fact"
    # Dimension: a key plus descriptive/categorical attributes, few/no measures.
    if n_id >= 1 and (n_desc + len([f for f in fields if f.role is SemanticRole.DIMENSION])) >= 1 and n_measures == 0:
        return "dimension"
    return "unknown"


def _entity_hint(table_name: str) -> str:
    """Best-guess singular business entity from a table name (orders → Order)."""
    base = re.split(r"[._]", table_name)[-1]
    base = base.replace("dim_", "").replace("fact_", "")
    singular = _singularize(base)
    return _titleize(singular)


# ── small deterministic helpers ──────────────────────────────────────────────────

def _infer_grain(col) -> str | None:
    """Light grain read from the time column's name; finer detection is grain_engine's job."""
    low = col.name.lower()
    for token, grain in (("year", "year"), ("quarter", "quarter"), ("month", "month"),
                         ("week", "week"), ("day", "day"), ("date", "day"),
                         ("hour", "hour"), ("time", "timestamp")):
        if token in low:
            return grain
    return None


def _singularize(word: str) -> str:
    w = word
    if w.endswith("ies") and len(w) > 3:
        return w[:-3] + "y"
    if w.endswith("ses") or w.endswith("xes") or w.endswith("ches") or w.endswith("shes"):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _normalize_match(name: str) -> str:
    """Lowercase, with camelCase/underscore boundaries opened to spaces, so the
    word-boundary keyword matchers can see the tokens inside compact column names."""
    s = re.sub(r"[_\-]+", " ", name)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.lower()


def _titleize(name: str) -> str:
    cleaned = re.sub(r"[_\-]+", " ", name).strip()
    cleaned = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cleaned)  # split camelCase
    return " ".join(w.capitalize() for w in cleaned.split())


# ── FIX 4: identifier-measure fail-safe (used by the semantic model + KPI ranking) ──
# A token-based guard that runs AFTER classification: even if a key/code/zip/year column
# leaks through as a MEASURE, this removes it from the measure pool before it can become a
# KPI, headline, insight driver, forecast target, or recommendation basis.
_ID_MEASURE_TOKENS = frozenset({
    "id", "key", "code", "zip", "postal", "uuid", "guid", "sku", "isbn", "ssn",
    "year", "yr", "number", "no", "nbr", "seq", "sequence", "pin", "fips",
})


def is_identifier_like_name(name: str) -> bool:
    """True if a measure NAME/column reads like an identifier, code, zip, or year — things that
    are categorical/joins and must never be aggregated into a metric. Token-based on the
    normalized name so 'CustomerKey', 'SalesTerritoryKey', 'zip_code', 'OrderYear' all match."""
    if not name:
        return False
    toks = _normalize_match(name).split()
    if not toks:
        return False
    if toks[-1] in _ID_MEASURE_TOKENS:          # trailing token is the strongest signal
        return True
    return any(t in _ID_MEASURE_TOKENS for t in toks)
