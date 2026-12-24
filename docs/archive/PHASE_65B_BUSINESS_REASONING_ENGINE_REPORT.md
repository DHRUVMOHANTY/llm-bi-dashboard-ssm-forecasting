# Phase 65B — Business Reasoning Engine (Domain-Specific Reasoning Depth)

**Scope discipline:** this is a reasoning phase, not language/UI/model integration. No new
reasoning engine, recommendation engine, root-cause engine, narrator, or adapter was created.
Every fix reuses machinery that already exists — the Phase 55/65A narrative-enrichment pipeline
and the Phase 54A/54B Enterprise Knowledge Layer — extended to surface authored data that was
already being parsed and carried all the way to the adapter but was never read by any consumer.

This phase follows directly from Phase 65A (`PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`), which
wired the Risk Engine and Recommendation Engine to the Narrative Adapter for the first time.
65B asks: now that they're wired, is what they're saying actually as rich, causal, and
domain-specific as the brief wants? Audited first, again.

## Audit

Traced the full pipeline (metric → driver selection → entity resolution → business rules →
relationships → recommendation → risk → executive briefing) across the same domain set as 65A,
plus explicitly re-examined the two things this phase's brief calls out that 65A didn't cover:
entity-resolution fabrication guards, and the executive briefing surface.

**1. FIX 1 (entity resolution) — verified clean, no code change needed.** Grepped
`driver_engine/`, `risk_engine/`, `recommendation_engine/`, `entity_intelligence/` for the exact
failure modes named in the brief (`"Unknown"`, `Unnamed`, raw `.iloc[`/`columns[0]`/`df.index`
usage, `or 0`/`or None` defaults feeding into an entity/driver label). None found. The two
`or "..."` fallbacks that do exist (`recommendation_engine/engine.py`: `top.dimension_value or
"the leading driver"`, `sec.dimension_value or "a secondary driver"`) are honest generic English,
never a fabricated specific name — consistent with the brief's "discard or fallback, never
fabricate" instruction. This discipline pre-dates this phase and needed no fix.

**2. The real finding: authored reasoning fields were parsed but never read.** Every knowledge
pack's `kpis.json` authors, per KPI, `business_meaning`, `operational_meaning`,
**`typical_causes`**, `business_impact`, `executive_decision`, **`leading_indicators`**,
**`lagging_indicators`**, `related_kpis`, and **`narrative_trigger`** — e.g. marketing's
`campaign_roi`:

```json
"typical_causes": "Targeting, creative, offer, channel efficiency.",
"executive_decision": "Scale the campaigns that clear the hurdle rate; kill the rest.",
"leading_indicators": ["campaign_conversion_rate", "click_through_rate"]
```

Traced the parse chain: `enterprise_knowledge/loader.py` → `context/builder.py` →
`context/models.py::BusinessReasoning` → `context/narrative_adapter.py::BusinessReasoningContext`
— every one of these fields survives, verbatim, all the way to the adapter DTO. But
`narrative_enrichment/enrich.py::build_enrichment()` — the ONE function every 55A–F and 65A
consumer shares — only ever read `business_meaning` and `business_impact` into the returned
block. `typical_causes`, `operational_meaning`, `leading_indicators`, `lagging_indicators`, and
`narrative_trigger` were dead data: authored, parsed, DTO'd, and then dropped on the floor.
`executive_decision` was a partial exception — it reaches consumers indirectly via
`adapter.executive_decisions()` (a decision list, already used to append "Business decision —"
bullets to Narrative Authority and Decision Intelligence) — but Risk and Recommendation
enrichment (Phase 65A, written this same session) hadn't consumed it either; 65A only appended
`business_meaning`.

**3. FIX 6 (executive briefing) — a genuine, real, domain-uniform gap.**
`analysis_planner/briefing.py::build_briefing()` (the Phase 27 "senior analyst" autonomous-mode
opening — headline/situation/complication/outlook/priorities) had **zero adapter parameter, zero
EKL wiring, of any kind**. It's a separate, older object from the Studio decision package
(`ca.decision_package`) but it IS user-facing — it's surfaced today as `analysis.briefing` in the
dashboard schema (`intelligence_layer/__init__.py::dashboard_intelligence_block`). Exactly the
same shape of gap 65A found in Risk/Recommendation: a real consumer, wired to nothing.

