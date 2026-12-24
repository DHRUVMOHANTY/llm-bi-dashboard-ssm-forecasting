"""
Phase 35.8 / 35.9 — Entity Root Cause → surface text.

Pure adapters that turn an EntityRootCause into presentation slides and memo sections,
plus a banned-phrase scrubber that guarantees the legacy metric-level explanations
("Volume drove 100%", "Build secondary drivers") cannot survive on any surface.

The cardinal rule, inherited from the engine: when `reports_causes` is False the adapter
states the honest verdict ("No statistically reliable root cause identified") — it never
fabricates an entity cause.
"""
from __future__ import annotations

import re

from .models import EntityRootCause

# Legacy metric-level phrases that must never reach a surface (35.8.5 / 35.9.7).
# These are the self-referential "the metric moved because its own volume moved" tautologies and
# the canned remediations they spawn. The list is matched as a substring against every rendered
# string, so include the exact surface phrasings the legacy blocks emit ("driven by volume",
# "relies heavily on volume") — not just the analytic-engine phrasings.
BANNED_SUBSTRINGS = (
    "drove 100", "100% of the change", "declined because volume",
    "depends almost entirely on volume", "reversal in volume would",
    "build secondary", "investigate what powered", "double down on growth",
    "driven by volume", "relies heavily on volume", "relies on volume",
    "rests on volume", "heavily on volume", "volume 100", "beyond volume",
    "volume accounts for", "accounts for 100", "100% of the revenue change",
)

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


# ── case resolution ────────────────────────────────────────────────────────────────

def primary_case(rc: EntityRootCause) -> str:
    """stasis | concentrated | diffuse | offsetting | below_noise."""
    if rc.stasis and rc.stasis.is_stasis:
        return "stasis"
    if rc.chain and rc.chain.causes:
        return "concentrated"
    if rc.attributions:
        a = max(rc.attributions, key=lambda x: abs(x.net_delta))
        return a.stability
    return "below_noise"


def _lead_attribution(rc):
    return max(rc.attributions, key=lambda x: abs(x.net_delta)) if rc.attributions else None


# ── 35.8.1 / 35.9.2 — root-cause statements (case A/B/C/D + stasis) ─────────────────

def root_cause_statements(rc: EntityRootCause, metric: str = "Revenue") -> list[str]:
    case = primary_case(rc)
    if case == "stasis":
        s = rc.stasis
        return [
            f"The business is not declining — it is standing still.",
            f"{metric} has remained effectively unchanged across {s.periods} periods "
            f"(mean {s.mean:,.0f}, ±{s.cv:.0%}, net {s.net_growth_pct:+.1f}%).",
            "The challenge is creating growth, not stopping a decline.",
        ]
    if case == "concentrated":
        c = rc.chain.causes[0]
        return [
            f"{metric} movement was concentrated in {c.entity} ({c.dimension}).",
            f"Approximately {c.contribution} originated from {c.entity}; it {c.behavior}.",
            "Other entities contributed materially less.",
        ]
    a = _lead_attribution(rc)
    dim = a.dimension if a else "the portfolio"
    header = "No statistically reliable root cause identified."
    if case == "diffuse":
        return [header, "No single entity explains recent movement.",
                f"Changes were distributed across multiple {dim} with no dominant driver."]
    if case == "offsetting":
        return [header, "Entity gains and losses largely offset one another.",
                "No stable attribution is supported by the data."]
    return [header, f"Recent {metric} movement falls within normal period-to-period variation.",
            "No reliable causal attribution is supported."]


# ── 35.9.1 — executive position (memo opening, stasis-first) ─────────────────────────

