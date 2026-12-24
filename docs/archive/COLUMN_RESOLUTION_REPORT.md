# Column Resolution Report — v1.1 (Task 2)

Built `services/backend/knowledge_audit/column_resolution.py` — new, read-only audit tooling over
the existing, unmodified resolver (`enterprise_knowledge.explain.explain_columns`, Phase 53's own
explainability layer). Computes nothing new about resolution; classifies each column using the
resolver's own gates (`TAU_HIGH=0.75`, `TAU_EMBED=0.55`).

Ran every column of every full-pipeline sample dataset (the same 14-domain roster `qa_engine`
already validates against — no second, parallel dataset list) through the real resolver.

## Results by dataset

| Dataset | Domain | Total | Resolved | Partial | Unresolved | Resolved % |
|---|---|---|---|---|---|---|
| HPCL Retail | hpcl_retail | 16 | 15 | 1 | 0 | 93.8% |
| HPCL Marketing | marketing | 13 | 13 | 0 | 0 | 100.0% |
| HPCL Pipeline | hpcl_pipeline | 14 | 13 | 1 | 0 | 92.9% |
| HPCL LPG | hpcl_lpg | 13 | 13 | 0 | 0 | 100.0% |
| Supply Chain | hpcl_supply_chain | 13 | 13 | 0 | 0 | 100.0% |
| CRM | crm | 14 | 14 | 0 | 0 | 100.0% |
| Finance | hpcl_finance | 12 | 11 | 0 | 1 | 91.7% |
| HR | hr | 14 | 13 | 1 | 0 | 92.9% |
| Manufacturing | manufacturing | 24 | 23 | 1 | 0 | 95.8% |
| Logistics | logistics | 22 | 21 | 1 | 0 | 95.5% |
| SaaS | saas | 23 | 23 | 0 | 0 | 100.0% |
| Northwind | retail (generic) | 61 | 32 | 9 | 20 | 52.5% |
| Chinook | saas (mismatched) | 37 | 28 | 6 | 3 | 75.7% |
| Superstore | retail (generic) | 15 | 11 | 1 | 3 | 73.3% |
| **Pooled total** | | **291** | **243** | **21** | **27** | **83.5%** |
| **Macro-average** (per-dataset) | | | | | | **90.3%** |

The 11 EKL-authored domains (the ones whose sample datasets were built directly from each pack's
own concept vocabulary — Phase 57A/v1.1) resolve at 92-100%. The 3 non-EKL, real-world-schema
datasets (Northwind, Chinook, Superstore) resolve at 52.5-75.7% — this gap is the real signal,
not a flaw in the audit.

## What the residual gap in the 11 EKL-authored domains actually is

Every single one of the 6 near-100% domains' only non-resolved column is an **auto-generated
system measure name** (`Record Count`, `Average Value per Unit`) — verified by checking the
underlying CSV headers directly (e.g. `hpcl_retail_data.csv`'s real header list does not contain
`"Average Value per Unit"` at all; the semantic model synthesizes it). These are correctly
Structural (Phase 67A's classifier) and correctly excluded from resolution — attempting to alias
them to a business concept would fabricate a mapping for a measure with no independent business
meaning. **Every genuine authored source column in these 11 domains resolves.**

## What the Northwind/Chinook/Superstore gap actually is

Categorized every unresolved/partial column by root cause (full per-column detail in
`services/backend/knowledge_audit/column_resolution_results.json`):

| Root cause | Example columns | Action |
|---|---|---|
| Non-KPI descriptive/contact fields | Customer Fax, Home Phone, Photo Path, Supplier Address, Notes, Extension | None — correctly unresolved, not a business concept |
| Auto-generated measures | Record Count, Average Value per Unit | None — correctly unresolved (Structural) |
| Pre-existing D-01 domain mismatch (Chinook→saas) | Track Name, Album Title, Artist Name, Composer, Genre Name | None — out of scope; fixing would require the domain-resolution change Phase 66A deliberately deferred |
| **Genuinely missing concepts** (not alias gaps) | Order Detail Unit Price / Track Unit Price (no "price" concept in `core/finance` or `retail`), Freight (no shipping-cost concept), Reorder Level (no reorder-point concept in `retail`), Segment (no customer-segment concept reachable from `retail`) | **Recommended follow-up** — new concept authoring, out of Task 3's alias-only scope (see `ALIAS_COVERAGE_REPORT.md`) |
| Fixed this phase via the resolution-depth fix | Sales (Superstore/Northwind, now resolves as an alias of `revenue`); Customer Count (Chinook, now resolves via an alias match) | See below |

## A real column-to-concept resolution gap found and fixed (not just content)

`find_authored_kpi`/`_primary` (the narrative-adapter-level KPI lookup used for headline
classification and enrichment) only ever matched a metric name against a KPI's literal `name` or
its normalised `concept_id` — never against the concept's own authored **alias** list, even though
the column-level resolver one layer down (`enterprise_knowledge.index.match_exact`) already
matches aliases directly. This meant a column literally named `"Sales"` — a long-authored alias of
the `revenue` concept — never resolved to the `Net Revenue` KPI at the narrative layer, even
though the identical alias resolves the underlying column correctly. Added a third pass (alias
match) to both `narrative_enrichment.enrich._primary` and
`business_plausibility.constraints.find_authored_kpi`, keeping them independently duplicated per
Phase 66B's own established precedent (private/public split). See
`VERSION_1_1_KNOWLEDGE_REPORT.md` for the full before/after and regression story (a self-caught
test-fixture defect was found and fixed before shipping, same discipline as every prior phase).

**Live effect**: Superstore's headline stopped falling back to the unauthored tier (`"Sales"` now
resolves to `Net Revenue`); Chinook's headline and traceability both improved for the same reason
(`"Customer Count"` now resolves via an alias). Fallback rate across all 14 domains dropped from
28.6% (4/14) to 14.3% (2/14) — the two remaining are both independently investigated,
already-documented, non-resolution-gap cases (Marketing's RC1 direction-conflict guard; HR's
dataset-specific EKL schema-matching gap, unrelated to alias coverage).
