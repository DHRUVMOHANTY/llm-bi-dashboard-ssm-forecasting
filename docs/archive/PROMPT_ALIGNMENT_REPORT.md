# Prompt Alignment Report — v1.2 (Task 5)

## Found live

Sent `"Show me a revenue dashboard"` to the HR dataset (`hr_data`, no revenue measure anywhere in
its schema) via `POST /api/studio/generate`. The response's `intent.focus` correctly recorded
`["revenue"]` — the system understood the request — but `resolve_semantic_focus()` /
`plan_communication()` silently resolved zero matching measures and generated the same standing
HR dashboard (Headcount/Attrition/Retention/Absenteeism) with **no message anywhere** telling the
user their request wasn't honoured. The user has no way to distinguish "the system didn't
understand my prompt" from "the system understood it and this dataset doesn't have it" — exactly
the silent-substitution failure mode the mission names.

## Fix

New module `studio_semantic/prompt_alignment.py`:
- `validate_prompt_alignment(prompt, measure_names) -> dict | None` — reuses the SAME synonym
  vocabulary the resolver itself uses (`communication_planner.planner._FOCUS_SYNONYMS` — revenue,
  sales, cost, growth, retention, churn, forecast, inventory, demand, pricing; dimension-like keys
  region/category/channel/supply-chain excluded, since checking them against *measure* names would
  misfire). For each canonical business concept the prompt actually names, checks whether that
  concept (or any of its synonyms) appears among this dataset's real measure names. Returns
  `None` when aligned; otherwise a notice: `requestedTerms`, `detectedKpis` (up to 8 real measures
  from this dataset), and a plain-English `message` in the mission's own worked-example shape:

  > "Revenue metrics were not detected in this dataset. Generating a dashboard from the KPIs that
  > are available instead: Headcount, Employee Attrition Rate, Employee Retention Rate, …"

- Takes a plain measure-name list (not a `SemanticModel`), so it works from **both** live
  generation pipelines discovered during this audit:
  1. `POST /api/studio/generate` (`api/studio.py`) — the `semantic_parser`/`communication_planner`
     pipeline. Wired directly: the response now carries a `promptValidation` field (`null` when
     aligned).
  2. The conversational Studio session (`studio_session/orchestrator.py::apply_message`) — the
     `SemanticModel`/`resolve_semantic_focus` pipeline. Wired so a GENERATE/REFOCUS/CHANGE_SURFACE/
     PACKAGE turn's reply text is prefixed with the notice message when misaligned, e.g.: *"Revenue
     metrics were not detected in this dataset. Generating a dashboard from the KPIs that are
     available instead: … Built a dashboard."*

## Live verification

- Re-ran `"Show me a revenue dashboard"` against HR post-fix (via the session/message path):
  the turn reply now leads with the mismatch notice before the normal "Built a …" confirmation.
- Re-ran `"Give me an executive dashboard"` / `"Give me an executive memo"` (no business-concept
  claim) against the same dataset: `promptValidation` is `null` — no false positive.
- New QA check `check_prompt_dataset_alignment` (Task 9) probes every one of the 14 live domains
  with (a) a prompt naming that domain's own first real measure — must NOT be flagged — and (b) a
  prompt naming a `_FOCUS_SYNONYMS` concept genuinely absent from that domain's measures — MUST be
  flagged. **Live: 14/14 pass, 0 false positives, 0 false negatives.**

## What was deliberately NOT done

- **Blocking generation** on a misaligned prompt — the mission's own example ends with "Generating
  an HR executive dashboard instead," not "refuse to generate." The fix informs, it never blocks;
  this matches the mission's literal instruction.
- **A third wiring point** at `semantic_validation/validator.py::validate_widget()` — an existing,
  UNRELATED per-widget validation gate (silently repairs/rejects a candidate chart when its
  measure/dimension pairing can't resolve) was found during the audit and is a genuinely different
  concern (structural widget repair, not prompt-level concept detection); left untouched.
