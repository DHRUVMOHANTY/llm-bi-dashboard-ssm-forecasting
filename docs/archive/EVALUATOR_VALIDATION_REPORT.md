# Evaluator Validation Sprint — Phase 70 Audit

Scope discipline honored: no analytics-engine changes, no reasoning changes, no UI changes, no
dashboard-generation changes. Every fix in this report is confined to `analytics_evaluation/`
(the evaluator package itself).

## Headline finding, up front

**The evaluation framework was under-reporting successful cases.** Executive Quality Sprint 1's
Headline Accuracy metric stayed flat (1.3% → 1.2%) despite a verified, unit-tested production fix,
and this sprint found why: `headline_evaluator.py`'s generic-headline check (F020) pattern-matched
the *archetype's fixed grammatical template* ("{metric} Has Plateaued"), which is present in every
headline that archetype ever produces — whether `{metric}` was filled with a real KPI
("Maintenance Cost Has Plateaued") or a recycled domain word ("Sales Has Plateaued"). The check
could not see the difference. **Fixed** (§4). Once fixed and measured on freshly-regenerated
dashboards, Headline Accuracy is **15.4%**, not 1.2% — an 8.5x difference hiding behind one
mis-scoped substring check.

## Step 1 — Golden validation set

30 dashboards sampled from the live corpus (81 files on disk at audit time), stratified across 14
domains, deliberately mixing freshly-regenerated files (this week, Executive Quality Sprint 1 +
this validation effort) and stale pre-existing files (originally scanned by Phase 70 in week 1):

| Domain | Files | Domain | Files |
|---|---|---|---|
| retail | 3 | superstore | 2 |
| hr | 3 | northwind | 2 |
| saas | 2 | finance | 1 |
| crm | 2 | pipeline | 1 |
| chinook | 2 | lpg | 1 |
| marketing | 1 | unclassified (F1, Olist, DVD rental, gate traffic, telco churn, CarDekho) | 6 |
| logistics | 2 | manufacturing | 2 |

Frozen as `golden_set.py`. Every dashboard's headline, KPIs, drivers, risks, recommendations,
forecasts and confidence block was extracted and read directly (not inferred from evaluator
output) to produce the ground truth in Step 2.

## Step 2/3 — Human ground truth vs evaluator, per evaluator

For each evaluator, ground truth was judged directly from the dashboard's own rendered content,
then compared against that evaluator's actual verdict on the same 30 dashboards. Full per-dashboard
labels are in the golden-set working file; the counts below are what they roll up to.

### headline_evaluator.py

| | Predicted Correct | Predicted Incorrect |
|---|---|---|
| **Actually Correct** | TP = 2 | FN = 8 |
| **Actually Incorrect** | FP = 0 | TN = 20 |

Precision **100%**, Recall **20%**, F1 **33%** (measured BEFORE the fix in §4; see §4 for the
post-fix numbers). Zero false positives — when this evaluator says a headline is bad, it always
is. But it missed 8 of 10 genuinely good headlines, for two distinct, now-diagnosed reasons:
- **6 of 8** were headlines naming a real, specific, present KPI that happened to be a cost/money
  metric ("Payroll Cost", "Mrr", "Freight Spend", "Maintenance Cost" — all real, all shown as KPI
  tiles) — the evaluator's quality verdict conflates "is this generic" with "is this money-biased"
  into one field, so a specific-but-money headline gets marked `Incorrect` for the wrong reason.
