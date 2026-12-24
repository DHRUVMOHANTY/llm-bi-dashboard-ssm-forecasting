# Changelog — v1.0.0 (Release Candidate)

This is the first version-tagged release. It closes out the Phase 65A → 65B → 66A → RC1 arc: teach
every business domain to reason as richly as Retail (65A), surface previously-dead authored
business-reasoning fields into that output (65B), independently audit the whole pipeline for
quality against 14 named domains (66A), then stabilize and fix the two confirmed-but-deferred
defects that audit found (RC1). Everything below is the delta since the last informally-tracked
state (`PROJECT_STATUS.md`, last reviewed 2026-07-01).

## Major capabilities (cumulative, as of this release)

- **Deterministic BI pipeline**: dataset → semantic model → metric/grain/entity intelligence →
  driver/risk/recommendation/decision reasoning → governed narrative → dashboard / presentation /
  memo, with SSM (Mamba) forecasting throughout. The LLM (`transformer` service) is a copywriter
  only — every figure comes from the deterministic Python stack.
- **Enterprise Knowledge Layer (EKL)**: 19 authored, industry-neutral + HPCL-specific knowledge
  packs (`crm`, `finance`, `hr`, `logistics`, `manufacturing`, `marketing`, `retail`, `saas`, plus
  11 `hpcl_*` business units) giving the platform real business vocabulary — domain resolution,
  authored KPI meanings/causes/decisions, business rules, and relationships — consulted by Risk
  Engine, Recommendation Engine, Decision Intelligence, and the Executive Briefing (Phase 54–65B).
  *[Correction added 2026-07-22, historical entry above left as originally written: the count is
  18 fully authored packs, not 19 — `finance` was a 2-file reference stub, never fully authored.
  See `VERSION.md` and the 2026-07-22 entry below.]*
- **Executive QA Engine** (`services/backend/qa_engine/`, Phase 66A): a standing, re-runnable
  quality gate scoring 7 dimensions (driver/recommendation/risk/forecast quality, narrative
  completeness, cross-artifact consistency, traceability) against real pipeline runs — this
  release's own regression gate for reasoning quality (`python -m qa_engine.run_all`).
- **Canonical single-source-of-truth architecture** (Phase 59A): one `CanonicalExecutiveAnalysis`
  per Studio request; Dashboard, Presentation, and Memo are read-only projections of it — so any
  fix to the shared reasoning automatically reflects on all three surfaces and on every
  "Start with a business question" quick-start prompt, with no per-surface code required.

## Fixed in this release

