"""
Lightweight runtime instrumentation — timing for the interaction path.

Deliberately not a metrics framework: a context manager that logs a duration and
keeps a small in-memory ring buffer so the /query endpoint can return per-call
timings (recompute / narrative) and a dev health view can read recent traces.

These are observations, not assertions — timing thresholds are environment-dependent
and must never gate the test suite.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)

_RING_MAX = 200
_TRACE: list[dict[str, Any]] = []


@contextmanager
def timed(label: str, sink: dict[str, float] | None = None):
    """Measure the wrapped block in ms; log it, record it, optionally write to `sink`."""
    t0 = time.perf_counter()
    try:
        yield
    finally:
        ms = round((time.perf_counter() - t0) * 1000, 2)
        logger.info("[timing] %s %.2fms", label, ms)
        _TRACE.append({"label": label, "ms": ms, "t": time.time()})
        if len(_TRACE) > _RING_MAX:
            del _TRACE[:-_RING_MAX]
        if sink is not None:
            sink[label] = ms


def recent_timings(limit: int = 50) -> list[dict[str, Any]]:
    """Most recent timing records (for a dev runtime-health view)."""
    return list(_TRACE[-limit:])


def clear_timings() -> None:
    _TRACE.clear()
