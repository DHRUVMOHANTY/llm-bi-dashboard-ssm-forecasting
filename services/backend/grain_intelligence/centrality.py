"""
Relationship centrality (Phase 22, slice 4).

Scores each entity by how central it is in the join graph — a blend of *connectivity*
(how many relationships touch it) and *reachability* (how much of the model it can reach).
A fact that many dimensions hang off scores high. Used as a supporting signal for primary
fact selection (never the sole one — a highly connected dimension table must not beat the
measure-bearing fact). Pure function of ``SemanticModel.relationships``.
"""

from __future__ import annotations

from collections import deque

from semantic_model.models import SemanticModel


def relationship_centrality(model: SemanticModel) -> dict[str, float]:
    """Entity name → centrality in [0, 1] (degree-weighted, reachability-blended)."""
    names = [e.name for e in model.entities]
    if not names:
        return {}

    adj: dict[str, set[str]] = {n: set() for n in names}
    degree: dict[str, int] = {n: 0 for n in names}
    for r in model.relationships:
        if not r.is_active:
            continue
        if r.from_entity in adj and r.to_entity in adj:
            adj[r.from_entity].add(r.to_entity)
            adj[r.to_entity].add(r.from_entity)
            degree[r.from_entity] += 1
            degree[r.to_entity] += 1

    reach = {n: _reach_count(n, adj) for n in names}

    max_deg = max(degree.values()) or 1
    max_reach = max(reach.values()) or 1
    # Degree (local connectivity) dominates; reachability (global position) refines.
    return {
        n: round(0.65 * degree[n] / max_deg + 0.35 * reach[n] / max_reach, 4)
        for n in names
    }


def _reach_count(start: str, adj: dict[str, set[str]]) -> int:
    seen = {start}
    q = deque([start])
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return len(seen) - 1  # exclude self
