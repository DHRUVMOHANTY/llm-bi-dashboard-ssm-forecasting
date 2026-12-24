# Phase 55B — Concept-Based Narrative Enrichment

**Type:** extension of Phase 55A enrichment coverage · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phase 55A introduced narrative enrichment, but it could only fire when the narrative's primary metric name was an exact (case-insensitive) match for an authored KPI name — e.g. `"Customer Retention"`. In practice, `EntityRootCause.metric` is often a raw database column name (e.g. `"customer_retention_rate"`), which 55A could not match. Phase 55B adds a second matching pass so column-name style metrics resolve to their authored KPI via the concept id, significantly widening coverage without loosening any 55A guarantee.

> Evidence > Governance > Business Context > generic templates. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no scores/facts/numbers/verdicts/ordering changed. Flag OFF (default) → byte-identical.

---

## 1. What changed

**One function, one helper** in `narrative_enrichment/enrich.py` — no other file was touched.

### `_normalize(s)` — new helper
```python
def _normalize(s: str) -> str:
    return _clean(s).lower().replace("_", " ")
```
Maps both `"customer_retention_rate"` (column name) and `"Customer Retention Rate"` (titled phrase) to `"customer retention rate"` — metric-form-agnostic canonical token for concept-id comparison.

### `_primary()` — two-pass lookup (was one-pass)

**Before (55A):** single pass — exact `kpi.name.lower() == metric.lower()`.

**After (55B):**
1. **Pass 1 — Name match (55A, unchanged):** exact authored KPI name equality. Fires for friendly names like `"Customer Retention"`. Checked first; highest priority.
2. **Pass 2 — Concept match (55B, new):** `_normalize(kpi.concept_id) == _normalize(metric)`. Fires for raw column names like `"customer_retention_rate"` whose concept id normalises to the same token. Only KPIs flagged `resolved_in_schema` are tested (`resolved_kpis()` default) — enrichment stays scoped to concepts actually present in the data.

The rest of the enrichment pipeline (`build_enrichment`, `_rationale_bullets`, `_append_clause`, `enrich_narrative_authority`) is **unchanged**. 55B is purely a wider `_primary()`.

No EKL, Semantic Parser, Governance, NarrativeAuthority, or consumer code was touched.

---

## 2. Coverage improvement over 55A

### 2.1 The gap 55A left

In 55A, enrichment required that `rc.metric` exactly match a KPI name. KPI names are authored short-form labels. Column names are full concept ids with underscores:

| Column (rc.metric) | Authored KPI name | 55A matched? | 55B matched? |
|---|---|---|---|
| `customer_retention_rate` | Customer Retention | ✗ | ✓ |
| `customer_churn_rate` | Customer Churn | ✗ | ✓ |
| `net_promoter_score` | Net Promoter Score | ✓ (tokens match) | ✓ |
| `customer_satisfaction` | Customer Satisfaction | ✓ (tokens match) | ✓ |
| `lead_conversion` | Lead Conversion | ✓ (tokens match) | ✓ |
| `sales_win_rate` | Sales Win Rate | ✓ (tokens match) | ✓ |
| `gross_refining_margin` | Gross Refining Margin | ✓ (tokens match) | ✓ |
| `Customer Retention` | Customer Retention | ✓ | ✓ |

The critical new cases are `customer_retention_rate` and `customer_churn_rate` — where the column name has a `_rate` suffix not present in the KPI's short label.

### 2.2 Why concept_id is the right match key

Every CRM KPI's `concept` field equals its `id` (e.g. `"customer_retention_rate"`). The Business Context's `metrics` collection maps each resolved column to its concept. So `_normalize(kpi.concept_id)` = `_normalize(column_name)` when the column name *is* the concept id — which is the convention in every pack in this codebase. The match is structurally sound, not a heuristic.

### 2.3 Safety: `resolved_in_schema` gate

`resolved_kpis()` defaults to `only_resolved=True`. A KPI whose concept is not present in the schema's columns is not in the returned tuple — so concept-based matching cannot attach the meaning of a KPI that has nothing to do with the current dataset. "Revenue" in a CRM schema (no revenue column) is still a no-op.

---

## 3. Before vs After

### 3.1 CRM — primary metric `customer_retention_rate` (column name)

**55A result:** no enrichment (exact `"customer_retention_rate"` ≠ `"Customer Retention"`).

**55B result:** enrichment fires (concept `"customer_retention_rate"` normalises to `"customer retention rate"` — same as `_normalize("customer_retention_rate")`).

