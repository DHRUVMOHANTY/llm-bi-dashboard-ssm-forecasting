# Unit / Semantic Type Classification

How `semantic_registry.classifier.classify_semantic_type()` assigns exactly one of ten types
to every metric (Step 1/2). Highest-priority signal that fires wins; a metric is never left
unclassified when ANY real signal exists, and never fabricated a type when none does.

## The ten types

| Type | Example | Legacy render format | Scale factor |
|---|---|---|---|
| Currency | Payroll Cost → ₹82.4M | `currency` | 1× |
| Percentage | Employee Attrition → 23.4% | `percent` | 1× (already 0-100) |
| Ratio | a raw 0-1 fraction (Margin % = Profit/Revenue) | `percent` | **100×** |
| Count | Headcount → 24,183 | `compact` | 1× |
| Index | Productivity Index → 81.2 | `number` | 1× |
| Duration | Time To Hire → 14.2 days | `number` (+ " days"/" hrs" suffix) | 1× |
| Boolean | an is_/has_ flag | `number` | 1× |
| Score | Customer Satisfaction Score → 8.7 / 10 | `number` (+ " / 10" suffix) | 1× |
| Forecast Only | a measure that only exists as a forecast target | pass-through | 1× |
| Unknown | no signal fired | `number` | 1× |

Percentage and Ratio are the two types that ever needed to be told apart in the first
place — see `SEMANTIC_REGISTRY.md` for exactly why getting this backwards produced the
mission's headline bug.

## Priority order (Step 2 — "never rely on name alone if metadata exists")

**1. Enterprise Knowledge Layer** (`classifier._from_ekl`, confidence 0.85-0.95)

Reuses `business_plausibility.constraints.find_authored_kpi(name, adapter)` — the SAME KPI
lookup Business Plausibility's own range checker already uses — read-only, not re-parsed. Two
authored fields, richest first:

- `expected_units` (e.g. `"hours"`, `"index"`, `"count"`, `"percent"`) — the most specific
  signal available; mapped via a fixed unit→type table.
- `format` (`"percent"` / `"currency"` / `"number"`) — the coarser authored fallback when
  `expected_units` doesn't resolve to a known type.

Built inside a scoped `narrative_adapter_enabled()` block (Phase A's precedented context
manager) for the duration of the audit/rendering call only — the same pattern the Smart KPI
Recommendation Panel mission already established for this exact purpose, so authored
enrichment is available even though `EKL_NARRATIVE_ADAPTER` is off by default.

**2. `metric_intelligence`'s own signals** (`classifier._from_metric_intelligence`, confidence
0.65-0.8)

- `MetricRole.COUNT` → Count.
- `MetricRole.RATIO` → **Ratio**, unconditionally — this is metric_intelligence's own "a
  derived ratio (Margin %) — recomposed" role, assigned only to `NON_ADDITIVE` + calculated/
  derived measures, which by construction are always a raw quotient (`profit / revenue`). This
  role wins over the format_hint string below because `semantic_model.derived_metrics.py`
  hardcodes `format_hint="percent"` on these measures at synthesis time regardless of the fact
  the value is never pre-scaled — found live, not theorized: Margin % = 0.13 would otherwise
  render "0.13%" instead of "13%" (see `SEMANTIC_REGISTRY.md`).
- `MetricRole.CURRENCY_ADDITIVE` / `DERIVED_STRATEGIC` with `format_hint == "currency"` → Currency.
- Bare `format_hint == "ratio"` → Ratio (a real 0-1 fraction, needs scaling).
- Bare `format_hint == "percent"` → Percentage (already 0-100, per `_format_hint()`'s own
  `series.max() <= 1.0` split — see `SEMANTIC_REGISTRY.md`).
- Bare `format_hint == "currency"` → Currency.

**3. Name/alias keyword heuristics** (`classifier._keyword_type`, confidence 0.5)

Finer-grained than `semantic_parser.measure_detector`'s own 4-way keyword table (Currency/
Percent/Count/Number) — extended with the four types that table can't express:

| Type | Keywords checked |
|---|---|
| Boolean | `is_`/`has_` prefix, `_flag`, `active`, `enabled` |
| Score | `score`, `nps`, `csat`, `rating`, `satisfaction` |
| Index | `index`, `productivity_index`, `efficiency_index` |
| Duration | `days`, `hours`, `minutes`, `duration`, `tenure`, `time_to`, `cycle_time`, `turnaround`, `downtime`, `dwell`, `age` |
| Percentage | `rate`, `ratio`, `pct`, `percent`, `share`, `utilization`, `attrition`, `retention`, `absenteeism`, `churn`, `conversion`, `growth` |
| Currency | `revenue`, `cost`, `price`, `spend`, `budget`, `payroll`, `profit`, `income`, `expense`, `salary`, `amount` |
| Count | `count`, `number`, `num_`, `headcount`, `quantity`, `units`, `orders`, `customers`, `employees`, `tickets`, `records`, `transactions` |

**4. Unknown** (confidence 0.2) — no signal fired. Never assigned a type by guessing.

## Duration's unit label

`render_rule_for(DURATION, ekl_unit=...)` refines the generic `" days"` suffix from the
authored `expected_units` when one resolved (`hours` → `" hrs"`, `minutes` → `" min"`), so an
authored duration KPI displays in its actual recorded unit rather than a blanket default.
