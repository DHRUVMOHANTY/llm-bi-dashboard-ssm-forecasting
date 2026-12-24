# GO / NO-GO — Smart KPI & Chart Picker (UX Sprint)

(Named `SMART_PICKER_GO_NO_GO.md` rather than `GO_NO_GO.md` to avoid colliding with the existing
Sprint 1 `GO_NO_GO.md` at repo root — same collision-avoidance convention used earlier this
session for `PACKAGE_AUDIT_GO_NO_GO.md`.)

## Verdict: GO, with two disclosed, pre-existing/out-of-scope limitations

The picker itself does exactly what the mission asked, live-verified against real data, and
touches zero protected analytics code. Ship it. The two limitations below are not regressions —
one predates this sprint and was only *discovered* here, the other is an explicit scope boundary
this sprint's own strict rules require.

## Success criteria — self-check

- [x] Users never have to guess available KPIs — every discovered measure is listed, searchable,
      badged with its semantic type.
- [x] Users never have to guess supported charts — the full 14-type catalog is always visible with
      icons, searchable the same way.
- [x] Search is instant — client-side substring match over an already-fetched list, no per-keystroke
      network call.
- [x] Semantic badges are shown — sourced from the existing Semantic Registry, not reinvented.
- [x] Suggestions improve usability — a simple, transparent, per-KPI advisory heuristic; every
      other option remains fully selectable.
- [x] Existing analytics remain unchanged — no ranking/forecast/business-reasoning/decision-layer/
      QA/evaluation file was opened for editing.
- [x] Existing dashboard generation remains unchanged — `insert-kpi`/`insert-chart`/`_plan_chart`/
      `_match_measure`/`_match_dimension` are byte-for-byte as they were; the new endpoint is
      strictly additive (new functions, new route, appended after the existing code).

## Disclosed limitations (not fixed here, by design)

1. **Chart-type selection is advisory, not literal.** `insert-chart` was never built to accept an
   explicit shape and this sprint did not add that capability (would touch dashboard-generation
   code the mission protects). Selecting "Treemap" biases the query text sent to the unchanged
   endpoint; it does not guarantee a treemap comes back. Full detail: CHART_DISCOVERY.md.
2. **`insert-kpi`/`insert-chart` already 400 on every semantic/studio-session dashboard** (all of
   HR/Finance/Marketing/Retail/Manufacturing/CRM/Sales/Logistics) — confirmed via direct code
   reading to be pre-existing, unrelated to this sprint's changes (no line in either function's
   body was touched). The picker's own new endpoint deliberately supports both dashboard types so
   discovery works everywhere, but pressing "Add" on these dashboards still hits the pre-existing
   400. Full detail: CHART_DISCOVERY.md. **Recommended as a follow-up mission**, not attempted
   here, since fixing it means extending `insert-kpi`/`insert-chart` to resolve a semantic/
   connector config the way `/query`'s `_recompute_semantic` already does — a small, well-scoped,
   separately-reviewable change.

## What would block a GO (none of these occurred)

- Any edit to Canonical Analysis, Executive Metric Hierarchy, Forecast Engine, Decision Layer,
  Evidence Coverage, Business Plausibility, Executive QA, Analytics Evaluation, Narrative,
  Dashboard/Presentation/Memo Generation. **None occurred** — verified by listing every file this
  sprint touched (SPRINT_REPORT.md) and confirming none is in that set.
- A regression to `ci/run_gates.py`'s measured surface. **Not applicable** — nothing on that
  surface was touched, so no re-run was needed to prove "unchanged."
- The new endpoint mutating a dashboard, dataset, or session. **Did not occur** — it's a plain
  `GET`, reads `model.all_measures()`/`metadata.measures` and classifies them; no query executes
  against the underlying data, no widget is created, no schema is written.
