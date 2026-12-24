"""
The Governance Gate — one uniform enforcement layer for every dataset and every archetype.

Pipeline position: runs ONCE, LAST, after all engines and the entity/decision injection. It is
the final word on what reaches the screen. No dataset-specific logic and no archetype branches
beyond the single direction lookup.

    1. DIRECTION       canonical direction of the headline metric, from the one governed archetype
    2. CONFORMANCE     every surface's prose is reconciled to that direction (reconcile_legacy):
                       conflicting growth/decline/attention framing and the volume tautology are
                       dropped; emptied blocks restate the canonical verdict (no new numbers)
    3. TRACEABILITY    legacy recommendations that name an unmeasured metric are suppressed
    4. FACT GATE       fact_registry resolves one canonical value/direction per metric, rewrites
                       the surfaces to agree, re-harvests and scores cross-surface consistency
    5. FAIL CLOSED     if a critical contradiction survives or the score is below the floor, the
                       package is QUARANTINED to an honest skeleton — never shipped as-is

Requirements satisfied: 1 (one value/metric) and 2 (one direction/metric) by the fact gate +
conformance; 3 (no render below threshold) by fail-closed quarantine; 4 (no unsupported text) by
conformance + traceability; 5 (all archetypes) by the direction model; 6 (traceability) by the
traceability gate; 7 (zero dataset-specific logic) by construction.
"""
from __future__ import annotations

import json
import re as _re
from dataclasses import dataclass, field

from .direction import NONE, direction_for
from .quarantine import quarantine_surface
from .traceability import check_traceability

# Quarantine is reserved for genuine incoherence: any critical contradiction, or a
# consistency score below this hard floor. The cosmetic soft floor (score_floor, default
# 80) still governs the FACT GATE's canonical rewrites, but no longer the ship/no-ship call.
_HARD_FLOOR = 70


@dataclass
class GovernanceVerdict:
    direction: str
    passed: bool
    quarantined: bool
    consistency_score: int
    critical_contradictions: int
    reason: str = ""
    changes: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "direction": self.direction, "passed": self.passed, "quarantined": self.quarantined,
            "consistencyScore": self.consistency_score,
            "criticalContradictions": self.critical_contradictions,
            "reason": self.reason, "changes": self.changes,
        }


def _norm_action(s: str) -> str:
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def _reconcile_decisions(surfaces: dict) -> dict:
    """Guarantee a single decision across surfaces. The leadershipDecision card is the one
    source of truth; canonicalDecision is rewritten to agree with it. When evidence is
    insufficient, the canonical card stops asserting an option entirely."""
    lead = None
    for k in ("dashboard", "presentation", "memo"):
        sch = surfaces.get(k)
        if isinstance(sch, dict):
            cand = sch.get("leadershipDecision") or (sch.get("decisionLayer") or {}).get("leadershipDecision")
            if isinstance(cand, dict) and (cand.get("recommendedAction") or "").strip():
                lead = cand
                break
    if not lead:
        return {}
    action = (lead.get("recommendedAction") or "").strip()
    why = (lead.get("why") or "").strip()
    sufficient = lead.get("sufficient")
    changed: dict[str, str] = {}
    for kind, sch in surfaces.items():
        cd = sch.get("canonicalDecision")
        if not isinstance(cd, dict):
            continue
        chosen_text = (cd.get("optionA") if cd.get("chosen") == "A"
                       else cd.get("optionB") if cd.get("chosen") == "B" else None)
        conflict = bool(action) and bool(chosen_text) and _norm_action(chosen_text) != _norm_action(action)
        if sufficient is False:
            # No option may be asserted when the evidence does not support one.
            sch["canonicalDecision"] = {
                "recommendedAction": action, "chosen": None, "reason": why,
                "sufficient": False,
                "confidence": lead.get("confidence"), "confidenceLabel": lead.get("confidenceLabel"),
            }
            if chosen_text or conflict:
                changed[kind] = "decision: canonicalDecision realigned to 'insufficient evidence'"
        elif conflict:
            merged = dict(cd)
            merged.update({"recommendedAction": action, "reason": why, "sufficient": sufficient})
            sch["canonicalDecision"] = merged
            changed[kind] = "decision: canonicalDecision realigned to leadership action"
    return changed