def executive_position(rc: EntityRootCause, metric: str = "Revenue") -> str:
    case = primary_case(rc)
    if case == "stasis":
        s = rc.stasis
        return (f"{metric} has remained effectively flat for {s.periods} periods. The business "
                f"is not experiencing a downturn — it has not established a durable growth "
                f"engine. The strategic task is creating growth, not arresting a decline.")
    if case == "concentrated":
        c = rc.chain.causes[0]
        return (f"{metric} movement is attributable primarily to {c.entity} ({c.dimension}), "
                f"which {c.behavior} — {c.contribution}.")
    a = _lead_attribution(rc)
    verdict = {"diffuse": "broad-based across many entities with no dominant driver",
               "offsetting": "the net of large offsetting entity movements",
               "below_noise": "within normal period-to-period variation"}.get(case, "inconclusive")
    return (f"{metric} moved within recent ranges; no statistically reliable root cause explains "
            f"the change — the movement is {verdict}. Honesty beats certainty here: the data "
            f"does not support naming a cause.")


# ── 35.8.3 / 35.9.3 — opportunity (entity, evidence) or honest empty ────────────────

def opportunity_statements(rc: EntityRootCause) -> list[str]:
    out: list[str] = []
    for o in rc.opportunities:
        out.append(f"{o.entity} ({o.dimension}): {o.evidence} Confidence {o.confidence:.0%}.")
    if not out:
        out.append("No entity currently shows growth momentum on a material base — the "
                   "portfolio lacks an organic growth signal. This is itself the finding.")
    return out


# ── 35.8.4 / 35.9.4 — recommendations (entity-grounded; engine already enforces) ────

def recommendation_statements(rc: EntityRootCause) -> list[str]:
    return list(rc.recommendations) if rc.recommendations else [
        "Evidence does not support a single entity-level intervention; monitor before acting."]


# ── 35.9.5 — decision required ──────────────────────────────────────────────────────

def _largest_base(rc):
    """The member with the largest CURRENT value across attributions (a real base, not the
    top mover of a noisy dimension)."""
    best = None
    for a in rc.attributions:
        for m in a.members:
            if best is None or m.current > best[0]:
                best = (m.current, m.member, a.dimension)
    return best


def decision_statement(rc: EntityRootCause, metric: str = "Revenue") -> str:
    cites = []
    base = _largest_base(rc)
    if base:
        cites.append(f"largest base {base[1]}")
    if rc.opportunities:
        cites.append(f"emerging {rc.opportunities[0].entity}")
    cite = f" ({'; '.join(cites)})" if cites else ""
    if primary_case(rc) == "stasis":
        return (f"Option A — invest in creating a new growth engine. Option B — continue "
                f"optimising the existing base. Current evidence favours Option A: no organic "
                f"growth signal exists in the portfolio{cite}.")
    return (f"Option A — act on the identified entity signal. Option B — hold and monitor. "
            f"The choice should be evidence-led{cite}.")


# ── slide / section builders ────────────────────────────────────────────────────────

def root_cause_slide(rc: EntityRootCause, metric: str = "Revenue") -> dict:
    stmts = root_cause_statements(rc, metric)
    case = primary_case(rc)
    title = ("Standing Still, Not Declining" if case == "stasis"
             else ("Where the Change Came From" if case == "concentrated"
                   else "No Reliable Root Cause"))
    # Phase 62B — dedicated Root Cause slide (`type` was `insight`). `rootCause`/`case` expose the
    # SAME already-computed EntityRootCause object (rc.to_dict() — no new reasoning) so the
    # renderer can compose attribution/chain/opportunities/recommendations panels instead of
    # squeezing everything into a plain text grid. `insights`/`highlights`/`text` are kept for
    # back-compat / scrubbing (scrub_schema walks every string field regardless of slide type).
    return {"id": "slide_entity_root_cause", "type": "rootCause", "title": title,
            "case": case,
            "statements": stmts[:4],
            "rootCause": rc.to_dict(),
            "insights": [{"text": s, "severity": "info"} for s in stmts[:4]],
            "text": " ".join(stmts), "highlights": stmts[:3], "speakerNotes": ""}


def memo_sections(rc: EntityRootCause, metric: str = "Revenue") -> dict[str, list[str]]:
    """Title-keyword → paragraphs, for replacing the matching memo sections."""
    return {
        "executive summary": [executive_position(rc, metric)],
        "key drivers": root_cause_statements(rc, metric),
        "why": root_cause_statements(rc, metric),
        "growth opportunities": opportunity_statements(rc),
        "strategic recommendations": recommendation_statements(rc),
        "decision required": [decision_statement(rc, metric)],
    }


