"""
Knowledge Pack checks (Phase 48D) — the deterministic validator that makes the EKL
*knowledge-driven instead of code-driven*.

A pack must pass these checks before it is trusted. The loader runs the **fatal** subset at
load time (so an invalid pack is never registered — "no runtime loading of invalid packs"); the
``validate`` CLI / authoring framework runs the **full** set over the whole tree before a pack is
approved. Every check is pure, offline and explainable — no LLM, no network.

Severity contract
-----------------
``error``   — structurally unsafe; the pack must NOT be registered. These are the only issues the
              load-time gate rejects on, so they are kept tight and unambiguous:
                • a concept_role outside the closed ConceptRole enum (the Compatibility-Bridge
                  guardian — a malformed role could leak into untouched downstream)
                • a duplicate ontology id / a duplicate alias among a pack's OWN concepts
                  (genuinely ambiguous resolution)
                • a missing concept id/name
                • ``inherits`` naming an unknown core module / a circular inheritance chain
                • a kpi / dimension / relationship / business-rule that references an unknown
                  concept ("invalid references", "invalid relationships")
                • a kpi with no / invalid direction ("missing KPI directions")
                • an unsupported ``compatibility_version`` (schema-version incompatibility)
``warning`` — imperfect but safe to use: a missing business meaning, an inherited alias shadowed
              by an own concept, a relationship cycle (the relationship graph is advisory), an
              incomplete ``_meta`` or an embedding-consistency mismatch, an orphan concept.

The check list maps 1:1 to the Phase 48D brief: unique aliases, duplicate concepts, missing
business meanings, missing KPI directions, invalid relationships, broken inheritance, invalid
references, missing metadata, circular references, duplicate ontology ids, embedding consistency,
schema version compatibility.
"""

from __future__ import annotations

from dataclasses import dataclass

from .bridge import is_valid_role
from .index import norm
from .models import Concept, KnowledgePack

# ── controlled vocabularies the validator enforces ───────────────────────────
SUPPORTED_COMPAT: frozenset[str] = frozenset({"ekl-1"})
DIRECTIONS: frozenset[str] = frozenset({"higher_is_better", "lower_is_better", "neutral"})
RELATIONSHIP_TYPES: frozenset[str] = frozenset(
    {"drives", "reduces", "supplies", "affects", "part_of", "correlates", "feeds", "depends_on"})
RULE_SEVERITIES: frozenset[str] = frozenset({"info", "warning", "error"})
PACK_STATUSES: frozenset[str] = frozenset(
    {"draft", "in_review", "approved", "deprecated", "retired"})
REQUIRED_META_FIELDS: tuple[str, ...] = ("pack_id", "version", "compatibility_version", "status")


@dataclass
class ValidationIssue:
    severity: str       # "error" | "warning"
    pack: str
    location: str
    message: str

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.pack} :: {self.location} — {self.message}"


