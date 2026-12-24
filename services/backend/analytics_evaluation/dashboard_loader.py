"""
Phase 70, Step 1 — Discover Dashboards.

The platform already persists every generated dashboard as a JSON file at
``data/dashboards/*.json`` (``api/dashboard.py``'s file-based registry, loaded into the live
``_REGISTRY`` at process start and served by ``GET /api/dashboard/dashboard/{id}``). That directory
IS the workspace's accumulated corpus of generated dashboards — this module scans it directly
rather than re-deriving dashboards from raw datasets, so the framework evaluates what the platform
actually shipped, not a freshly-idealized re-run.

``CANONICAL_DOMAINS`` mirrors ``qa_engine.run_all.FULL_DATASETS`` verbatim (the same 14 domains/
files this whole session already treats as the platform's supported-domain set) — reused, not
re-invented, so "which domains does this platform support" has exactly one answer across both
Phase 66A's QA harness and this evaluation framework.
"""
from __future__ import annotations

import glob
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone

log = logging.getLogger(__name__)

_DASH_DIR = "/app/data/dashboards"
_DATA = "/app/data"

# domain_key -> (display label, connector kind, path kwarg, path, [dataset-name keywords], [industry/title keywords])
CANONICAL_DOMAINS: dict[str, dict] = {
    "retail":       {"label": "HPCL Retail", "kind": "csv", "path": f"{_DATA}/hpcl_retail_data.csv",
                      "dataset_kw": ("hpcl_retail", "retail_huge"), "text_kw": ("oil & gas", "india / retail")},
    "marketing":    {"label": "HPCL Marketing", "kind": "csv", "path": f"{_DATA}/marketing_data.csv",
                      "dataset_kw": ("marketing_data",), "text_kw": ("marketing",)},
    "pipeline":     {"label": "HPCL Pipeline", "kind": "csv", "path": f"{_DATA}/hpcl_pipeline_data.csv",
                      "dataset_kw": ("hpcl_pipeline",), "text_kw": ("pipeline",)},
    "lpg":          {"label": "HPCL LPG", "kind": "csv", "path": f"{_DATA}/hpcl_lpg_data.csv",
                      "dataset_kw": ("hpcl_lpg", "lpg_term"), "text_kw": ("lpg",)},
    "supply_chain": {"label": "Supply Chain", "kind": "csv", "path": f"{_DATA}/hpcl_supply_chain_data.csv",
                      "dataset_kw": ("supply_chain",), "text_kw": ("supply chain",)},
    "crm":          {"label": "CRM", "kind": "csv", "path": f"{_DATA}/crm_data.csv",
                      "dataset_kw": ("crm.db", "crm_data"), "text_kw": ("customer value",)},
    "finance":      {"label": "Finance", "kind": "csv", "path": f"{_DATA}/hpcl_finance_data.csv",
                      "dataset_kw": ("hpcl_finance",), "text_kw": ("finance",)},
    "hr":           {"label": "HR", "kind": "csv", "path": f"{_DATA}/hr_data.csv",
                      "dataset_kw": ("hr_data",), "text_kw": ("hr / workforce", "payroll")},
    "northwind":    {"label": "Northwind", "kind": "sqlite", "path": f"{_DATA}/northwind.db",
                      "dataset_kw": ("northwind",), "text_kw": ()},
    "chinook":      {"label": "Chinook", "kind": "sqlite", "path": f"{_DATA}/chinook.db",
                      "dataset_kw": ("chinook",), "text_kw": ()},
    "superstore":   {"label": "Superstore", "kind": "csv", "path": f"{_DATA}/superstore.csv",
                      "dataset_kw": ("superstore",), "text_kw": ()},
    "manufacturing":{"label": "Manufacturing", "kind": "csv", "path": f"{_DATA}/manufacturing_data.csv",
                      "dataset_kw": ("manufacturing_data", "p51_manufact"), "text_kw": ("manufacturing",)},
    "logistics":    {"label": "Logistics", "kind": "csv", "path": f"{_DATA}/logistics_data.csv",
                      "dataset_kw": ("logistics_data", "logistics_ext"), "text_kw": ("logistics",)},
    "saas":         {"label": "SaaS", "kind": "csv", "path": f"{_DATA}/saas_data.csv",
                      "dataset_kw": ("saas_data", "p51_saas"), "text_kw": ("saas", "recurring revenue")},
}


@dataclass
class RawDashboardFile:
    file_name: str
    path: str
    mtime: str
    schema: dict


def _blob(schema: dict) -> str:
    return " ".join(str(schema.get(k, "")) for k in ("industry", "datasetId", "title", "headline")).lower()


def classify_domain(schema: dict) -> str:
    """Best-effort domain classification from the schema's own industry/datasetId/title/headline —
    dataset-filename keywords checked first (most reliable), then industry/title text keywords.
    Returns "unclassified" (never a guessed wrong domain) when nothing matches."""
    blob = _blob(schema)
    for domain, spec in CANONICAL_DOMAINS.items():
        if any(kw in blob for kw in spec["dataset_kw"]):
            return domain
    for domain, spec in CANONICAL_DOMAINS.items():
        if any(kw in blob for kw in spec["text_kw"]):
            return domain
    return "unclassified"


