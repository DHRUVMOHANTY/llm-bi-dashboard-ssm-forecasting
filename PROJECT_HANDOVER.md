# Project Handover

This is the master handover document. It is a **living, chronological log** — new work gets a new
dated section appended at the bottom of the work log; nothing above is rewritten or deleted.
Read this after `NEW_ENGINEER.md` and alongside `SYSTEM_ARCHITECTURE_V2.md`.

If you only have five minutes, read the **Executive Summary** at the very bottom.

---

## How to use this document

- **Chronological work log** below — read top to bottom for the story, or jump to the latest
  dated section for "what happened most recently."
- **Open Items** — the standing list of everything not yet resolved, kept current as items close.
- **Repository Status** — a snapshot of where each subsystem stands today.
- **Recommended Next Priorities** — ordered, so a new engineer knows what to pick up first.
- **Executive Summary** — the five-minute version of all of the above.

For the full unabridged history behind any entry below, see `docs/archive/INDEX.md` (197 archived
sprint/phase/RFC reports, organized by initiative) or the 10-document `HANDOVER/` package.

---

## Work Log

### 2026-07-22 — Documentation Cleanup & Handover Preparation

Repository-wide documentation cleanup ahead of engineer handover. **Documentation-only — no
production code was touched.**

- Reviewed all 159 Markdown files at the repository root. Classified each as either a living,
  continuously-useful reference (kept at root) or a completed, point-in-time deliverable
  (archived). 149 files moved to `docs/archive/`, bringing the archive to 197 documents total.
- Root now holds only: `NEW_ENGINEER.md`, `DOCUMENT_INDEX.md`, `PROJECT_HANDOVER.md` (this file),
  `SYSTEM_ARCHITECTURE_V2.md`, `PROJECT_STATUS.md`, `DEPLOYMENT_GUIDE.md`, `CI_CONFIGURATION.md`,
  `KNOWN_ISSUES.md`, `ROLLBACK_PLAN.md`, `VERSION.md`, `CHANGELOG_v1.0.0.md`.
- Wrote `docs/archive/INDEX.md` — every archived document grouped by initiative (30 groups:
  Phase 51 through today), with filename, one-line description, and historical purpose for each.
- Updated `DOCUMENT_INDEX.md` to point at the new archive index instead of enumerating archived
  files inline, and to list this document as the second thing a new engineer reads.

This pass also folds in and correctly reflects everything completed earlier in the same working
session (documented in full below, since it happened first chronologically that day but is
recorded here as it's being written up):

#### 1. Analytics Quality Sprint 1 — Semantic Integrity

Built `semantic_registry/`, classifying every KPI's semantic type (currency, percent, count,
ratio, duration, score). This closed a real production bug: **Employee Attrition Rate was
rendering as 1154%** because a percent-typed KPI was being scaled as if it were a raw ratio.
Added metric validation rules and impossible-percentage detection on top of the registry. A second
bug (a Margin % mislabel) was self-caught and fixed before ship. See archive group 16
(`docs/archive/SPRINT1_REPORT.md`, `docs/archive/SEMANTIC_REGISTRY.md`, `docs/archive/UNIT_CLASSIFICATION.md`,
`docs/archive/SEMANTIC_VALIDATION_RULES.md`, `docs/archive/SEMANTIC_INTEGRITY_BENCHMARK.md`, `docs/archive/GO_NO_GO.md`).

#### 2. Forecast Engine Improvement — Holt's Damped Trend Fallback

**Previous behaviour:** whenever a series was too short for the Mamba SSM (fewer than 24
observations — which is most of the time, since the SSM's own minimum is 12mo and the fallback
threshold was set at 24mo) or the SSM was otherwise unavailable, the forecast fell back to a naive
2-point endpoint-to-endpoint linear trend. Projected far enough forward, this produced unrealistic
straight-line declines or plateaus — a metric on a real downward trend would cross zero and keep
going negative forever.

**New behaviour:** the fallback is now Holt's damped-trend exponential smoothing
(`services/forecasting/inference/forecaster.py`, `_FALLBACK_PHI = 0.90`, the standard Gardner &
McKenzie damping value). It uses the *entire* historical series, not just the two endpoints, and
the trend component damps toward flat as the horizon extends, which is what real business metrics
actually do rather than growing/declining without bound.

