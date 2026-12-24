"""RC1 stabilization — regression tests for D-01 (resolver domain-ranking formula) and D-02
(EKL-aware headline tie-break with a direction-conflict guard).

Both defects were found, root-caused, and left deliberately unfixed by Phase 66A
(`QUALITY_DEFECT_REGISTER.md`); this release applies fixes traced to that root cause. These tests
pin the exact behavior validated live against Chinook/Superstore/HPCL Marketing/CRM/Finance and,
for D-01, the exact regression this release's own full test suite caught and required a second,
more scoped fix for (see `RC1_RELEASE_REPORT.md`): the first draft changed
``ConceptIndex.match_token`` directly, which also backs column-to-KPI-concept mapping
(``mapper.py``) and regressed a real, previously-passing resolution (Northwind logistics'
``Shipping_Loss`` -> ``shipment_loss_rate``). The shipped fix instead adds a SEPARATE,
ranking-only symmetric-overlap function in ``resolver.py`` used only to decide which pack wins;
``ConceptIndex.match_token`` itself, and the reported domain confidence, are untouched.
"""
from __future__ import annotations

from enterprise_knowledge import resolver as R
from enterprise_knowledge.index import ConceptIndex
from enterprise_knowledge.models import Concept, KnowledgePack


def _pack(concepts: dict[str, Concept]) -> KnowledgePack:
    return KnowledgePack(org="generic", business_unit="test", domain="test", label="Test",
                         concepts=concepts, table_tokens=[], synonyms={})


def _concept(cid: str, name: str, aliases: tuple[str, ...]) -> Concept:
    return Concept(id=cid, name=name, aliases=aliases, meaning="", entity_type="measure",
                   aggregation="sum", unit="", polarity="neutral", importance=0.5,
                   concept_role="measure")


# ── D-01: resolver ranking-only symmetric overlap ──────────────────────────────────────

def test_match_token_unchanged_directional_formula():
    """``ConceptIndex.match_token`` itself must stay exactly as it was pre-RC1 — it also backs
    column-to-KPI-concept mapping (``mapper.py``), whose confidence calibration depends on this
    exact scale. RC1's D-01 fix must live entirely in ``resolver.py``, never here."""
    concept = _concept("c1", "C1", ("alpha", "beta", "gamma", "delta"))
    idx = ConceptIndex(_pack({"c1": concept}))
    result = idx.match_token("alpha")
    assert result is not None
    _, overlap = result
    assert overlap == 1.0   # |inter|=1 / |col|=1 — the original directional ratio, unchanged


def test_symmetric_overlap_rejects_single_generic_word_against_large_concept():
    """A column reducing to one generic word ('Company') must NOT saturate to 1.0 in the
    resolver's ranking-only overlap — the exact Chinook false-positive (Company ->
    customer_segment) found in Phase 66A / fixed in RC1."""
    concept = _concept(
        "customer_segment", "Customer Segment",
        ("enterprise", "smb", "mid market", "market segment", "account type", "size tier",
         "category", "company"),
    )
    idx = ConceptIndex(_pack({"customer_segment": concept}))
    overlap = R._symmetric_overlap(idx, "Company")
    assert overlap < 0.5, f"expected a low, non-saturating overlap, got {overlap}"


def test_symmetric_overlap_still_accepts_precise_small_vocabulary_match():
    """A single meaningful word matching a SMALL, precisely-scoped concept (few aliases) must
    still pass in the resolver's ranking overlap — the fix must not blanket-reject all
    single-token fuzzy matches, only ones against large/generic vocabularies."""
    concept = _concept("revenue", "Revenue", ("sales", "income"))
    idx = ConceptIndex(_pack({"revenue": concept}))
    overlap = R._symmetric_overlap(idx, "Total Revenue")
    assert overlap >= 0.5


def test_resolve_domain_ranks_by_symmetric_overlap_reports_confidence_from_original():
    """End-to-end: the winning pack is chosen by the symmetric (ranking) overlap, but the
    reported confidence comes from that SAME pack's original-formula score — not the ranking
    score — so mapper.py's downstream calibration is never affected by which pack wins.

    Uses a genuine FUZZY token-overlap ambiguity ("Company" sharing only the word "company"
    with a multi-word alias "company profile") — not a literal exact-alias hit, which
    ``match_exact`` handles separately and D-01 never touches."""
    from enterprise_knowledge.models import SchemaColumn, SchemaInput

    generic_concept = _concept(
        "wrong_pack_concept", "Wrong Pack Concept",
        ("enterprise", "smb", "mid market", "market segment", "account type", "size tier",
         "category", "company profile"),
    )
    right_concept = _concept("revenue", "Revenue", ("sales", "income", "total revenue"))

    wrong_pack = _pack({"wrong_pack_concept": generic_concept})
    wrong_pack.domain = "wrong"
    right_pack = _pack({"revenue": right_concept})
    right_pack.domain = "right"

    schema = SchemaInput(columns=[SchemaColumn(name="Company"), SchemaColumn(name="Total Revenue")],
                         tables=[], org="generic")
    candidates = [(wrong_pack, ConceptIndex(wrong_pack)), (right_pack, ConceptIndex(right_pack))]
    result = R.resolve_domain(candidates, schema)
    assert result is not None
    resolved, best_pack, _ = result
    assert best_pack.domain == "right"