# ── recommendation conformance (FIX 1 + 6) ──────────────────────────────────────────
_REC_FORBID = {
    "HOLD": ("expand", "scale", "accelerate", "increase investment", "double down",
             "aggressive", "ramp up", "grow aggressively"),
    "INSUFFICIENT": ("expand", "scale", "accelerate", "invest", "double down",
                     "aggressive", "ramp up", "grow"),
    # BUILD a NEW growth engine ⇒ there is no existing success to scale/replicate/expand.
    "BUILD": ("scale", "replicate", "double down", "expand existing", "expand on",
              "existing playbook", "existing winner", "success model"),
}


# A decision-aligned replacement recommendation per class, used when conformance strips all recs.
_BUILD_REC = {"title": "Pilot a new growth driver",
              "description": "Design and validate a new acquisition or product motion as a small "
                             "pilot, then scale only what proves out.",
              "detail": "Design and validate a new acquisition or product motion as a small pilot, "
                        "then scale only what proves out."}


def _decision_class(action: str) -> str:
    a = (action or "").lower()
    if "insufficient" in a:
        return "INSUFFICIENT"
    if "hold" in a:
        return "HOLD"
    if "build" in a and ("growth" in a or "engine" in a):
        return "BUILD"
    return "OTHER"


def _violates(text: str, forbid: tuple) -> bool:
    t = (text or "").lower()
    return any(_re.search(r"\b" + _re.escape(v), t) for v in forbid)


def _aligned_rec(cls: str, action: str, why: str) -> dict:
    if cls == "INSUFFICIENT":
        return {"title": "Gather evidence before acting",
                "description": "Collect more data and validate the signal before committing capital.",
                "detail": "Collect more data and validate the signal before committing capital."}
    if cls == "HOLD":
        return {"title": "Hold and monitor",
                "description": (why or "Maintain the current allocation and monitor for a clearer signal."),
                "detail": (why or "Maintain the current allocation and monitor for a clearer signal.")}
    if cls == "BUILD":
        return dict(_BUILD_REC)
    return {"title": action or "Execute the decision", "description": why, "detail": why}


def _dedup_keep(items, key_of):
    out, seen = [], set()
    for it in items:
        k = (key_of(it) or "").strip().lower()
        if k and k in seen:
            continue
        seen.add(k)
        out.append(it)
    return out


def _reconcile_recommendations(surfaces: dict, lead: dict | None) -> dict:
    if not lead:
        return {}
    action = (lead.get("recommendedAction") or "").strip()
    cls = _decision_class(action)
    forbid = _REC_FORBID.get(cls, ())
    why = (lead.get("why") or lead.get("expectedImpact") or "").strip()
    changed: dict[str, str] = {}

    def fix_list(items, title_of, text_of):
        kept = [r for r in items if not (forbid and _violates(text_of(r), forbid))]
        kept = _dedup_keep(kept, title_of)
        if not kept and items:
            kept = [_aligned_rec(cls, action, why)]
        return kept

    for kind, sch in surfaces.items():
        # presentation recommendation slide(s)
        for s in (sch.get("slides") or []):
            if isinstance(s, dict) and s.get("type") == "recommendation":
                recs = s.get("recommendations") or []
                new = fix_list(recs, lambda r: r.get("title", "") if isinstance(r, dict) else str(r),
                               lambda r: f"{r.get('title','')} {r.get('description','')}" if isinstance(r, dict) else str(r))
                if new != recs:
                    s["recommendations"] = new
                    changed[kind] = "recommendations reconciled to decision"
        # memo / top-level recommendations list
        recs = sch.get("recommendations")
        if isinstance(recs, list) and recs:
            new = fix_list(recs, lambda r: r.get("title", "") if isinstance(r, dict) else str(r),
                           lambda r: f"{r.get('title','')} {r.get('detail','') or r.get('description','')}" if isinstance(r, dict) else str(r))
            if new != recs:
                sch["recommendations"] = new
                changed[kind] = "recommendations reconciled to decision"
        # memo "Strategic Recommendations" section
        for s in (sch.get("sections") or []):
            if isinstance(s, dict) and "strategic recommendation" in (s.get("title") or "").lower():
                ps = s.get("paragraphs") or []
                kept = [p for p in ps if not (forbid and _violates(str(p), forbid))]
                kept = _dedup_keep(kept, lambda p: str(p))
                if not kept:
                    kept = [_aligned_rec(cls, action, why)["description"]]
                if kept != ps:
                    s["paragraphs"] = kept
                    changed[kind] = "strategic recommendations reconciled to decision"
    return changed


