# AI Studio — Recommendation Panel Click Actions

Every click composes plain text and calls the SAME `onSend` callback (`page.tsx`'s `send`,
which posts to the existing `POST /api/studio/session/{id}/message`) a typed prompt already
uses. No new generation endpoint, no new action kind in `studio_dialogue.ActionKind` — the
existing classifier (`studio_dialogue/classifier.py`) parses every composed sentence exactly
as it would parse the equivalent hand-typed sentence.

## Recommended KPI card (canvas panel)

```
click "Employee Attrition Rate" (rank #1, 92%)
  → onSend("Build an executive dashboard focused on Employee Attrition Rate.")
```

`classify()` sees `has_generate = True` ("build"), `explicit_surface = "dashboard"`
("dashboard" in text), and `resolve_semantic_focus` matches "Employee Attrition Rate"
against the model's own measure name — `focus.measures = ["Employee Attrition Rate"]`. On a
fresh session (`has_artifact = False`) rule 3 ("first turn always generates") fires
regardless, so this works even if the measure-name match were imperfect.

## Forecast Candidate chip (canvas panel)

```
click "Payroll Cost"
  → onSend("Build an executive dashboard focused on Payroll Cost.")
```

Identical shape to a KPI click — a forecast candidate is still a real measure name.

## Suggested Driver chip (canvas panel)

```
click "Department"
  → onSend("Build an executive dashboard on Department.")
```

Drivers are frequently a *dimension value* (`Driver.dimension_value`, e.g. "Western Europe")
or a dimension name (`Driver.dimension`, e.g. "Department"), not always a measure — the
composed sentence deliberately omits "focused on" (which `resolve_semantic_focus` also
resolves against dimensions, not only measures) so a dimension-shaped driver name still
produces a valid, generation-triggering sentence.

## Business Objective card (canvas panel)

```
click "Reduce Attrition" (primaryKpis: ["Employee Attrition Rate", "Voluntary Turnover"])
  → onSend("Build an executive dashboard whose business objective is Reduce Attrition,
            focused on Employee Attrition Rate.")
```

An objective name alone ("Reduce Attrition") is not itself a measure `resolve_semantic_focus`
can match, so the composed sentence always appends `, focused on <first primary KPI>` —
using the SAME `primary_kpis` the Executive Objective Engine (Phase 69 Module 1) already
attached to that objective, not an invented one. If an objective somehow has no primary KPI,
the sentence still composes ("Build an executive dashboard whose business objective is
X.") and still generates — just without a specific measure focus, identical to a user typing
"build a dashboard" with no focus named.

## Composer chip bar (StudioComposer, Step 8 grouping)

Unlike the canvas panel's cards, a chip click in the persistent composer bar preserves the
PRE-EXISTING behavior (inserts the token into the text box via `chip()`, does not
auto-submit) — this lets a user combine several chips ("Employee Attrition Rate" +
"Department") before pressing send, exactly as the old flat vocabulary chips already allowed.
Step 8 only changes how the chips are grouped/labeled, not what clicking one does.

## Addendum — the compose screen (`/studio`, `SmartStartingPoints.tsx`)

**Revised after user feedback**: the first version of this screen's cards auto-generated on
a single click, same as the chat canvas — but on the compose screen that meant picking one
KPI locked you into exactly that one choice, with no way to combine it with a driver or a
second KPI before building anything. Changed to **multi-select**: a click toggles a card
on/off (any number, across any of the four groups); each toggle recomposes ONE combined
sentence from every currently-selected card and writes it into the page's own prompt
textarea via `onSelectionChange` — it does **not** generate anything by itself. The existing
"Generate {surface}" button (unchanged) is the one action that actually opens a session and
navigates, once the user is done combining picks. A "N selected · Clear" row and a checkmark
badge on each selected card make the current combination visible before committing.

```
click "Employee Attrition Rate" (KPI)     → prompt: "Executive dashboard focused on Employee Attrition Rate."
+ click "Reduce Attrition" (Objective)    → prompt: "Executive dashboard focused on Employee Attrition Rate,
                                                       whose business objective is Reduce Attrition."
+ click "Department" (Driver)             → prompt: "...whose business objective is Reduce Attrition,
                                                       analyzing Department."
press Generate                            → opens the session, navigates to
                                             /studio/chat/{id}?q=<the combined sentence>
```

The chat canvas's own recommendation cards (`RecommendationPanel.tsx`, below) keep the
original single-click-generates behavior — a session already exists there, and
`StudioComposer`'s chip bar directly below it already lets several chips be combined into one
message before sending, so the same "can't combine picks" problem doesn't exist on that page.

### Card anatomy — every icon has a text caption right next to it

```
┌─────────────────────────────┐
│ RECOMMENDED KPI      92%    │   <- caption (what this card IS) + confidence
│ Employee Attrition Rate     │   <- the metric name
│ Executive importance        │   <- top "why" reason
└─────────────────────────────┘
```

The small-caps caption ("RECOMMENDED KPI" / "FORECAST CANDIDATE" / "SUGGESTED DRIVER" /
"BUSINESS OBJECTIVE") is real text on every card, not implied by an icon alone — the section
header above each group of cards repeats the same label next to its icon (Star / TrendingUp
/ Search / Target), so the icon is always redundant with visible words, never the only signal.

Single card selected (each is its own clause; `composeSentence` joins whichever clauses are
currently selected, in this fixed order — KPIs, then objectives, then forecasts, then drivers):

| Card selected alone | Composed prompt |
|---|---|
| Recommended KPI "Employee Attrition Rate" | `Executive dashboard focused on Employee Attrition Rate.` |
| Business Objective "Reduce Attrition" | `Executive dashboard whose business objective is Reduce Attrition.` |
| Forecast Candidate "Payroll Cost" | `Executive dashboard with a forecast for Payroll Cost.` |
| Suggested Driver "IT" (a dimension value) | `Executive dashboard analyzing IT.` |

Selecting both the KPI and the objective above at once composes:
`Executive dashboard focused on Employee Attrition Rate, whose business objective is Reduce
Attrition.` — the objective clause no longer auto-appends its own `primaryKpis[0]` the way
the single-click canvas-panel version above does; on the compose screen the user adds the
KPI explicitly (or not) by picking its own card, since picks are visible and combinable
here rather than fired-and-gone.

Once the Generate button is pressed, the combined sentence passes through `enrichedPrompt()`
(unchanged), which appends the selected surface/archetype/density controls exactly as a
hand-typed prompt already does — the cards only ever supply the subject line, never bypass
the existing semantic controls panel.

## Verified live

`SMART_PANEL_REGRESSION_REPORT.md`'s
`test_click_composed_prompt_matches_typed_prompt_byte_identical` sends the exact composed
sentence for a real recommended KPI through `apply_message` twice — once "as if clicked",
once as a literal typed string — and asserts the resulting dashboard schemas are identical
(excluding the per-session `bundleId`/`generatedTimestamp` stamps every independent
generation already varies by design).
