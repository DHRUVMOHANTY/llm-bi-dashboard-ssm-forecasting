# Quality Defect Register — Phase 66A

Every row here is backed by a reproducible, real pipeline run (`qa_engine/phase66a_results.json`)
and, for D-01/D-02, direct instrumentation of the resolver's own scoring internals — not
inference from memory or documentation. Per the mission brief: **defects are documented here;
none of D-01/D-02 was silently patched.** Two additional false positives found IN THE QA HARNESS
ITSELF (not the product) were fixed directly, since they were newly-authored this same phase with
zero blast radius elsewhere — see D-03/D-04.

---

## D-01 — EKL domain resolution can confidently match the wrong pack on vocabulary-free datasets

| Field | Detail |
|---|---|
| **Dataset(s)** | Chinook (digital music store) → resolved to `saas` at confidence 1.00; Superstore (Tableau retail sample) → resolved to `hpcl_supply_chain` at confidence 1.00 instead of the clearly-appropriate `generic/retail` |
| **Component** | Enterprise Knowledge Layer — domain resolver (`enterprise_knowledge/resolver.py`, `enterprise_knowledge/index.py::ConceptIndex.match_token`) |
| **Problem** | A dataset with no genuine domain-specific vocabulary can still resolve to a specific pack at full (1.00) confidence. Confirmed by directly scoring Chinook's real columns against every pack: `generic/saas` "explained" 31/37 columns, narrowly beating `hr` (28/37), `hpcl_supply_chain` (30/37), `generic/retail` (28/37) — all four scored within a few points of each other, which is itself evidence of noise, not signal. Inspecting individual matches: `"Company"` → `customer_segment` at token-overlap 1.0; `"Artist Name"` / `"Genre Name"` / `"Track Name"` / `"Playlist Name"` → `subscription_plan` at 0.5; `"Billing State"` → `subscription_status` at 1.0; `"Customer Address/City/State/Country/Phone/Fax/Email"` → `acv` at 0.5. None of these are legitimate semantic matches. |
| **Root cause** | Two compounding causes, both confirmed by direct instrumentation: **(a)** `ConceptIndex.match_token()` computes overlap as `\|intersection\| / \|column tokens\|` — a column that reduces to a single common word after stopword-stripping (e.g. `"Company"`, `"Billing State"`) can hit a spurious 1.0 "overlap" against any concept whose alias set happens to contain that one word, with no penalty for how generic the word is or how large the concept's own token set is (a symmetric/Jaccard measure would not have this failure mode). **(b)** Several packs author very common structural/geographic terms (`city`, `state`, `region`, `customer`) as concept aliases; a dataset with ANY location columns — true of nearly every business dataset — accrues "evidence" for whichever pack happens to have authored those universal terms, regardless of topical fit. Same root cause reproduced independently on Superstore (`"City"`/`"State"`/`"Region"` hit `hpcl_supply_chain`'s aliases as exact 1.0 matches). |
| **Severity** | **High.** This does not currently corrupt the output on the two datasets tested (see D-02 — enrichment happened not to fire), but the mechanism means a similarly generic dataset COULD receive a fully-confident wrong-domain narrative — e.g. authored SaaS churn/MRR language stamped onto a music store's sales numbers, presented as fact at 100% "confidence." That is a correctness/trust failure, not a cosmetic one. |
| **Suggested fix (NOT applied this phase)** | Replace the directional overlap ratio with a symmetric measure (Jaccard: `\|intersection\| / \|union\|`) so a single common word can no longer saturate the score; and/or raise `_TOKEN_MIN` (currently 0.5, `enterprise_knowledge/resolver.py`) enough to exclude sub-0.7 fuzzy hits; and/or require ≥2 token hits (not 1) before a column counts as "explained" by fuzzy matching. **Not implemented in Phase 66A** because `enterprise_knowledge/index.py`/`resolver.py` is shared, load-bearing code for domain resolution across all 19 authored packs — any threshold change needs re-validation of every pack's OWN sample data (to confirm legitimate fuzzy matches, e.g. minor column-naming variants, still resolve correctly) before it can ship. Recommend a dedicated "Resolver Precision Hardening" phase with that regression as its explicit acceptance bar. |

---

## D-02 — Headline/strategic metric selection has no preference for an authored EKL KPI, silently blocking all enrichment

