"""Suggestion engine — proactive, deterministic next steps from data + intent."""
from __future__ import annotations

from intent_engine.models import CommunicationIntent
from suggestion_engine import suggest


def _ids(intent, meta):
    return {s.id for s in suggest(intent, meta)}


def test_returns_capped_list_of_suggestions(meta):
    s = suggest(CommunicationIntent(), meta, max_n=4)
    assert isinstance(s, list) and len(s) <= 4
    for x in s:
        assert x.label and x.reason


def test_general_audience_gets_executive_nudge(meta):
    assert "make_executive" in _ids(CommunicationIntent(audience="general"), meta)


def test_executive_audience_no_executive_nudge(meta):
    assert "make_executive" not in _ids(CommunicationIntent(audience="executive"), meta)


def test_compare_dimension_suggested(meta):
    # The panel has region/product_category dimensions → a comparison suggestion exists.
    sug = suggest(CommunicationIntent(audience="executive"), meta)
    assert any(s.id == "compare_dim" for s in sug)


def test_suggestions_are_applicable(meta):
    # Every suggestion must carry an actionable patch or a prompt suffix.
    for s in suggest(CommunicationIntent(), meta):
        assert s.patch or s.prompt_suffix
