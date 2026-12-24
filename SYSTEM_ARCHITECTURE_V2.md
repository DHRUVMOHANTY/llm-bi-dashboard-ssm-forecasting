# System Architecture V2 — Baseline Snapshot

**Status:** authoritative architectural baseline · **As of:** 2026-07-06 (end of Phase 54I), with a pointer addendum (§0) added 2026-07-22 for everything built since · **Supersedes:** ad-hoc phase reports as the single reference

This document is the consolidated architectural picture after the Phase 54 series (Business Context → Narrative Adapter → 5-consumer wiring → runtime activation → unified Explainability). It is the baseline against which every future architectural change (Phase 55+) is measured. Everything here reflects the shipped code, not intent.

> **One-line summary of the current runtime posture:** the Enterprise Knowledge Layer (EKL) and its entire Business-Context / Explainability pipeline are **built and wired but inert by default**. With `EKL_NARRATIVE_ADAPTER` off (the production default), every surface is **byte-identical** to the pre-54 system. Turning the flag on adds only additive `businessContext` / `explainability` provenance — no scoring, ordering, layout or wording changes.

---

## 0. What's been added since this baseline (Phase 55–71, RC1, and beyond)

This document's sections 1–12 remain the accurate, unmodified Phase 54I picture — nothing below
changes or removes anything they describe. What follows is a pointer layer for the architecture
that was **added around** the Phase 54 overlay afterward. For the full narrative behind any of
these, see `PROJECT_HANDOVER.md` (chronological work log) and `docs/archive/INDEX.md` (every
sprint/phase/RFC report, grouped by initiative).

| Subsystem | Owns | Lives at | Added |
|---|---|---|---|
| **Semantic Registry** | Classifies every KPI's semantic type (currency, percent, count, ratio, duration, score) so downstream code never has to guess a unit from a name; the fix behind a real production bug (Employee Attrition Rate rendering as 1154% from an incorrectly-scaled percent) | `semantic_registry/` | Analytics Quality Sprint 1 |
| **Canonical Analysis ownership** | `CanonicalExecutiveAnalysis` — one object per Studio request; dashboard/presentation/memo are read-only projections of it. Confirmed still the single source of truth by the Full Package vs. Single Artifact Audit (2026-07-22): Canonical Analysis, Forecasts, Decision Package, Evidence Graph, Execution Plan, and Narrative Authority are all byte-identical whether generated standalone or as part of a full package | `studio_session/canonical_analysis.py` | Phase 59A; re-verified 2026-07-22 |
| **Decision Layer & Evidence Coverage** | `evidence_coverage/` computes per-metric evidence coverage as an additive side-channel; `decision_layer` block reads `drivers`/`risks`/`recommendations_v2` and is defined coherent when every populated field agrees with `ca.metric`. RFC-001 added an optional `metric=` override; RFC-003's `promote_evidence()` took Driver/Risk/Recommendation ownership from 66.7% to 100% | `evidence_coverage/`, `decision_layer/engine.py`, `executive_metric_intelligence/` | RFC-001 / RFC-002 / RFC-003 |
| **Forecast fallback architecture** | When Mamba SSM is unavailable or the series is too short, the fallback is Holt's damped-trend exponential smoothing (`_FALLBACK_PHI = 0.90`) over the full historical series — not the old naive 2-point endpoint trend, which produced unbounded straight-line forecasts. The model actually used (`mamba` / `gru_fallback` / `damped_trend_fallback`) is tracked internally but **not yet surfaced to the UI** — see Known Issue "Forecast Transparency" | `services/forecasting/inference/forecaster.py`, `connector_forecasting/models.py` | 2026-07 session; label gap still open |
| **Story Thesis ownership (current, as-is)** | Generated from whichever rendered surface happens to be available first, **not** derived directly from the Canonical Decision Package — confirmed by the Package Consistency Audit as the one place standalone vs. full-package builds can diverge in wording (never in fact). Classified as an architectural improvement opportunity, not a defect. `story_thesis` field lives on `CanonicalExecutiveAnalysis` | `studio_session/canonical_analysis.py` (`story_thesis` field) | Finding: 2026-07-22 audit; fix not yet started |
| **Governance architecture (current, as-is)** | `governance_gate/` remains the single fail-closed enforcement layer (unchanged from the invariant this document already states). The Package Consistency Audit found that when governance flags one surface inside a full-package build, the quarantine currently propagates **package-wide** rather than scoping to the triggering surface. Whether that's the intended conservative policy or over-broad is an open product decision — no code changed pending that call | `governance_gate/` | Finding: 2026-07-22 audit; policy decision open |
| **KPI Picker / dashboard widget resolution** | `_resolve_dashboard_source` (schema-first canonical baseline + best-effort `_SEM_DASHBOARDS` enrichment) replaced a picker that depended solely on the volatile in-memory cache; `_recompute_widgets_by_metric` gives ID-preserving recompute for cache entries whose original generation params can't be fully reconstructed | `api/dashboard.py` | 2026-07 session; resolved |

