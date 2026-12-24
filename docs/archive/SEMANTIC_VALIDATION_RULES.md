# Semantic Validation Rules

`semantic_registry/validation.py` — Step 4 (ranges) and Step 5 (warnings).

## Step 4 — expected ranges

`expected_range_for(name, semantic_type, adapter, legacy_format)` resolves a range in
priority order:

1. **Authored EKL range** — reuses `business_plausibility.constraints.resolve_range()` /
   `parse_expected_range()` read-only (the exact parser Business Plausibility's own Ruleset
   1/6 range checker already uses on the bundle's `FigureRegistry` — not a second,
   disconnected convention). Handles `"0 .. 100"`, `">= 0"`, `"any"` (no bound), and
   non-numeric authored text (`"0 .. tank capacity"`) by falling through to the next tier
   rather than fabricating a number from unparseable prose.
2. **ROI/Contribution carve-out** (Step 4's own explicit example) — a Percentage/Ratio metric
   whose name contains `roi`, `contribution`, `growth`, `variance`, `yoy`, or `index` is left
   unbounded rather than flagged for exceeding 100%, matching the mission's brief exactly:
   *"ROI — may exceed 100%"*, *"Contribution — may exceed 100% ONLY if decomposition mode is
   active"* (decomposition-mode gating is a driver-engine concern, out of this sprint's scope
   — the carve-out here is conservative: name-signaled unbounded metrics are never flagged,
   which is a superset of the decomposition-only case, never a false positive against it).
3. **Semantic-type default** — used only when neither of the above resolves:

| Type | Default range | Rationale |
|---|---|---|
| Percentage / Ratio | 0-100% | Step 4's own Retention/Attrition/Absenteeism examples |
| Count | ≥ 0 | Step 4's own Headcount example |
| Currency | ≥ 0 | Step 4's own Payroll Cost example |
| Duration | ≥ 0 | a negative duration is never physically meaningful |
| Boolean | 0 or 1 | — |
| Index / Score / Forecast Only / Unknown | unbounded | no safely-generalizable bound exists across domains (an index can legitimately run 0-10, 0-100, or 0-1000) — never fabricated |

## Step 5 — semantic warnings

Three checks, most-specific first (`validate()`), each firing at most one warning per metric
so the message is always actionable rather than a pile of overlapping flags:

### 1. Incorrect unit (`check_unit_mismatch`)

*Mission example: "If Payroll = 42% mark Incorrect unit."*

Fires when a metric's NAME strongly signals Currency (`cost`, `revenue`, `payroll`, `salary`,
`price`, `spend`, `budget`, `expense`, `profit`, `income`, `amount`) but its assigned type is
Percentage or Ratio — the name and the classification disagree about what kind of number this
is, which is a stronger signal than any range check.

### 2. Format mismatch (`check_format_mismatch`)

*Mission example: "If Productivity Index = 140% suggest Index should not use percentage
formatting."*

Fires when a metric classified Index, Score, Count, or Duration is about to be rendered with
`legacy_format == "percent"` — this can only happen for a metric this sprint's OWN registry
didn't classify (a legacy/pre-registry code path), since `rendering.py`'s own rule table never
maps those four types to `"percent"` itself. Severity `"info"` (a suggestion, not an error) —
matches the mission's own "suggest" wording.

### 3. Impossible range (`check_range`)

*Mission example: "If Retention = 8869% mark Impossible percentage."*

Fires when the (already correctly-scaled) display value falls outside the resolved
`ValidationRange`. Message wording is type-aware — a Percentage/Ratio violation reads
`"... — impossible percentage."`; every other type reads a generic out-of-range message.

## Never crashes generation

Every function in `validation.py` is a pure computation over already-known values (a name
string, a semantic type, a float, a resolved range) — no I/O, no query, no external call that
could raise. `check_range`'s own test (`test_warnings_never_raise_on_pathological_input`)
confirms `NaN`/empty-string input degrades to "no warning" rather than raising. `_kpi_widget`'s
call site wraps nothing in `try/except` around these calls because nothing here can throw.