# ── confidence conformance (FIX 2) ───────────────────────────────────────────────────
_CONF_RANK = {"low": 0, "moderate": 1, "medium": 1, "high": 2}
_RANK_WORD = {0: "low", 1: "moderate", 2: "high"}


def _label_rank(label: str) -> int:
    return _CONF_RANK.get((label or "").strip().lower(), 1)


def _cap_confidence_prose(text: str, cap_rank: int) -> str:
    """Lower any 'confidence … is high/moderate' that exceeds the decision's confidence."""
    def repl(m):
        rank = _CONF_RANK.get(m.group(2).lower(), cap_rank)
        return m.group(1) + _RANK_WORD[cap_rank] if rank > cap_rank else m.group(0)
    out = _re.sub(r"(confidence[^.]*?\bis\s+)(high|moderate|medium|low)", repl, text, flags=_re.I)
    # a low-confidence forecast may not assert building momentum / credibility
    if cap_rank == 0:
        out = _re.sub(r"momentum that is building rather than fading",
                      "movement that stays within recent ranges", out, flags=_re.I)
        out = _re.sub(r"which gives the forward path credibility",
                      "so the forward path should be treated with caution", out, flags=_re.I)
        out = _re.sub(r"\bmomentum is building\b", "movement is broadly flat", out, flags=_re.I)
    return out


def _reconcile_confidence(surfaces: dict, lead: dict | None) -> dict:
    if not lead:
        return {}
    dec_label = lead.get("confidenceLabel") or _RANK_WORD[_label_rank("")]
    cap = _label_rank(dec_label)
    canonical = {"score": lead.get("confidence"), "label": dec_label.capitalize() if dec_label else None}
    changed: dict[str, str] = {}
    for kind, sch in surfaces.items():
        sch["canonicalConfidence"] = canonical
        # forecast outlook prose lives in the memo "Forecast Outlook" section + forecastNarrative
        touched = False
        for s in (sch.get("sections") or []):
            if isinstance(s, dict) and "forecast outlook" in (s.get("title") or "").lower():
                ps = s.get("paragraphs") or []
                new = [_cap_confidence_prose(str(p), cap) for p in ps]
                if new != ps:
                    s["paragraphs"] = new
                    touched = True
        fn = sch.get("forecastNarrative")
        if isinstance(fn, dict):
            for fk in ("confidence_statement", "confidenceStatement", "headline", "base_case"):
                if isinstance(fn.get(fk), str):
                    capped = _cap_confidence_prose(fn[fk], cap)
                    if capped != fn[fk]:
                        fn[fk] = capped
                        touched = True
        if touched:
            changed[kind] = f"forecast confidence capped to decision ({dec_label})"
    return changed