**Do not describe any of the Phase 54 systems above as removed or superseded** — the Narrative
Adapter / Business Context / Explainability pipeline (§3–§6 below) is unchanged and still the
architecture of record for that concern. The table above is additive context, not a replacement.

---

## 1. Complete runtime flow

The **Studio orchestrator** (`studio_session/orchestrator.py`) is the convergence point — the only path that builds dashboard + presentation + memo from one shared intelligence bundle and runs the narrative/decision/storyplan stack. This is the PACKAGE flow.

```
apply_message(session, message)            one conversational turn
  └─ _route → PACKAGE
       │
       │  A  = _session_adapter(session)          ← ONE Narrative Adapter (built once, cached)
       │  EX = _session_explainability(session)   ← ONE Explainability object (built once, cached)
       │
       ├─ _generate(surface="dashboard")
       │     • build_query_dashboard(..., adapter=A)      [54F]  → additive businessContext
       │     • _stamp_explainability(schema, session)     [54I]  → additive explainability
       ├─ _generate(surface="presentation")
       │     • (StoryPlan deck) + _stamp_explainability
       ├─ _generate(surface="memo")
       │     • build_executive_memo(..., adapter=A)       [54G]  → additive businessContext
       │     • _stamp_explainability
       │
       ├─ _inject_entity_intelligence(session, created)
       │     A = _session_adapter(session)                 (same cached instance)
       │     • build_narrative_authority(rc, ..., adapter=A)   [54C]
       │     • build_decision_package(..., adapter=A)          [54D]
       │     • plan_story(graph, thesis, adapter=A)            [54E]
       │
       ├─ governance gate + _narrate_surfaces + _final_render_cleanup   (walk & mutate schemas)
       ├─ _stamp_explainability_all(session, created)     [54I]  ← FINAL pristine re-stamp
       └─ _repersist_gated(...)
```

**Upstream of the orchestrator** (unchanged by Phase 54): connectors → discovery → semantic model → metric engine → query planner → runtime → intelligence bundle (findings + insights + narrative arc + forecasts + quality) → analysis planner → governance → the three artifact builders. See `docs/archive/INDEX.md` groups
16–21 (semantic-layer and intelligence-chain phases) for those internals; Phase 54 sits **beside**
them as a read-only provenance overlay.

**Key invariants:**
- The adapter is fetched **once per session** and threaded to all five consumers; no logic is reordered.
- Each consumer computes its full result **before** consulting the adapter; provenance is attached **after** — so it is structurally impossible for provenance to alter a verdict, score, ordering or wording.
- The Explainability block is stamped early per surface, then **re-stamped pristine as the last additive package step**, because governance/narrator/cleanup passes walk and mutate schema dicts in place.

---

## 2. Knowledge packs

Packs live under `services/backend/knowledge/`, loaded from JSON (`ontology / kpis / dimensions / relationships / business_rules / synonyms / glossary / narratives / _meta`).

### Core modules (industry-neutral, inherited — never authored against directly)
`core/time` · `core/geography` · `core/finance` · `core/products` · `core/people` · `core/assets`

Every pack inherits `core/` modules only — **never a peer pack**. This inheritance discipline is what keeps concepts reusable and the Compatibility Bridge intact (all concept roles stay inside the closed `ConceptRole` enum, so downstream governance / StoryPlan / narrative code never changes).

