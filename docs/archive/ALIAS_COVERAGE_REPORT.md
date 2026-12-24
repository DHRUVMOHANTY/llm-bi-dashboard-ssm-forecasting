# Alias Coverage Report — v1.1 (Task 3)

Scope discipline per the brief: **every alias added must map to an authored concept that already
exists.** No speculative aliases, no new concepts invented under cover of "alias expansion."

## What was added

| Concept | Pack/module (inherited by) | New aliases | Why |
|---|---|---|---|
| `revenue` | `core/finance` (crm, hr, marketing, retail, all hpcl_* packs that list `core/finance` in `inherits`) | `"revenue inr"`, `"revenue usd"`, `"sales value"`, `"business volume"` | The brief's own worked example, verbatim. The concept already had `sales`, `turnover`, `income`, `gross sales`, `net sales`, `amount`, `total_revenue` — these four were the genuine gap against the brief's own list. |
| `cost` | `core/finance` (same inheritance set) | `"opex"`, `"operating expense"`, `"operating cost"` | Common ERP/SAP terminology not previously present alongside the existing `cogs`, `cost of goods sold`, `expense`, `spend`, `expenditure`, `total_cost`. |

Both concepts are inherited broadly (verified via each pack's own `inherits` list in
`ontology.json`), so the fix applies platform-wide from two edits, not one edit per pack.

## Why this is a short list, not a long one

Task 1's audit (`KNOWLEDGE_PACK_AUDIT.md`) found alias coverage already mature — 509 concepts
across 19 packs, averaging 8.4 aliases each, zero concepts under 2 aliases. Task 2's column
resolution audit (`COLUMN_RESOLUTION_REPORT.md`), run against all 14 domains' real sample data,
found that every genuine authored source column in the 11 EKL-authored domains already resolves;
the residual unresolved columns in the 3 non-EKL datasets are either non-KPI descriptive fields
(correctly unresolved), a pre-existing deliberately-unfixed domain mismatch (Chinook), or
**genuinely missing concepts** rather than missing aliases on existing concepts (unit price,
freight cost, reorder point, customer segment — see the recommendation below).

This is the same "audit before authoring" discipline every prior phase in this project has
applied: the evidence did not support a large alias-expansion effort, so a large one was not
manufactured. The `revenue`/`cost` fix above is the one alias gap the evidence directly supported,
matching the brief's own example exactly.

## Recommended follow-up (not done this phase — new concepts, not aliases)

Four real, evidenced business measures have no authored concept to alias against at all:

| Missing concept | Where it showed up | Would live in |
|---|---|---|
| Unit price / price-per-unit | Northwind (`Order Detail Unit Price`), Superstore/Northwind (`Average Value per Unit`), Chinook (`Track Unit Price`) | `core/finance` or `retail` — a new `price` concept |
| Freight / shipping cost | Northwind (`Freight`) | `core/finance` or `retail` — a new `freight_cost` concept |
| Reorder point / threshold | Northwind (`Reorder Level`) | `retail` — a new `reorder_point` concept (distinct from the existing `inventory_on_hand`, which is a snapshot quantity, not a threshold) |
| Customer segment | Superstore (`Segment`) | `retail` — a new `customer_segment` dimension concept (the `crm` pack already has one, but per-column resolution only searches the single winning pack's own effective concepts, not other packs') |

Authoring these four is a genuine, bounded content task (~4 new concept entries, each needing a
name, aliases, meaning, and role) — deliberately not done here since it is new-concept authoring,
not alias expansion, and the brief scoped Task 3 to aliases on existing concepts specifically.

## A second, larger resolution win — not an alias, a code-level lookup fix

Task 2 found and fixed a real column-to-**concept** resolution gap that alias authoring alone
could not close: the narrative-adapter-level KPI lookup (`_primary`/`find_authored_kpi`) never
consulted a concept's own alias list, only its literal name/concept_id — see
`COLUMN_RESOLUTION_REPORT.md` and `VERSION_1_1_KNOWLEDGE_REPORT.md` for the full story. This
closed more resolution gap than any alias addition this phase (fallback rate 28.6% → 14.3%) because
it activated the ALREADY-authored alias corpus (all 509 concepts' 8.4-aliases-average) for KPI-level
matching, not just column-level matching.
