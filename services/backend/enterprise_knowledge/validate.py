"""
Knowledge Validation (Phase 48B → 48D) — the ``knowledge validate`` gate (A10).

Thin orchestration over :mod:`enterprise_knowledge.checks`, which holds the pure, deterministic
check functions. This module composes them across a whole store and provides the CLI.

  • :func:`validate_store`     — validate every pack the (gated) store actually serves.
  • :func:`validate_tree`      — validate the ENTIRE tree, including packs the runtime gate would
                                  reject (built with ``gate=False``), so CI/authoring sees them.
  • ``python -m enterprise_knowledge.validate [root]`` — exits non-zero on any error.

``ValidationIssue`` and the severity helpers are re-exported from ``checks`` for back-compat.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .checks import (  # noqa: F401 — re-exported public surface
    ValidationIssue, errors, has_errors, validate_core, validate_pack,
)
from .loader import KnowledgeStore, get_store


def validate_store(store: KnowledgeStore | None = None) -> list[ValidationIssue]:
    """Validate the core modules and every pack the store serves. (A gated store has already
    refused invalid packs, so this reports on the *trusted* set.)"""
    store = store or get_store()
    issues = list(validate_core(store.core_modules()))
    known = set(store.core_modules())
    for pack in store.all_packs():
        issues += validate_pack(pack, known)
    return issues


def validate_tree(root: Path | str | None = None) -> list[ValidationIssue]:
    """Validate the full tree at ``root`` (default: shipped ``knowledge/``), INCLUDING packs the
    runtime gate would reject — this is the pre-registration / CI check an author runs."""
    store = KnowledgeStore(root=Path(root) if root else None, gate=False).load()
    return validate_store(store)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    root = argv[0] if argv else None
    issues = validate_tree(root)
    for i in issues:
        print(i)
    errs = errors(issues)
    warns = [i for i in issues if i.severity == "warning"]
    print(f"\nknowledge validate: {len(issues)} issue(s) — "
          f"{len(errs)} error(s), {len(warns)} warning(s).")
    return 1 if errs else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