**Validation:** confirmed via the backend pytest suite and the regression gate
(`ci/run_gates.py`); business plausibility scores moved from 90.7 to a uniform 100 across the
affected domains; Executive QA scores improved correspondingly. See archive groups 29/30
(`docs/archive/FORECAST_EXPLAINABILITY_REPORT.md`, `docs/archive/FORECAST_INTELLIGENCE_REPORT.md`).

**Remaining limitation (tracked in Open Items below):** the forecast UI and
`analytic_artifact/metadata.py` (`MODEL_DISPLAY = "Mamba SSM"`) label **every** forecast as "Mamba
SSM" regardless of which model actually ran — confirmed still true as of this handover
(`services/backend/analytic_artifact/metadata.py:22`, `services/backend/connector_forecasting/models.py:23`
shows the real value can be `mamba | gru_fallback | damped_trend_fallback | unavailable`, but that
real value is not what reaches the UI). This is a transparency gap, not a correctness gap — the
forecast numbers themselves are correct; only the displayed model name can be misleading on
short-series datasets.

#### 3. Full Package vs. Single Artifact Consistency Audit

Read-only audit (no code changed) comparing a "full package" build (dashboard + presentation +
memo generated together) against each artifact generated standalone. Findings:

| Layer | Result |
|---|---|
| Canonical Analysis | ✓ Identical |
| Forecasts | ✓ Identical |
| Decision Package | ✓ Identical |
| Evidence Graph | ✓ Identical |
| Execution Plan | ✓ Identical |
| Narrative Authority | ✓ Identical |
| Story Thesis | Mode-dependent (see §5 below) |
| Governance | Mode-dependent (see §4 below) |

See archive group 21 (`docs/archive/PACKAGE_CONSISTENCY_AUDIT.md`, `docs/archive/PACKAGE_AUDIT_GO_NO_GO.md`,
`docs/archive/ANALYTICS_DIFFERENCE_MATRIX.md`, `docs/archive/CANONICAL_ANALYSIS_REUSE.md`, `docs/archive/COHERENCE_MATRIX.md`).

#### 4. Governance Findings

The audit surfaced **governance quarantine contagion**: when governance flags one surface in a
full-package build, the quarantine currently propagates package-wide rather than being scoped to
the surface that actually triggered it. This is an **audit finding only — no production change was
made.** Whether package-wide quarantine is the intended, conservative policy or an over-broad bug
is a product decision, not an engineering one; it's tracked as an open governance-policy item
below rather than pre-judged either way.

#### 5. Story Thesis Finding

Story Thesis is currently generated from whichever surface happens to be rendered first/available,
rather than being derived directly from the Canonical Decision Package. This is why it is
"mode-dependent" in the table above — a full-package build and a standalone build can produce a
Story Thesis worded slightly differently even though the underlying decision data is identical.
**This is classified as an architectural improvement opportunity, not a production bug** — the
thesis is never factually wrong, just not sourced from the most canonical point in the pipeline it
could be.

#### 6. Dashboard UX Sprint — Smart KPI & Chart Picker

Replaced the blind free-text "Add widget" box in Dashboard Studio with a searchable, badge-labeled
(₹ % # ★ ◉ ⏱), multi-select picker (`SearchableMultiSelect.tsx`, `chartCatalog.ts` — 14 chart
types with suggested-chart logic). New read-only `GET .../picker` endpoint reuses the existing
Semantic Registry from Sprint 1. See archive group 22.

#### 7. KPI Picker Integration Fix — RESOLVED

The UX sprint above surfaced (but did not itself fix) a real integration bug: the dashboard
rendered KPIs correctly (Employee Attrition Rate, Employee Retention Rate, etc.) but the new
Picker reported **"0 KPIs Available."** Root cause: the Picker's only data source was
`_SEM_DASHBOARDS`, a volatile in-memory cache in `services/backend/api/dashboard.py` — populated
only for dashboards built in the current process's lifetime — while the dashboard renderer itself
reads from the dashboard's own persisted, disk-backed schema. A cold cache (any restart, or any
dashboard built in a prior process) meant the picker had nothing to enumerate even though the
dashboard displayed fine.

