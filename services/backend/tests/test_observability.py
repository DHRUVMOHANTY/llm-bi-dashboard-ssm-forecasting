"""Timing instrumentation — records durations without gating on thresholds."""
import time

from observability import clear_timings, recent_timings, timed


def test_timed_records_into_sink():
    sink = {}
    with timed("unit_work", sink):
        time.sleep(0.001)
    assert "unit_work" in sink
    assert sink["unit_work"] >= 0.0


def test_recent_timings_accumulates():
    clear_timings()
    with timed("a"):
        pass
    with timed("b"):
        pass
    labels = [t["label"] for t in recent_timings()]
    assert "a" in labels and "b" in labels


def test_timed_records_even_on_exception():
    clear_timings()
    try:
        with timed("boom"):
            raise ValueError("x")
    except ValueError:
        pass
    assert any(t["label"] == "boom" for t in recent_timings())
