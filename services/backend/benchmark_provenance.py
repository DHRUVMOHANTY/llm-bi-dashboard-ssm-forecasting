"""Phase A hardening — Benchmark Reproducibility.

Every benchmark this project has published (BENCHMARK_REPORT.md, RFC001_BENCHMARK.md,
RFC003_BENCHMARK.md, FINAL_BENCHMARK.md, ...) reported the numbers it measured, but not always the
conditions under which they were measured. `REGRESSION_HISTORY.md`'s central, still-open finding
is exactly this gap: two benchmark runs measured Headline Accuracy at 28.6% and 71.4% respectively,
and it took a dedicated certification mission's own live investigation to discover the difference
was `verbosity` ("medium" vs "detailed"), not a real change in platform behavior — a fact neither
benchmark had recorded about itself.

This module is additive and mechanical: it stamps a small, explicit provenance record onto a
benchmark run. It computes no scores, changes no evaluator, and is never called from any existing
production or evaluation code path — a future benchmark script opts in by calling `stamp()` and
including its return value in the report it writes. Nothing about `qa_engine`, `analytics_
evaluation`, or `business_plausibility` is touched by adding this.

`verbosity` and `benchmark_version` have no default — omitting either is a caller bug, not a
silently-accepted gap, so both are required keyword arguments with no fallback value. Every other
field is auto-derived where a reliable signal exists, and reported as "unknown" (never guessed)
where it doesn't, so a report reader can tell "we didn't record this" apart from a real value.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class BenchmarkProvenance:
    """One benchmark run's recorded conditions. Every field is a plain string so this serializes
    identically however the caller chooses to persist it (JSON, a markdown table row, ...)."""
    verbosity: str
    generation_method: str
    benchmark_version: str
    dataset_version: str
    engine_version: str
    python_version: str
    recorded_at: str
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "verbosity": self.verbosity,
            "generationMethod": self.generation_method,
            "benchmarkVersion": self.benchmark_version,
            "datasetVersion": self.dataset_version,
            "engineVersion": self.engine_version,
            "pythonVersion": self.python_version,
            "recordedAt": self.recorded_at,
            **({"extra": self.extra} if self.extra else {}),
        }

    def to_markdown_row(self) -> str:
        return (f"| {self.verbosity} | {self.generation_method} | {self.dataset_version} "
                f"| {self.engine_version} | {self.benchmark_version} | {self.recorded_at} |")


_ALLOWED_VERBOSITY = {"minimal", "medium", "detailed"}


def _engine_version() -> str:
    """Best-effort: a git commit hash if this checkout is a git repo, else 'unknown (no git repo
    and no VERSION file found)'. Never fabricated — an ops reader must be able to trust that a
    non-'unknown' value is real."""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=os.path.dirname(__file__),
                             capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            return f"git:{out.stdout.strip()}"
    except Exception:
        pass
    version_file = os.path.join(os.path.dirname(__file__), "..", "..", "VERSION")
    if os.path.isfile(version_file):
        try:
            return f"file:{open(version_file).read().strip()}"
        except Exception:
            pass
    return "unknown (no git repo and no VERSION file found)"


def dataset_fingerprint(path: str) -> str:
    """A stable, cheap fingerprint for one dataset file — sha256 of its bytes if it's small enough
    to read fully (every canonical domain's CSV/SQLite file in this project is), else a size+mtime
    fingerprint for anything larger. Two runs against a genuinely unchanged file always agree; a
    single byte of drift never does."""
    try:
        size = os.path.getsize(path)
        if size <= 50_000_000:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            return f"sha256:{h.hexdigest()[:16]}"
        mtime = os.path.getmtime(path)
        return f"size{size}_mtime{int(mtime)}"
    except OSError as e:
        return f"unavailable ({e})"


def stamp(*, verbosity: str, generation_method: str, benchmark_version: str,
          dataset_paths: list[str] | None = None, extra: dict | None = None) -> BenchmarkProvenance:
    """Build a provenance record for one benchmark run. Called explicitly by the benchmark script
    itself — this module has no autouse hook and no default; a report with no `stamp()` call
    simply has no provenance recorded, same as every benchmark before this one, so the gap is
    always visible in the report's own content, never hidden by an implicit default.

    Raises ``ValueError`` (not a silent fallback) if ``verbosity`` isn't one of the platform's own
    three verbosity levels, or if ``benchmark_version`` is empty — "No benchmark may silently
    inherit defaults" means an invalid or missing value must fail loudly, not degrade quietly.
    """
    if verbosity not in _ALLOWED_VERBOSITY:
        raise ValueError(f"verbosity must be one of {sorted(_ALLOWED_VERBOSITY)}, got {verbosity!r} — "
                         f"if the generation method doesn't let you control verbosity (see "
                         f"ARCHITECTURE_CERTIFICATION.md's PACKAGE-action finding), record the value "
                         f"it actually produced, don't guess or omit it")
    if not benchmark_version or not benchmark_version.strip():
        raise ValueError("benchmark_version is required and must be non-empty — bump it whenever "
                         "this benchmark's methodology changes, so two reports with the same version "
                         "number are known to be methodologically comparable")
    if not generation_method or not generation_method.strip():
        raise ValueError("generation_method is required and must be non-empty (e.g. "
                         "'studio_session PACKAGE action' or 'build_query_dashboard direct call')")

    dataset_version = "n/a (no dataset_paths supplied)"
    if dataset_paths:
        fps = [f"{os.path.basename(p)}={dataset_fingerprint(p)}" for p in sorted(dataset_paths)]
        dataset_version = ";".join(fps)

    return BenchmarkProvenance(
        verbosity=verbosity,
        generation_method=generation_method,
        benchmark_version=benchmark_version,
        dataset_version=dataset_version,
        engine_version=_engine_version(),
        python_version=sys.version.split()[0],
        recorded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        extra=extra or {},
    )