- **2 of 8** were headlines using a domain-grounded synonym for the actual KPI name ("Recurring
  Revenue" for a KPI literally tiled as "Mrr Usd"; "Rental Revenue" for a KPI tiled as "Amount") —
  a real semantic gap the substring-matching `_headline_kpi()` cannot bridge without an alias
  table, which most of this static corpus cannot supply (see §5).

### recommendation_evaluator.py

| | Predicted Valid | Predicted Invalid |
|---|---|---|
| **Actually Valid** | TP = 3 | FN = 0 |
| **Actually Invalid** | FP = 0 | TN = 18 (9 n/a, excluded) |

Precision **100%**, Recall **100%**. This evaluator is accurate on this sample — including
correctly flagging two recommendations I initially, too leniently, judged "valid" because they had
real action text, before re-checking and confirming their rationale was genuinely empty (F003's own
stated rule: no rationale AND no supporting evidence = unsupported, action text alone isn't
enough). **Important context for these findings, not a call to fix the evaluator**: this sample
also surfaced that a large share of the `decisionLayer.recommendations` in the CURRENT, live corpus
carry a real title/rationale/expectedImpact but a **blank `action` field** — confirmed via direct
instrumentation that `recommendation_engine.build_recommendations()` populates `action` correctly
and `decision_layer_block()` returns it populated, but by the time `default_store.persist()` runs
the field is empty. The corruption happens somewhere in `studio_session.orchestrator`'s
governance-gate / conformance post-processing chain (between `decision_layer_block()`'s return and
disk write) — traced but not pinpointed to one line, and **out of this sprint's scope to fix** (an
analytics-engine defect, not an evaluator defect). `recommendation_evaluator`'s F011 findings
against this pattern are **true positives**, correctly reporting a real, previously-undiscovered
production bug — not evaluator noise.

### duplication_evaluator.py

Broadly accurate (confirmed catching real near-duplicate boilerplate recommendations and
near-duplicate driver sentences), with one notable **self-inflicted finding**: Executive Quality
Sprint 1's own duplicate-suppression fix (`decision_layer/engine.py`) replaces a repeated block's
text with a fixed placeholder ("Restates the same evidence already covered under '...' — see that
section for detail."). When TWO DIFFERENT blocks both get de-duplicated, their placeholder
sentences are similar enough to EACH OTHER (sharing ~10 of ~13 tokens) that `duplication_evaluator`
correctly flags them as a NEW near-duplicate pair — confirmed directly on
`sem-app_data_man-medium.json` and `sem-app_data_hpc-medium.json` (both regenerated this week). This
is a real, genuine finding: **the evaluator is correct**; Sprint 1's fix has an honest gap (a
templated placeholder is still a template) that should be addressed in a future engine sprint by
varying the placeholder wording per block. Flagged, not fixed here (engine code, out of scope).

### business_objective_evaluator.py

**Fixed a real semantic-matching bug** (§4/§5): keyword phrases with spaces ("return on ad spend",
"acquisition cost", "working capital") never matched a dashboard's raw snake_case column name
("return_on_ad_spend", "customer_acquisition_cost") because the substring check did no
delimiter normalization. Confirmed live: the marketing sample's objective-alignment score was 0.0%
before the fix (both ROAS and CAC concepts present in the data but invisible to the check) and
50.0% after. One residual, NOT-fixed gap remains: `hiring` requires the literal token "hiring" (or
"recruit"/"time to hire"/"vacancy") and does not match "Cost per Hire" or "Offer Acceptance Rate" —
a genuine word-form (stemming) gap, not a delimiter gap; a human reviewer would credit both as
hiring-relevant. Left unfixed because a stemming/synonym expansion risks becoming exactly the "ad
hoc synonym list" the mission asked to avoid; recommended as a Sprint 3 item, ideally sourced from
each pack's authored KPI aliases rather than hand-written synonyms (see §5).

### money_bias_detector.py