**4. FIX 2 (driver attribution) — deliberately NOT changed, and why.** The brief asks drivers to
combine statistical importance with EKL relationships/business rules/causal confidence, "not
simply highest score." Driver Engine's ranking logic (`driver_engine/engine.py`,
`pvm_decompose`/`build_drivers`) was left untouched. Reasoning: a driver's *statistical*
contribution-to-change (what fraction of the delta a dimension value explains) and its authored
*business* meaning are different claims — conflating them risks the engine asserting that an
authored relationship is *why* a number moved, which the codebase has never verified
computationally and Phase 35's "stability guard" was built specifically to prevent (never
fabricate a cause). Instead, the fix delivers "why it mattered" at the surface that already
frames the driver's evidence — the risk/recommendation text that cites it — via the SAME
enrichment now carrying `typical_causes` and `leading_indicators`. The driver's own statistical
explanation stays exactly as computed; the business framing arrives as separately-labeled,
verbatim-authored context alongside it, never merged into a causal claim.

## The fix

Extended `narrative_enrichment/enrich.py`'s `build_enrichment()` to surface the previously-dead
fields on `primaryMetric` (`typicalCauses`, `operationalMeaning`, `leadingIndicators`,
`laggingIndicators`, `narrativeTrigger`) — purely additive new dict keys; every existing key and
every existing consumer's byte-identical-when-disabled guarantee is unchanged.

Then, three consumers got richer, not new:

- **`enrich_risk()`** (Phase 65A → extended 65B): the appended clause now combines
  `business_meaning` **and** `typical_causes` ("...Customers kept. Typically driven by
  Satisfaction, value, service, competition."), and — new — the authored `executive_decision`
  is appended to `risk.mitigation` as a "Recommended action —" clause, giving mitigation
  domain-specific verbs instead of only the engine's generic "Broaden X beyond Y" phrasing.
- **`enrich_recommendation()`** (same extension): `rationale` gains the same meaning+cause clause
  plus a "Recommended action —" clause from `executive_decision`. `action` itself is never
  touched — the engine's own evidence-derived directive is never second-guessed by authored text;
  the domain-specific verb arrives as supporting rationale, not a rewritten instruction.
- **`enrich_briefing()`** (new, Phase 65B): the Phase 27 `ExecutiveBriefing.situation` gains one
  meaning+cause clause when the lead insight's metric resolves to an authored KPI. `headline`,
  `complication`, `outlook`, and `priorities` — Phase 27's own SCQA computation — are never
  changed. New `ExecutiveBriefing.business_context: dict | None` field, matching the
  `DecisionPackage`/`Risk`/`Recommendation` precedent exactly.

Wiring: `adapter=None` threaded through `analysis_planner.briefing.build_briefing()` →
`analysis_planner.planner.build_analysis_plan()` / `autonomous_plan()` →
`intelligence_layer.assemble_intelligence()`'s existing call to `build_analysis_plan` (which
already receives `adapter` since Phase 65A's wiring) — no new adapter-construction code needed,
the Studio orchestrator was already building and forwarding it.

Every appended fragment remains independently verbatim-traceable to authored text (the
`unsupported_statement_count`/`_authored_corpus` ground-truth helper was itself extended to
include `typical_causes`, since 65B is the first phase to append it — otherwise the platform's
own zero-fabrication check would have falsely flagged genuinely-authored content).

## Before / after (live, real datasets, real column names)

Same five domains as 65A, `EKL_NARRATIVE_ADAPTER` forced on.

**Marketing — recommendation rationale** (campaign_conversion_rate)

- 65A: *"...campaign_conversion_rate is projected to grow 12% over the next 12 months. In
  business terms, Responders that complete the goal action."*
- 65B: same **+** *"Typically driven by Offer, landing page, targeting, friction."* **+**
  *"Recommended action — Fix the weakest step in the conversion path."*

**Pipeline — risk mitigation** (pipeline_throughput)

- 65A: *"Broaden pipeline_throughput growth beyond TopSegment so the forecast does not depend on
  a single segment."*
- 65B: same **+** *"Recommended action — Increase throughput / debottleneck."*

**HR — recommendation rationale** (employee_retention_rate)

- 65B: *"...In business terms, Employees kept. Typically driven by Engagement, growth, reward,
  leadership. Recommended action — Invest to retain the groups with the scarcest skills."*

**LPG — risk mitigation** (dispatch_volume)

- 65B: *"...Recommended action — Optimize dispatch."*

**Executive briefing situation** (any of the above, e.g. marketing):

- Before: *"Performance is broadly steady. 1 strategic metric moved materially this period."*
- After: same **+** *"In business terms, Responders that complete the goal action. Typically
  driven by Offer, landing page, targeting, friction."*

This is the concrete shape of FIX 3 ("Increase dealer activation" / "Pressure optimization" /
"Yield improvement") arriving through authored data the packs had already written, not new
templated logic per domain.

## Architecture changes

None to the reasoning architecture or any engine's scoring/ranking. Additive only:

- `narrative_enrichment/enrich.py` — `build_enrichment()` surfaces 5 new dict keys;
  `_meaning_and_cause()` and `_append_decision_clause()` new helpers; `enrich_risk()` /
  `enrich_recommendation()` extended (2 clauses instead of 1); `enrich_briefing()` new;
  `_authored_corpus()` extended (1 new field) to keep the zero-fabrication ground truth accurate
- `analysis_planner/models.py` — `ExecutiveBriefing.business_context: dict | None = None`
- `analysis_planner/briefing.py` — optional `adapter=None` param + additive `_enrich()` call
- `analysis_planner/planner.py` — optional `adapter=None` threaded through
  `build_analysis_plan()` / `autonomous_plan()` into `build_briefing()`
- `intelligence_layer/__init__.py` — one-line forward of the (already-received) `adapter` into
  `build_analysis_plan()`

## Files modified

```
services/backend/narrative_enrichment/enrich.py         build_enrichment new fields, cause/decision
                                                          clauses, enrich_briefing, corpus fix
services/backend/narrative_enrichment/__init__.py        export enrich_briefing
services/backend/analysis_planner/models.py              + ExecutiveBriefing.business_context
services/backend/analysis_planner/briefing.py             + adapter param + enrichment call
services/backend/analysis_planner/planner.py              thread adapter through plan/autonomous_plan
services/backend/intelligence_layer/__init__.py            forward adapter to build_analysis_plan
services/backend/tests/test_narrative_enrichment_65a.py    fixed 2 assertions invalidated by 65B,
                                                          rewrote unsupported-statement check to be
                                                          multi-clause aware
services/backend/tests/test_narrative_enrichment_65b.py    new, 26 tests
```

## Regression

Directly-affected suites re-run in isolation first (narrative_enrichment 55A–F, risk_engine,
recommendation_engine_v2, all seven `analysis_planner` test files, intelligence_layer,
studio_session) — 100% clean, zero failures. `test_narrative_enrichment_65a.py` +
`test_narrative_enrichment_65b.py` — 50/50 passing (24 from 65A, updated for 65B's new fields; 26
new for 65B: dead-field surfacing, mitigation/rationale decision clauses, briefing enrichment,
multi-clause zero-unsupported-statement verification, byte-identical-without-adapter guarantees).

Full backend suite re-run after all changes: same 4 pre-existing order-dependent
`RuntimeError: no current event loop in thread 'MainThread'` failures seen in every prior
session's baseline (Northwind forecast-path tests, unrelated to this phase's changes), zero new
failures.

