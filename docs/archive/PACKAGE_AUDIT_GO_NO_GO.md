# GO / NO-GO — Full Package vs Single Artifact Consistency Audit

(Named `PACKAGE_AUDIT_GO_NO_GO.md` rather than `GO_NO_GO.md` to avoid colliding with the existing
Sprint 1 `GO_NO_GO.md` at repo root — same convention this project has used before, e.g. the Smart
Panel mission's `SMART_PANEL_REGRESSION_REPORT.md`.)

## Verdict

**NO ACTION on the Canonical Analysis itself — it is sound.** The underlying business reasoning
(headline metric, forecast, root cause, narrative archetype, decision package, evidence graph,
outcome model, execution plan) is byte-identical whether the user asks for a Dashboard, a Memo, a
Presentation, or the Full Package, on the same data. This was the mission's central question, and
the answer is **no, analytics are not recomputed differently** — confirmed by direct code reading
of `studio_session/orchestrator.py::_build_canonical_analysis` and live-verified across four
independent generation runs on the HR dataset.

**Two real, user-visible inconsistencies exist downstream of the Canonical Analysis**, in the
governance-gate and narrative-thesis layers. Both are traced to an exact module and mechanism.
Per the mission brief, no fix is proposed here — this is a naming-and-tracing exercise only.

## What passed clean

- Headline metric selection: identical across all 4 modes.
- Forecast model, forecast values, forecast horizon: identical across all 4 modes.
- Root cause / narrative archetype / narrative headline: identical across all 4 modes.
- Decision package (recommended action, sufficiency): identical across all 4 modes.
- Evidence graph (node/edge counts, traceability score): identical across all 4 modes.
- Outcome model and execution plan: identical across all 4 modes.
- Rendered KPI figures (value, delta%, forecast value/growth) for every metric checked: identical
  across all 4 modes, no drift observed.
- Full Package confirmed to build the Canonical Analysis exactly once and share it across all
  three surfaces (never independently re-derived per surface).

## What needs attention (named, not fixed)

1. **Governance verdict severity is mode-dependent for identical underlying analytics.** The
   same dataset/metric produces a clean pass standalone as a memo (98/100) or presentation
   (99/100), a quarantine standalone as a dashboard (58/100, 1 critical contradiction), and a
   full quarantine of all three surfaces together as a Full Package (19/100, 2 critical
   contradictions) — even though two of those three surfaces were perfectly clean moments earlier
   in isolation. Root cause chain: `enterprise_narrative/executive_insight.py` (independent
   per-surface insight recompute, self-healing but still logged as a violation) →
   `fact_registry/consistency.py` (cross-surface checks that only activate with 2+ surfaces
   present) → `governance_gate/gate.py::enforce_governance` line 707-708 (one shared verdict
   stamped onto every surface in scope — contagion by design) → `governance_gate/quarantine.py`
   lines 64-69 (strips decisionLayer content on every quarantined surface).
2. **Story Thesis confidence and recommended action are mode-dependent.** `storyThesis.confidence`
   read 0.432 for a standalone dashboard vs 0.83 for memo/presentation/Full Package on the exact
   same data, because the thesis is computed once per action from whichever single surface
   happens to exist (`source = pres or dash or memo`, `orchestrator.py::_inject_from_canonical`),
   not from a mode-independent source.
3. **Latent asymmetry, not yet manifested as a defect**: `verify_rendered_consistency` (which
   repairs numeric drift against the canonical Figure Registry) runs only inside PACKAGE, never
   for a standalone single-surface GENERATE. No drift was observed on the HR dataset in this
   audit, so this did not change any number here — but the repair mechanism simply does not exist
   on the single-surface path, so a future drift would go uncorrected there while being silently
   fixed inside a Full Package.

## Recommendation

**NO ACTION required on the Canonical Analysis, ranking, forecast engine, driver/risk/
recommendation engines, decision layer, or any of the strictly-protected modules** — none of them
were found to behave inconsistently.

Two items are recommended for a **future, separately-scoped mission** (not this one, per the
"no fixes in this mission" instruction):

- Decide whether governance-gate quarantine should remain all-or-nothing across a package (one
  bad surface currently drags two clean ones down with it), or whether it should quarantine only
  the surface that actually failed.
- Decide whether the Story Thesis should have one canonical, mode-independent source (e.g. always
  compute it from the canonical decision package / evidence graph directly, rather than from
  whichever one surface's rendered decisionLayer happens to exist) so a standalone Dashboard-only
  build states the same confidence and next action a Full Package would.

Both recommendations name the exact responsible modules (above) so a follow-up mission can start
directly from this trace rather than re-discovering it.
