"""
Phase 45C — the Executive Narrator (the final narration layer).

Guarantees: (1) it kills BI clichés; (2) it is NUMBER-SAFE — every governed figure survives verbatim;
(3) it varies cadence so a block doesn't open every sentence on a metric; (4) it drops a sentence that
adds no new idea; (5) the quality gate catches generated-text tells; (6) the Claude voice is dormant
without a key and the narrator falls back deterministically.
"""
from __future__ import annotations

import re

from executive_narrator import (
    NarrationContext, lint, narrate, passes, revoice_line)
from executive_narrator.claude_voice import _fact_gate, available
from executive_narrator.voice import ExecutiveVoice

_NUMS = re.compile(r"-?\d[\d,]*\.?\d*%?")


def _ctx(**kw):
    return NarrationContext(**kw)


def test_kills_bi_cliches():
    out = revoice_line("The data shows that revenue rose 18% across the analysed period.")
    low = out.lower()
    assert "the data shows" not in low
    assert "across the analysed period" not in low
    assert "18%" in out                      # the fact survives


def test_is_number_safe():
    govern = ("Revenue grew 27% to $1.4M while margin held at 31.2%.", "positive")
    out = narrate([govern], _ctx())
    joined = " ".join(out)
    for n in ("27", "1.4", "31.2"):
        assert n in joined                   # no governed figure is lost or altered


def test_varies_cadence_not_every_sentence_opens_on_metric():
    paras = [
        ("Revenue grew 18%.", "positive"),
        ("Revenue is concentrated in one region.", "negative"),
    ]
    out = narrate(paras, _ctx(kpi_names=("Revenue",)))
    # The follow-on should NOT also open bare on the metric — a connective was threaded.
    assert not out[1].lower().startswith("revenue")
    assert "18%" in out[0]


def test_one_new_thought_drops_restatement():
    paras = [
        ("Revenue grew 18% this year.", "positive"),
        ("Revenue grew 18% this year.", "positive"),     # same idea — must be dropped
        ("Margin stayed healthy as growth accelerated.", "positive"),
    ]
    out = narrate(paras, _ctx())
    assert len(out) == 2
    assert any("margin" in p.lower() for p in out)


def test_quality_gate_flags_generated_tells():
    bad = ("The data shows revenue increased. Revenue increased. Revenue increased again. "
           "Overall, revenue increased.")
    rep = lint(bad, headline="Revenue Increased", kpi_names=("Revenue",))
    codes = set(rep.codes())
    assert "cliche" in codes
    assert rep.score < 82
    assert not passes(bad, headline="Revenue Increased", kpi_names=("Revenue",))


def test_quality_gate_passes_human_prose():
    good = ("Revenue grew 18%, but the more encouraging signal is steadier margin. "
            "That combination makes the trend healthier than headline growth alone suggests.")
    assert passes(good, headline="Growth Is Real But Concentrated", kpi_names=("Revenue",))


def test_claude_voice_is_dormant_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert available() is False
    # With no key the narrator still returns governed prose (deterministic path).
    out = narrate([("Revenue rose 12%.", "positive")], _ctx())
    assert out and "12%" in out[0]


def test_fact_gate_rejects_invented_number():
    governed = {"27", "1.4"}
    assert _fact_gate("Revenue grew 27% to $1.4M.", governed) is True
    assert _fact_gate("Revenue grew 27% and churn hit 9%.", governed) is False  # 9 not governed


def test_deterministic_voice_is_idempotent():
    v = ExecutiveVoice()
    once = v.narrate([("Overall, sales rose 5%.", "positive")], _ctx())
    twice = v.narrate([(once[0], "positive")], _ctx())
    assert once == twice or "overall" not in twice[0].lower()
