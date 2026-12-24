"""
Phase 39.5 — Legacy-surface reconciliation under the unified narrative.

Phases 35–39 ADD governed cards, slides and sections. But several LEGACY blocks were authored
before governance and still render alongside the governed ones, where they contradict the
canonical story on screen:

  • ``decisionLayer.{briefing, drivers, recommendations, forecastOutlook}`` — the dashboard-style
    "EXECUTIVE BRIEFING / WHY IT HAPPENED / FORECAST OUTLOOK" blocks ("adverse movement … decline
    11% … driven by volume 100%");
  • memo ``sections`` "Forecast Outlook" / "Emerging Risks", and the memo tail
    ``highlights`` / ``outlook`` / ``recommendations`` ("Revenue moved 22.5% … decline 10.7% …");
  • the presentation hero subtitle/description ("revenue down 50.6%"), the "Number to Watch"
    stat slide ("$3.9K +59.6% / −50.9%"), and the "Executive KPI Summary" vanity tiles
    (Total / Quantity / Record Count).

On a business the stasis engine has ruled FLAT, every "decline X% / risk posture / deteriorating
momentum" assertion is a contradiction; and a vanity count is noise on any deck. This pass
reconciles those legacy blocks to the canonical narrative.

It is pure hygiene over already-computed outputs: it REMOVES or NEUTRALISES contradictory
sentences, drops contradictory list items, prunes vanity tiles, and drops the manufactured-drama
stat slide. It never authors a new analytical claim. The two governed replacements it writes are
verbatim restatements of the stasis verdict (no fabricated number).

Honesty: the contradiction-drop is gated on ``is_stasis`` — on a genuinely declining business the
forecast/risk prose is true and is left untouched. The banned-phrase and vanity passes run on
every dataset (those are never legitimate on an executive surface).
"""
from __future__ import annotations

import re

from .surface_adapter import BANNED_SUBSTRINGS

# ── direction-driven conformance (archetype-agnostic) ─────────────────────────────────
# The canonical DIRECTION of the headline metric (up | down | flat | none) is supplied by the
# governance layer from the one governed archetype. A sentence is dropped when its framing
# CONFLICTS with that direction. The same rules run for every archetype and every dataset —
# what changes is only which framing groups conflict.

# Always wrong, on any dataset: the self-referential volume tautology and its canned remedies.
_TAUTOLOGY = re.compile(
    r"drove this|double down on|relies (?:heavily )?on volume|driven by volume|"
    r"depends almost entirely on volume|volume accounts for|accounts for 100|"
    r"100% of the (?:change|revenue change)|build secondary|investigate what powered|"
    r"beyond volume|powered by volume", re.I)
# A directional MAGNITUDE ≥ 100% on a normal metric is numerically incoherent on screen
# ("Margin declined 158.6%") — never legitimate regardless of direction.
_INCOHERENT = re.compile(
    r"(?:declined?|fell|dropped|grew|rose|gained?|growth of|decline of)\s+1\d\d(?:\.\d+)?\s*%|"
    r"\b1\d\d(?:\.\d+)?\s*% (?:gain|growth|decline|drop)", re.I)
# Decline / risk framing — conflicts with an UP or FLAT verdict.
_DECLINE = re.compile(
    r"adverse movement|risk posture|projected to decline|further deterioration|deterioration of|"
    r"momentum is (?:deteriorat|slow)|material headwind|\bheadwind\b|is declined|declined? \d|"
    r"decline of \d|\d+(?:\.\d+)?% decline|decline into|continued decline|further decline|"
    r"decline is deepening|is deepening|contracting|reverse .{0,24}decline|down \d+(?:\.\d+)?%|"
    r"fell \d|dropped \d", re.I)
# Growth framing — conflicts with a DOWN or FLAT verdict.
_GROWTH = re.compile(
    r"projected to grow|\d+(?:\.\d+)?% (?:gain|growth)|growth rate|rose \d|grew \d|gained \d|"
    r"\bsurge|up \d+(?:\.\d+)?%|accelerat", re.I)
# Attention / urgency framing — only legitimate when the verdict is DOWN (a real problem).
_ATTENTION = re.compile(r"needs attention|requires attention|corrective action|"
                        r"window for corrective|warrant(?:s)? a decision", re.I)
