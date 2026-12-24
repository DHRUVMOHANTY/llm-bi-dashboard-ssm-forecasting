"""
Phase 30.6 — cross-dataset contamination regression.

Two datasets that share a filename must NOT collide into one artifact id (the bug: basename-only
slug → same presentation/memo id → one dataset served another's content). Every surface built from
one bundle must carry the same dataset_id + bundle_id.

Run: pytest tests/test_cross_dataset_30_6.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from schema_assembler.presentation_builder import safe_dataset_slug


# ── id uniqueness (the contamination root cause) ─────────────────────────────────

class TestArtifactIdUniqueness:
    def test_same_basename_different_path_do_not_collide(self):
        a = safe_dataset_slug("/tmp/a/Sample - Superstore.csv")
        b = safe_dataset_slug("/tmp/b/Sample - Superstore.csv")
        assert a != b                                  # was identical before the fix
        for s in (a, b):
            assert "/" not in s and " " not in s and "\\" not in s

    def test_same_full_path_is_stable(self):
        # Deterministic: the SAME dataset always maps to the SAME id (so regeneration dedups).
        assert safe_dataset_slug("/data/x.csv") == safe_dataset_slug("/data/x.csv")

    def test_distinct_sources_distinct_ids(self):
        ids = {safe_dataset_slug(s) for s in
               ["/a/sales.csv", "/b/sales.csv", "northwind", "/app/data/northwind.db", ""]}
        assert len(ids) == 5

    def test_empty_is_route_safe(self):
        s = safe_dataset_slug("")
        assert s and "/" not in s and " " not in s


# ── bundle identity stamping ──────────────────────────────────────────────────────

class TestBundleIdentity:
    def test_bundle_has_unique_id_and_dataset_id_field(self):
        from enterprise_narrative import build_analytics_bundle
        from enterprise_narrative.narrative_arc import build_arc
        b1 = build_analytics_bundle([], "steady_state")
        b2 = build_analytics_bundle([], "steady_state")
        assert b1.bundle_id and b2.bundle_id and b1.bundle_id != b2.bundle_id
        assert hasattr(b1, "dataset_id")

    def test_dataset_key_uses_full_identity(self):
        from intelligence_layer import dataset_key
        cfg_a = SimpleNamespace(kind="csv", file_path="/a/sales.csv")
        cfg_b = SimpleNamespace(kind="csv", file_path="/b/sales.csv")
        assert dataset_key(cfg_a) != dataset_key(cfg_b)
        assert dataset_key(cfg_a) == "csv:/a/sales.csv"


# ── contamination guard ────────────────────────────────────────────────────────

class TestContaminationGuard:
    def _session(self, schemas):
        return SimpleNamespace(schemas=schemas)

    def test_guard_passes_when_all_surfaces_share_identity(self):
        from studio_session.orchestrator import _verify_no_contamination
        created = [SimpleNamespace(id="d", kind="dashboard"),
                   SimpleNamespace(id="p", kind="presentation"),
                   SimpleNamespace(id="m", kind="memo")]
        schemas = {a.id: {"datasetId": "csv:/x.csv", "bundleId": "abc"} for a in created}
        audit = _verify_no_contamination(self._session(schemas), created)
        assert audit["consistent"] is True
        assert schemas["d"]["crossDatasetAudit"]["consistent"] is True

    def test_guard_flags_a_leaked_artifact(self):
        from studio_session.orchestrator import _verify_no_contamination
        created = [SimpleNamespace(id="d", kind="dashboard"),
                   SimpleNamespace(id="p", kind="presentation"),
                   SimpleNamespace(id="m", kind="memo")]
        schemas = {
            "d": {"datasetId": "csv:/superstore.csv", "bundleId": "abc"},
            "p": {"datasetId": "sqlite:/northwind.db", "bundleId": "xyz"},   # leaked from another dataset
            "m": {"datasetId": "csv:/superstore.csv", "bundleId": "abc"},
        }
        audit = _verify_no_contamination(self._session(schemas), created)
        assert audit["consistent"] is False
        assert len(audit["datasets"]) == 2 and len(audit["bundles"]) == 2
