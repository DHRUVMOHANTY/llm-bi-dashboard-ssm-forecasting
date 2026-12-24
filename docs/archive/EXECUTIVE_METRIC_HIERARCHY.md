# Executive Metric Hierarchy — Phase 67A

## Ruleset 1: the five classes

Every metric the platform can headline belongs to exactly one class, computed by
`executive_metric_intelligence.classify_metric()`:

| Class | Meaning | Examples (mission brief) |
|---|---|---|
| **Executive** | What leadership steers the business by | Revenue, Gross Margin, Customer Lifetime Value, Attrition Rate, OTIF, Customer Acquisition Cost |
| **Business** | Meaningful, but not the top-line story | Inventory Days, Cost Per Hire (at moderate authored importance) |
| **Operational** | Day-to-day inputs/costs | Payroll Cost, Employee Count, Ad Spend |
| **Structural** | Row/reference cardinality — no business meaning of its own | Record Count, Row Count, Primary Keys |
| **Technical** | Data-quality / QA metrics | Missing Values, Null Rate |

**The guarantee (Rulesets 1 + 5, one mechanism):** a metric that is not classified Executive or
Business must never become the executive headline while an Executive- or Business-classed
candidate exists anywhere in the ranking — not just among near-tied candidates (see
`METRIC_CLASSIFICATION_GUIDE.md` for why this had to be stronger than RC1's existing tie-break).
This covers Structural (Ruleset 1's own wording: "must never... if a Business or Executive KPI
exists") as the unconditional, always-enforced subset, and extends to Operational too — the
phase's own mission statement names Payroll Cost, an Operational-classed metric, as a co-equal
example of the problem being fixed, and Ruleset 5 ("would an executive care? If a better KPI
exists, replace it") is not scoped to Structural alone.

## Classification priority order

1. **Technical** — name matches a data-quality pattern (`missing values`, `null rate`, `duplicate
   rate`, `error rate`, `data quality`…). Checked first: never overridden by anything else.
2. **Structural** — name matches a row-count/identifier pattern (`record count`, `row count`,
   `primary key`, an `_id`/`_key`/`_code` suffixed column), OR metric_intelligence's own existing
   vanity-count demotion (Phase 42 FIX 5 — a non-core `COUNT DISTINCT` of Circuit/Language/
   Territory-style reference data). Checked before any EKL lookup — a structural metric is
   structural regardless of what an (unlikely) coincidental pack authoring might say.
3. **Authored EKL KPI found** — importance-threshold class (see `METRIC_CLASSIFICATION_GUIDE.md`
   for the exact thresholds and the dedicated cost-role rule).
4. **No EKL authoring** — falls back to metric_intelligence's own tier (Ruleset 2's "strongly
   supported by business rules" clause): tier 1 → Executive, tier 2 → Business, tier ≥ 3 →
   Operational.
5. **Neither** — Operational. Never defaults to Structural/Technical without positive evidence.

## Ruleset 2: promotion conditions

A metric can only reach Executive/Business class by one of three routes:

- **Authored by EKL** — resolves to a pack's `kpis.json` entry (route 3 above).
- **Strongly supported by business rules** — metric_intelligence's own tier-1/tier-2
  classification, which already encodes real business-rule signals (executive-token boosting,
  off-fact demotion, vanity-count suppression — see Phase 42's `_build_metric_ranking`) when no
  EKL pack resolves at all (route 4 above).
- **Explicitly requested by the user** — no code path currently passes an explicit user-selected
  metric into headline selection (verified by direct inspection of `studio_session/orchestrator.py`
  before writing the classifier). This promotion route is a documented no-op today, not a fabricated
  wiring — a future Studio feature that lets a user pin a specific metric can plug into
  `classify_metric()`'s priority order ahead of step 3 without changing anything else.

## Ruleset 4: domain priority — read, not hardcoded

The brief's own domain-priority examples (HR: Attrition/Retention/Engagement Executive, Payroll
Cost Operational; Finance: Revenue/Profit/Margin/Cash Flow Executive; Marketing: Revenue/ROAS/
Conversion/CAC Executive, Campaign Count/Impressions Operational; Supply Chain: Inventory/Fill
Rate/OTIF/Forecast Accuracy Executive, Shipment/Warehouse Count Operational) were checked against
what the platform ALREADY authors, before writing a single line of classification code — see
`METRIC_CLASSIFICATION_GUIDE.md`'s "what was found" section. Every pack's `ontology.json` already
carries a per-concept `importance` (0-1) and `concept_role`, authored since Phase 48B — this
phase's classifier reads that authored signal directly rather than hardcoding a second, parallel
per-domain priority table (the same "read the pack's own configured file, don't reinvent it"
discipline Phase 66B applied to `expected_range`).

## Ruleset 6: forecast priority

Never let a Structural/Technical metric become the *headline* forecast:

- `studio_session/orchestrator.py::_headline_from_ranking` — the primary gate (Ruleset 1/5's own
  mechanism naturally covers this: if Record Count can't be the headline, it can't be the headline
  forecast either).
- `intelligence_layer/figures.py::_lead_forecast_metric` — the secondary "no tier-1 measure has a
  forecast" fallback also excludes Structural/Technical candidates before falling back to
  `next(iter(forecasts))`.

**Not done this phase, and why:** the underlying `ForecastOrchestrator` still computes a forecast
for every time-spined measure, Record Count included — it just never becomes *the* executive
forecast anymore. Fully suppressing Record Count's own forecast computation is a Forecast
Orchestrator change, out of scope for a metric-hierarchy phase (same "audit, don't silently patch
a different engine" precedent Phase 66B applied to this exact same underlying gap). Tracked as the
phase's one real remaining finding — see `PHASE_67A_EXECUTIVE_METRIC_INTELLIGENCE_REPORT.md`.

## Ruleset 7: one promoted KPI across every artifact

Root Cause, Decision Package, and Narrative Authority are already built sequentially FROM the
chosen headline metric (`studio_session/orchestrator.py::_build_canonical_analysis` — Phase 59A's
single `CanonicalExecutiveAnalysis` architecture): `ca.root_cause = analyze_root_cause(..., ca.metric)`,
then `ca.decision_package = build_decision_package(metric=ca.metric, ...)`, then narrative authority
and every surface (Dashboard/Presentation/Memo/Executive Summary) reads from that ONE analysis
object. This guarantee pre-dates this phase (confirmed by RC1's own audit of the same architecture)
and needed no code change — verified this phase specifically by re-running the QA engine's
`consistency` check after widening the headline gate: zero new contradictions across all 11 live
domains, including the two domains whose headline actually changed (HPCL Pipeline, Supply Chain).

The broader `risks`/`recommendations_v2` lists on the bundle are intentionally NOT scoped to one
metric — they legitimately span whichever metrics have material findings, and Phase 65A/65B's
enrichment attaches business meaning per-metric independently. This is correct existing behavior,
not a Ruleset 7 gap: the qa_engine's `consistency` check (Phase 66A) targets exactly the failure
mode Ruleset 7 warns about (headline-vs-realized direction, risk-vs-recommendation direction
clash), not "every risk must name the headline metric."