# A bare "moved N%" magnitude — conflicts with FLAT (no move) and with a known direction.
_MOVE = re.compile(r"moved -?\d+(?:\.\d+)?% (?:year|across)", re.I)

# Governed verdict sentences that legitimately contain "decline"/"flat"/"growth" — never drop.
_KEEP = re.compile(
    r"not declining|not stopping a decline|not arresting|standing still|creating growth|"
    r"effectively (?:flat|unchanged)|remains? flat|broadly flat|stagnation|has remained|"
    r"plateau, not a decline|extends a plateau",
    re.I)

_SENT = re.compile(r"(?<=[.!?])\s+")

# valid directions
FLAT, UP, DOWN, NONE = "flat", "up", "down", "none"


def _drop_groups(direction: str):
    """Which framing groups CONFLICT with the canonical direction (so must be dropped)."""
    groups = [_TAUTOLOGY, _INCOHERENT, _MOVE]            # always wrong
    if direction == UP:
        groups += [_DECLINE, _ATTENTION]                 # keep growth framing
    elif direction == DOWN:
        groups += [_GROWTH]                              # keep decline + attention framing
    else:                                                # FLAT or NONE → nothing may be directional
        groups += [_DECLINE, _GROWTH, _ATTENTION]
    return groups

# A flat-consistent forward statement — the honest replacement for an emptied legacy forecast
# block. No fabricated number; it restates the stasis verdict.
FLAT_FORECAST = ("The trajectory has been broadly flat; the projection shows no durable break "
                 "from it. The task is to create growth, not to arrest a decline.")

# Bare aggregates with no executive meaning at the headline grain (beyond the catalog-count
# vanity that ``is_vanity_count`` already covers).
_AMBIGUOUS_KPI = ("total", "quantity", "count", "rows", "row count", "record count", "records")


# ── sentence / item classification ───────────────────────────────────────────────────

def _banned(text: str) -> bool:
    low = (text or "").lower()
    return any(b in low for b in BANNED_SUBSTRINGS)


def _contradicts(text: str, direction: str) -> bool:
    t = text or ""
    if _banned(t) or _TAUTOLOGY.search(t) or _INCOHERENT.search(t):
        return True
    if _KEEP.search(t):                                   # governed verdict prose is sacrosanct
        return False
    return any(rx.search(t) for rx in _drop_groups(direction))


def _neutralize(text: str, direction: str) -> str:
    """Drop the conflicting / banned sentences from a free-text string, keep the rest."""
    if not text:
        return text
    kept = [s for s in _SENT.split(text) if not _contradicts(s, direction)]
    out = " ".join(kept).strip()
    return out if out != text else text


# Keys whose text identifies a contradictory list item. Includes the SCQA Executive-Insight
# fields (observation/driver/impact/recommendation) so a "drove this 22.5% gain" insight is
# dropped whole, not left half-neutralised.
#
# Sprint 2, Work Item 2 — ``action`` deliberately excluded: it is the governed leading verb (same
# policy as the per-field walk below and studio_session/orchestrator.py's Phase 61A revoicing) and
# must never itself be the reason a whole recommendation card gets dropped. Before this exclusion,
# a real, evidence-cited recommendation_engine action ("Build secondary Maintenance Cost drivers
# so the outlook does not rest on ATF.") tripped the same _TAUTOLOGY phrases the OLD legacy
# surface's bare, unattributed remediation prose was meant to catch, silently discarding the whole
# card. Title/rationale/detail still gate whole-item survival as before.
_ITEM_TEXT_KEYS = ("title", "statement", "detail", "summary", "text", "context",
                   "observation", "driver", "impact", "recommendation", "headline")


def _item_text(d: dict) -> str:
    return " ".join(str(d.get(k, "")) for k in _ITEM_TEXT_KEYS)


# ── recursive walk ───────────────────────────────────────────────────────────────────