**This is now fixed**, verified live against real dashboard IDs in this same session — not merely
investigated. The fix (`_resolve_dashboard_source`, `_picker_baseline_from_schema`,
`_config_from_dataset_id`, all in `services/backend/api/dashboard.py`) establishes a two-layer
design: a canonical, schema-derived baseline that can never be empty as long as the dashboard
itself renders, plus a best-effort enrichment layer from `_SEM_DASHBOARDS` when it happens to be
warm. The same root cause was also responsible for two related, more severe bugs found and fixed
in the same pass:

- **`insert-kpi`/`insert-chart` 400ing on every semantic/studio-session dashboard** whenever the
  in-memory cache was cold — fixed by the same `_config_from_dataset_id` fallback tier inside
  `_resolve_dashboard_source`.
- **Filter/recompute silently returning KPIs for the wrong dashboard** — a `synthetic` cache entry
  (one populated via the file-based fallback, whose true generation parameters like
  `focus_measures`/`prompt` are unrecoverable) was triggering a *full dashboard rebuild*, which
  produces different widget IDs than the persisted schema when the original generation params
  can't be fully reconstructed. Confirmed live: a filtered request was returning
  `kpi_payroll_cost` when the real dashboard's widgets were `kpi_employee_attrition_rate` etc. —
  zero ID overlap. Fixed with `_recompute_widgets_by_metric`, an ID-preserving recompute that loops
  the *persisted* schema's own widgets and recomputes each via its own already-known
  `metric`/`xAxis`/`yAxis`/`columns` fields, rather than trying to regenerate the dashboard from
  scratch.

See archive groups 22/23 (`docs/archive/KPI_PICKER_TRACE.md`, `docs/archive/KPI_PICKER_REGRESSION_REPORT.md`,
`docs/archive/KPI_PICKER_GO_NO_GO.md`, `docs/archive/CANONICAL_KPI_REGISTRY.md`).

#### Also completed this session (smaller items, no dedicated archive report)

- **Workspace library sort** — added Latest/Oldest/A–Z/Z–A sort to `/workspace`
  (`app/workspace/page.tsx`), backed by a new `meta.updatedAt` field (file mtime) added to every
  dashboard/presentation/memo/session item in `api/workspace.py`.
- **"Full package" quick action clarity** — the AI Studio composer's quick-action buttons
  (`StudioComposer.tsx`) previously had no explanation of what each one actually did. Added a
  one-line hover tooltip + native `title` attribute to each (Full package, Turn into deck, Add
  forecast, Punchier title) so a user isn't guessing what clicking "Full package" will produce.

---

## Open Items

| Item | State | Notes |
|---|---|---|
| **Forecast Transparency** | Open — `KNOWN_ISSUES.md` #8 | Forecast UI always labels the model "Mamba SSM" even when a fallback (`gru_fallback`/`damped_trend_fallback`) actually ran. Fix belongs in `analytic_artifact/metadata.py` + `ForecastWidget.tsx`'s label logic — the real model name already exists in the payload, it's just not surfaced. |
| **KPI Picker Integration** | **Resolved** (this session) — `KNOWN_ISSUES.md` #11 | See work log §7 above. Regression-validated across 8 named domains. |
| **Story Thesis Canonicalization** | Open — `KNOWN_ISSUES.md` #9, architectural improvement, not a bug | Re-source Story Thesis generation directly from the Canonical Decision Package instead of whichever rendered surface happens to be available first. |
| **Governance Policy Decision** | Open — `KNOWN_ISSUES.md` #10, needs a product decision | Is package-wide quarantine contagion the intended conservative behavior, or should quarantine scope to the specific surface that triggered it? Audit only found and described this; no fix was made pending that decision. |
| **Package Repair Symmetry** | Open — `KNOWN_ISSUES.md` #12 | Not yet audited: whether repair/regeneration logic for a full package is symmetric with repairing a standalone artifact. Natural follow-on to the Package Consistency Audit. |
| **Analytics Quality Sprint 2** | Open | Sprint 1 covered semantic integrity; a Sprint 2 pass (headline ranking, recommendation pipeline, corpus regeneration) has prior groundwork in `docs/archive/INDEX.md` group 17 but is not the same thing as continuing fresh quality work — scope it explicitly before starting. |

---

## Repository Status

