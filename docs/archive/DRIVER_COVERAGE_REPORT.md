# Driver Coverage Report

## Before → After

| | Before | After |
|---|---|---|
| Overall | 9/179 (5.0%) | 39/179 (21.8%) |

## Root cause

`driver_engine.build_drivers(config, ...)` always resolved `metric = _lead_metric(registry,
ranking)` internally, with no way to ask for a different metric's decomposition — the single call
site (`intelligence_layer/__init__.py::_safe_build_drivers`) was invoked once per request.

## Fix

Added an explicit `metric: str | None = None` parameter to `driver_engine.build_drivers` — when
omitted, behavior is byte-identical to every existing caller (still resolves the same lead
metric); when supplied, decomposes that metric instead. `evidence_coverage/engine.py` calls it
once per ranked candidate (cap 25).

## Live evidence: why coverage (21.8%) trails Forecast coverage (92.7%)

Retail (12 candidates) spot-checked directly against `driver_engine`'s own two gates:

| Metric | `delta_pct` (from `time_intelligence.best_time_signal`) | Materiality gate (`≥3.0%`) | Got a driver? |
|---|---|---|---|
| Revenue | -5.02% | pass | Yes |
| Marketing Spend | 21.48% | pass | Yes |
| Sales Volume Liters | -4.61% | pass | Yes |
| Record Count | 3.33% | pass | Yes |
| Customer Satisfaction | 5.88% | pass | **No** |
| Station Downtime | -12.27% | pass | **No** |
| Anomaly Flag | -9.77% | pass | **No** |
| Digital Payment Share | -5.99% | pass | **No** |
| Gross Margin | 7.58% | pass | **No** |
| Average Value per Unit | -0.43% | fail (flat) | No |
| Realisation Per Litre | -0.16% | fail (flat) | No |
| Station Uptime | -0.10% | fail (flat) | No |

8 of 12 candidates clear the materiality gate, but only 4 produce an actual driver — the other 4
fail the SECOND gate: `_consistent(dim_total, ref_delta)`, which requires at least one of the
model's first 3 candidate dimensions to decompose to a total that agrees (sign + magnitude, within
tolerance) with the metric's own delta. When no dimension decomposes consistently (a fan-trap risk
— see Phase 22/30.5's own "never contradict" policy) AND no volume/rate companion measure exists
for that metric, `build_drivers` correctly returns `[]`. This is the SAME gate that already
protected the single headline metric from a misleading driver story; it now legitimately blocks
~half of the newly-attempted candidates too.

**Root cause category: driver engine limitation (dimension-consistency gate), confirmed via live
per-candidate trace — not a bug, not fabricatable, and not this sprint's to loosen** (loosening
the consistency tolerance is a correctness-risk change to the driver engine itself, out of this
sprint's "expand coverage, don't change engine behavior" scope).