def _walk(node, direction: str) -> None:
    if isinstance(node, dict):
        for k, v in list(node.items()):
            # Sprint 2, Work Item 2 — same exclusion as ``entity_intelligence.surface_adapter.
            # scrub_schema`` and studio_session/orchestrator.py's Phase 61A revoicing: a
            # recommendation's ``action`` is the governed leading verb and must never be rewritten
            # by prose reconciliation. ``_TAUTOLOGY`` bans the bare phrases "build secondary" /
            # "investigate what powered" (authored against the OLD legacy surface's own
            # unattributed remediation prose), which collide verbatim with recommendation_engine's
            # real, evidence-cited action templates and were emptying them before persist.
            if k == "action":
                continue
            if isinstance(v, str):
                nv = _neutralize(v, direction)
                if nv != v:
                    node[k] = nv
            else:
                _walk(v, direction)
    elif isinstance(node, list):
        # Drop whole list items whose representative text conflicts with the canonical direction
        # (a driver/risk/rec/highlight card — or a stat slide — built on the tautology or the
        # wrong direction).
        kept = [it for it in node
                if not (isinstance(it, dict) and _contradicts(_item_text(it), direction))]
        if len(kept) != len(node):
            node[:] = kept
        for i, it in enumerate(node):
            if isinstance(it, str):                       # neutralise free-text list elements
                nv = _neutralize(it, direction)           # (e.g. memo section paragraphs)
                if nv != it:
                    node[i] = nv
            else:
                _walk(it, direction)


# ── vanity KPI pruning (every dataset) ───────────────────────────────────────────────

def _is_vanity_label(label: str) -> bool:
    n = re.sub(r"[\s_]+", " ", (label or "").strip().lower())
    if not n:
        return False
    try:
        from executive_relevance import is_technical, is_vanity_count
        if is_vanity_count(label) or is_technical(label):
            return True
    except Exception:
        pass
    return n in _AMBIGUOUS_KPI


def _prune_kpi_list(items: list) -> int:
    """Keep the executive-relevant tiles; never empty the row (keep the first if all are vanity)."""
    if not items:
        return 0
    keep = [it for it in items
            if not (isinstance(it, dict) and _is_vanity_label(it.get("label") or it.get("title", "")))]
    if not keep:
        keep = items[:1]
    removed = len(items) - len(keep)
    if removed:
        items[:] = keep
    return removed


def _prune_vanity(schema: dict) -> int:
    """Prune vanity tiles from any KPI list (presentation kpi slides + dashboard kpi widgets)."""
    n = 0

    def looks_like_kpi_list(v) -> bool:
        return (isinstance(v, list) and v and isinstance(v[0], dict)
                and ("label" in v[0] or "title" in v[0])
                and any(key in v[0] for key in ("value", "change", "delta")))

    def walk(node):
        nonlocal n
        if isinstance(node, dict):
            for k, v in list(node.items()):
                if k in ("kpis", "items", "cards") and looks_like_kpi_list(v):
                    n += _prune_kpi_list(v)
                else:
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return n


# ── presentation-only structural fixes ───────────────────────────────────────────────

def _drop_stat_slide(pres: dict, direction: str) -> int:
    """The 'Number to Watch' stat slide manufactures a single dramatic move. On a FLAT or
    insufficient business that premise is false — remove it. On a real up/down business the
    stat slide IS the story, so it stays (the generic walk still conforms its caption)."""
    if direction not in (FLAT, NONE):
        return 0
    slides = pres.get("slides")
    if not isinstance(slides, list):
        return 0
    before = len(slides)
    slides[:] = [s for s in slides if not (isinstance(s, dict) and s.get("type") == "stat")]
    removed = before - len(slides)
    if removed:
        pres["slideCount"] = len(slides)
    return removed


def _fix_hero(pres: dict, headline: str, direction: str) -> bool:
    """The cover carries the ONE canonical headline on every archetype — never a stale
    risk-framed subtitle or a contradictory lead. Applies to all directions."""
    if not headline:
        return False
    changed = False
    if pres.get("subtitle") != headline:
        pres["subtitle"] = headline
        changed = True
    for s in pres.get("slides", []) or []:
        if isinstance(s, dict) and s.get("type") == "hero":
            if s.get("subtitle") != headline:
                s["subtitle"] = headline
                changed = True
            desc = s.get("description", "")
            if desc and not _neutralize(desc, direction):
                s["description"] = ""        # the whole line was the contradictory claim
                changed = True
    return changed


# ── known-block fallbacks (restate the canonical verdict where a legacy block emptied) ──

