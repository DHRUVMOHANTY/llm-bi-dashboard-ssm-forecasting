"""
Studio override layer (Phase 21, slice 3).

A per-artifact stack of :class:`OverrideOp` over the pristine generated schema. The
effective artifact is resolved by replaying the stack (``resolve_effective`` /
``effective_schema``) and written via ``persist_effective`` — edits are reversible
(pop an op) and never mutate the base.
"""

from .models import OpKind, OverrideOp
from .persist import effective_schema, persist_effective, repersist
from .resolve import resolve_effective

__all__ = [
    "OpKind", "OverrideOp",
    "resolve_effective", "effective_schema", "persist_effective", "repersist",
]
