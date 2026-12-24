"""
Analyst voice — grounded, human phrasing of computed changes.

Guarantees: (1) the canonical number always survives verbatim (the fact gate depends on this),
(2) magnitude picks the verb, (3) qualifiers are grounded (rank/magnitude/severity) — never an
invented cause, (4) no robot tells ("moved", "across the analysed period").
"""
from __future__ import annotations

import re

from analyst_voice import Change, DeterministicVoiceWriter, headline, sentence


def _num_in(s: str, pct: float) -> bool:
    return f"{abs(pct):.1f}" in s


def test_number_survives_verbatim():
    for p in (17.3, -1.7, 42.0, -18.0, 0.4):
        c = Change(metric="Revenue", pct=p)
        assert _num_in(sentence(c), p)
        assert _num_in(headline(c), p)


def test_magnitude_picks_the_verb():
    assert "edged" in sentence(Change(metric="M", pct=1.2))          # tiny
    assert "rose" in sentence(Change(metric="M", pct=6.0))            # small
    assert "climbed" in sentence(Change(metric="M", pct=17.0))       # mid
    assert "surged" in sentence(Change(metric="M", pct=40.0))        # big
    assert "edged down" in sentence(Change(metric="M", pct=-1.5))    # tiny down
    assert "slipped" in sentence(Change(metric="M", pct=-5.0))       # small down
    assert "dropped" in sentence(Change(metric="M", pct=-30.0))      # big down


def test_qualifier_is_grounded_not_invented():
    # rank-0 earns "the sharpest/clearest" — grounded in rank, not a fabricated cause.
    top_pos = sentence(Change(metric="M", pct=17.0, rank=0, severity="positive"))
    assert "clearest tailwind" in top_pos
    top_neg = sentence(Change(metric="M", pct=-17.0, rank=0, severity="negative"))
    assert "sharpest move" in top_neg
    # a non-top, mid-size move gets no heroic qualifier
    plain = sentence(Change(metric="M", pct=7.0, rank=3, severity="positive"))
    assert "tailwind" not in plain and "sharpest" not in plain
    # NEVER an invented cause word
    for s in (top_pos, top_neg, plain):
        assert "because" not in s.lower() and "driven by" not in s.lower()


def test_no_robot_tells():
    for p in (17.3, -4.0, 33.0):
        s = sentence(Change(metric="Revenue", pct=p, timeframe="over the period"))
        assert "moved" not in s
        assert "across the analysed period" not in s


def test_none_change_is_flat_not_fabricated():
    s = sentence(Change(metric="Orders", pct=None))
    assert "flat" in s
    assert "%" not in s  # no fabricated magnitude


def test_writer_protocol_is_swappable():
    # A custom writer can rephrase; the default stays deterministic.
    class Loud(DeterministicVoiceWriter):
        def sentence(self, c: Change) -> str:
            return super().sentence(c).upper()
    c = Change(metric="Revenue", pct=10.0)
    assert sentence(c, Loud()) == sentence(c).upper()