| Field | Detail |
|---|---|
| **Dataset(s)** | HPCL Marketing (headline picked: `Ad Spend`), HPCL LPG (`Record Count`), CRM (`Record Count`), HPCL Finance (`Revenue`), HR (`Payroll Cost`), Chinook (`Customer Count`), Superstore (`Sales`) — **7 of 11 full-pipeline domains tested (64%)** |
| **Component** | `studio_session/orchestrator.py::_headline_from_ranking` (shared by every artifact — dashboard, presentation, memo — and by Phase 65A/65B's own adapter-fed engines) |
| **Problem** | The domain resolves with full (1.00) confidence and the pack contains rich, directly-relevant authored reasoning — but ZERO risk, recommendation, or decision enrichment fires, because the auto-selected headline metric was never promoted to an authored KPI concept in that pack. E.g. HPCL Marketing's pack authors rich reasoning for `marketing_roi`, `return_on_ad_spend`, `campaign_conversion_rate`, `cost_per_click`, `brand_awareness` — but the ranking engine's #1 pick, `Ad Spend`, is a raw cost input the pack never promotes to a KPI at all. HR's pack authors `cost_per_hire`, `employee_retention_rate`, `time_to_hire`, etc. — but `Payroll Cost` (also never authored as its own KPI, consistent with the deliberate ambiguity already documented in `project_hr_measure_fabrication_fix`) wins the headline slot instead. |
| **Root cause** | `_headline_from_ranking` selects strictly by statistical importance tier/score (`metric_intelligence.build_metric_ranking`) with **no tie-break or preference for EKL-resolvability** at all. Confirmed by direct inspection of the ranking: for HPCL LPG and CRM, **no measure reaches tier 1** at all, so the function falls back to the single top `ranked_names()` entry — which for both datasets is `Record Count`, edging out legitimate business measures by a handful of points (68.0 vs 62.0 for CRM's `Customer Lifetime Value`). This is a pure importance-ranking tie-break gap, not a fabrication or a "vanity count" bug — `Record Count` is *intentionally* kept at a legitimate tier-2 by the platform's existing vanity-suppression logic (`metric_intelligence/engine.py` — only non-additive `COUNT DISTINCT` of a non-core entity is suppressed; a fact-grain row count is deliberately treated as a real business measure, per that module's own inline documentation). |
| **Severity** | **Medium-High** by frequency (64% of tested domains), **Low** by content-correctness (no wrong text is ever produced — this is an absence, not an error; every check that WAS applicable — recommendation/risk/narrative/consistency quality — still scored 100% on these same 7 datasets, because the underlying reasoning is sound wherever it does run). |
| **Suggested fix (NOT applied this phase)** | When multiple ranking candidates are within a small score margin (e.g. within 15% of the top score) OR no candidate reaches tier 1, prefer whichever candidate resolves to an authored EKL KPI (`adapter.resolved_kpis()`) as the headline — falling back to the current behavior unchanged when the adapter is unavailable/disabled, so datasets with no matching pack are unaffected. **Not implemented in Phase 66A** because `_headline_from_ranking` determines the literal headline KPI shown on every dashboard/presentation/memo for every dataset in the platform, tested across a very large existing suite; changing its tie-break rule needs its own scoped phase with full regression against that whole suite, not an in-place patch during a QA-measurement phase. |

---

## D-03 — QA harness false positive: PVM "volume"/"rate" drivers flagged as fabricated (FOUND AND FIXED)

| Field | Detail |
|---|---|
| **Dataset(s)** | HPCL Retail, HPCL Marketing, HPCL Pipeline, HPCL LPG, CRM (5 of 11) |
| **Component** | `qa_engine/checks.py::check_driver_quality` (new QA tooling authored this phase — not the product) |
| **Problem** | The harness's first pass flagged every driver with `dimension_value=None` as a fabricated label, including `driver_type="volume"` drivers. |
| **Root cause** | `driver_engine/models.py::Driver` documents `dimension`/`dimension_value` as intentionally `None` for `"volume"`/`"rate"` PVM-decomposition drivers — the contribution isn't tied to a dimension member at all (it's the price/volume effect itself), not a resolution failure. Confirmed directly: `Driver(metric='Revenue', driver_type='volume', dimension=None, dimension_value=None, contribution_pct=91.9)` on HPCL Retail is legitimate, documented output, not `Driver=None` fabrication. |
| **Severity** | Low (tooling-only; never reached a shipped surface) |
| **Suggested fix** | **Applied.** `check_driver_quality` now exempts `driver_type in {"volume","rate"}` from the dimension-value requirement (still requires a non-empty `metric`). Re-run confirmed 0 false positives across all 7 real datasets with drivers. |

---

## D-04 — QA harness false positive: "insufficient evidence" honesty path flagged as missing evidence (FOUND AND FIXED)

| Field | Detail |
|---|---|
| **Dataset(s)** | Superstore |
| **Component** | `qa_engine/checks.py::check_narrative_completeness` (new QA tooling authored this phase — not the product) |
| **Problem** | The harness's first pass flagged Superstore's `decision_package.supporting_evidence == []` as a narrative-completeness failure. |
| **Root cause** | Superstore's decision package has `sufficient=False` — Phase 37.11/37.12's deliberate honesty path (`"Insufficient evidence for a high-confidence recommendation."`), which correctly emits empty evidence rather than fabricate a claim. This is the exact behavior the Phase 66A brief itself asks for ("if evidence is insufficient, say so honestly") — flagging it as a defect would have punished the platform for being honest. |
| **Severity** | Low (tooling-only; never reached a shipped surface) |
| **Suggested fix** | **Applied.** `check_narrative_completeness` now only requires `supporting_evidence` when `decision_package.sufficient` is `True`. Re-run confirmed the check now scores this case correctly (excluded from the applicable-item count, not failed). |

---

## Severity summary

| ID | Severity | Status |
|---|---|---|
| D-01 | High | Documented; fix recommended for a dedicated future phase (blast radius: all 19 packs) |
| D-02 | Medium-High (frequency) / Low (correctness) | Documented; fix recommended for a dedicated future phase (blast radius: every dashboard/presentation/memo headline) |
| D-03 | Low | Fixed this phase |
| D-04 | Low | Fixed this phase |

No defects were found in: driver-label fabrication (once D-03 corrected the check), recommendation
genericness, risk evidence quality, forecast completeness, executive-narrative completeness, or
cross-artifact consistency — all scored 100% across every applicable real-dataset check.
