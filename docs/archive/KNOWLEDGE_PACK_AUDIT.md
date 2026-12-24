# Knowledge Pack Audit — v1.1 (Task 1)

Audited all 19 organization packs + 6 core inheritance modules (525 concept definitions total)
for alias/synonym richness, before touching any content — the same "measure first" discipline
every prior phase in this project has applied.

## Method

A direct script scan (`knowledge_audit/alias_audit.py`, one-off, not shipped tooling) over every
pack's `ontology.json`, counting concepts, measures, and the authored `aliases` array length per
concept.

## Result: alias coverage is already mature

| Pack | Concepts | Measures | Avg aliases/concept | Thin (<2 aliases) |
|---|---|---|---|---|
| crm | 38 | 20 | 6.2 | 0 |
| finance (generic) | 2 | 1 | 4.0 | 0 |
| hpcl_asset_mgmt | 27 | 18 | 7.7 | 0 |
| hpcl_aviation | 30 | 20 | 8.3 | 0 |
| hpcl_esg_hse | 33 | 21 | 7.3 | 0 |
| hpcl_finance | 29 | 25 | 6.1 | 0 |
| hpcl_lpg | 30 | 20 | 9.4 | 0 |
| hpcl_pipeline | 21 | 13 | 11.5 | 0 |
| hpcl_procurement | 33 | 20 | 7.2 | 0 |
| hpcl_refinery | 27 | 21 | 10.4 | 0 |
| hpcl_retail | 13 | 10 | 14.7 | 0 |
| hpcl_supply_chain | 33 | 25 | 8.0 | 0 |
| hpcl_terminal | 14 | 11 | 14.6 | 0 |
| hr | 39 | 22 | 6.0 | 0 |
| logistics | 32 | 20 | 10.2 | 0 |
| manufacturing | 33 | 21 | 10.0 | 0 |
| marketing | 37 | 23 | 6.0 | 0 |
| retail (generic) | 6 | 5 | 4.8 | 0 |
| saas | 32 | 25 | 9.8 | 0 |
| core/assets | 3 | — | 4.7 | 0 |
| core/finance | 7 | — | 5.9 | 0 |
| core/geography | 3 | — | 3.0 | 0 |
| core/people | 3 | — | 4.3 | 0 |
| core/products | 3 | — | 3.7 | 0 |
| core/time | 4 | — | 3.5 | 0 |

**509 concepts across the 19 organization packs, averaging 8.4 aliases each. Zero concepts with
fewer than 2 authored aliases.** This contradicts the working assumption the brief's Task 1
implies (that alias coverage is a widespread weakness) — it is not. The platform's knowledge
authoring, across 11 separate phase-by-phase authoring passes (Phase 52 through Phase 58C), has
consistently included a real alias list per concept, not just a canonical name.

## Where the genuine gaps actually were

Cross-referencing this audit against the real column-resolution failures found in Task 2
(`COLUMN_RESOLUTION_REPORT.md`) narrows the true gap to four categories, in order of how much of
the residual "unresolved" volume each explains:

1. **Non-KPI descriptive/contact columns** (Customer Fax, Home Phone, Photo Path, Supplier
   Address…) — correctly unresolved. These are not business concepts and authoring an alias for
   them would be exactly the kind of speculative fabrication the brief prohibits. No action.
2. **Auto-generated system measure names** (Record Count, Average Value per Unit) — not real
   source columns at all (verified by checking the underlying CSV headers directly), so there is
   no dataset alias to author. Correctly unresolved (Structural, per Phase 67A's classifier). No
   action.
3. **A pre-existing, deliberately unfixed domain mismatch** (Chinook, a music store, resolving to
   the `saas` pack — Phase 66A's own documented D-01). Track-name/album-name columns will never
   resolve against SaaS concepts regardless of alias richness; adding music-industry aliases to
   the SaaS pack would be an actively wrong mapping, not a fix. Out of scope for this task by
   design (see Phase 66A's own reasoning for leaving D-01 unfixed).
4. **Genuinely missing CONCEPTS, not missing aliases** (unit price, freight/shipping cost, reorder
   point, customer segment) — see `COLUMN_RESOLUTION_REPORT.md` for the exact columns. The brief's
   own instruction ("every alias must map to an authored concept") explicitly scopes this task to
   aliasing *existing* concepts; authoring a brand-new concept is a different, larger content
   decision deliberately left as a follow-up recommendation, not silently done here.

## What was fixed (Task 3, cross-referenced here)

The one genuine, evidenced alias gap that matched the brief's own worked example exactly:
`core/finance`'s `revenue` concept was missing `"Revenue INR"`, `"Revenue USD"`, `"Sales Value"`,
and `"Business Volume"` — added. `cost` gained `"opex"`, `"operating expense"`, `"operating
cost"` — common ERP/SAP terms not previously present. Both concepts are inherited by every pack
that lists `core/finance`, so the fix is platform-wide, not single-pack. See
`ALIAS_COVERAGE_REPORT.md` for the full before/after.
