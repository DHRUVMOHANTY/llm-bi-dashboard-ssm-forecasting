# Risk Coverage Report

## Before → After

| | Before | After |
|---|---|---|
| Overall | 9/179 (5.0%) | 50/179 (27.9%) |

## Root cause

`risk_engine.build_risks`/`risks_from_bundle` already accepted an explicit `lead_metric=`
override (used internally by the recommendation engine's own risk-anchoring logic since Sprint
1). The limitation was purely at the CALL SITE: `intelligence_layer/__init__.py`'s
`_safe_build_risks(bundle, **kw)` was only ever invoked once per request, implicitly scoped to
`bundle`'s single lead metric. No interface change was needed in `risk_engine` itself.

## Fix

`evidence_coverage/engine.py` calls `risk_engine.build_risks(..., lead_metric=m, ...)` once per
ranked candidate (up to cap 25), reusing the SAME six detectors (`concentration`, `forecast`,
`deceleration`, `dependency`, `volatility`, `confidence`) and the SAME materiality gate
(`severity × confidence >= _MIN_SCORE`) unchanged.

## Why coverage (27.9%) trails Forecast coverage (92.7%)

Every risk detector requires a `figure` (forecast/trend data) AND, for the structural detectors,
a `driver` — so risk coverage is architecturally capped by driver coverage (21.8%) and further
gated by the SAME materiality bar (`_MIN_SCORE`, `_SOFT_MIN_SCORE` for a positive deck) the risk
engine has always enforced. This is not a shortfall in the new candidate selection — it is the
existing, correct "no evidence → no risk" discipline (`risk_engine/engine.py`'s own stated
principle: "a flat/stable/positive business with no adverse evidence → []") now exercised over a
much larger candidate pool.

## Notable per-domain finding

Superstore's risk coverage reached 100% (7/7) despite 0% forecast coverage — because the
`confidence` risk archetype (`_confidence_risk`) can fire off a forecast attempt's OWN low-quality
signal even when the forecast itself isn't renderable ("weak evidence — sparse history / an
unreliable forecast" is itself a valid, evidenced risk). This is a genuine, evidence-backed
finding, not an artifact: Superstore's entire candidate set is now correctly flagged as
forecast-unreliable, which is more honest than the pre-sprint state (1/7, only the headline
checked at all).