# ── banned-phrase scrub (safety net) ────────────────────────────────────────────────

def _scrub_text(text: str) -> str:
    if not text:
        return text
    low = text.lower()
    if not any(b in low for b in BANNED_SUBSTRINGS):
        return text
    kept = [s for s in _SENTENCE_SPLIT.split(text)
            if not any(b in s.lower() for b in BANNED_SUBSTRINGS)]
    return " ".join(kept).strip()


def scrub_schema(schema) -> int:
    """Remove every sentence containing a banned legacy phrase, in place. Returns count."""
    n = 0

    def walk(node):
        nonlocal n
        if isinstance(node, dict):
            for k, v in list(node.items()):
                # Sprint 2, Work Item 2 — a recommendation's ``action`` is the governed leading
                # verb (the same policy studio_session/orchestrator.py's Phase 61A revoicing
                # already honors: "the leading action verb IS the governed decision, so action is
                # left untouched"). BANNED_SUBSTRINGS was authored against the OLD legacy surface's
                # own bare, unattributed remediation prose ("Build secondary drivers.") — but
                # recommendation_engine's real, evidence-cited action text happens to open with
                # the identical words ("Build secondary {metric} drivers so the outlook does not
                # rest on {anchor}.", "Investigate what powered recent {metric} performance...")
                # and was being silently emptied here before it ever reached the schema on disk
                # (confirmed via direct instrumentation: action is populated at
                # ``decision_layer_block()`` return, empty by persist time). Title/rationale/
                # expectedImpact are untouched by this exclusion and still get scrubbed normally.
                if k == "action":
                    continue
                if isinstance(v, str):
                    nv = _scrub_text(v)
                    if nv != v:
                        node[k] = nv
                        n += 1
                else:
                    walk(v)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str):
                    nv = _scrub_text(v)
                    if nv != v:
                        node[i] = nv
                        n += 1
                else:
                    walk(v)
    walk(schema)
    return n


# ── injection ───────────────────────────────────────────────────────────────────────

def _set_section(sections: list, keyword: str, paragraphs: list[str]) -> bool:
    for s in sections:
        if isinstance(s, dict) and keyword in str(s.get("title", "")).lower():
            s["paragraphs"] = paragraphs
            return True
    return False


def inject_memo(memo: dict, rc: EntityRootCause, metric: str = "Revenue") -> list[str]:
    if not memo:
        return []
    changes: list[str] = []
    secs = memo.get("sections")
    mapping = memo_sections(rc, metric)
    if isinstance(secs, list):
        for kw, paras in mapping.items():
            if kw == "why":
                continue
            if _set_section(secs, kw, paras):
                changes.append(f"memo section '{kw}' ← entity intelligence")
    # the one-line summary leads with the executive position
    memo["summary"] = executive_position(rc, metric)
    memo["entityRootCause"] = rc.to_dict()
    n = scrub_schema(memo)
    if n:
        changes.append(f"memo scrubbed {n} banned-phrase sentence(s)")
    return changes


def inject_presentation(pres: dict, rc: EntityRootCause, metric: str = "Revenue") -> list[str]:
    if not pres:
        return []
    changes: list[str] = []
    slides = pres.get("slides")
    if isinstance(slides, list):
        # drop any pre-existing entity root-cause slide, then insert a fresh one after the hero
        slides[:] = [s for s in slides if not (isinstance(s, dict)
                     and s.get("id") == "slide_entity_root_cause")]
        insert_at = 1 if slides and slides[0].get("type") == "hero" else 0
        slides.insert(insert_at, root_cause_slide(rc, metric))
        changes.append("presentation ← entity root-cause slide")
    if isinstance(pres.get("recommendations"), list):
        pres["recommendations"] = [{"title": r[:60], "detail": r}
                                   for r in recommendation_statements(rc)]
        changes.append("presentation recommendations ← entity intelligence")
    pres["entityRootCause"] = rc.to_dict()
    n = scrub_schema(pres)
    if n:
        changes.append(f"presentation scrubbed {n} banned-phrase sentence(s)")
    return changes