- Position appended: *"In business terms, Customers kept."*
- Rationale grows 1 → 7 (same authored bullets as the 55A friendly-name match):
  - `Business meaning — Customer Retention: Customers kept. The dominant driver of lifetime value.`
  - `Business decision — Invest in the segments with the best retained value. (trigger: retention falling in a key segment)`
  - `Business rule — [info] Higher customer retention is better; …`
  - `Business rule — [warning] Rate measures … must fall within 0–100%; …`
  - `Known relationship — customer_satisfaction → customer_retention_rate: Satisfaction is the leading driver of retention.`
  - `Known relationship — net_promoter_score → customer_retention_rate: Advocacy (NPS) leads retention and referral.`

Unsupported = 0. Verdict unchanged.

### 3.2 CRM — primary metric `customer_churn_rate` (column name)

**55A result:** no enrichment.

**55B result:** enrichment fires. Position appended: *"In business terms, Customers lost."* Rationale 1 → 6 (meaning + decision + rules + relationships for `customer_churn_rate`). Unsupported = 0.

### 3.3 The no-op cases that remain no-ops

| Metric | Why no enrichment |
|---|---|
| `revenue` in CRM | `"revenue"` is not a CRM pack concept_id |
| `"Revenue"` in CRM | same — neither name nor concept match |
| Any metric in a generic/low-confidence domain | `is_available = False` → no-op |
| Adapter disabled / absent | `is_available = False` → byte-identical |

### 3.4 Enrichment is identical whether the metric is the column name or the friendly name

For every authored KPI where both forms are tried, 55A name-match and 55B concept-match produce the same block — same KPI id, same authored decision/rules/relationships. The appended authored clause to `executive_position` is identical; only the base sentence (which embeds `rc.metric`) naturally differs between `"customer_retention_rate has remained…"` and `"Customer Retention has remained…"`.

---

## 4. Benchmark

| Measure | 55A | 55B (this phase) |
|---|---|---|
| **Enrichment coverage** | only friendly KPI names hit | all column-name forms that map to an authored concept also hit |
| **New CRM column matches** | 0 of `customer_retention_rate`, `customer_churn_rate` | both ✓ |
| **Business-terminology usage** | 0 → 3–6 per enriched narrative | same range, wider set of triggering metrics |
| **Unsupported-statement count** | 0 | **0** — same guarantee; concept match uses the same authored corpus |
| **Determinism** | byte-identical across runs | byte-identical across runs (tested) |
| **Performance** | +0.58 ms under flag+authored name | negligible additional cost (one extra `next()` pass over a small tuple) |
| **55A regression** | — | 12/12 55A tests pass unchanged |

---

## 5. Regression

- **17/17** new `test_narrative_enrichment_55b.py` pass:
  - `_normalize` helper correctness (underscores→spaces, case)
  - Column-name enriches: `customer_retention_rate`, `customer_churn_rate`, `net_promoter_score`, `customer_satisfaction`, `lead_conversion`
  - Concept and name match produce the same KPI / same authored bullets
  - 55A name-match path unchanged
  - Verdict unchanged under concept-based enrichment
  - `revenue` still no-op in CRM (concept not present)
  - 0 unsupported statements for churn and NPS (concept path)
  - Deterministic: two runs byte-identical
  - `build_enrichment` returns a valid block for column-name style input
  - Coverage: all tested column names return a block
- **12/12** `test_narrative_enrichment_55a.py` — all 55A guarantees preserved
- **Full backend regression:** standing baseline held — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`).

---

## 6. Remaining gaps / future work

1. **Surface rendering.** The enriched rationale and `narrativeEnrichment` block still reach the frontend as raw JSON. A renderer pass (behind the same flag) would make the authored bullets visible to executives, not just present in the governed object.
2. **Decision-reason enrichment.** The canonical `decision.reason` wording is left untouched (verdict-adjacent). Enriching it from the matching authored decision — additively — is a candidate once surface rendering exists.
3. **Partial concept id matches.** A metric like `"retention_rate"` (prefix of `"customer_retention_rate"`) does not match under the current scheme (exact normalised equality). Prefix/suffix matching could widen coverage further but would need a deterministic tiebreak rule.
4. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it should ship with a byte-diff capture (only `rationale` growth, the appended position clause, `businessContext` and `narrativeEnrichment` may appear) before defaulting on.

---

## 7. Success criteria — met

- ✅ Concept-based enrichment replaces exact-name-only matching (55B two-pass `_primary()` implemented).
- ✅ Coverage increases: column-name metrics `customer_retention_rate`, `customer_churn_rate` and others now enrich where 55A left them as no-ops.
- ✅ Zero unsupported statements (same definitional-only authored corpus, same `unsupported_statement_count` mechanism; 0 across every domain tested).
- ✅ Zero governance regressions (verdict keys unchanged; all 55A + full regression baseline held).
- ✅ Deterministic behaviour preserved (byte-identical across runs; flag-OFF byte-identical).

Stopped after successful implementation, as instructed.