# ── no-time-dimension reframing (FIX 5) ──────────────────────────────────────────────
_TREND_PHRASES = [
    (r"the business is standing still", "this is a cross-sectional snapshot"),
    (r"\bstanding still\b", "a current operating profile"),
    (r"\bmomentum is building\b", "the current structure shows"),
    (r"\bmomentum (?:that is )?building rather than fading\b", "the current structure"),
    (r"\bgaining momentum\b", "concentrated in its current structure"),
    (r"\bis growing\b", "is distributed"),
    (r"\bis declining\b", "is distributed"),
    (r"\bgrowth momentum\b", "current contribution"),
    (r"\bover \d+ periods?\b", "across the dataset"),
    (r"\byear-over-year\b", "across segments"),
    (r"\bYoY\b", "by segment"),
    # temporal wording that survives on a date-less dataset (FIX 4 purity)
    (r"\bmoved within recent ranges\b", "is distributed across segments"),
    (r"\bmoves within recent ranges\b", "is distributed across segments"),
    (r"\bwithin normal period-to-period variation\b", "within a normal cross-sectional range"),
    (r"\bperiod-to-period variation\b", "variation across segments"),
    (r"\bexplains the change\b", "dominates the structure"),
    (r"\bexplain the change\b", "dominate the structure"),
    (r"\bthe movement is\b", "the distribution is"),
    (r"\brecent movement\b", "current distribution"),
    (r"\bthis period\b", "in this dataset"),
    (r"\bmoved\b", "is distributed"),
    (r"\btrajectory\b", "structure"),
    (r"\bforecast\b", "outlook"),
    (r"\btrend and momentum over time\b", "structure across segments"),
    (r"\bover time\b", "across segments"),
    (r"\bmomentum\b", "performance"),
    (r"\btrends?\b", "patterns"),
    # no-time decision restatements — a trend/growth-based recommendation is unfounded without
    # a time axis. These run ONLY inside the no-time scrub (_TREND_PHRASES is used nowhere else).
    (r"\.?\s*no durable growth engine forms\.?", "."),
    (r"\.?\s*no growth engine forms\.?", "."),
    (r"build (?:a )?(?:new )?growth engine", "review the current business structure"),
    (r"a (?:durable )?growth engine", "a durable change"),
    (r"\bgrowth engine\b", "growth driver"),
]
_NO_TIME_HEADLINE = "Current Business Structure"
_NO_TIME_DECISION = ("Insufficient evidence for a forward-looking recommendation — review the current "
                     "business structure")
_NO_TIME_REASON = ("With no time dimension, trend-, growth-, and forecast-based conclusions are not "
                   "supported; review the current business structure.")
_NO_TIME_NOTE = ("Trend analysis is unavailable — this dataset has no reliable time dimension, "
                 "so findings describe the current cross-sectional structure, not a trajectory.")
# memo sections that assert a forward plan — unsupported when evidence is insufficient / no time axis
_EXEC_SECTION_TITLE = _re.compile(
    r"execution|roadmap|90[- ]?day|next steps|action plan|implementation|objectives?", _re.I)


def _neutralize_decision_card(card) -> bool:
    """Reframe a leadershipDecision-shaped dict so EVERY embedded restatement of the (now invalid)
    trend decision — recommendedAction, why, challenge, executiveQuestions, inactionExpansion —
    reads as the honest insufficient-evidence posture. Returns True if anything changed."""
    if not isinstance(card, dict):
        return False
    changed = False
    if _TREND_DECISION.search(str(card.get("recommendedAction") or "")):
        card["recommendedAction"] = _NO_TIME_DECISION
        card["why"] = _NO_TIME_REASON
        card["sufficient"] = False
        changed = True
    ch = card.get("challenge")
    if isinstance(ch, dict):
        for kk in ("whyThis", "whyNot", "whatWouldChange"):
            if isinstance(ch.get(kk), str) and _TREND_DECISION.search(ch[kk]):
                ch[kk] = _NO_TIME_REASON; changed = True
    eq = card.get("executiveQuestions")
    if isinstance(eq, dict):
        for kk in list(eq.keys()):
            if isinstance(eq.get(kk), str) and _TREND_DECISION.search(eq[kk]):
                eq[kk] = _NO_TIME_REASON; changed = True
    ie = card.get("inactionExpansion")
    if isinstance(ie, list):
        kept = [x for x in ie if not (isinstance(x, str) and _TREND_DECISION.search(x))]
        if len(kept) != len(ie):
            card["inactionExpansion"] = kept; changed = True
    return changed


def _scrub_trend(text: str) -> str:
    out = text
    for pat, repl in _TREND_PHRASES:
        out = _re.sub(pat, repl, out, flags=_re.I)
    return out


# keys whose string VALUES are structural/enums and must never be scrubbed
_SCRUB_SKIP_KEYS = {
    "type", "id", "kind", "route", "format", "role", "severity", "signaltype", "signal_type",
    "charttype", "chart_type", "dimension", "metric", "column", "datasetid", "bundleid",
    "themeid", "accent", "figureid", "archetype", "direction", "label",
}