## Performance impact

Negligible — the same handful of dict/string operations per risk/recommendation/briefing as
65A, gated on `adapter.is_available`; when disabled (the default) the check short-circuits with
zero allocation. No new I/O, no new model or database calls.

## Known limitations / recommended follow-up (not done in this phase)

1. **`related_kpis`/`operational_meaning`/`narrative_trigger` are now surfaced in the block but
   not yet consumed by any appended clause** — only `typicalCauses` and the (already-existing)
   `executiveDecisions` list are used by Risk/Recommendation/Briefing today. They're available
   for a future phase to build a richer "leading indicator to watch" clause without needing
   another EKL-core change.
2. **Metric-name matching is still exact/concept_id only** (unchanged from 65A) — alias-broadened
   matching remains a deliberate deferral; see 65A's report for the reasoning.
3. **The one-shot generation path still isn't wired** (unchanged from 65A) — only the Studio
   PACKAGE path receives the adapter end-to-end.
4. **Driver Engine's statistical ranking is intentionally untouched** (see audit finding 4 above)
   — "why it mattered" arrives via the surrounding risk/recommendation text, not by the driver
   engine asserting causation it can't verify.

## Stop condition

Validation complete: audit performed and documented before any code change; every fix reuses only
existing modules (narrative_enrichment, the Phase 54A/B adapter, analysis_planner); live-validated
richer, domain-specific output across five real datasets; full regression clean against the
established baseline. No further action taken per the mission's "stop after validation."
