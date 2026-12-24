"""
Phase 37.5 — Evidence Graph & Traceability acceptance tests.

The graph must make the decision auditable: every recommendation linked to evidence, every
confidence score linked to its sources, a working challenge mode, and an honest refusal to build
a chain when there is no evidence. Pure traceability over duck-typed fakes (no DB).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from decision_intelligence import build_decision_package
from evidence_graph import (
    build_evidence_graph, score_traceability, explain_decision, confidence_traceability,
    evidence_items, evidence_graph_block, inject_dashboard, inject_memo, inject_presentation,
)


@dataclass
class FakeDecision:
    option_a: str; option_b: str; chosen: str; reason: str
    supporting: list = field(default_factory=list)


@dataclass
class FakeAuthority:
    archetype: str; headline: str; executive_position: str
    decision: FakeDecision; confidence: float = 0.7


@dataclass
class FakeStasis:
    is_stasis: bool = True; periods: int = 5
    headline: str = "Revenue has been effectively flat for five years."
    confidence: float = 0.7


@dataclass
class FakeMember:
    member: str; current: float


@dataclass
class FakeAttribution:
    dimension: str; net_delta: float
    members: list = field(default_factory=list); stability: str = "below_noise"


@dataclass
class FakeOpportunity:
    kind: str; entity: str; dimension: str; evidence: str; confidence: float


@dataclass
class FakeRC:
    metric: str = "Revenue"; stasis: object = None; chain: object = None
    attributions: list = field(default_factory=list); opportunities: list = field(default_factory=list)


@dataclass
class FakeBundle:
    figures: object = None; forecasts: dict = field(default_factory=dict)
    risks: list = field(default_factory=list); model: object = None; catalog: object = None
    recommendations_v2: list = field(default_factory=list)


def _stagnation():
    auth = FakeAuthority(
        archetype="strategic_stagnation",
        headline="The Business Is Standing Still",
        executive_position="Revenue has remained effectively flat for five years.",
        decision=FakeDecision("Build a new growth engine", "Continue optimising the existing base",
                              "A", "No organic growth signal exists.", ["largest base USA"]))
    rc = FakeRC(stasis=FakeStasis(),
                attributions=[FakeAttribution("Country", 1000.0, members=[
                    FakeMember("United Kingdom", 290.0), FakeMember("USA", 1000.0)])],
                opportunities=[FakeOpportunity("fastest_growing", "United Kingdom", "Country",
                                               "United Kingdom grew 190% on a material base.", 0.78)])
    pkg = build_decision_package(authority=auth, rc=rc, bundle=FakeBundle())
    graph = build_evidence_graph(pkg=pkg, rc=rc, authority=auth, bundle=FakeBundle())
    return pkg, rc, auth, graph


# ── 37.5.13 A — Chinook-shaped evidence chain ───────────────────────────────────────

def test_acceptance_a_evidence_chain():
    _, _, _, g = _stagnation()
    titles = " ".join(n.title for n in g.nodes).lower()
    assert "flat" in titles
    assert "no durable growth engine" in titles
    assert "united kingdom" in titles
    # the spine is ordered finding → … → decision
    order = g.chain.ordered()
    assert g.chain.finding and g.chain.decision
    assert order[-1] == "decision"


# ── 37.5.13 B — every recommendation linked to evidence ─────────────────────────────

def test_acceptance_b_recommendation_linked():
    _, _, _, g = _stagnation()
    rec = g.recommendation_node()
    assert rec is not None
    assert g.evidence_count() >= 3                       # ≥3 distinct supporting signals
    assert g.supporting_nodes(rec.id)


# ── 37.5.13 C — confidence linked to its four sources ───────────────────────────────

def test_acceptance_c_confidence_sources():
    pkg, _, _, g = _stagnation()
    ct = confidence_traceability(pkg)
    assert ct["available"] and len(ct["sources"]) == 4
    labels = {s["source"] for s in ct["sources"]}
    assert {"Forecast Confidence", "Entity Confidence", "Risk Confidence",
            "Opportunity Confidence"} == labels
    # graph carries the confidence machinery too
    assert g.nodes_of("confidence") and len(g.nodes_of("confidence_source")) == 4


# ── 37.5.13 D — decision challenge mode ─────────────────────────────────────────────

def test_acceptance_d_challenge_mode():
    pkg, _, _, g = _stagnation()
    ex = explain_decision(pkg, g)
    assert "growth engine" in ex["whyThis"].lower()
    assert "optimis" in ex["whyNotAlternative"].lower()
    assert ex["whatWouldChange"] and isinstance(ex["whatWouldChange"], list)


# ── 37.5.13 E / F — surface injection (slide + memo section) ────────────────────────

def test_acceptance_e_f_surfaces():
    pkg, _, _, g = _stagnation()
    block = evidence_graph_block(g, pkg=pkg)

    # E — decision evidence slide immediately before the decision recommendation slide
    pres = {"slides": [
        {"type": "hero", "title": "H"},
        {"id": "slide_leadership_decision", "type": "decisionRecommendation", "title": "The Decision"},
        {"type": "summary", "title": "Key Takeaways"}]}
    inject_presentation(pres, g, block)
    ids = [s.get("id") or s["type"] for s in pres["slides"]]
    di = ids.index("slide_decision_evidence")
    assert pres["slides"][di + 1]["id"] == "slide_leadership_decision"

    # F — memo Supporting Evidence section, numbered, prose-free
    memo = {"sections": [{"title": "Decision Required", "paragraphs": ["..."]}]}
    inject_memo(memo, g, block)
    sec = next(s for s in memo["sections"] if "supporting evidence" in s["title"].lower())
    assert sec["paragraphs"][0].startswith("1.")
    assert len(sec["paragraphs"]) >= 3

    # dashboard card gains an evidence count
    dash = {"leadershipDecision": {"recommendedAction": pkg.recommended_action}}
    inject_dashboard(dash, g, block)
    assert dash["leadershipDecision"]["evidenceCount"] >= 3
    assert dash["evidenceGraph"]["traceability"]["overall"] > 0


# ── 37.5.13 G — traceability score > 90 ─────────────────────────────────────────────

def test_acceptance_g_traceability_over_90():
    pkg, _, _, g = _stagnation()
    score = score_traceability(g, pkg)
    assert score.overall > 90


# ── 37.5.12 — honesty: no evidence → no fabricated chain ────────────────────────────

def test_honesty_insufficient_no_chain():
    pkg = build_decision_package(authority=None, rc=FakeRC(), bundle=FakeBundle())
    g = build_evidence_graph(pkg=pkg, rc=FakeRC(), bundle=FakeBundle())
    assert not g.sufficient
    assert g.note == "Insufficient evidence available."
    assert g.recommendation_node() is None
    assert evidence_items(g) == []
    assert explain_decision(pkg, g)["whyThis"] == "Insufficient evidence available."
    assert score_traceability(g, pkg).overall == 0


# ── 37.5.12 — honesty: missing confidence → no fabrication ──────────────────────────

def test_honesty_confidence_unavailable():
    @dataclass
    class NoConfPkg:
        sufficient: bool = True
        decision_confidence: object = None
    ct = confidence_traceability(NoConfPkg())
    assert not ct["available"] and ct["note"] == "Confidence source unavailable."