def scan_registry(dash_dir: str = _DASH_DIR) -> list[RawDashboardFile]:
    """Every dashboard JSON currently on disk — the platform's real, accumulated corpus."""
    out = []
    for path in sorted(glob.glob(os.path.join(dash_dir, "*.json"))):
        try:
            schema = json.loads(open(path, encoding="utf-8").read())
        except Exception as e:
            log.warning("analytics_evaluation: skipping unreadable %s: %s", path, e)
            continue
        if not isinstance(schema, dict) or schema.get("deleted_at"):
            continue
        mtime = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc).isoformat()
        out.append(RawDashboardFile(file_name=os.path.basename(path), path=path, mtime=mtime, schema=schema))
    return out


def domains_present(files: list[RawDashboardFile]) -> set[str]:
    return {classify_domain(f.schema) for f in files} - {"unclassified"}


async def generate_dashboard_for_domain(domain: str) -> RawDashboardFile | None:
    """Step 1's "if a domain dashboard is missing, generate from data" fallback — creates a real
    Studio session on the domain's canonical sample dataset (the SAME file
    ``qa_engine.run_all.FULL_DATASETS`` already uses) and asks it to generate a dashboard, exactly
    the conversational path a user would take. The resulting dashboard is persisted to
    ``data/dashboards/`` by the existing dashboard-registration code (unchanged this phase) — this
    function only re-scans afterward to pick it up. Returns ``None`` (never fabricates a dashboard)
    if generation fails for any reason."""
    spec = CANONICAL_DOMAINS.get(domain)
    if spec is None:
        return None
    from data_connectors.models import ConnectionConfig, SourceKind
    from studio_session import apply_message, create_session, default_store

    kind = SourceKind.CSV if spec["kind"] == "csv" else SourceKind.SQLITE
    cfg = (ConnectionConfig(kind=kind, file_path=spec["path"]) if kind is SourceKind.CSV
           else ConnectionConfig(kind=kind, database=spec["path"]))

    def _generate():
        # ``apply_message`` internally calls its OWN ``asyncio.run(...)`` (studio_session's sync
        # turn pattern) to build the intelligence bundle. Calling it directly from inside THIS
        # coroutine — itself always awaited from an async evaluation driver — means an event loop
        # is already running, so that inner ``asyncio.run()`` raises immediately and is swallowed
        # by ``_session_intelligence``'s own broad except, silently returning a bundle-less/plan-
        # less dashboard (no headline, no recommendations) with no visible error. Running the sync
        # call chain in a worker thread (no running loop there) is what the real HTTP route already
        # gets for free (FastAPI executes a sync ``def`` endpoint in a thread pool) — this restores
        # that same safe execution context for evaluation-time generation.
        session = create_session(cfg)
        reply = apply_message(session, "Generate an executive dashboard")
        default_store.persist(session)
        return reply

    try:
        import asyncio
        reply = await asyncio.to_thread(_generate)
        log.info("analytics_evaluation: generated a fresh dashboard for domain=%s (%s)",
                  domain, getattr(reply, "artifact_id", None))
    except Exception as e:
        log.warning("analytics_evaluation: could not generate a dashboard for domain=%s: %s", domain, e)
        return None

    for f in scan_registry():
        if classify_domain(f.schema) == domain:
            return f
    return None


async def load_registry(*, fill_missing_domains: bool = True) -> tuple[list[RawDashboardFile], frozenset[str]]:
    """The full evaluation corpus: every dashboard already on disk, plus a freshly-generated one
    for any of the 14 canonical domains with no existing match. Returns (files, fresh_file_names) —
    the second so callers can flag which dashboards this run itself created.

    NOTE (honestly documented, not silently hidden): the platform's dashboard-id-from-path slug can
    collide across two genuinely different datasets whose paths truncate to the same prefix (e.g.
    ``hpcl_pipeline_data.csv`` and ``hpcl_supply_chain_data.csv`` were both observed to slug to
    ``app_data_hpc``) — generating the second overwrites the first's file ON DISK, even though both
    are captured correctly in-memory for THIS run (each ``RawDashboardFile`` snapshot is taken
    immediately after its own generation, before any later overwrite). A later, independent run
    would find the overwritten domain "missing" again. This is a pre-existing platform id-slugging
    behavior, not something this evaluation-only phase changes."""
    files = scan_registry()
    fresh: list[str] = []
    if fill_missing_domains:
        missing = set(CANONICAL_DOMAINS) - domains_present(files)
        for domain in sorted(missing):
            generated = await generate_dashboard_for_domain(domain)
            if generated is not None:
                files.append(generated)
                fresh.append(generated.file_name)
    return files, frozenset(fresh)
