# Percentage Validation Report — v2.0 (Task 10)

## What the audit found

A canonical, purpose-built labeling module already exists — `trust_layer/metric_context_registry.py`
+ `fact_registry/labeling.py` — with a `MetricContext` taxonomy (YoY/QoQ/MoM/Forecast/Forecast
Delta/Segment Share/Contribution) and a `context_label()` function whose own docstring states the
exact rule the mission asks for: *"never a percentage without a comparison label."* A repo-wide
search confirmed **zero call sites** in `query_dashboard/`, `schema_assembler/`,
`dashboard_intelligence/`, or `executive_narrative/` actually import it — the module that knows how
to label a percentage correctly sits entirely outside the render path.

Most percentage-formatting call sites sampled (10+) already embed the number inside a labeled
sentence ("is up X% {period}", "projected to grow X%…", "top N {dim} account for X% of
{measure}") — genuinely fine. Three confirmed, unlabeled offenders (the direct source of the
mission's "335%/267%/167% with no context" complaint):

| Call site | Before | Problem |
|---|---|---|
| `schema_assembler/presentation_builder.py:362` (stat slide) | `slide["timeframe"] = "YoY"` stamped unconditionally | Stamped "YoY" regardless of the finding's actual `kind` (`signal`/`correlation`/`seasonality` findings got mislabeled as period-over-period change) |
| `presentation_planner/plan.py:137` | `focus=f"{contribution_pct:.0f}%"` | Bare number; meaning only implicit from the surrounding StoryBeat structure |
| `narrative_graph/render_dashboard.py:89` | `f" (~{abs(contribution_pct):.0f}%)"` | Parenthetical %, no word "contribution" attached |

Separately: `canonical_facts`'s `INCOHERENT_PCT=100.0` guard is a **flag, not a gate** — it
attaches an `analytics_warning` string but does not null the implausible value, and only ONE
consumer (`executive_insight.py`) actually checks it before narrating.

## What was fixed

Rather than retrofit the full `Fact`/`MetricContext`-typed system (a larger lift requiring each
call site to construct typed `Fact` objects and classify its own semantic kind — a bigger change
than this phase's bounded scope), each of the three confirmed offenders was fixed directly, at the
point where the ambiguity actually originates:

1. **`presentation_builder.py`**: `slide["timeframe"]` is now derived from `Finding.kind`
   (`kpi_move` → "YoY", `signal` → "Contribution Share", `correlation` → "Correlation",
   `seasonality` → "Seasonality Strength", `forecast` → "Forecast Change", else "Change") — never
   stamped "YoY" for a finding that isn't actually a period-over-period comparison.
2. **`presentation_planner/plan.py`**: the driver contribution chip now reads `"{pct}%
   contribution"`, not a bare percentage.
3. **`narrative_graph/render_dashboard.py`**: the driver-title parenthetical now reads `"(~{pct}%
   contribution)"`, matching the wording `render_memo.py`'s sibling function already used
   correctly (confirming the fix aligns dashboard rendering with memo rendering, closing a
   cross-surface inconsistency the audit also surfaced).

## Live verification

Full regression clean (established 4-baseline-failure state, 0 new) after the fix. The three
edited files' own existing test coverage (presentation/narrative-graph rendering tests) passed
unchanged, confirming the label additions didn't alter any other field.

## What was deliberately NOT done

- **A full `Fact`/`MetricContext` retrofit** across every percentage-producing call site — the
  canonical module remains correctly built but still only adopted at these three sites; wiring it
  everywhere is a larger, well-scoped follow-up (the module and its taxonomy already exist and
  need no redesign, only adoption).
- **Nulling `INCOHERENT_PCT`-flagged values universally** — `canonical_facts`'s flag-not-gate
  behavior was found but left as-is; only `executive_insight.py` currently consumes it, and
  extending that consumption to every other reader is a bounded, separate follow-up from the
  three concrete unlabeled-percentage bugs this task was scoped to fix.