### HPCL series — 11 packs, all `org="generic"`, `status: approved` (Phases 52–53J)
`hpcl_retail` · `hpcl_terminal` · `hpcl_pipeline` · `hpcl_refinery` (flagship, GRM) · `hpcl_lpg` · `hpcl_aviation` · `hpcl_asset_mgmt` · `hpcl_supply_chain` · `hpcl_procurement` · `hpcl_esg_hse` · `hpcl_finance`

Portfolio (baseline end of 53J): **290 own concepts / 486 effective (incl. inherited) · 3,390 aliases · 202 KPIs · 110 dimensions · 249 relationships · 135 business rules · ~100 business-event definitions · avg coverage 0.908 · 0 errors / 0 warnings**. Highest coverage: `esg_hse` 0.939, `procurement` 0.935, `finance` 0.932.

### Industry-neutral generic packs (Phases 53K–53M)
`generic/crm` (reuses `core/people.customer`) · `generic/marketing` · `generic/hr` (reuses `core/people.headcount`) — reusable across industries, isolated from live CRM/brand data.

### Reference BUs
5 generic reference units also served: `finance`, `logistics`, `manufacturing`, `retail`, `saas`.

> **Honesty note (carried from the Maturity Report):** all pack numbers are **knowledge-layer readiness** — validation, terminology recognition, domain detection, cross-domain isolation, embedding recall. **No live HPCL datasets have been loaded**, so artifact (dashboard/deck/memo) quality on HPCL data is **unmeasured**.

---

## 3. Business Context lifecycle (Phase 54A)

- **What:** `enterprise_knowledge/context/` builds **one canonical, immutable `BusinessContext`** from a resolved schema — domain, resolved KPIs, business rules, relationships, executive reasoning, executive decisions (each carrying `sourceEvent` + lineage), explainability sub-context (domain confidence, resolution trace, inheritance trace, unresolved columns, lineage index), and a confidence signal.
- **When:** built lazily, once, from the session's **stable schema** (`all_measures + all_dimensions + entity tables`) — not from the turn's focus, so it is correct to cache across turns and strictly cheaper.
- **Cost (flag ON):** ~3 ms, ~90 KB, once per session.
- **Purity:** additive infrastructure over zero pre-existing files → byte-identical when unbuilt. It is never consumed directly by consumers — only through the adapter.

---

## 4. Narrative Adapter lifecycle (Phase 54B)

- **What:** `enterprise_knowledge/context/narrative_adapter.py` — a **read-only, frozen** DTO facade (`NarrativeIntelligenceAdapter`) exposing the Business Context as self-contained, duck-typed DTOs so consumers need **no `enterprise_knowledge` import**.
- **Interface:** `is_available` (enabled + context + confident), `business_domain()`, `resolved_kpis()`, `executive_reasoning()`, `business_rules()`, `relationships()`, `narrative_hints()`, `executive_decisions()` (folds business events in via `sourceEvent`), `explainability()`, `confidence()`, `to_dict()`, `fingerprint()`.
- **Construction:** `narrative_adapter_for(columns, tables=, roles=, org="generic", store=, force_enabled=None)` honours the flag; `narrative_adapter_from_context(ctx, enabled=)`; `disabled_adapter()`; `adapter_enabled()`.
- **The flag gate is a true short-circuit:** off → `disabled_adapter()` is returned **without building a Business Context at all** → zero cost.
- **Read-only guarantee:** consumers only read; a fingerprint test asserts adapter/context are unchanged after use.
- This is **the single shared adapter** reused by every downstream phase (54C–54I).

---

## 5. Runtime activation flow (Phase 54H)

- The orchestrator builds **one adapter per session** (`_build_session_adapter` → cached via `_session_adapter` on the excluded `StudioSession.narrative_adapter` field) and threads that **same instance** to all five consumers.
- Because `narrative_adapter_for` never returns `None` (returns a disabled adapter when off), a cached `None` unambiguously means "not built yet" → built **exactly once**, verified by a spy asserting **1** call across a full PACKAGE and across two turns.
- **Never fatal:** any build error degrades to `disabled_adapter()`.
- The cached field is `exclude=True` → no client projection / dump / persisted-schema change.
- Before 54H there was **no** context construction in the runtime at all; 54H introduces exactly one per session and shares it — there is no duplicate construction to remove.