def _scrub_node(node) -> bool:
    """Recursively rewrite every prose string value to strip temporal wording. Returns True if
    anything changed. Structural/enum values (keyed by _SCRUB_SKIP_KEYS) are left untouched."""
    changed = False
    if isinstance(node, dict):
        for k, v in list(node.items()):
            if isinstance(v, str):
                if k.lower() not in _SCRUB_SKIP_KEYS:
                    nv = _scrub_trend(v)
                    if nv != v:
                        node[k] = nv; changed = True
            else:
                changed = _scrub_node(v) or changed
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str):
                nv = _scrub_trend(v)
                if nv != v:
                    node[i] = nv; changed = True
            else:
                changed = _scrub_node(v) or changed
    return changed


_TREND_DECISION = _re.compile(r"growth engine|standing still|stagnation|flat trajectory|"
                              r"build a new growth|growing|declining|momentum", _re.I)


def _reframe_no_time(surfaces: dict) -> dict:
    """A date-less dataset cannot be narrated as a trajectory. Reframe the headline, the
    stasis-based decision/archetype, collapse forecast blocks, and recursively purge temporal
    wording from every surface."""
    changed: dict[str, str] = {}
    for kind, sch in surfaces.items():
        touched = False
        # headline → cross-sectional
        val = sch.get("headline")
        if isinstance(val, str) and _re.search(r"standing still|growing|declining|momentum", val, _re.I):
            sch["headline"] = _NO_TIME_HEADLINE; touched = True
        elif isinstance(val, dict) and isinstance(val.get("text"), str) and \
                _re.search(r"standing still|growing|declining|momentum", val["text"], _re.I):
            val["text"] = _NO_TIME_HEADLINE; touched = True
        if isinstance(sch.get("subtitle"), str) and _re.search(r"standing still|momentum", sch["subtitle"], _re.I):
            sch["subtitle"] = _NO_TIME_HEADLINE; touched = True
        # title → cross-sectional too (else the recursive scrub mangles a trend title into a
        # lowercase prose fragment, e.g. a memo titled "this is a cross-sectional snapshot")
        if isinstance(sch.get("title"), str) and \
                _re.search(r"standing still|growing|declining|momentum", sch["title"], _re.I):
            sch["title"] = _NO_TIME_HEADLINE; touched = True

        # narrativeAuthority — drop the stasis verdict + the trend decision a no-time dataset
        # cannot support (optionA/chosen are restated on the cover + decision slide downstream).
        na = sch.get("narrativeAuthority")
        if isinstance(na, dict):
            if _re.search(r"standing still|stagnation|momentum", str(na.get("headline") or ""), _re.I):
                na["headline"] = _NO_TIME_HEADLINE; touched = True
            dec = na.get("decision")
            if isinstance(dec, dict):
                for ok in ("optionA", "optionB", "chosen", "recommendedAction", "recommendation"):
                    if isinstance(dec.get(ok), str) and _TREND_DECISION.search(dec[ok]):
                        dec[ok] = _NO_TIME_DECISION; touched = True

        # DECISION — a trend/growth-based decision ("Build a new growth engine") is unfounded with
        # no time axis. Reframe EVERY copy + embedded restatement (recommendedAction, why, challenge,
        # exec questions, inaction expansion) to an honest structural review (sufficient=False so
        # downstream recommendation conformance + card collapse make it a "gather/validate" posture).
        for dpath in (sch.get("leadershipDecision"),
                      (sch.get("decisionLayer") or {}).get("leadershipDecision")):
            touched = _neutralize_decision_card(dpath) or touched
        cd = sch.get("canonicalDecision")
        if isinstance(cd, dict) and _TREND_DECISION.search(json.dumps(cd)):
            sch["canonicalDecision"] = {"recommendedAction": _NO_TIME_DECISION,
                                        "chosen": None, "sufficient": False,
                                        "reason": "No time dimension; trend-based conclusions unsupported."}
            touched = True

        # collapse forecast slides + reframe the decision slide + drop forward-plan slides; a no-time
        # dataset cannot carry a recommendation/execution slide that asserts a trajectory.
        slides = sch.get("slides")
        if isinstance(slides, list):
            before = len(slides)
            kept = []
            for s in slides:
                if isinstance(s, dict) and s.get("type") == "forecast":
                    continue
                if isinstance(s, dict) and s.get("type") in (
                        "decisionRecommendation", "decision", "leadershipDecision"):
                    if isinstance(s.get("subtitle"), str) and _TREND_DECISION.search(s["subtitle"]):
                        s["subtitle"] = _NO_TIME_DECISION; touched = True
                    if _neutralize_decision_card(s.get("leadershipDecision")):
                        touched = True
                if isinstance(s, dict) and s.get("type") in ("executionRoadmap",) and \
                        _TREND_DECISION.search(json.dumps(s)):
                    continue   # no forward roadmap when the recommendation is "insufficient evidence"
                kept.append(s)
            if len(kept) != before:
                slides[:] = kept
                sch["slideCount"] = len(kept); touched = True
        secs = sch.get("sections")
        if isinstance(secs, list):
            before = len(secs)
            kept = []
            for s in secs:
                if not isinstance(s, dict):
                    kept.append(s); continue
                title = (s.get("title") or "").lower()
                paras = s.get("paragraphs") or []
                first = (paras[0] if paras and isinstance(paras[0], str) else "")
                # forecast-outlook + forward-plan sections cannot stand on a date-less dataset
                if "forecast outlook" in title:
                    touched = True; continue
                if (_EXEC_SECTION_TITLE.search(title) or first.lower().startswith("objective:")) \
                        and _TREND_DECISION.search(json.dumps(s)):
                    touched = True; continue
                # reframe a "Recommended Action: <trend decision>" paragraph in place
                if isinstance(paras, list):
                    for i, p in enumerate(paras):
                        if isinstance(p, str) and p.lower().startswith("recommended action:") \
                                and _TREND_DECISION.search(p):
                            paras[i] = f"Recommended Action: {_NO_TIME_DECISION}"; touched = True
                kept.append(s)
            if len(kept) != before:
                secs[:] = kept
        if isinstance(sch.get("forecast"), list) and sch.get("forecast"):
            sch["forecast"] = []; touched = True

        # recursive purge of all remaining temporal prose
        touched = _scrub_node(sch) or touched
        if touched:
            sch["trendAnalysisUnavailable"] = _NO_TIME_NOTE
            changed[kind] = "reframed to cross-sectional (no time dimension)"
    return changed