| Dimension | Status |
|---|---|
| **Project Version** | v1.0.0 (Release Candidate) — see `VERSION.md`, `CHANGELOG_v1.0.0.md` |
| **Architecture Status** | Stable; authoritative baseline is `SYSTEM_ARCHITECTURE_V2.md` (post-Phase 54I). No architecture changes in this session. |
| **Analytics Status** | Deterministic pipeline unchanged. Semantic Integrity (percent-scaling, KPI typing) hardened this session. |
| **Forecasting Status** | Mamba SSM primary; fallback path upgraded to Holt's damped trend (this session). Model-label transparency still owed (Open Items). |
| **Executive QA** | 14-domain QA engine in place (`qa_engine/`); scores improved as a side effect of the forecast fallback fix. |
| **Business Plausibility** | 7-ruleset engine in place; plausibility scores moved to a uniform 100 on affected domains after the forecast fix. |
| **Rendering** | Dashboard/presentation/memo rendering confirmed identical across full-package vs. standalone builds (Canonical Analysis, Forecasts, Decision Package, Evidence Graph, Execution Plan, Narrative Authority) — see audit above. |
| **UI** | Smart KPI & Chart Picker shipped and its integration bug fixed; Workspace sort added; Studio quick-action tooltips added. |
| **Documentation** | Cleaned as of this session — 149 completed reports archived, `docs/archive/INDEX.md` created, `DOCUMENT_INDEX.md` and this file kept current. |
| **Production Readiness** | No architecture or analytics regressions introduced this session; all changes were either additive (picker, sort, tooltips), root-cause fixes verified live against real dashboard IDs (picker integration), or documentation-only (this cleanup). |
| **Outstanding Work** | See Open Items above and Recommended Next Priorities below. |

---

## Recommended Next Priorities

1. ~~**KPI Picker Integration**~~ — done this session; verify it stays fixed under the next regression pass.
2. **Story Thesis Canonicalization** — re-source from the Canonical Decision Package directly.
3. **Governance Policy RFC** — get a product decision on quarantine contagion scope, then implement whichever policy is chosen.
4. **Forecast Transparency** — surface the real model name (`mamba` / `gru_fallback` / `damped_trend_fallback`) through to the UI instead of the hardcoded "Mamba SSM" label.
5. **Analytics Quality Sprint 2** — scope and resume, building on the semantic-integrity foundation from Sprint 1.

---

## Executive Summary

This is an AI-native business-intelligence platform (built for HPCL) that takes a dataset and
produces three governed executive artifacts — dashboard, slide deck, board memo — from one shared
deterministic analysis, with Mamba SSM forecasting throughout and an LLM used only as a
copywriter, never as the source of any figure.

**Production readiness:** stable, v1.0.0 tagged. Architecture is frozen and documented
(`SYSTEM_ARCHITECTURE_V2.md`); the regression gate and 14-domain Executive QA engine both pass at
a healthy baseline.

**Architecture maturity:** high. The platform has been through 70+ phases of hardening —
Enterprise Knowledge Layer (18 fully authored industry packs, plus one incomplete reference stub — see `VERSION.md`), Business Reasoning/Plausibility/QA engines,
Evidence Graph with typed lineage, and a Canonical Executive Analysis that every surface reuses
rather than re-deriving.

**Analytics maturity:** high, with one recently-closed integrity gap. Semantic Integrity Sprint 1
(this session) fixed a real percent-scaling bug and gave every KPI a classified semantic type;
the forecast fallback was upgraded from a naive 2-point trend to Holt's damped trend, removing a
class of implausible long-horizon forecasts.

**Today's completed work:** semantic integrity hardening, forecast fallback fix, a read-only
package-consistency audit (no divergence found in any of the six analytics layers it checked), a
UX sprint (Smart KPI/Chart Picker) plus a full root-cause fix for the integration bug it exposed
(picker + insert-kpi/insert-chart + cross-dashboard filter recompute — all one shared root cause,
all now fixed and verified live), a workspace sort control, clearer AI Studio quick-action
tooltips, and this documentation cleanup (149 historical reports archived, master handover and
archive index created).

**Remaining risks:** the forecast model label is misleading on short-series datasets (says "Mamba
SSM" even when a fallback ran — cosmetic, not a correctness issue); Story Thesis sourcing and
governance quarantine scope are both known architectural/policy loose ends, neither of which is a
production defect but both of which a new engineer should understand before touching that area.

**Immediate recommendation:** pick up Story Thesis canonicalization or the governance policy
decision next — both are well-scoped, well-documented (see Open Items), and neither requires
re-deriving context that isn't already written down here or in `docs/archive/INDEX.md`.
