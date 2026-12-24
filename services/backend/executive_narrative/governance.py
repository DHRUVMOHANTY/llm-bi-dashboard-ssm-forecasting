"""
Phase 36.3 / 36.4 / 36.8 — Surface synchronization + narrative consistency audit.

`apply_narrative_authority` stamps the ONE canonical narrative onto the dashboard,
presentation and memo schemas — headline, archetype (new + legacy), executive position and
canonical decision — so an executive reading any surface sees the same business story.

`audit_narrative` re-reads the stamped schemas and scores cross-surface narrative
consistency (36.4). Because the same authority is stamped on every surface, a correctly
governed package scores 100; the audit exists to catch a surface that slipped the gate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .narrative_authority import NarrativeAuthority


# ── application (36.3 / 36.8) ──────────────────────────────────────────────────────

def _reconcile_posture_metadata(schema: dict, legacy_archetype: str) -> None:
    """Phase 51E — point legacy posture METADATA at the ONE governed archetype.

    The Phase-28 ``consistency`` fingerprint and the presentation ``narrativeArc.title`` are
    stamped earlier (verify_consistency / presentation_builder) from ``bundle.archetype_id``,
    which can differ from the governed posture — e.g. a bundle 'growth_story' or 'risk_alert'
    sitting under a governed 'steady_state' plateau. Neither is executive wording rendered to the
    user (the arc is backend-only; the consistency block is a metadata fingerprint whose stated
    purpose is "the realigned shared story"), so re-pointing them removes metadata drift only —
    no business logic, scoring, or governance decision changes. The label reuses the SAME
    archetype→title map the narrative arc uses (no second source of truth)."""
    try:
        from enterprise_narrative.narrative_arc import _ARCHETYPE_TITLES
        title = _ARCHETYPE_TITLES.get(legacy_archetype)
    except Exception:
        title = None
    cons = schema.get("consistency")
    if isinstance(cons, dict):
        cons["archetype"] = legacy_archetype
        if title:
            cons["narrative"] = title
    arc = schema.get("narrativeArc")
    if isinstance(arc, dict) and title:
        arc["title"] = title


def _stamp_common(schema: dict, auth: NarrativeAuthority) -> None:
    schema["narrativeAuthority"] = auth.to_dict()
    schema["archetype"] = auth.legacy_archetype       # keep legacy renderers working
    schema["canonicalDecision"] = auth.decision.to_dict()
    schema["headline"] = auth.headline
    _reconcile_posture_metadata(schema, auth.legacy_archetype)


def apply_to_dashboard(schema: dict, auth: NarrativeAuthority) -> list[str]:
    if not schema:
        return []
    _stamp_common(schema, auth)
    es = schema.get("executiveSummary")
    if isinstance(es, dict):
        es["headline"] = auth.headline
        # lead the summary with the canonical position, keep any existing detail after it
        prior = str(es.get("summary", "")).strip()
        es["summary"] = (auth.executive_position
                         + ((" " + prior) if prior and auth.headline.lower() not in prior.lower() else ""))
    return [f"dashboard ← '{auth.headline}' / {auth.archetype}"]


def apply_to_presentation(schema: dict, auth: NarrativeAuthority) -> list[str]:
    if not schema:
        return []
    _stamp_common(schema, auth)
    slides = schema.get("slides")
    if isinstance(slides, list) and slides and isinstance(slides[0], dict) \
            and slides[0].get("type") == "hero":
        slides[0]["subtitle"] = auth.headline
        slides[0]["narrativeHeadline"] = auth.headline
    return [f"presentation hero ← '{auth.headline}' / {auth.archetype}"]


def apply_to_memo(schema: dict, auth: NarrativeAuthority) -> list[str]:
    if not schema:
        return []
    _stamp_common(schema, auth)
    schema["title"] = auth.headline                   # was "A Mixed Picture" etc.
    if not str(schema.get("summary", "")).strip():
        schema["summary"] = auth.executive_position
    return [f"memo title ← '{auth.headline}' / {auth.archetype}"]


def apply_narrative_authority(by_kind: dict[str, dict], auth: NarrativeAuthority) -> dict[str, list[str]]:
    """Stamp the canonical narrative on every surface present. `by_kind` maps
    dashboard/presentation/memo → schema dict."""
    changes: dict[str, list[str]] = {}
    if by_kind.get("dashboard"):
        changes["dashboard"] = apply_to_dashboard(by_kind["dashboard"], auth)
    if by_kind.get("presentation"):
        changes["presentation"] = apply_to_presentation(by_kind["presentation"], auth)
    if by_kind.get("memo"):
        changes["memo"] = apply_to_memo(by_kind["memo"], auth)
    return changes


# ── audit (36.4) ───────────────────────────────────────────────────────────────────

@dataclass
class NarrativeConsistencyReport:
    archetype_consistent: bool
    headline_consistent: bool
    decision_consistent: bool
    root_cause_consistent: bool
    narrative_consistency_score: int
    surfaces: int
    detail: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.narrative_consistency_score >= 95

    def to_dict(self) -> dict:
        return {
            "archetype_consistent": self.archetype_consistent,
            "headline_consistent": self.headline_consistent,
            "decision_consistent": self.decision_consistent,
            "root_cause_consistent": self.root_cause_consistent,
            "narrative_consistency_score": self.narrative_consistency_score,
            "surfaces": self.surfaces, "passed": self.passed, "detail": self.detail,
        }


def _collect(by_kind, path):
    vals = []
    for kind, schema in by_kind.items():
        if not schema:
            continue
        na = schema.get("narrativeAuthority") or {}
        cur = na
        for p in path:
            cur = cur.get(p) if isinstance(cur, dict) else None
        vals.append((kind, cur))
    return vals


def audit_narrative(by_kind: dict[str, dict]) -> NarrativeConsistencyReport:
    present = {k: v for k, v in by_kind.items() if v}
    n = len(present)
    detail: list[str] = []

    def consistent(path, label) -> bool:
        vals = _collect(present, path)
        uniq = {v for _, v in vals if v is not None}
        ok = len(uniq) <= 1
        if not ok:
            detail.append(f"{label} diverges: " + ", ".join(f"{k}={v}" for k, v in vals))
        return ok

    arche = consistent(["archetype"], "archetype")
    head = consistent(["headline"], "headline")
    dec = consistent(["decision", "chosen"], "decision")
    root = consistent(["rootCauseSummary"], "root cause")

    penalty = sum(0 if ok else 1 for ok in (arche, head, dec, root)) * 25
    score = max(0, 100 - penalty)
    return NarrativeConsistencyReport(
        archetype_consistent=arche, headline_consistent=head, decision_consistent=dec,
        root_cause_consistent=root, narrative_consistency_score=score, surfaces=n, detail=detail)