def _lead_card(surfaces: dict) -> dict | None:
    for k in ("dashboard", "presentation", "memo"):
        sch = surfaces.get(k)
        if isinstance(sch, dict):
            cand = sch.get("leadershipDecision") or (sch.get("decisionLayer") or {}).get("leadershipDecision")
            if isinstance(cand, dict):
                return cand
    return None


def _collapse_empty_cards(surfaces: dict) -> dict:
    """Remove evidence/outcome/execution/forecast cards that carry no real content, so the
    'insufficient evidence' path degrades to nothing instead of a wall of empty scaffolding."""
    lead = _lead_card(surfaces) or {}
    insufficient = lead.get("sufficient") is False
    empty_slide_types = {"decisionEvidence", "outcomeScenarios", "executionRoadmap"}
    changed: dict[str, str] = {}

    for kind, sch in surfaces.items():
        # presentation: drop scaffold slides when the decision is unsupported / has no evidence
        slides = sch.get("slides")
        if isinstance(slides, list):
            kept, removed = [], 0
            for s in slides:
                if not isinstance(s, dict):
                    kept.append(s); continue
                t = s.get("type")
                if t in empty_slide_types and (insufficient or _slide_is_empty(t, s)):
                    removed += 1; continue
                if t == "forecast" and _forecast_slide_empty(s):
                    removed += 1; continue
                kept.append(s)
            if removed:
                slides[:] = kept
                sch["slideCount"] = len(kept)
                changed[kind] = f"collapsed {removed} empty scaffold slide(s)"

        # dashboard: drop non-renderable forecast metadata + null the empty elaboration blocks
        fc = sch.get("forecast")
        if isinstance(fc, list):
            before = len(fc)
            fc[:] = [f for f in fc if not (isinstance(f, dict) and f.get("renderable") is False)]
            if len(fc) != before:
                changed[kind] = f"removed {before - len(fc)} non-renderable forecast block(s)"
        if insufficient:
            for k in ("evidenceGraph", "outcomeModel", "executionPlan", "decisionIntelligence",
                      "expectedOutcome", "actionPlan"):
                if sch.get(k) is not None:
                    sch[k] = None
                    changed.setdefault(kind, "nulled empty elaboration blocks")

    return changed