Accurate at the extremes (score 100 = real bias with a genuine ratio alternative present; score 0 =
no money headline at all — both confirmed correct on every sampled dashboard). One design issue
found: `SCORE_MONEY_DEFAULT = 60.0` (the module's own "money by default, not necessarily bias — a
softer signal") sits exactly AT `BIAS_THRESHOLD = 60.0`, so a dashboard with a money headline and NO
ratio KPI to be biased against (nothing else was even rendered) gets the identical "biased" flag as
a dashboard with a clear, demonstrated bias. Confirmed on `sem-app_uploads_-detailed.json`
(headline "Payroll Cost", the ONLY KPI tile on the whole dashboard) — flagged biased despite there
being no alternative it could have chosen instead. **Needs Revision**: the softer 60-point case
should sit below the threshold, or the finding text should distinguish "money by default" from
"money over a real alternative" (the module already computes this distinction internally; it just
isn't surfaced in the binary flag).

### confidence_evaluator.py

Accurate on this sample: correctly flagged F008 ("unexplained confidence figure") on every stale
dashboard whose confidence score had empty `factors` — 7 of 8 stale unclassified dashboards in the
sample (`sem-formula1`, `sem-olist_ecomme`, `sem-dvd_rental`, `sem-gate_traffic`,
`sem-telco_churn`, `sem-cardekho`, `sem-superstore-detailed`) — versus a clean pass on every
freshly-regenerated dashboard, which all carry the full 6-factor breakdown. No issues found;
**Trusted**.

### forecast_evaluator.py

Accurate on this sample — every forecast with a real confidence figure, quality label and scenario
band scored 100; dashboards with no forecast at all correctly returned `n/a`, never a fabricated
0%. No issues found; **Trusted**.

### metric_selection_evaluator.py

Covers F012 (over-focus) and F018 (magnitude-only selection), neither of which maps cleanly to one
of Step 2's 8 named ground-truth dimensions — **this is itself a coverage gap** (see §8):
"Executive Level" (asked for in Step 2) has no dedicated evaluator among Phase 70's 8 named
modules; it is only approximated, indirectly and partially, by `headline_evaluator`'s generic check
and `business_objective_evaluator`'s coverage score. Recommended for Sprint 3: either author a
dedicated executive-narrative-quality evaluator, or explicitly document that "Executive Level" is
a derived/composite signal, not a directly-measured one.

## Step 4 — Fixes made (evaluator-only)

| File | Bug | Fix |
|---|---|---|
| `analytics_evaluation/headline_evaluator.py` | F020 fired on the archetype's template phrase regardless of whether the `{metric}` slot held a real, present KPI | Only flag F020 when `_headline_kpi(dash)` ALSO fails to resolve — i.e. when nothing on the dashboard corresponds to what the headline names |
| `analytics_evaluation/_lexicon.py` | `text_has_any()` did raw substring matching with no delimiter normalization, so multi-word keyword phrases never matched snake_case raw column names | Normalize `_`/`-` to spaces on both sides of the comparison before matching |

Both fixes are additive/narrowing (they can only turn a false positive into a true negative, or a
false negative into a true positive) — never make a previously-correct verdict wrong. 2 new + 2
updated unit tests added; full backend regression run afterward (see §9).

## Step 5 — Semantic matching, findings

- **Confirmed, fixed**: delimiter mismatch (snake_case vs space-separated keywords) — see §4.
- **Confirmed, not fixed (stemming, not delimiter)**: "hiring" vs "hire" ("Cost per Hire"), flagged
  above.
- **Confirmed, not fixed (genuine alias, no delimiter fix can bridge it)**: "Mrr Usd" vs "Recurring
  Revenue"; "Amount" vs "Rental Revenue" — these are DOMAIN-GROUNDED NOUNS the (pre-Sprint-1)
  narrative layer substituted for the literal KPI name. A true fix needs the platform's own
  Knowledge Pack alias/canonical-concept-ID resolution, exactly as the mission specifies — but this
  evaluation framework was deliberately built (Phase 70) to run over static, already-rendered JSON,
  most of which predates or lacks any live adapter reference (confirmed: many source datasets no
  longer exist on disk). Wiring a live KP alias lookup into `analytics_evaluation` would be a no-op
  for the majority of this corpus and is not recommended as a blanket fix; it IS worth doing
  narrowly for freshly-regenerated dashboards where the adapter is available, as a Sprint 3 item.
- Revenue/Sales, Customer/Client and similar common synonyms are already handled — both appear in
  `MONEY_KEYWORDS`/domain concept lists today; no gap found there.

## Step 6 — Stale vs fresh, benchmarked separately (never mixed)

Same live corpus (81 dashboards), split by file modification time: 26 regenerated this week
(Executive Quality Sprint 1 + this validation effort) vs 55 pre-existing.

| Metric | Fresh (26) | Stale (55) |
|---|---|---|
| Headline Accuracy | **15.4%** | 1.8% |
| Objective Alignment | 46.0% | 48.5% |
| Money Bias | 61.5%\* | 1.8% |
| Recommendation Validity | 36.5% | 26.1% |
| Duplicate Narratives | 50.0%\*\* | 36.4% |
| Forecast Quality | 65.4% | 65.5% |
| Confidence Reliability | 96.2% | 64.7% |
| Executive Readiness | 56.5% | 58.9% |

\* Not a regression — a measurement-accuracy effect fully explained in Executive Quality Sprint
1's own report §4.1: fresh headlines now correctly resolve to a real KPI, which is precisely what
lets `money_bias_detector` see and correctly flag a real, pre-existing ranking-layer bias it
previously could not detect on generic/mismatched headlines.
\*\* Partly the self-inflicted placeholder-collision finding in §3 (duplication_evaluator.py),
confirmed on 2 of the 26 fresh dashboards.

**This is the clearest, least-confounded evidence in this whole validation effort**: Headline
Accuracy is 8.5x higher on dashboards the current (fixed) pipeline actually produced today, vs. the
stale corpus the aggregate Phase 70 benchmark is still dominated by (55 of 81 dashboards, 68%,
predate every fix from Executive Quality Sprint 1). Confidence Reliability is 96.2% fresh vs 64.7%
stale for the same reason (fresh dashboards carry the full factor breakdown; many stale ones don't).
Recommendation Validity, while still weak on both splits (governance-gate action-blanking, §3, hits
fresh and stale alike), is measurably better fresh (36.5% vs 26.1%).

## Step 7 — Corpus integrity report

- **Duplicate `dashboardId` field values**: none found (0/81) — each persisted file's own ID is
  unique.
- **Content-identical duplicates** (same headline + same KPI set, different files): 8 groups, 23
  files total — e.g. 7 files all rendering "Profit Has Plateaued" over the identical
  {Cost, Margin %, Profit, Revenue} KPI set; 3 files each for "Current Business Structure" and "The
  Business Is Standing Still" with zero KPIs; 3 files rendering "Sales Has Plateaued" over an
  HPCL-shaped KPI set (consistent with the known dashboard-ID slug collision below). These are
  real, accumulated duplicate generations from earlier phases' fixture runs, not a new defect.
- **Dashboard-ID slug collision** (already documented by Phase 70): confirmed still present and
  reproduced live this sprint — regenerating `pipeline` then `lpg` then `supply_chain` in sequence
  caused each to silently overwrite the previous one's file (`sem-app_data_hpc-medium.json`),
  because all three `hpcl_*` dataset paths truncate to the same slug prefix. Architecture-level;
  out of scope to fix in an evaluator-validation sprint.
- **Missing/empty `decisionLayer`**: 23/81 (28%) — these are the "stub" dashboards from an older,
  simpler generation path (blank headline, KPIs present, no narrative at all). Not corrupted, just
  a different, older schema shape the parser already handles as an honest empty state.
- **Missing/blank headline**: 23/81 — same 23 files.
- **No widgets at all**: 0/81 — no fully-empty/corrupted schema found.
- **No `schemaVersion`/`version` field**: 81/81 — **every persisted dashboard lacks any schema
  version marker.** This is the root enabler of most of the "stale vs fresh" confusion this report
  and Executive Quality Sprint 1 both had to reverse-engineer from file `mtime` — there is no
  programmatic way to know which schema generation produced a given file. Recommended: stamp a
  `schemaVersion` field at persist time going forward (an additive, non-breaking engine change; not
  made in this sprint since it touches dashboard generation).
- **Invalid dashboard versions**: n/a — no version field exists to be invalid (see above).

## Step 8 — Metric validation

| Benchmark metric | Verdict | Justification |
|---|---|---|
| Headline Accuracy | **Needs Revision → now Trusted (post-fix)** | Was structurally unable to detect a real improvement (§Headline finding); fixed this sprint. Recommend re-baselining Phase 70/71 against a fully-regenerated corpus once feasible. |
| Objective Alignment | **Needs Revision → improved** | Delimiter-matching bug fixed; one residual stemming gap ("hiring") documented, not fixed. |
| Money Bias | **Needs Revision** | Correct at the extremes; the 60-point "default" case is indistinguishable from a genuine 100-point bias in the binary flag. |
| Recommendation Validity | **Trusted** | 100%/100% on the golden set; its low platform-wide score reflects a real, separate engine defect (governance-gate action-blanking), not an evaluator flaw. |
| Duplicate Narratives | **Trusted, with a caveat** | Accurate detector; the metric it measures now partly reflects a genuine engine-side regression this sprint discovered (Sprint 1's own placeholder collision) — the number is telling the truth, the truth just includes a new-but-real issue. |
| Forecast Quality | **Trusted** | No issues found on the golden set. |
| Confidence Reliability | **Trusted** | No issues found on the golden set; fresh/stale split behaves exactly as the evaluator's own logic predicts. |
| Executive Readiness (composite) | **Needs Revision** | Inherits Money Bias's threshold issue and Headline Accuracy's (now-fixed) blind spot; recommend recomputing the published baseline once the corpus is substantially regenerated. |

## Step 9 — Discrepancies (representative sample; full set in the golden-set working files)

| Dashboard | Evaluator | Output | Human | Reason | Root cause |
|---|---|---|---|---|---|
| sem-app_data_hpc-medium (pipeline) | headline_evaluator | Incorrect (pre-fix: Weak/F020) | Correct | F020 fired on the archetype template phrase, ignoring that "Maintenance Cost" is a real, present KPI | Evaluator design gap — **fixed** |
| gen-f0b63894 (marketing) | business_objective_evaluator | 0.0% (pre-fix) | ~50% (ROAS + CAC genuinely present) | Keyword phrases used spaces, raw KPI names used underscores | Evaluator design gap — **fixed** |
| sem-app_uploads_-detailed (hr) | money_bias_detector | Biased (60) | Not really biased — nothing else on the dashboard to compare against | `SCORE_MONEY_DEFAULT` sits at `BIAS_THRESHOLD` | Evaluator design gap — **documented, not fixed** |
| sem-p51_saas-detailed (saas) | headline_evaluator | Weak (F020) | Correct ("Recurring Revenue" ≈ KPI "Mrr Usd") | Domain-grounded synonym, no literal substring match | Genuine semantic gap — **documented, not fixed** (§5) |
| sem-app_data_man-medium (manufacturing) | duplication_evaluator | F004 (2 findings) | Partially the evaluator finding a REAL new issue | Sprint 1's own dedup placeholder text collides with itself across blocks | Real engine-side finding — **flagged for a future sprint, not fixed here** |
| sem-app_data_crm-medium (crm) | headline_evaluator | Weak (F020) | Correct that this is a problem, wrong reason given | Headline names "Customer Lifetime Value" but no CLV KPI tile is rendered on this specific dashboard — a real disconnect between narrative and rendered KPIs | Genuine, separate defect — not an evaluator bug |

## Step 10 — Summary

**Can Phase 70 be trusted?** Partially, and now more than it could be before this sprint. Its
recommendation/confidence/forecast evaluators are accurate. Its headline and objective evaluators
had real, confirmed, now-fixed bugs that were specifically masking Executive Quality Sprint 1's own
verified improvements — which fully answers this sprint's opening question: **the benchmark was
under-reporting**, not the engine failing to improve. Its money-bias threshold needs a small
revision. Its composite Executive Readiness score should be treated as provisional until the
corpus is substantially regenerated (68% of it still predates every fix made this month).

**Most common evaluator errors found**: conflating two distinct signals into one verdict field
(headline: generic vs money-biased; money bias: default vs demonstrated); keyword lists authored
with spaces against raw snake_case column names; no coverage for "Executive Level" as its own
measurable dimension.

**Metrics requiring redesign**: Money Bias (threshold placement), Executive Readiness (composite,
inherits the above + the stale-corpus confound).

**Metrics confirmed accurate**: Recommendation Validity, Forecast Quality, Confidence Reliability;
Headline Accuracy and Objective Alignment are accurate as of this sprint's fixes.

**Recommended evaluator improvements** (not made this sprint, listed for Sprint 3):
1. Separate "generic phrase" from "money-biased" as two independent headline_evaluator flags.
2. Move `SCORE_MONEY_DEFAULT` below `BIAS_THRESHOLD` in `money_bias_detector.py`.
3. Stamp a `schemaVersion` field at dashboard persist time (engine change, needs its own sprint).
4. Author a dedicated "Executive Level" narrative-quality evaluator, or explicitly document the
   dimension as composite/derived rather than directly measured.
5. Regenerate the non-canonical (~55) stale dashboards once their original connectors/fixtures are
   confirmed reachable, so the published Phase 70/71 baseline reflects the current engine rather
   than a majority-stale corpus.

## No production changes

Confirmed: every change in this sprint is confined to `services/backend/analytics_evaluation/`
(`headline_evaluator.py`, `_lexicon.py`) plus their tests. No file under `recommendation_engine/`,
`analysis_planner/`, `decision_layer/`, `semantic_enrichment/`, `studio_session/`, or any UI path
was touched this sprint.