def _restore_forecast_blocks(schema: dict, headline: str, direction: str) -> None:
    # the honest replacement for an emptied forecast block: a flat restatement when the verdict
    # is flat/insufficient, else the canonical headline (we never re-author a direction/number).
    restore = FLAT_FORECAST if direction in (FLAT, NONE) else (headline or "")
    head = headline or "The trajectory is broadly stable."
    if not restore:
        restore = head

    dl = schema.get("decisionLayer")
    if isinstance(dl, dict):
        fo = dl.get("forecastOutlook")
        if isinstance(fo, dict) and not (fo.get("statement") or "").strip():
            fo["statement"] = restore
        br = dl.get("briefing")
        if isinstance(br, dict) and not (br.get("summary") or "").strip():
            br["summary"] = (f"{headline}. " if headline else "") + restore
    if isinstance(schema.get("outlook"), str) and not schema["outlook"].strip():
        schema["outlook"] = restore
    secs = schema.get("sections")
    if isinstance(secs, list):
        for s in secs:
            if (isinstance(s, dict) and "forecast outlook" in str(s.get("title", "")).lower()
                    and not [p for p in (s.get("paragraphs") or []) if str(p).strip()]):
                s["paragraphs"] = [restore]

    # legacy "analysis.briefing" block (dashboard EXECUTIVE BRIEFING)
    ab = (schema.get("analysis") or {}).get("briefing") if isinstance(schema.get("analysis"), dict) else None
    if isinstance(ab, dict):
        if headline and not (ab.get("headline") or "").strip():
            ab["headline"] = headline
        if not (ab.get("outlook") or "").strip():
            ab["outlook"] = restore

    # Phase 26 forecastNarrative dict (baseCase / headline drive the prose)
    fn = schema.get("forecastNarrative")
    if isinstance(fn, dict):
        if not (fn.get("headline") or "").strip():
            fn["headline"] = head
        if not (fn.get("baseCase") or "").strip():
            fn["baseCase"] = restore

    # chart-slide narratives ("Revenue is contracting …") emptied by neutralisation
    for s in schema.get("slides", []) or []:
        if isinstance(s, dict) and isinstance(s.get("narrative"), dict):
            nar = s["narrative"]
            if "headline" in nar and not (nar.get("headline") or "").strip():
                nar["headline"] = head


# ── public entry point ───────────────────────────────────────────────────────────────

def reconcile_legacy(schema: dict, *, kind: str, direction: str = FLAT, headline: str = "",
                     metric: str = "Revenue") -> list[str]:
    """Reconcile one surface's legacy blocks to the canonical narrative, in place, using the
    canonical DIRECTION (up | down | flat | none) of the headline metric. Archetype-agnostic:
    the same code runs for growth, decline, mixed, stasis and insufficient-evidence packages.

    Returns a short audit list of what changed. Never raises on a malformed schema."""
    if not isinstance(schema, dict):
        return []
    direction = direction if direction in (FLAT, UP, DOWN, NONE) else FLAT
    changes: list[str] = []
    try:
        before = _snapshot(schema)
        _walk(schema, direction)
        _restore_forecast_blocks(schema, headline, direction)
        if _snapshot(schema) != before:
            changes.append("neutralised contradictory/banned legacy prose")

        v = _prune_vanity(schema)
        if v:
            changes.append(f"pruned {v} vanity KPI tile(s)")

        if kind == "presentation":
            slides_before = len(schema.get("slides") or [])
            if _drop_stat_slide(schema, direction):
                changes.append("removed manufactured 'Number to Watch' stat slide")
            if _fix_hero(schema, headline, direction):
                changes.append("reconciled hero subtitle/description to the headline")
            # the generic walk may also have dropped a contradictory slide — keep slideCount honest
            slides_now = schema.get("slides")
            if isinstance(slides_now, list) and (
                    len(slides_now) != slides_before or schema.get("slideCount") != len(slides_now)):
                schema["slideCount"] = len(slides_now)
    except Exception as e:  # reconciliation must never break generation
        import logging
        logging.getLogger(__name__).warning("Phase 39.5 reconcile (%s) skipped: %s", kind, e)
    return changes


def _snapshot(schema: dict) -> str:
    import json
    try:
        return json.dumps(schema, sort_keys=True, default=str)
    except Exception:
        return str(id(schema))
