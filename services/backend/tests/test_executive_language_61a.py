"""
Phase 61A — Executive Language Engine tests.

Phase 61A extends the existing Phase 45C `executive_narrator/` (it does NOT add a parallel
engine). These tests pin the two guarantees that matter: the elevation pass lifts register
while preserving every governed fact, and it is safe to run on any surface (idempotent,
number-safe, no fabricated content).
"""
import re

import pytest

from executive_narrator import elevate, revoice_line, NarrationContext, lint

_NUM = re.compile(r"-?\d[\d,]*\.?\d*%?")


def _nums(s: str) -> list[str]:
    return _NUM.findall(s)


# ── elevation: register lift ─────────────────────────────────────────────────

@pytest.mark.parametrize("plain,expected_word", [
    ("In order to grow the base, we act.", "To"),
    ("Revenue rose due to the fact that demand held.", "because"),
    ("A large number of accounts renewed.", "many"),
    ("Margins got worse this period.", "deteriorated"),
    ("Order volume went up sharply.", "rose"),
])
def test_elevation_lifts_register(plain, expected_word):
    out = elevate(plain)
    assert expected_word.lower() in out.lower()


# ── number & entity safety ───────────────────────────────────────────────────

def test_numbers_preserved_verbatim():
    src = ("Western Europe accounts for 31% of Revenue ($137,927,994 of $448,386,633); "
           "in order to close the gap, act now.")
    out = elevate(src)
    assert _nums(src) == _nums(out)
    # the concision edit still applied
    assert "in order to" not in out.lower()
    assert "$137,927,994" in out and "$448,386,633" in out and "31%" in out


def test_entity_substrings_not_touched():
    # 'many' must not be created inside 'Germany'; 'to' inside words untouched.
    src = "Germany and the majority of regions held flat."
    out = elevate(src)
    assert "Germany" in out
    assert "most regions" in out  # 'the majority of' -> 'most'


# ── idempotency ──────────────────────────────────────────────────────────────

def test_elevation_is_idempotent():
    src = "In order to make a decision, look into a number of options."
    once = elevate(src)
    twice = elevate(once)
    assert once == twice


def test_revoice_line_idempotent_and_number_safe():
    src = "The data shows Revenue rose 31% due to the fact that demand held at $448,386,633."
    ctx = NarrationContext()
    once = revoice_line(src, ctx)
    assert _nums(src) == _nums(once)
    assert revoice_line(once, ctx) == once
    # a cliché removed AND a verbose phrase tightened
    assert "the data shows" not in once.lower()
    assert "due to the fact that" not in once.lower()


# ── no fabrication: elevation never lengthens meaning ────────────────────────

def test_elevation_adds_no_new_content_words():
    # every alphabetic word in the output must trace to the input or be an approved synonym.
    src = "In order to grow, make sure the plan is funded."
    out = elevate(src).lower()
    # approved synonyms that may appear
    allowed_new = {"to", "ensure"}
    src_words = set(re.findall(r"[a-z]+", src.lower()))
    out_words = set(re.findall(r"[a-z]+", out))
    new = out_words - src_words - allowed_new
    assert not new, f"elevation introduced unexpected words: {new}"


def test_empty_and_whitespace_safe():
    assert elevate("") == ""
    assert elevate("   ") == "   "
    assert revoice_line("", NarrationContext()) == ""


# ── quality: elevation should not reduce the narration score ─────────────────

def test_elevation_does_not_lower_quality_score():
    src = "The data shows that in order to win, revenue went up."
    before = lint(src).score
    after = lint(revoice_line(src, NarrationContext())).score
    assert after >= before
