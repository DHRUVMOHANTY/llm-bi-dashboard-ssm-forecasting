"""
Phase 40 — recomputation-violation telemetry (requirement #4).

When a narrative engine is handed a finding whose magnitude/direction disagrees with the
canonical fact, it consumes the canonical value AND records a violation here. The violation is
the regression signal: it means some upstream path produced a non-canonical number for a metric
the store already resolved (e.g. the trend finding's +30.8% vs the canonical −0.3% YoY). Tests
assert this list is empty for the engines that have been migrated.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

_log = logging.getLogger(__name__)
_VIOLATIONS: list["FactViolation"] = []


@dataclass
class FactViolation:
    engine: str
    metric: str
    field: str
    attempted: float | None
    canonical: float | None

    def to_dict(self) -> dict:
        return {"engine": self.engine, "metric": self.metric, "field": self.field,
                "attempted": self.attempted, "canonical": self.canonical}


def record_violation(*, engine: str, metric: str, field: str,
                     attempted: float | None, canonical: float | None) -> "FactViolation":
    v = FactViolation(engine=engine, metric=metric, field=field,
                      attempted=attempted, canonical=canonical)
    _VIOLATIONS.append(v)
    _log.warning("Canonical-fact violation: %s tried %s=%s for %r but canonical=%s — "
                 "consumed canonical instead.", engine, field, attempted, metric, canonical)
    return v


def get_violations() -> list[FactViolation]:
    return list(_VIOLATIONS)


def drain_violations() -> list[FactViolation]:
    out = list(_VIOLATIONS)
    _VIOLATIONS.clear()
    return out


def reset_violations() -> None:
    _VIOLATIONS.clear()