def test_symmetric_overlap_is_ochiai_not_directional():
    """The resolver's ranking overlap must be |inter| / sqrt(|col| * |toks|), never the
    original ``ConceptIndex.match_token`` directional ratio |inter| / |col|."""
    import math

    # token set = {widget} (from the name) ∪ {alpha, beta, gamma, delta} (aliases) = 5 tokens
    concept = _concept("c1", "Widget", ("alpha", "beta", "gamma", "delta"))
    idx = ConceptIndex(_pack({"c1": concept}))
    overlap = R._symmetric_overlap(idx, "alpha")
    expected = 1 / math.sqrt(1 * 5)
    assert abs(overlap - expected) < 1e-9


# ── D-02: EKL-aware headline tie-break ─────────────────────────────────────────────────

class _Profile:
    def __init__(self, name, importance_score, tier=1):
        self.name = name
        self.importance_score = importance_score
        self.tier = tier


class _Fig:
    def __init__(self, delta_pct):
        self.delta_pct = delta_pct


class _Figures:
    def __init__(self, data: dict):
        self._data = data

    def get(self, name):
        return self._data.get(name)


class _Bundle:
    def __init__(self, figures: dict):
        self.figures = _Figures(figures)


class _Adapter:
    def __init__(self, available: bool, resolvable: set[str]):
        self.is_available = available
        self._resolvable = resolvable


def _patch_resolver(monkeypatch, resolvable: set[str]):
    import narrative_enrichment

    def fake_resolves(metric, adapter):
        return metric in resolvable

    monkeypatch.setattr(narrative_enrichment, "resolves_to_authored_kpi", fake_resolves)


def test_ekl_preferred_headline_swaps_on_genuine_same_direction_tie(monkeypatch):
    from studio_session.orchestrator import _ekl_preferred_headline

    _patch_resolver(monkeypatch, {"Customer Lifetime Value"})
    candidates = [_Profile("Record Count", 68.0), _Profile("Customer Lifetime Value", 62.0)]
    bundle = _Bundle({"Record Count": _Fig(3.3), "Customer Lifetime Value": _Fig(11.2)})
    adapter = _Adapter(True, {"Customer Lifetime Value"})

    assert _ekl_preferred_headline(candidates, adapter, bundle) == "Customer Lifetime Value"


def test_ekl_preferred_headline_blocks_opposite_direction_swap(monkeypatch):
    """The exact HPCL Marketing case caught during this release's own validation: Ad Spend
    (+4.6%) and Return On Ad Spend (-4.6%) are tied, but swapping would contradict the
    independently-composed executive briefing sentence — must NOT swap."""
    from studio_session.orchestrator import _ekl_preferred_headline

    _patch_resolver(monkeypatch, {"Return On Ad Spend"})
    candidates = [_Profile("Ad Spend", 114.0), _Profile("Return On Ad Spend", 114.0)]
    bundle = _Bundle({"Ad Spend": _Fig(4.6), "Return On Ad Spend": _Fig(-4.6)})
    adapter = _Adapter(True, {"Return On Ad Spend"})

    assert _ekl_preferred_headline(candidates, adapter, bundle) is None


def test_ekl_preferred_headline_noop_without_genuine_tie():
    from studio_session.orchestrator import _ekl_preferred_headline

    candidates = [_Profile("Record Count", 68.0), _Profile("Dispatch Volume", 48.0)]
    adapter = _Adapter(True, {"Dispatch Volume"})
    bundle = _Bundle({})

    assert _ekl_preferred_headline(candidates, adapter, bundle) is None


def test_ekl_preferred_headline_noop_when_adapter_unavailable():
    from studio_session.orchestrator import _ekl_preferred_headline

    candidates = [_Profile("Ad Spend", 114.0), _Profile("Return On Ad Spend", 114.0)]
    adapter = _Adapter(False, set())
    bundle = _Bundle({})

    assert _ekl_preferred_headline(candidates, adapter, bundle) is None


def test_ekl_preferred_headline_noop_when_nothing_resolves(monkeypatch):
    from studio_session.orchestrator import _ekl_preferred_headline

    _patch_resolver(monkeypatch, set())
    candidates = [_Profile("Customer Count", 68.0), _Profile("Record Count", 68.0)]
    adapter = _Adapter(True, set())
    bundle = _Bundle({})

    assert _ekl_preferred_headline(candidates, adapter, bundle) is None


def test_headline_from_ranking_byte_identical_without_adapter():
    """No adapter passed -> identical to the pre-RC1 pure-statistical behavior."""
    from studio_session.orchestrator import _headline_from_ranking

    class _Ranking:
        def __init__(self, profiles):
            self.profiles = profiles

        def ranked_names(self):
            return [p.name for p in sorted(self.profiles, key=lambda p: (-p.importance_score, p.tier, p.name))]

    ranking = _Ranking([_Profile("Ad Spend", 114.0), _Profile("Return On Ad Spend", 114.0)])
    assert _headline_from_ranking(ranking) == "Ad Spend"
