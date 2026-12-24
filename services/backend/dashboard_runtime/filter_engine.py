"""
Filter engine — applies the unified interaction state to the raw DataFrame.

The interaction state is a single `{field: value}` map that funnels BOTH sources
of interaction into one place:
  • FilterBar controls  — fields that have a generated filter spec.
  • Chart cross-filters — ad-hoc selections on ANY dimension a chart exposes.

Because a cross-filter can target a column the FilterBar never surfaced, the engine
does not require a spec: when a field has no spec it infers the operation from the
value shape + column dtype. Value shapes:
  "North"                       → equality      (dropdown / cross-filter click)
  ["North", "South"]            → membership    (multiselect)
  {"start": ..., "end": ...}    → date range
  {"min": ..., "max": ...}      → numeric range (slider)
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def _infer_type(value: Any) -> str:
    """Infer the filter operation from an ad-hoc value's shape."""
    if isinstance(value, dict):
        if "min" in value or "max" in value:
            return "slider"
        if "start" in value or "end" in value:
            return "date_range"
        return "dropdown"
    if isinstance(value, (list, tuple, set)):
        return "multiselect"
    return "dropdown"


def apply_filters(
    df: pd.DataFrame,
    filter_specs: list[dict[str, Any]],
    filter_state: dict[str, Any],
) -> pd.DataFrame:
    """Return the subset of df selected by the active interaction state.

    `filter_specs` are the dashboard's generated filter definitions; `filter_state`
    maps field → chosen value and may include ad-hoc cross-filter fields not present
    in the specs. Empty / "All" / unknown-column values are no-ops, so an empty
    state returns df unchanged.
    """
    out = df

    for field, value in (filter_state or {}).items():
        if value is None or field not in out.columns:
            continue
        # The VALUE shape determines the operation, not the generated spec type.
        # A 'dropdown' field can receive a list (a 'compare'/multi cross-filter) — that
        # must be treated as membership, never string-equality against a stringified list.
        ftype = _infer_type(value)

        try:
            if ftype == "date_range" and isinstance(value, dict):
                dates = pd.to_datetime(out[field], errors="coerce")
                mask = pd.Series(True, index=out.index)
                if value.get("start"):
                    mask &= dates >= pd.to_datetime(value["start"])
                if value.get("end"):
                    mask &= dates <= pd.to_datetime(value["end"])
                out = out[mask]

            elif ftype == "slider" and isinstance(value, dict):
                nums = pd.to_numeric(out[field], errors="coerce")
                mask = pd.Series(True, index=out.index)
                if value.get("min") is not None:
                    mask &= nums >= float(value["min"])
                if value.get("max") is not None:
                    mask &= nums <= float(value["max"])
                out = out[mask]

            elif ftype == "multiselect":
                if not value:
                    continue
                wanted = {str(v) for v in value}
                out = out[out[field].astype(str).isin(wanted)]

            else:  # dropdown / equality (FilterBar select or chart cross-filter)
                if value in (None, "", "All"):
                    continue
                out = out[out[field].astype(str) == str(value)]

        except Exception as exc:
            logger.warning("Filter on %s (%s) failed — skipping: %s", field, ftype, exc)

    return out
