"""
v1.1 Task 4 — backfill expected_range (+ the fields that travel with it: expected_units,
impossible_values, missing_value_rule, anomaly_rule) for the 6 packs Phase 66B's own audit found
with 0% coverage: hpcl_lpg, hpcl_pipeline, hpcl_refinery, hpcl_retail, hpcl_terminal, retail.

Idempotent: only adds the field to a KPI entry that doesn't already have it (safe to re-run).
Derives the range from the KPI's own already-authored ``format``/``direction`` fields — the same
signal ``business_plausibility.constraints.resolve_range`` already reads — never a second,
disconnected convention. One deliberate exception: ``flash_point`` (hpcl_refinery) is a physical
property that can be genuinely negative for some fuel grades — rather than assert an unverified
numeric floor, it's marked ``"any"`` (Ruleset 1's own documented "no bound fabricated" behavior for
concepts with no safely inferable constraint).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "knowledge" / "organizations" / "generic"

GAP_PACKS = ["hpcl_lpg", "hpcl_pipeline", "hpcl_refinery", "hpcl_retail", "hpcl_terminal", "retail"]

# id -> (expected_units, expected_range) overrides for entries that need a unit/range different
# from the blanket format-based default below (physical semantics, not a blind format rule).
_OVERRIDES: dict[str, tuple[str, str]] = {
    "flash_point": ("celsius", "any"),
}

# id -> expected_units override (range still derived from format normally).
_UNIT_HINTS: dict[str, str] = {
    "station_downtime": "minutes", "pipeline_downtime": "hours", "repair_time": "hours",
    "cylinder_turnaround_time": "hours", "delivery_time": "hours", "downtime": "hours",
    "avg_dwell": "minutes", "turnaround": "minutes", "driver_wait": "minutes",
    "mtbf": "hours", "mttr": "hours", "turnaround_duration": "hours",
    "sales_volume": "litres", "plant_throughput": "count", "dispatch_volume": "count",
    "sulfur_content": "ppm", "octane": "index", "pressure": "bar", "inventory": "count",
    "congestion": "index", "load_efficiency": "percent_equivalent",
}


def _range_for(fmt: str, kid: str) -> tuple[str, str, str]:
    """(expected_units, expected_range, impossible_values) for a format, absent an override."""
    if kid in _OVERRIDES:
        units, rng = _OVERRIDES[kid]
        return units, rng, "none defined"
    if fmt == "percent":
        return "percent", "0 .. 100", "< 0 or > 100"
    if fmt == "currency":
        return "currency", ">= 0", "negative"
    # "number" and anything else observed in these 6 packs is a non-negative physical quantity
    # (count, volume, duration, consumption, loss, index) — verified by direct inspection of all
    # 85 KPI names/directions across the 6 packs before writing this default.
    return _UNIT_HINTS.get(kid, "count"), ">= 0", "negative"


def _missing_rule_for(fmt: str) -> str:
    return "exclude" if fmt == "percent" else "0 if none"


def _anomaly_rule_for(fmt: str, expected_range: str) -> str:
    if fmt == "percent":
        return "value outside 0-100 indicates a data or calculation error"
    if expected_range == "any":
        return "an implausible jump with no corresponding process change is a data quality flag"
    return "a negative value indicates a data or sign error"


def backfill_pack(pack: str) -> int:
    path = ROOT / pack / "kpis.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    changed = 0
    for kpi in data.get("kpis", []):
        if kpi.get("expected_range"):
            continue
        fmt = kpi.get("format", "number")
        units, rng, impossible = _range_for(fmt, kpi["id"])
        kpi["expected_units"] = units
        kpi["expected_range"] = rng
        kpi["impossible_values"] = impossible
        kpi.setdefault("missing_value_rule", _missing_rule_for(fmt))
        kpi.setdefault("anomaly_rule", _anomaly_rule_for(fmt, rng))
        changed += 1
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed


def main() -> None:
    total = 0
    for pack in GAP_PACKS:
        n = backfill_pack(pack)
        print(f"{pack}: backfilled {n} KPIs")
        total += n
    print(f"\nTotal: {total} KPI entries backfilled across {len(GAP_PACKS)} packs")


if __name__ == "__main__":
    main()