---

## 6. Explainability flow (Phase 54I)

- **`explainability/`** is a new, self-contained package (`models.py`, `service.py`, `__init__.py`) that consumes the Business Context **only through the adapter's public interfaces** (duck-typed, no EKL import). It holds the **only** provenance-assembly logic — nothing is re-derived per consumer.
- **`Explainability`** — a frozen, deterministic dataclass exposing **all 15 provenance fields**: Knowledge Pack, Business Unit, Domain, Concept, KPI, Business Rule, Executive Reasoning, Executive Decision, Relationships, Business Events, Resolution Method, Confidence, Lineage (flat index + per-object), Resolution Trace, Inheritance Trace. `fingerprint()` is a stable sha256 (two builds identical). `inert()` → `{"available": False}`.
- **Built once** per session via `_session_explainability` (cached on excluded `StudioSession.explainability`); stamped on dashboard/presentation/memo as the **same object's** serialization → every surface's `explainability` block is byte-for-byte identical.
- **The one operational subtlety:** governance/narrator/cleanup passes run after the per-surface stamp and mutate schema dicts in place, so `_stamp_explainability_all` re-stamps the pristine object as the **last** additive package step.
- Per-consumer `businessContext` slices (54C–54G) remain in place but all derive from the **same** one Business Context; migrating consumers to read the unified object directly is deferred (requires touching frozen builders).

---

## 7. Feature flags

| Flag | Env var | Default | Effect |
|---|---|---|---|
| Narrative Adapter / Business Context / Explainability master switch | `EKL_NARRATIVE_ADAPTER` | **OFF** | Truthy (`1/true/yes/on`) → adapter builds context, consumers attach additive `businessContext`, Explainability is stamped. Off → `disabled_adapter()`, no context built, nothing stamped → **byte-identical**. |
| Semantic embedding retrieval | (Phase 53 embedding path) | offline/cached | `all-MiniLM-L6-v2` offline, cached under `_embeddings/`; recall lever = concept name + aliases only. |

`EKL_NARRATIVE_ADAPTER` is the **single master gate** for the entire Phase 54 overlay. There is one gate, checked in exactly one place (`adapter_enabled()`), consulted at adapter construction. `force_enabled=` exists only for tests.

---

## 8. Extension points

- **New knowledge pack:** author JSON under `knowledge/organizations/<org>/<pack>/`, inherit `core/` only, run the validator + gate (must be 0/0). No code change.
- **New core concept:** add to a `core/` module; packs inherit automatically. Keep every role inside the `ConceptRole` enum (Compatibility Bridge).
- **New consumer of provenance:** accept an optional `adapter` param, add a duck-typed `_business_context_from_adapter` helper (`None` when unavailable), attach an additive key only when `is_available`. Or (preferred going forward) read the unified `Explainability` object.
- **New adapter interface field:** add a DTO method on `NarrativeIntelligenceAdapter` + a lift in `build_explainability`. Keep it read-only.
- **New surface stamp:** call `_stamp_explainability(schema, session)` in `_generate` and include the surface in `_stamp_explainability_all`.

---

## 9. Performance benchmarks

| Path | Flag OFF (default) | Flag ON |
|---|---|---|
| Business Context build | not built (short-circuit) → ~0 | ~3 ms, ~90 KB, **once/session** |
| Adapter projection | `disabled_adapter()` (2-field object) | ~0.2 ms, **once/session** |
| Explainability build | inert object, no allocation | ~0.2 ms projection, **once/session** |
| Per-surface stamp | skipped | one `to_dict()` per surface (µs) |
| Net per request | effectively zero, zero extra allocation | one context + one adapter + one Explainability retained on session (excluded from client payloads), released with session |

De-duplication is by construction: everything is built on first use and cached, so there is never duplicate construction across the 3 surfaces + narrative/decision/storyplan.

---

## 10. Known limitations