- **Domain resolution false positives on vocabulary-free datasets** (`enterprise_knowledge/
  resolver.py`). The fuzzy token-overlap score used to pick a domain winner was directional
  (`|intersection| / |column tokens|`), letting a column that reduces to one common word (e.g.
  "Company", "Name") saturate to a spurious 1.00 "match" against any concept whose alias list
  happened to contain that word, regardless of how large or generic that concept's own vocabulary
  was. Fixed with a symmetric (Ochiai/cosine) coefficient,
  `|intersection| / sqrt(|column tokens| * |concept tokens|)`, used to rank which pack wins.
  **This required two iterations**: the first draft changed the formula inside
  `ConceptIndex.match_token` itself, which also backs column-to-KPI-concept mapping
  (`mapper.py`) — this release's own full regression suite caught it silently regressing a real,
  previously-passing mapping (Northwind logistics' `Shipping_Loss` → `shipment_loss_rate`) before
  it shipped. The final version instead adds a ranking-only function (`resolver.py::
  _symmetric_overlap`) used solely to choose the winning pack; the reported confidence number and
  everything `mapper.py` consumes still come from the original, unchanged formula. Effect,
  re-validated against all 14 QA-engine domains with zero regressions on the 9 previously-correct
  resolutions:
  - **Superstore** now correctly resolves to `retail` (was `hpcl_supply_chain`) — the winner-
    selection defect, the more severe half of D-01, is fixed.
  - **Chinook** still nominally resolves to `saas` (no pack legitimately fits a music-store schema)
    at its original confidence (1.00) — an earlier draft achieved an honest 0.50 here, but that
    came from the same change that regressed `Shipping_Loss`, so it was not retained (see
    `KNOWN_ISSUES.md` #2). No fabricated SaaS-specific content is produced for Chinook regardless,
    per the headline-selection fix below.
- **Headline-metric selection had no preference for an authored EKL KPI**
  (`studio_session/orchestrator.py::_headline_from_ranking`). When multiple candidates were within
  15% of the top statistical score — a real, frequent tie, not a hypothetical edge case — the
  function had no way to prefer whichever one is an authored business KPI over a raw,
  never-authored measure. Fixed with a scoped tie-break (`_ekl_preferred_headline`) that, among
  near-tied candidates, prefers one that resolves to an authored KPI via the same resolution rule
  Phase 55A/55B enrichment already uses (`resolves_to_authored_kpi`, new). A direction-conflict
  guard (`_direction_conflicts`) additionally refuses to swap to a tied candidate moving in the
  opposite direction from the default pick, since the executive briefing's opening sentence is
  composed by a wholly separate system (`analysis_planner`'s Phase 27 insight-prioritization) that
  this fix does not touch — swapping to an opposite-direction metric was found, during this
  release's own validation, to create a genuine sentence-vs-KPI-card contradiction on HPCL
  Marketing, and the guard specifically prevents that. Effect: CRM's headline correctly becomes
  Customer Lifetime Value (was Record Count) and HPCL Finance's becomes Revenue Growth (was
  Revenue), with zero cross-artifact contradictions introduced (cross-checked via the QA engine's
  consistency check, which held at 100% before, during, and after).
- Traceability (the QA engine's measure of "did authored business reasoning actually reach the
  output") improved from **36.4% → 54.5%** average across the 11 full-pipeline domains; platform
  quality average improved from **88.1% → 91.1%**.

## Completed milestones (prior phases, carried into this release)

- Phase 65A — Domain Intelligence: wired Risk Engine and Recommendation Engine to the Narrative
  Adapter (previously only Decision Intelligence consulted it).
- Phase 65B — Business Reasoning Engine: surfaced previously-dead authored fields
  (`typical_causes`, `leading_indicators`, `executive_decision`) into risk/recommendation/briefing
  wording.
- Phase 66A — Executive Intelligence QA: built the Executive QA Engine; scored all 14 domains;
  found and documented D-01/D-02 (fixed this release) without silently patching them at the time.
- Phase 64A — Engineering Handover: 10 PDFs, `SYSTEM_MAP.pdf`, `NEW_ENGINEER.md`, archived 48
  historical reports.
- Phase 62C / 62B / 61A / 60B / 60A — Executive narrative designer, slide composer, language
  engine, layout optimizer, UX polish.
- Phase 59A — Canonical Analysis (single source of truth for all three surfaces).
- Phase 48–58C — Enterprise Knowledge Layer build-out: 19 knowledge packs, semantic embeddings
  (offline `all-MiniLM-L6-v2`), knowledge acquisition engine, evaluation framework.
- Phases 4–47 — Foundation: Docker/CUDA infra, FastAPI + Mamba SSM + flan-t5 stack, theme engine,
  dashboard/presentation renderers, cognition modes, semantic data layer, decision/evidence/outcome
  intelligence, governance gate, presentation-layer redesign (Aurora).

## Known limitations

See `KNOWN_ISSUES.md` for full detail. Summary: headline selection still has no EKL preference
outside near-ties (residual D-02, affects HPCL LPG/HR/Chinook/Superstore for pack-authoring
reasons, not code); Chinook's domain label is still nominally wrong at reduced (0.50) confidence
with no fabricated content following from it (residual D-01); the one-shot presentation path
remains unwired to the newer intelligence stack (pre-existing, undated); Manufacturing/Logistics/
SaaS have no authored sample dataset yet; `PROJECT_STATUS.md` predates Phase 51 and was not updated
this release per standing instruction; a full from-scratch Docker rebuild and a fresh frontend
visual audit were not re-run this session.

## Version

Backend service version bumped from `0.3.0` to `1.0.0` (`services/backend/main.py`,
`GET /health`) to match this release tag. See `VERSION.md`.

---

## 2026-07-22 — Unreleased (staged for v1.0.1)

Everything below is the delta since the v1.0.0 entry above. Not yet tagged — `services/backend/main.py`
still reports `1.0.0`; see `VERSION.md` "Unreleased since this tag."

### Added

- **Semantic Registry** (`semantic_registry/`) — classifies every KPI's semantic type (currency,
  percent, count, ratio, duration, score). Analytics Quality Sprint 1.
- **Smart KPI & Chart Picker** — searchable, badge-labeled, multi-select widget picker replacing
  the free-text "Add widget" box in Dashboard Studio; new read-only `GET .../picker` endpoint.
- **Workspace sort control** — Latest/Oldest/A–Z/Z–A on `/workspace`, backed by a new
  `meta.updatedAt` field (file mtime) on every artifact.
- **AI Studio quick-action tooltips** — hover explanation + native `title` on each Studio
  composer quick-action button (Full package, Turn into deck, Add forecast, Punchier title).
- **`docs/archive/INDEX.md`** and **`PROJECT_HANDOVER.md`** — new permanent documentation.

### Changed

- **Forecast fallback**: naive 2-point endpoint-to-endpoint linear trend replaced with Holt's
  damped-trend exponential smoothing (`_FALLBACK_PHI = 0.90`) over the full historical series.
  Business plausibility scores moved from 90.7 to a uniform 100 on affected domains.
- **Documentation structure**: 149 completed sprint/phase/RFC reports moved from repository root
  to `docs/archive/` (197 total archived, none deleted). All 11 permanent root docs
  (`PROJECT_HANDOVER.md`, `DOCUMENT_INDEX.md`, `NEW_ENGINEER.md`, `SYSTEM_ARCHITECTURE_V2.md`,
  `PROJECT_STATUS.md`, `DEPLOYMENT_GUIDE.md`, `CI_CONFIGURATION.md`, `KNOWN_ISSUES.md`,
  `ROLLBACK_PLAN.md`, `VERSION.md`, this file) reviewed and cross-referenced.

### Fixed

- **KPI Picker reporting "0 KPIs Available"** while the dashboard itself rendered correctly.
  Root cause: the picker's only data source was the volatile in-memory `_SEM_DASHBOARDS` cache,
  never the dashboard's own persisted schema. Fixed with a two-layer design — canonical
  schema-derived baseline (`_picker_baseline_from_schema`) that can never be empty, plus
  best-effort cache enrichment (`api/dashboard.py`).
- **`insert-kpi`/`insert-chart` 400ing** on every semantic/studio-session dashboard whenever the
  in-memory cache was cold — same root cause, same fix tier (`_config_from_dataset_id` /
  `_resolve_dashboard_source`).
- **Filter/recompute returning the wrong dashboard's KPIs** — a `synthetic` cache entry was
  triggering a full dashboard rebuild that produced different widget IDs than the persisted
  schema. Fixed with `_recompute_widgets_by_metric`, an ID-preserving recompute that loops the
  persisted schema's own widgets.
- **Two stale factual claims propagated across documentation**, corrected at the source: (1) "19
  authored knowledge packs" — actually 18; `generic/finance` is a 2-file reference stub, not a
  fully authored pack. (2) "EKL embeddings still on `NullEmbeddingProvider`" / "no HPCL packs
  authored yet" in `PROJECT_STATUS.md` §6 — both resolved since Phase 53/52 respectively, `PROJECT_STATUS.md`
  simply hadn't been updated to say so.

### Known Limitations (new or reclassified this entry — full detail in `KNOWN_ISSUES.md` #8–#12)

- Forecast UI always labels the model "Mamba SSM," even when a fallback actually ran — the real
  model name exists in the payload but isn't surfaced. (`KNOWN_ISSUES.md` #8)
- Story Thesis is sourced from whichever rendered surface is available first, not directly from
  the Canonical Decision Package — architectural improvement opportunity, not a defect.
  (`KNOWN_ISSUES.md` #9)
- Governance quarantine contagion (package-wide vs. surface-scoped) is a pending policy decision,
  not yet a defect either way. (`KNOWN_ISSUES.md` #10)
- Package repair symmetry (standalone vs. full-package repair/regeneration) has not been audited.
  (`KNOWN_ISSUES.md` #12)

### Audits performed (read-only, no code changed)

- **Full Package vs. Single Artifact Consistency Audit**: Canonical Analysis, Forecasts, Decision
  Package, Evidence Graph, Execution Plan, and Narrative Authority confirmed byte-identical
  between full-package and standalone builds. Story Thesis and Governance are mode-dependent (see
  Known Limitations above).

### Future Work

See `PROJECT_HANDOVER.md` → Recommended Next Priorities: Story Thesis canonicalization, Governance
Policy RFC, Forecast Transparency fix, Analytics Quality Sprint 2 (scope not yet defined).
