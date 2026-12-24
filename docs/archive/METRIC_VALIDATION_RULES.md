# Metric Validation Rules — Phase 66B

Every rule below is implemented in `services/backend/business_plausibility/` and covered by
`services/backend/tests/test_business_plausibility_66b.py`. No LLM anywhere in this document's
scope — every rule is a deterministic function over already-computed values.

---

## Ruleset 1 — Metric Range Validation

**Module**: `constraints.py::check_metric_ranges` / `resolve_range`

**Rule**: every figure with a resolvable value gets a plausible range `(lo, hi)`, resolved in
priority order:

1. **Authored** — the metric resolves to an authored EKL KPI (`enterprise_knowledge`) whose
   `kpis.json` entry has an `expected_range` field. Parsed via `parse_expected_range()`:
   - `"0 .. 100"` → `(0, 100)`
   - `"-100 .. +"` → `(-100, None)` (unbounded above)
   - `">= 0"` → `(0, None)`
   - `"any"` / unparseable prose (`"implausible vs revenue"`) → **no bound** (never fabricates one)
2. **Fallback** — no authored range exists. Only applies to `percent`-format figures, and only
   rejects values beyond `±1000%` — a deliberately wide "smell test" (see `DOMAIN_CONSTRAINTS.md`
   for why it isn't a tighter `0..100`). Currency/number-format figures get **no fallback bound**
   at all (too varied to safely guess — a Net Income figure legitimately can be very negative).

**Violation → HIGH severity** (authored) or **MEDIUM severity** (fallback). Verified directly
against the mission's own headline examples: `Retention Rate = 8869%` against an authored `0..100`
range, and `Attrition Rate = 1154%` — both caught
(`test_authored_range_catches_mission_headline_example`, `test_authored_range_catches_second_
mission_example`).

**Action taken**: `sanitize_invalid_figures()` sets `figure.value = None` and
`figure.invalid_reason = "Unavailable due to invalid metric computation."` — an already-Optional
field (every consumer must already guard on a missing value) plus one new, additive,
`None`-by-default field on `Figure` (`intelligence_layer/figures.py`).

**Examples (from the mission brief, all verified working)**:

| Metric | Value | Authored range | Result |
|---|---|---|---|
| Retention Rate | 8869% | 0 .. 100 | REJECTED — `INVALID_METRIC` |
| Attrition Rate | 1154% | 0 .. 100 | REJECTED — `INVALID_METRIC` |
| Capex Utilization | 150% | 0 .. 150 | ACCEPTED — within its own authored range |
| Revenue Growth | -40% | -100 .. + | ACCEPTED — negative growth is legitimate |

---

## Ruleset 2 — Derived KPI Validation

**Module**: `derived_kpi.py::check_derived_kpis`

**Rule**: the semantic model layer (`semantic_model/calculated_measures.py`) already refuses to
*synthesize* a calculated measure unless its source columns exist — a derived KPI structurally
cannot be built from data that isn't there. What this rule catches is what happens AFTER that:
a ratio/rate computation whose denominator was zero or whose cohort was empty for the current
period, which surfaces as `NaN`/`Infinity` rather than a fabricated number.

**Violation**: `figure.value` or `figure.delta_pct` is not a finite real number
(`math.isnan`/`math.isinf`). **HIGH severity** — a non-real number reaching a dashboard is a
correctness bug, not a style nit.

**Action taken**: `sanitize_non_computable_figures()` nulls the non-finite field(s) and stamps the
same `invalid_reason` message — "NOT COMPUTABLE" is communicated identically to "impossible value,"
since both mean the same thing to an executive reader: don't trust this number.

---

## Ruleset 3 — Business Semantic Validation

**Module**: `semantics.py::check_business_semantics`

**Rule**: a small, curated table of `(metric keywords, conclusion keywords, evidence keywords)`
triples. A rule fires only when a metric-keyword and a conclusion-keyword co-occur in the SAME
sentence of a risk/recommendation/briefing text, AND none of the rule's evidence-keywords appear
anywhere else in that same text block. This is intentionally narrow — a deterministic pattern
detector for known overreach, not a general entailment/NLU system (no LLM).

| Rule | Metric mentions | Rejected conclusion | Required evidence |
|---|---|---|---|
| `cost_implies_capability` | payroll, compensation, salary, headcount, labor cost, wage | capability, competent, skilled workforce, expertise | training, performance, skill, productivity, certification |
| `growth_implies_leadership` | revenue growth, sales growth | market leader, dominant position, beating competitors | market share, competitor, benchmark |
| `spend_implies_loyalty` | ad spend, marketing spend, campaign spend | brand loyalty, customer loyalty, brand strength | retention, repeat purchase, NPS, satisfaction, churn |
| `volume_implies_quality` | shipment volume, order volume, throughput | service quality, customer experience, operational excellence | on-time, damage rate, loss rate, satisfaction, complaint |

**Example (from the mission brief)**: *"Payroll Cost rose 12%, demonstrating strong workforce
capability this quarter"* → REJECTED (`cost_implies_capability`, no training/performance/
productivity evidence present). *"Payroll Cost rose 12%, and training completion and
productivity both improved, indicating stronger workforce capability"* → ACCEPTED (evidence
present).