1. **HPCL artifact quality is unmeasured** — no live HPCL datasets loaded; all pack numbers are knowledge-layer readiness only.
2. **Direct single-surface API endpoints** (`api/dashboard.py`, one-shot memo/presentation) do **not** build an adapter — they stay flag-OFF/byte-identical. They surface only one consumer each, so there is no "one context, many consumers" win to activate there.
3. **Per-consumer `businessContext` slices still exist** alongside the unified Explainability — provenance has one source object, but consumers haven't been migrated to read it directly (their builders are frozen).
4. **Adapter cache assumes fixed connection/schema per session.** If a session ever re-points to a different source mid-life, the cache would need clearing (not a concern in the current model).
5. **3 standing baseline test failures** (pre-existing, knowledge-unrelated, expected): `test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`.

---

## 11. Deferred work (documented, not started — requires explicit go-ahead)

1. **Migrate the five consumers to reference the unified `Explainability` object directly** (requires touching their frozen builders).
2. **Explainability API + frontend provenance panel** — a governed number one lookup from its pack/concept/rule/lineage.
3. **Persisted provenance store keyed by `fingerprint`** — so exports cite provenance without a rebuild (the final re-stamp already lands before `_repersist_gated`, so persisted copies carry it today).
4. **Wire the direct single-surface endpoints** to the adapter (optional).
5. **Load live HPCL datasets** to move pack quality from "readiness" to "measured artifact quality."

---

## 12. Rollout strategy — enabling `EKL_NARRATIVE_ADAPTER`

The flag is OFF in production. Recommended staged enablement:

1. **Byte-diff capture (pre-flight).** In a non-prod environment, generate the full artifact set (dashboard/presentation/memo + narrative/decision/storyplan) twice — flag OFF vs ON — and diff. **The only keys that may appear are `businessContext` and `explainability`.** Any other diff is a regression and blocks rollout.
2. **Confidence-gated exposure.** The adapter is only `is_available` when the domain resolves confidently; low-confidence schemas stay inert. Verify the target datasets resolve to the intended pack (`lineage.knowledgePack`) before enabling.
3. **Shadow / internal first.** Enable for internal sessions; confirm provenance blocks are correct and no scoring/ordering/wording drift (guaranteed by construction, but verify on real data).
4. **Frontend readiness.** Provenance is additive and ignored by current clients; ship the Explainability panel (deferred work #2) alongside or after enablement so the data is surfaced, not just carried.
5. **Default on.** Once the byte-diff shows only additive keys and the panel consumes them, flip the default. Keep the flag as a kill-switch.
6. **Rollback.** Instant and safe — set the flag OFF; the runtime returns to byte-identical with no data migration, because nothing was ever mutated.

---

## Appendix — canonical file map

| Concern | Path |
|---|---|
| Business Context | `enterprise_knowledge/context/` (`builder.py`, `models.py`, `interfaces.py`) |
| Narrative Adapter | `enterprise_knowledge/context/narrative_adapter.py` |
| Unified Explainability | `explainability/` (`models.py`, `service.py`, `__init__.py`) |
| Orchestrator (convergence) | `studio_session/orchestrator.py` |
| Session cache fields (excluded) | `studio_session/models.py` (`narrative_adapter`, `explainability`) |
| Knowledge packs | `knowledge/core/**`, `knowledge/organizations/generic/**` |
| Consumer builders (adapter-aware) | `decision_intelligence/`, `presentation_planner/`, `query_dashboard/builder.py`, `schema_assembler/memo_builder.py`, narrative authority |
| Phase reports | `docs/archive/PHASE_54A..54I_*_REPORT.md`, `docs/archive/ENTERPRISE_KNOWLEDGE_MATURITY_REPORT.md` (archived Phase 64A — see `HANDOVER/08_PHASE_HISTORY.pdf` for the summarized version) |
| Semantic Registry (§0) | `semantic_registry/` |
| Evidence Coverage / Decision Layer (§0) | `evidence_coverage/`, `decision_layer/engine.py`, `executive_metric_intelligence/` |
| Canonical Analysis (§0) | `studio_session/canonical_analysis.py` |
| Forecast fallback (§0) | `services/forecasting/inference/forecaster.py`, `connector_forecasting/models.py` |
| Full documentation index (current) | `PROJECT_HANDOVER.md`, `docs/archive/INDEX.md` |