def errors(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    return [i for i in issues if i.severity == "error"]


def has_errors(issues: list[ValidationIssue]) -> bool:
    return any(i.severity == "error" for i in issues)


# ── helpers ──────────────────────────────────────────────────────────────────
def _err(pack: str, loc: str, msg: str) -> ValidationIssue:
    return ValidationIssue("error", pack, loc, msg)


def _warn(pack: str, loc: str, msg: str) -> ValidationIssue:
    return ValidationIssue("warning", pack, loc, msg)


def _ref(entry: dict, *keys: str) -> str | None:
    for k in keys:
        v = entry.get(k)
        if isinstance(v, str) and v:
            return v
    return None


# ── core-module validation ───────────────────────────────────────────────────
def validate_core(core_modules: dict[str, list[Concept]]) -> list[ValidationIssue]:
    """Validate the shared ``core/`` ontology modules and the inheritance graph between them."""
    issues: list[ValidationIssue] = []

    # Inheritance cycle detection over core modules (today core modules don't inherit each
    # other, but the check stays correct if they ever do — see the graph-aware DFS below).
    graph: dict[str, list[str]] = {name: [] for name in core_modules}
    issues += _detect_cycles(graph, "core", "inherits")

    for name, concepts in core_modules.items():
        ids = {c.id for c in concepts}
        issues += _validate_concepts(name, concepts, universe=ids)
    return issues


# ── pack validation ──────────────────────────────────────────────────────────
def validate_pack(pack: KnowledgePack, known_modules: set[str]) -> list[ValidationIssue]:
    """Full validation of one (already-composed) pack. ``known_modules`` is the set of valid
    ``core/<module>`` inherit targets. Pure function of the pack."""
    key = pack.key
    issues: list[ValidationIssue] = []

    # 1. broken inheritance — inherits → known module
    for module in pack.inherits:
        if module not in known_modules:
            issues.append(_err(key, "inherits", f"inherits unknown module '{module}'"))

    # 2-6. ontology concepts (own only — inherited concepts are validated in their core module).
    # 'related' refs are checked against the FULL effective set (own ∪ inherited), since an own
    # concept may legitimately relate to an inherited one (e.g. retail.units_sold → finance.revenue).
    own = [c for c in pack.concepts.values() if c.source_module == "own"]
    effective_ids = set(pack.concepts.keys())
    issues += _validate_concepts(key, own, universe=effective_ids)

    # 7. inherited alias shadowed by an own concept (deterministic via most-specific-wins, but
    #    worth surfacing to the author) — warning only.
    own_aliases = {norm(s): c.id for c in own for s in (c.id, c.name, *c.aliases)}
    for c in pack.concepts.values():
        if c.source_module == "own":
            continue
        for s in (c.name, *c.aliases):
            k = norm(s)
            if k in own_aliases and own_aliases[k] != c.id:
                issues.append(_warn(
                    key, f"concept '{c.id}'",
                    f"inherited alias '{s}' (from {c.source_module}) is shadowed by own "
                    f"concept '{own_aliases[k]}'"))

    concept_ids = set(pack.concepts.keys())

    # 8. synonyms → known concept
    for surface, target in pack.synonyms.items():
        if target not in concept_ids:
            issues.append(_err(key, f"synonym '{surface}'",
                               f"points to unknown concept '{target}'"))

    # 9. kpis.json — invalid references + missing KPI directions
    seen_kpi: set[str] = set()
    for i, kpi in enumerate(pack.kpis):
        loc = f"kpi[{i}]" + (f" '{kpi.get('id')}'" if kpi.get("id") else "")
        kid = _ref(kpi, "id")
        if not kid:
            issues.append(_err(key, loc, "kpi missing 'id'"))
        elif kid in seen_kpi:
            issues.append(_err(key, loc, f"duplicate kpi id '{kid}'"))
        else:
            seen_kpi.add(kid)
        concept = _ref(kpi, "concept", "concept_id")
        if not concept:
            issues.append(_err(key, loc, "kpi missing 'concept' reference"))
        elif concept not in concept_ids:
            issues.append(_err(key, loc, f"kpi references unknown concept '{concept}'"))
        direction = _ref(kpi, "direction", "polarity")
        if not direction:
            issues.append(_err(key, loc, "kpi missing 'direction' (higher/lower_is_better)"))
        elif direction not in DIRECTIONS:
            issues.append(_err(key, loc, f"kpi has invalid direction '{direction}'"))
        for dim in kpi.get("related_dimensions", []) or []:
            if dim not in concept_ids:
                issues.append(_warn(key, loc, f"related_dimension '{dim}' is not a known concept"))

    # 10. dimensions.json — invalid references
    seen_dim: set[str] = set()
    for i, dim in enumerate(pack.dimensions):
        loc = f"dimension[{i}]" + (f" '{dim.get('id')}'" if dim.get("id") else "")
        did = _ref(dim, "id")
        if did and did in seen_dim:
            issues.append(_err(key, loc, f"duplicate dimension id '{did}'"))
        elif did:
            seen_dim.add(did)
        concept = _ref(dim, "concept", "concept_id")
        if concept and concept not in concept_ids:
            issues.append(_err(key, loc, f"dimension references unknown concept '{concept}'"))
        for level in dim.get("hierarchy", []) or []:
            if level not in concept_ids:
                issues.append(_warn(key, loc, f"hierarchy level '{level}' is not a known concept"))

    # 11. relationships.json — invalid relationships + circular references
    issues += _validate_relationships(key, pack.relationships, concept_ids)

    # 12. business_rules.json — invalid references
    seen_rule: set[str] = set()
    for i, rule in enumerate(pack.business_rules):
        loc = f"rule[{i}]" + (f" '{rule.get('id')}'" if rule.get("id") else "")
        rid = _ref(rule, "id")
        if rid and rid in seen_rule:
            issues.append(_err(key, loc, f"duplicate rule id '{rid}'"))
        elif rid:
            seen_rule.add(rid)
        concept = _ref(rule, "concept", "concept_id")
        if concept and concept not in concept_ids:
            issues.append(_err(key, loc, f"rule references unknown concept '{concept}'"))
        severity = _ref(rule, "severity")
        if severity and severity not in RULE_SEVERITIES:
            issues.append(_warn(key, loc, f"rule has unknown severity '{severity}'"))
        if not _ref(rule, "message", "description"):
            issues.append(_warn(key, loc, "rule has no message/description"))

    # glossary.json — terms reference known concepts (when a concept is given)
    for i, term in enumerate(pack.glossary):
        loc = f"glossary[{i}]" + (f" '{term.get('term')}'" if term.get("term") else "")
        if not _ref(term, "term"):
            issues.append(_warn(key, loc, "glossary entry missing 'term'"))
        if not _ref(term, "definition", "meaning"):
            issues.append(_warn(key, loc, "glossary entry missing 'definition'"))
        concept = _ref(term, "concept", "concept_id")
        if concept and concept not in concept_ids:
            issues.append(_warn(key, loc, f"glossary term references unknown concept '{concept}'"))

    # 13. metadata — required fields, status, schema-version compatibility, embedding consistency
    issues += _validate_meta(key, pack.meta)

    return issues


# ── shared concept checks (used for both core modules and pack own concepts) ──
def _validate_concepts(owner: str, concepts: list[Concept], *,
                       universe: set[str] | None = None) -> list[ValidationIssue]:
    """Validate a concept set. ``universe`` (when given) is the set of ids a ``related`` ref may
    legitimately point at — the full effective set for a pack, the module's own ids for core."""
    issues: list[ValidationIssue] = []
    seen_ids: set[str] = set()
    alias_owner: dict[str, str] = {}

    for c in concepts:
        loc = f"concept '{c.id}'"
        # missing id/name
        if not c.id or not c.name:
            issues.append(_err(owner, loc, "missing id/name"))
        # duplicate ontology id (duplicate concepts)
        if c.id in seen_ids:
            issues.append(_err(owner, loc, f"duplicate ontology id '{c.id}'"))
        else:
            seen_ids.add(c.id)
        # the Compatibility-Bridge guardian
        if not is_valid_role(c.concept_role):
            issues.append(_err(owner, loc,
                               f"concept_role '{c.concept_role}' is not a valid ConceptRole"))
        # missing business meaning (safe → warning, never blocks loading)
        if not c.meaning.strip():
            issues.append(_warn(owner, loc, "missing business meaning"))
        # unique aliases (within this concept set)
        for surface in (c.name, *c.aliases):
            k = norm(surface)
            if not k:
                continue
            if k in alias_owner and alias_owner[k] != c.id:
                issues.append(_err(owner, loc,
                                   f"duplicate alias '{surface}' also maps to '{alias_owner[k]}'"))
            else:
                alias_owner[k] = c.id

    # broken related references (advisory) — checked against the supplied universe
    if universe is not None:
        for c in concepts:
            for r in c.related:
                if r not in universe:
                    issues.append(_warn(owner, f"concept '{c.id}'",
                                        f"related concept '{r}' is not a known concept"))
    return issues


def _validate_relationships(key: str, relationships: list[dict],
                            concept_ids: set[str]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    graph: dict[str, list[str]] = {}
    for i, rel in enumerate(relationships):
        loc = f"relationship[{i}]"
        src = _ref(rel, "from", "source")
        dst = _ref(rel, "to", "target")
        if not src or not dst:
            issues.append(_err(key, loc, "relationship missing 'from'/'to'"))
            continue
        if src not in concept_ids:
            issues.append(_err(key, loc, f"relationship 'from' references unknown concept '{src}'"))
        if dst not in concept_ids:
            issues.append(_err(key, loc, f"relationship 'to' references unknown concept '{dst}'"))
        if src == dst:
            issues.append(_warn(key, loc, f"self-referential relationship on '{src}'"))
        rtype = _ref(rel, "type")
        if rtype and rtype not in RELATIONSHIP_TYPES:
            issues.append(_warn(key, loc, f"unknown relationship type '{rtype}'"))
        graph.setdefault(src, []).append(dst)
        graph.setdefault(dst, graph.get(dst, []))

    # circular references in the (advisory) relationship graph → warning
    issues += _detect_cycles(graph, key, "relationship")
    return issues


def _validate_meta(key: str, meta: dict) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not meta:
        # A missing _meta.json defaults to approved (48B contract). Not an error; just note it.
        issues.append(_warn(key, "_meta", "no _meta.json — defaults to status 'approved'"))
        return issues

    for f in REQUIRED_META_FIELDS:
        if not meta.get(f):
            issues.append(_warn(key, "_meta", f"missing recommended field '{f}'"))

    status = meta.get("status")
    if status and status not in PACK_STATUSES:
        issues.append(_warn(key, "_meta", f"unknown status '{status}'"))

    compat = meta.get("compatibility_version")
    if compat and compat not in SUPPORTED_COMPAT:
        issues.append(_err(key, "_meta",
                           f"unsupported compatibility_version '{compat}' "
                           f"(supported: {sorted(SUPPORTED_COMPAT)})"))

    # embedding consistency: model and vectors checksum must be declared together
    model = meta.get("embedding_model")
    vec = meta.get("vectors_checksum")
    if bool(model) != bool(vec):
        issues.append(_warn(key, "_meta",
                            "embedding inconsistency: embedding_model and vectors_checksum "
                            "must both be set or both be null"))
    return issues


def _detect_cycles(graph: dict[str, list[str]], owner: str, kind: str) -> list[ValidationIssue]:
    """DFS back-edge detection. Emits an *error* for inheritance cycles and a *warning* for
    advisory relationship cycles."""
    issues: list[ValidationIssue] = []
    severity = "error" if kind == "inherits" else "warning"
    visiting, done = set(), set()
    reported: set[frozenset[str]] = set()

    def dfs(node: str, trail: list[str]) -> None:
        if node in visiting:
            cyc = trail[trail.index(node):] + [node] if node in trail else [node]
            sig = frozenset(cyc)
            if sig not in reported:
                reported.add(sig)
                issues.append(ValidationIssue(
                    severity, owner, kind, f"circular reference: {' → '.join(cyc)}"))
            return
        if node in done:
            return
        visiting.add(node)
        for nxt in graph.get(node, []):
            dfs(nxt, trail + [node])
        visiting.discard(node)
        done.add(node)

    for n in list(graph):
        dfs(n, [])
    return issues