**Extending this table**: add a new `_SemanticRule` tuple to `semantics.py::_RULES` — never loosen
the match bar (same-sentence co-occurrence + text-wide evidence absence) to catch more, since a
looser bar produces false positives on legitimate claims.

---

## Ruleset 4 — Forecast Plausibility

**Module**: `forecast_plausibility.py::check_forecast_plausibility`

**Rule**: a forecast whose `|forecast_growth| >= 25%` ("large") must be accompanied by:
1. a `confidence` figure,
2. a best/worst scenario band (`scenario_best`/`scenario_worst` — a confidence-interval proxy),
3. a named `Driver` explaining the move (or, failing that, the decision package's own
   `supporting_evidence` for that exact metric).

Missing any of the three is enumerated by name in the finding (never just "low confidence" with no
explanation). **MEDIUM severity** — the forecast value itself is a real SSM output, not suppressed;
only its confidence is downgraded, since suppression is reserved for genuinely impossible values
(Rulesets 1/2).

**Real finding (this run)**: `Record Count` (a structural row-count measure with no PVM driver
decomposition) shows a confident -36% forecast with zero driver explanation across 6 of 11
domains — see `BUSINESS_PLAUSIBILITY_REPORT.md`.

---

## Ruleset 5 — Narrative Validation

**Module**: `narrative_dedup.py::check_duplicate_narrative` / `check_circular_reasoning`

**Rule A (duplication)**: token-set Jaccard similarity ≥ 0.85 between any two bullets (risk
impacts, recommendation actions, briefing priorities) flags a near-duplicate — UNLESS the two
bullets can be attributed to two different, legitimately named metrics (a shared sentence template
applied to two real, distinct subjects is not padding — see the false positive this phase found
and fixed on Northwind/Superstore, documented in `BUSINESS_PLAUSIBILITY_REPORT.md`).

**Rule B (circular reasoning)**: a single risk's `impact` and `mitigation` text, or a single
recommendation's `rationale` and `action` text, being byte-identical — a degenerate
authoring/templating bug, not a report saying anything.

**Severity**: LOW (a narrative-quality issue, not a correctness defect).

---

## Ruleset 6 — Domain Constraints

See `DOMAIN_CONSTRAINTS.md` — this ruleset IS Ruleset 1's authored-range path, documented
separately per the mission brief's request, since it's specifically about which knowledge packs
configure their own constraints (vs. relying on the generic fallback).

---

## Ruleset 7 — Confidence Derivation

**Module**: `confidence.py::derive_confidence`

**Rule**: never expose a bare percentage. Starts from Decision Intelligence's own
`DecisionConfidence.score` (Phase 37 — reused, not recomputed) and applies named, capped penalties
per plausibility-finding category, always returning `(score, reasons)`:

| Category | Penalty (per finding) | Reason text pattern |
|---|---|---|
| Invalid KPI (Rulesets 1/6) | -15 | `✓ N invalid KPI value(s) removed (...)` |
| Not computable (Ruleset 2) | -15 | `✓ N derived KPI(s) marked NOT COMPUTABLE (...)` |
| Semantic overreach (Ruleset 3) | -8 | `✓ Weak semantic evidence — N unsupported claim(s) found` |
| Forecast uncertainty (Ruleset 4) | -10 | `✓ Forecast uncertainty — N large forecast(s) lack full supporting evidence` |
| Duplication (Ruleset 5) | -3 | `✓ N duplicated/circular statement(s) flagged` |

A high-severity finding of any kind additionally appends a `✓ Cross-surface contradiction risk...`
reason, naming how many findings would otherwise have reached a live surface unfiltered. Score is
bounded to `[5, 100]` — never a false 0 (a low but nonzero floor, since "some evidence exists" is
itself informative) and never a false 100 when any finding exists.
