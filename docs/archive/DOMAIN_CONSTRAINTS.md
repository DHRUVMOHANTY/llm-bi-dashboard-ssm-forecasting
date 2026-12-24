# Domain Constraints — Phase 66B

The mission brief asks for "configurable constraint files" per knowledge pack, with examples like:

```
HR:        Retention 0-100, Attrition 0-100, Payroll >=0, Headcount >=0
Finance:   Gross Margin 0-100, Revenue >=0
Marketing: CTR 0-100, Conversion 0-100, ROAS >=0
Supply Chain: Fill Rate 0-100, Inventory >=0
Manufacturing: OEE 0-100, Downtime >=0
```

**These files already exist.** Every knowledge pack's `kpis.json` (Phase 65B's authored KPI
reasoning, already parsed into `BusinessKPIContext.expected_range`/`impossible_values`) is exactly
this configurable constraint format — a per-KPI `expected_range` string like `"0 .. 100"` or
`">= 0"`. Rather than invent a second, parallel constraint format, Phase 66B's validator
(`business_plausibility/constraints.py::resolve_range`) reads this one directly. Verified by direct
inspection before building anything:

```
HR pack, kpis.json:      "employee_attrition_rate" expected_range "0 .. 100"
                         "employee_retention_rate" expected_range "0 .. 100"
Finance pack, kpis.json: "gross_margin"            expected_range "0 .. 100"
                         "revenue" [not itself a ratio — see gap note below]
Marketing pack, kpis.json: (CTR/conversion/ROAS-equivalent KPIs) expected_range "0 .. 100" / ">= 0"
Supply Chain pack:       fill-rate-equivalent KPIs               expected_range "0 .. 100"
Manufacturing pack:      OEE                                     expected_range "0 .. 100"
```

## Coverage: 12 of 18 packs fully authored, 6 not yet

Checked directly (`grep -c expected_range` against `total KPI count`, per pack):

| Pack | KPIs with `expected_range` | Total KPIs | Coverage |
|---|---|---|---|
| crm | 20 | 20 | 100% |
| hpcl_asset_mgmt | 21 | 21 | 100% |
| hpcl_aviation | 21 | 21 | 100% |
| hpcl_esg_hse | 20 | 20 | 100% |
| hpcl_finance | 20 | 20 | 100% |
| hpcl_procurement | 20 | 20 | 100% |
| hpcl_supply_chain | 20 | 20 | 100% |
| hr | 20 | 20 | 100% |
| logistics | 20 | 20 | 100% |
| manufacturing | 21 | 21 | 100% |
| marketing | 20 | 20 | 100% |
| saas | 25 | 25 | 100% |
| **hpcl_lpg** | **0** | 21 | **0%** |
| **hpcl_pipeline** | **0** | 14 | **0%** |
| **hpcl_refinery** | **0** | 23 | **0%** |
| **hpcl_retail** | **0** | 12 | **0%** |
| **hpcl_terminal** | **0** | 10 | **0%** |
| **retail** (generic) | **0** | 6 | **0%** |

The 6 gap packs are the platform's earliest-authored ones (Phase 52's first production packs,
predating the `expected_range` convention established in later authoring passes) — a content-
authoring gap, not a code defect. This is not silently patched: `resolve_range()` falls back to a
conservative, generic smell-test for `percent`-format figures from these packs (±1000%, still
catches the mission's own 8869%/1154% class of error, just with a wider net and MEDIUM rather than
HIGH severity — see `METRIC_VALIDATION_RULES.md`), and never fabricates a bound for
currency/number-format figures from them.

## Constraint resolution algorithm

```
resolve_range(metric, value_format, adapter):
    kpi = find_authored_kpi(metric, adapter)          # name match, then concept_id match
    if kpi and kpi.expected_range:
        parsed = parse_expected_range(kpi.expected_range)
        if parsed is not None:
            return parsed                              # AUTHORED — Ruleset 6
    if value_format == "percent":
        return (-1000, 1000)                           # FALLBACK smell-test — Ruleset 1
    return None                                          # no bound fabricated
```

`parse_expected_range` handles every format observed across all 18 packs' authored strings:
`"0 .. 100"`, `"-100 .. +"` (unbounded above), `">= 0"`, `"<= X"`, `"any"` (explicitly no
constraint), and unparseable prose like `"implausible vs revenue"` (also no constraint — never
guesses a number from free text).

## Extending constraints for the 6 gap packs (recommended follow-up, not done this phase)

Backfilling `expected_range`/`impossible_values` into the 6 gap packs' `kpis.json` files (mirroring
the other 12 packs' existing pattern) would bring them to the same authored-coverage level — a
knowledge-content authoring task (~20 KPI entries per pack), not a code change, and explicitly out
of scope for this phase's "no new architecture" / code-focused mandate. Tracked as v1.1 follow-up
work alongside the RC1 release's own Known Issues.

## Example bounds already authored (from the mission's own domain list)

| Domain | KPI | Authored `expected_range` |
|---|---|---|
| HR | Employee Attrition Rate | `0 .. 100` |
| HR | Employee Retention Rate | `0 .. 100` |
| Finance | Gross Margin | `0 .. 100` |
| Finance | Revenue Growth | `-100 .. +` |
| Finance | Inventory Value | `>= 0` |
| Marketing | (CTR/conversion-class KPIs) | `0 .. 100` |
| Supply Chain | (fill-rate-class KPIs) | `0 .. 100` |
| Manufacturing | OEE | `0 .. 100` |

These are read verbatim by `resolve_range()` — Phase 66B did not author or modify a single KPI
entry; it built the reader.
