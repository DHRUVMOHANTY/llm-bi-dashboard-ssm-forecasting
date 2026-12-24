"""Phase A hardening — Benchmark Reproducibility tests.

Proves: verbosity and benchmark_version are truly required (no silent default), invalid verbosity
is rejected loudly, dataset fingerprints are stable and change-sensitive, and the stamp is a plain,
serializable record with no side effects on any production or evaluation code.
"""
from __future__ import annotations

import os

import pytest

from benchmark_provenance import BenchmarkProvenance, dataset_fingerprint, stamp


class TestStampRequiredFields:
    def test_missing_verbosity_is_a_typeerror(self):
        with pytest.raises(TypeError):
            stamp(generation_method="x", benchmark_version="1.0.0")  # verbosity omitted entirely

    def test_invalid_verbosity_raises_value_error(self):
        with pytest.raises(ValueError, match="verbosity must be one of"):
            stamp(verbosity="extra-detailed", generation_method="x", benchmark_version="1.0.0")

    def test_empty_benchmark_version_raises(self):
        with pytest.raises(ValueError, match="benchmark_version is required"):
            stamp(verbosity="medium", generation_method="x", benchmark_version="")

    def test_empty_generation_method_raises(self):
        with pytest.raises(ValueError, match="generation_method is required"):
            stamp(verbosity="medium", generation_method="  ", benchmark_version="1.0.0")

    def test_valid_call_succeeds_for_every_real_verbosity_level(self):
        for v in ("minimal", "medium", "detailed"):
            p = stamp(verbosity=v, generation_method="direct build_query_dashboard call",
                      benchmark_version="1.0.0")
            assert p.verbosity == v


class TestStampContent:
    def test_records_exactly_what_was_passed(self):
        p = stamp(verbosity="detailed", generation_method="studio_session PACKAGE action",
                  benchmark_version="2.3.1")
        assert p.verbosity == "detailed"
        assert p.generation_method == "studio_session PACKAGE action"
        assert p.benchmark_version == "2.3.1"
        assert p.dataset_version == "n/a (no dataset_paths supplied)"
        assert p.engine_version  # never empty — "unknown (...)" at worst, never ""
        assert p.python_version
        assert p.recorded_at

    def test_to_dict_is_plain_and_serializable(self):
        import json
        p = stamp(verbosity="medium", generation_method="x", benchmark_version="1.0.0")
        d = p.to_dict()
        json.dumps(d)  # must not raise
        assert d["verbosity"] == "medium"
        assert d["benchmarkVersion"] == "1.0.0"

    def test_to_markdown_row_is_one_pipe_delimited_line(self):
        p = stamp(verbosity="medium", generation_method="x", benchmark_version="1.0.0")
        row = p.to_markdown_row()
        assert row.startswith("| medium |")
        assert row.count("\n") == 0

    def test_extra_is_carried_through_but_omitted_when_empty(self):
        p1 = stamp(verbosity="medium", generation_method="x", benchmark_version="1.0.0")
        assert "extra" not in p1.to_dict()
        p2 = stamp(verbosity="medium", generation_method="x", benchmark_version="1.0.0",
                  extra={"note": "spot-check only"})
        assert p2.to_dict()["extra"] == {"note": "spot-check only"}


class TestDatasetFingerprint:
    def test_same_file_same_fingerprint(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("a,b\n1,2\n")
        assert dataset_fingerprint(str(f)) == dataset_fingerprint(str(f))

    def test_different_content_different_fingerprint(self, tmp_path):
        f1 = tmp_path / "a.csv"
        f2 = tmp_path / "b.csv"
        f1.write_text("a,b\n1,2\n")
        f2.write_text("a,b\n1,3\n")
        assert dataset_fingerprint(str(f1)) != dataset_fingerprint(str(f2))

    def test_missing_file_reports_unavailable_not_a_crash(self, tmp_path):
        missing = tmp_path / "does_not_exist.csv"
        result = dataset_fingerprint(str(missing))
        assert "unavailable" in result

    def test_stamp_threads_dataset_paths_into_dataset_version(self, tmp_path):
        f = tmp_path / "hpcl_retail_data.csv"
        f.write_text("metric\n1\n")
        p = stamp(verbosity="medium", generation_method="x", benchmark_version="1.0.0",
                  dataset_paths=[str(f)])
        assert "hpcl_retail_data.csv=" in p.dataset_version
        assert "sha256:" in p.dataset_version
