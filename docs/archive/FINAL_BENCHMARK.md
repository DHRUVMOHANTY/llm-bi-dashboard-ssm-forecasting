# Final Platform Benchmark

All figures below are measured live, today, from a fresh full-package regeneration of all 14
canonical domains (`analytics_evaluation.dashboard_loader.CANONICAL_DOMAINS` — the platform's own
canonical domain registry, reused verbatim, not re-invented). Generation and Executive QA were run
in **separate, isolated processes** — a deliberate methodology correction explained in
`ARCHITECTURE_CERTIFICATION.md`'s first finding; running them interleaved in one process was tried
first and produced contaminated results, caught and discarded before publication here.

## Step 1 — Surface completeness (all 14 domains)

| Surface | Present |
|---|---|
| Dashboard | 14/14 |
| Memo | 14/14 |
| Presentation | 14/14 |
| Decision Package | 14/14 |
| Narrative Authority | 14/14 |
| Forecast (≥1 metric forecasted) | 14/14 |
| Executive Summary | **13/14** |

**HR is the one incomplete domain**: `executiveSummary` is absent from its dashboard schema. Every
other presence check is 14/14. This is a genuine, live-verified gap, not a projection — flagged here
rather than rounded away.

## Step 3 — Platform-wide Analytics Evaluation (Phase 70's own scorer, `analytics_evaluation.
scorecard`/`benchmark` — reused verbatim, not reimplemented)

| Metric | Value |
|---|---|
| Headline Accuracy (headline_quality ≥ Good) | 71.4% (10/14) |
| Objective Alignment (avg, all 14, neutral-default for domains with no authored concept list) | 45.7 |
| Money Bias (headline money-dominated with a ratio alternative available) | 64.3% (9/14) |
| Recommendation Validity | 85.7 |
| Duplicate Narratives | 50.0% |
| Forecast Quality | 85.7 |
| Confidence Reliability | 100.0 |
| **Executive Readiness (overall composite, 10 dimensions)** | **65.7 / 100** |

Executive QA (`qa_engine.runner.run_full`, live, all 14 domains): **1,098/1,124 verdicts passed
(97.7%)**, 309/350 checks applicable. Traceability: **31/31 verdicts passed (100%), 14/14 domains
applicable**.

Business Plausibility (`ca.plausibility`, live, all 14 domains): confidence scores ranged 80–100,
averaging **91.4/100**; no domain crashed or produced a degenerate score.

Decision Layer coherence / evidence ownership (RFC-002/RFC-003's own methodology, recomputed fresh
today): **100% (14/14)** — identical to RFC-003's last measurement, confirming the fix is stable and
reproducible, not a one-time artifact.

## Top systemic issues (platform-wide, ranked by domain count)

| Rank | Code | Issue | Domains affected |
|---|---|---|---|
| 1 | F005 | Forecast generic | 9/14 |
| 2 | F012 | Over-focus on one KPI | 9/14 |
| 3 | F014 | Contribution exceeds logical bounds | 9/14 |
| 4 | F004 | Duplicate reasoning | 7/14 |
| 5 | F006 | Business objective missing | 5/14 |
| 6 | F002 | Money bias | 2/14 |
| 7 | F007 | Driver unsupported | 2/14 |
| 8 | F018 | Metric selected because of absolute magnitude only | 2/14 |
| 9 | F019 | Repeated sentence | 2/14 |
| 10 | F020 | Narrative not executive level | 2/14 |

F012's persistence at 9/14 is expected and was predicted in `RFC003_REGRESSION.md` — it measures
concentration, not correctness, and RFC-003 correctly-anchored evidence is still concentrated on one
metric per domain (now the *right* one). F005 (forecast generic) and F014 (contribution bounds) are
the two largest UN-addressed systemic issues on the platform today — neither was in scope for any
RFC this session; both are new information from this certification, not previously measured.

## A critical methodology caveat — verbosity, not previously controlled for

This benchmark was generated via the studio session's `PACKAGE` action ("build the full package on
the key business story" — the same prompt every mission this session has used). Live-verified
during this certification: **that action always resolves `verbosity="detailed"`**, regardless of any
prior default or explicit override attempt (confirmed by presetting `working_plan.verbosity =
"medium"` before generation — it was silently overwritten back to `"detailed"` by the PACKAGE
handler). `Production Integration`'s original `BENCHMARK_REPORT.md` measured Headline Accuracy at
28.6% and Objective Alignment (computable domains only) at 55.0 — both at **`medium`** verbosity
(confirmed by that report's own referenced dashboard filenames, e.g. `sem-manufacturing-da-25852d-
medium.json`).

**This means the two are not directly comparable, and this report does not claim they are.** Money
Bias (64.3%, 9/14) landed on the *exact same* count as the medium-verbosity baseline, which is
mildly reassuring but not proof the other metrics are verbosity-invariant too — recomputing the same
5-domain "computable" Objective Alignment subset this benchmark's own data supports gives **38.0**
(marketing 75.0, crm 20.0, finance 75.0, hr 0.0, manufacturing 20.0 — averaged), materially *below*
Production Integration's 55.0. Whether that gap is a real regression or a verbosity artifact cannot
be determined from this data alone — a `medium`-pinned re-run (via direct `build_query_dashboard`
calls rather than the session `PACKAGE` action, which does not honor an override) would be required
to isolate the cause. This is flagged as an open question for a future, narrowly-scoped mission, not
resolved here — see `REGRESSION_HISTORY.md`.