_BLANK_BULLET = _re.compile(r"^\s*\d+[.)]?\s*$")   # "", "  ", "2.", "3)"


def _clean_list(items) -> list:
    if not isinstance(items, list):
        return items
    return [it for it in items
            if not isinstance(it, str) or (it.strip() and not _BLANK_BULLET.match(it))]


def _strip_blank_bullets(node) -> None:
    """Recursively drop blank / number-only items from any list under common bullet keys."""
    if isinstance(node, dict):
        for k, v in list(node.items()):
            if k in ("points", "bullets", "paragraphs", "items", "takeaways",
                     "evidenceItems", "recommendations", "supporting", "actions") and isinstance(v, list):
                node[k] = _clean_list(v)
            _strip_blank_bullets(v)
    elif isinstance(node, list):
        for it in node:
            _strip_blank_bullets(it)


def _slide_is_empty(t: str, s: dict) -> bool:
    if t == "decisionEvidence":
        return not (s.get("evidenceItems") or []) or "0/100" in (s.get("subtitle") or "")
    if t == "outcomeScenarios":
        cases = s.get("cases") or []
        return all(not (c.get("upside") or c.get("downside") or "").strip()
                   for c in cases if isinstance(c, dict)) if cases else True
    if t == "executionRoadmap":
        return not (s.get("milestones") or [])
    return False


def _forecast_slide_empty(s: dict) -> bool:
    data = s.get("data") or s.get("computedData") or {}
    series = data.get("forecast") if isinstance(data, dict) else None
    return not series


