# Benchmark Reproducibility

## The problem this solves

`REGRESSION_HISTORY.md` (Executive Platform Certification mission) found two benchmark runs
reporting Headline Accuracy at 28.6% and 71.4% for what looked like the same measurement. Neither
run had recorded what verbosity it used. It took a dedicated live investigation — including
discovering that the `PACKAGE` action silently overrides any caller-requested verbosity — to
determine the difference was measurement conditions, not platform behavior. That investigation
should not have been necessary; the two reports should have been self-evidently non-comparable
the moment someone opened them side by side.

## `services/backend/benchmark_provenance.py`

One function, `stamp(...)`, returns a `BenchmarkProvenance` record with 5 required-in-spirit
fields:

```python
from benchmark_provenance import stamp

provenance = stamp(
    verbosity="detailed",                                  # REQUIRED, no default
    generation_method="studio_session PACKAGE action",      # REQUIRED, no default
    benchmark_version="1.0.0",                               # REQUIRED, no default
    dataset_paths=["/app/data/hpcl_retail_data.csv", ...],   # optional — enables dataset_version
)
```

- **`verbosity`** — must be one of the platform's own three real levels (`minimal`/`medium`/
  `detailed`); anything else raises `ValueError` immediately, with a message pointing at
  `ARCHITECTURE_CERTIFICATION.md`'s finding for the specific case where a generation path (like
  `PACKAGE`) doesn't let the caller control verbosity — the guidance is "record what it actually
  produced," not "guess" or "leave blank."
- **`benchmark_version`** — a version string the benchmark author bumps whenever the methodology
  changes, so two reports carrying the same version number are known to be comparable, and two
  carrying different versions are a signal to check `REGRESSION_HISTORY.md`-style before comparing
  numbers directly.
- **`generation_method`** — free text, but required and non-empty (e.g. `"studio_session PACKAGE
  action"` vs. `"direct build_query_dashboard call"` — the exact distinction that caused this
  session's own comparability gap).
- **`dataset_version`** — auto-derived from a sha256 fingerprint of each dataset file (or a
  size+mtime fingerprint for anything too large to hash cheaply); "n/a (no dataset_paths supplied)"
  if the caller doesn't pass any, never a guessed value.
- **`engine_version`** — a git short-hash if the checkout is a git repo (`git:abc1234`); falls back
  to a `VERSION` file at the repo root if one exists; otherwise the honest string `"unknown (no git
  repo and no VERSION file found)"` — this repository is not currently a git checkout, so every
  provenance record stamped today will report `engine_version` as unknown, which is itself useful,
  disclosed information for a report reader, not a silently-missing field.

`to_dict()` gives a plain, JSON-serializable dict for embedding in a JSON report;
`to_markdown_row()` gives one pipe-delimited table row for embedding in a markdown report.

## What this module deliberately does not do

- It is **not wired into any existing benchmark script**. `RFC003_BENCHMARK.md`'s, `FINAL_
  BENCHMARK.md`'s, and every other benchmark this project has published were generated before this
  module existed and are not retroactively re-stamped — rewriting a prior mission's own capture
  script was out of this hardening mission's scope (and would itself have been a change to how a
  benchmark is generated, arguably analytics-adjacent). A future benchmark mission adopts it by
  calling `stamp()` in its own capture script and including the result in its own report.
- It computes no scores and reads no evidence — it is pure metadata about a run, not a participant
  in the run's own numbers.
- It does not force a specific report format — `to_dict()`/`to_markdown_row()` are conveniences,
  not a schema every future report must adopt verbatim.

## Recommended adoption for the next benchmark mission

`REGRESSION_HISTORY.md` explicitly recommends a controlled, medium-verbosity re-measurement of
Headline Accuracy and Objective Alignment to resolve this session's open question. Whoever runs
that re-measurement should call `stamp(verbosity="medium", generation_method="direct
build_query_dashboard call", benchmark_version="2.0.0", dataset_paths=[...])` and include the
result in its own report's header — at that point, this session's `detailed`-verbosity numbers and
the new `medium`-verbosity numbers become mechanically distinguishable by any future reader without
needing to re-derive the distinction from scratch, the way this session had to.

## Tests

`tests/test_benchmark_provenance.py` — 13 tests. Confirms: `verbosity` omitted entirely is a
`TypeError` (Python's own required-argument enforcement, not a custom check); an invalid verbosity
value, an empty `benchmark_version`, and an empty `generation_method` each raise a specific,
actionable `ValueError`; every real verbosity level is accepted; the stamp records exactly what was
passed; `to_dict()`/`to_markdown_row()` produce well-formed output; dataset fingerprints are stable
for an unchanged file and change when content changes; a missing dataset file reports
"unavailable," never crashes.
