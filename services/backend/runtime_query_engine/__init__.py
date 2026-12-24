"""
Runtime query engine (Phase 20, slice 7).

``default_engine.run(config, spec)`` is the one entry point the rest of the platform
uses to get data from any source: it builds (and caches) the semantic model, plans the
query, executes it (SQL for warehouses, pandas for files), and returns a shaped,
cached :class:`QueryResult`.
"""

from .engine import RuntimeQueryEngine, default_engine
from .models import ModelBundle, QueryResult, ResultColumn

__all__ = [
    "RuntimeQueryEngine",
    "default_engine",
    "QueryResult",
    "ResultColumn",
    "ModelBundle",
]