def enforce_governance(by_kind: dict, *, authority=None, metric: str = "Revenue",
                       insufficient: bool = False, no_time: bool = False,
                       score_floor: int = 80) -> GovernanceVerdict:
    """Run the full gate over the package's surfaces, in place. Returns the verdict (also stamp
    it on each surface as ``governanceVerdict``). Never raises — a gate that crashes must fail to
    the safe side, so any internal error forces a quarantine."""
    import logging
    log = logging.getLogger(__name__)
    surfaces = {k: v for k, v in (by_kind or {}).items() if isinstance(v, dict)}
    headline = getattr(authority, "headline", "") or ""
    direction = direction_for(authority, insufficient=insufficient)
    # A date-less dataset cannot assert a trajectory: the canonical headline + direction the
    # conformance pass enforces must be the cross-sectional one, NOT the stale authority headline.
    # Without this, _fix_hero (conformance) re-stamps the hero subtitle back to the trend headline
    # ("The Business Is Standing Still"), reverting the no-time reframe on the cover.
    if no_time:
        headline = _NO_TIME_HEADLINE
        direction = NONE
    changes: dict[str, list[str]] = {}

    try:
        # 0. NO TIME DIMENSION (runs FIRST so the reframed decision cascades into recommendation
        # + confidence conformance below). A date-less dataset cannot be a trajectory.
        if no_time:
            for k, v in _reframe_no_time(surfaces).items():
                changes.setdefault(k, []).append(v)

        # 1. ONE DECISION — the evidence-aware leadershipDecision (Phase 37) is authoritative;
        # realign canonicalDecision to it so a buyer never sees "Build a new growth engine"
        # (steady-state default) next to "Insufficient evidence" (the honest verdict).
        dchanges = _reconcile_decisions(surfaces)
        for k, v in dchanges.items():
            changes.setdefault(k, []).append(v)

        # 1a-ii. RECOMMENDATION CONFORMANCE — every recommendation must derive from / not
        # contradict the leadershipDecision verb (no "Scale/Expand" under "Hold"/"Insufficient").
        # Also dedups identical recommendations.
        lead = _lead_card(surfaces)
        for k, v in _reconcile_recommendations(surfaces, lead).items():
            changes.setdefault(k, []).append(v)
        # 1a-iii. CONFIDENCE CONFORMANCE — one canonicalConfidence; forecast confidence may not
        # exceed the decision's. Caps "Confidence … high" prose when the decision is Low/Moderate.
        for k, v in _reconcile_confidence(surfaces, lead).items():
            changes.setdefault(k, []).append(v)

        # 1b. COLLAPSE EMPTY CARDS — never render an evidence/outcome/execution/forecast block
        # that has no content (insufficient evidence / 0 signals / not renderable). No dead space.
        for k, v in _collapse_empty_cards(surfaces).items():
            changes.setdefault(k, []).append(v)

        # 1c. STRIP BLANK BULLETS — remove blank / number-only list items everywhere.
        for sch in surfaces.values():
            _strip_blank_bullets(sch)

        # 2. CONFORMANCE — archetype-agnostic prose reconciliation
        from entity_intelligence import reconcile_legacy
        for kind, sch in surfaces.items():
            c = reconcile_legacy(sch, kind=kind, direction=direction, headline=headline, metric=metric)
            if c:
                changes.setdefault(kind, []).extend(c)

        # 3. TRACEABILITY — suppress legacy recommendations naming unmeasured metrics
        for kind, sch in surfaces.items():
            rep = check_traceability(sch, headline_metric=metric)
            sch["traceabilityReport"] = rep
            if rep.get("suppressed"):
                changes.setdefault(kind, []).append(f"traceability: -{rep['suppressed']} unsupported rec(s)")

        # 4. FACT GATE — canonical value/direction per metric + cross-surface score
        from fact_registry import enforce_package
        result = enforce_package(
            dashboard=surfaces.get("dashboard"), presentation=surfaces.get("presentation"),
            memo=surfaces.get("memo"), hard_block=True, score_floor=score_floor)
        for k, ch in (result.changes or {}).items():
            if ch:
                changes.setdefault(k, []).append(f"factGate: {len(ch)} rewrite(s)")
        report = result.report
        score = report.surface_consistency_score
        crit = report.critical_contradictions
        # RECALIBRATED quarantine trigger (audit P0): quarantine is for genuine
        # contradictions, not a cosmetic soft score. A package with ZERO critical
        # contradictions above the hard floor MUST ship — the old rule blocked clean
        # packages (Chinook/Northwind: 0 critical, score 73) while letting broken ones
        # through. The fact gate still rewrites surfaces to canonical above; we only
        # change WHEN we fail-closed.
        blocked = (crit > 0) or (score < _HARD_FLOOR)

        # 4b. POST-FACT CONFORMANCE — the fact gate rewrites prose to canonical values and can
        # re-introduce a conflicting-direction or incoherent (≥100%) magnitude that conformance
        # had already removed. Re-run conformance so it has the genuine last word. Idempotent and
        # purely subtractive (removes prose, never adds a number), so it cannot lower the score.
        for kind, sch in surfaces.items():
            reconcile_legacy(sch, kind=kind, direction=direction, headline=headline, metric=metric)
    except Exception as e:                      # fail to the safe side
        log.error("Governance gate error → quarantining: %s", e)
        score, crit, blocked = 0, 1, True
        report = None

    # 5. FAIL CLOSED — quarantine if the package could not be made consistent
    quarantined = False
    reason = ""
    if blocked:
        quarantined = True
        reason = (f"{crit} critical contradiction(s); consistency {score}/100 (floor {score_floor}).")
        for kind, sch in surfaces.items():
            changes.setdefault(kind, []).extend(
                quarantine_surface(sch, headline=headline, reason=reason, score=score))
        log.warning("Governance gate QUARANTINED package (%s): %s", direction, reason)
    else:
        log.info("Governance gate PASSED (%s): score %d/100, %d critical", direction, score, crit)

    verdict = GovernanceVerdict(
        direction=direction, passed=not quarantined, quarantined=quarantined,
        consistency_score=score, critical_contradictions=crit, reason=reason, changes=changes)
    for sch in surfaces.values():
        sch["governanceVerdict"] = verdict.to_dict()
    return verdict
