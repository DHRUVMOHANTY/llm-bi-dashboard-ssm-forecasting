"""
Phase 26 S7 — tests for the Artifact Consistency Gate.

The gate reads three fields from the session:
  - session.analytics_bundle  (duck-typed; only .archetype_id accessed)
  - session.artifacts         (list of objects with .id and .kind)
  - session.schemas           (dict[artifact_id, dict] — pristine base schemas)

All session objects are SimpleNamespace stubs — no ConnectionConfig, no I/O.

Run: pytest tests/test_artifact_consistency.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from enterprise_narrative.artifact_consistency import (
    ConsistencyReport,
    ConsistencyViolation,
    check_consistency,
    enforce_alignment,
)


# ── Fixture helpers ───────────────────────────────────────────────────────────

def _bundle(archetype_id: str = "growth_story") -> SimpleNamespace:
    return SimpleNamespace(archetype_id=archetype_id)


def _artifact(artifact_id: str, kind: str = "dashboard") -> SimpleNamespace:
    return SimpleNamespace(id=artifact_id, kind=kind)


def _session(
    bundle=None,
    artifacts: list | None = None,
    schemas: dict | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        analytics_bundle=bundle,
        artifacts=artifacts or [],
        schemas=schemas or {},
    )


def _three_surface_session(
    bundle_archetype: str = "growth_story",
    dash_archetype: str = "growth_story",
    pres_archetype: str = "growth_story",
    memo_archetype: str = "growth_story",
) -> SimpleNamespace:
    """Session with three surfaces — vary archetypes to test divergence."""
    return _session(
        bundle=_bundle(bundle_archetype),
        artifacts=[
            _artifact("dash-1", "dashboard"),
            _artifact("pres-1", "presentation"),
            _artifact("memo-1", "memo"),
        ],
        schemas={
            "dash-1": {"archetype": dash_archetype, "dashboardId": "dash-1"},
            "pres-1": {"archetype": pres_archetype, "presentationId": "pres-1"},
            "memo-1": {"archetype": memo_archetype, "memoId": "memo-1"},
        },
    )


# ── ConsistencyReport model ───────────────────────────────────────────────────

class TestConsistencyReportModel:
    def test_consistent_report_has_no_violations(self):
        r = ConsistencyReport(consistent=True, bundle_archetype="growth_story")
        assert r.violations == []
        assert r.patched_ids == []

    def test_inconsistent_report_stores_violations(self):
        v = ConsistencyViolation(
            artifact_id="dash-1", artifact_kind="dashboard",
            surface_archetype="risk_alert", expected_archetype="growth_story",
        )
        r = ConsistencyReport(consistent=False, bundle_archetype="growth_story", violations=[v])
        assert len(r.violations) == 1
        assert r.violations[0].artifact_id == "dash-1"

    def test_violation_fields_accessible(self):
        v = ConsistencyViolation(
            artifact_id="pres-1", artifact_kind="presentation",
            surface_archetype=None, expected_archetype="turnaround",
        )
        assert v.surface_archetype is None
        assert v.expected_archetype == "turnaround"
        assert v.artifact_kind == "presentation"


# ── check_consistency ─────────────────────────────────────────────────────────

class TestCheckConsistency:
    def test_no_bundle_is_trivially_consistent(self):
        s = _session(bundle=None, artifacts=[_artifact("dash-1")],
                     schemas={"dash-1": {"archetype": "growth_story"}})
        r = check_consistency(s)
        assert r.consistent is True
        assert r.bundle_archetype is None
        assert r.violations == []

    def test_all_surfaces_match_bundle_is_consistent(self):
        s = _three_surface_session("growth_story", "growth_story", "growth_story", "growth_story")
        r = check_consistency(s)
        assert r.consistent is True
        assert r.violations == []
        assert r.bundle_archetype == "growth_story"

    def test_one_surface_diverges_produces_violation(self):
        s = _three_surface_session(
            bundle_archetype="growth_story",
            dash_archetype="risk_alert",    # diverges
            pres_archetype="growth_story",
            memo_archetype="growth_story",
        )
        r = check_consistency(s)
        assert r.consistent is False
        assert len(r.violations) == 1
        v = r.violations[0]
        assert v.artifact_id == "dash-1"
        assert v.artifact_kind == "dashboard"
        assert v.surface_archetype == "risk_alert"
        assert v.expected_archetype == "growth_story"

    def test_all_three_surfaces_diverge(self):
        s = _three_surface_session(
            bundle_archetype="turnaround",
            dash_archetype="growth_story",
            pres_archetype="risk_alert",
            memo_archetype="steady_state",
        )
        r = check_consistency(s)
        assert r.consistent is False
        assert len(r.violations) == 3

    def test_artifact_with_no_schema_is_skipped(self):
        s = _session(
            bundle=_bundle("growth_story"),
            artifacts=[_artifact("dash-1"), _artifact("missing-1")],
            schemas={"dash-1": {"archetype": "growth_story"}},  # missing-1 has no schema
        )
        r = check_consistency(s)
        assert r.consistent is True
        assert r.violations == []

    def test_schema_with_none_archetype_is_a_violation(self):
        s = _session(
            bundle=_bundle("growth_story"),
            artifacts=[_artifact("dash-1")],
            schemas={"dash-1": {"archetype": None}},
        )
        r = check_consistency(s)
        assert r.consistent is False
        assert r.violations[0].surface_archetype is None

    def test_schema_with_missing_archetype_key_is_a_violation(self):
        s = _session(
            bundle=_bundle("growth_story"),
            artifacts=[_artifact("dash-1")],
            schemas={"dash-1": {}},   # no "archetype" key at all
        )
        r = check_consistency(s)
        assert r.consistent is False
        assert r.violations[0].surface_archetype is None

    def test_empty_artifacts_list_is_consistent(self):
        s = _session(bundle=_bundle("growth_story"), artifacts=[], schemas={})
        r = check_consistency(s)
        assert r.consistent is True

    def test_bundle_archetype_echoed_in_report(self):
        s = _three_surface_session("risk_alert")
        r = check_consistency(s)
        assert r.bundle_archetype == "risk_alert"

    def test_check_has_no_side_effects_on_schemas(self):
        schemas = {"dash-1": {"archetype": "risk_alert"}}
        s = _session(bundle=_bundle("growth_story"),
                     artifacts=[_artifact("dash-1")], schemas=schemas)
        check_consistency(s)
        assert schemas["dash-1"]["archetype"] == "risk_alert"  # unchanged


# ── enforce_alignment ─────────────────────────────────────────────────────────

class TestEnforceAlignment:
    def test_already_consistent_returns_consistent_no_patches(self):
        s = _three_surface_session("growth_story")
        r = enforce_alignment(s)
        assert r.consistent is True
        assert r.patched_ids == []
        assert r.violations == []

    def test_one_violation_patched(self):
        s = _three_surface_session(
            bundle_archetype="growth_story",
            dash_archetype="risk_alert",   # diverges
            pres_archetype="growth_story",
            memo_archetype="growth_story",
        )
        r = enforce_alignment(s)
        assert r.consistent is True
        assert "dash-1" in r.patched_ids
        assert len(r.patched_ids) == 1

    def test_schema_archetype_updated_in_place(self):
        s = _three_surface_session(
            bundle_archetype="growth_story",
            dash_archetype="risk_alert",
            pres_archetype="growth_story",
            memo_archetype="growth_story",
        )
        enforce_alignment(s)
        assert s.schemas["dash-1"]["archetype"] == "growth_story"

    def test_all_three_violations_all_patched(self):
        s = _three_surface_session(
            bundle_archetype="turnaround",
            dash_archetype="growth_story",
            pres_archetype="risk_alert",
            memo_archetype="steady_state",
        )
        r = enforce_alignment(s)
        assert r.consistent is True
        assert set(r.patched_ids) == {"dash-1", "pres-1", "memo-1"}

    def test_all_three_schemas_corrected_after_enforcement(self):
        s = _three_surface_session(
            bundle_archetype="turnaround",
            dash_archetype="growth_story",
            pres_archetype="risk_alert",
            memo_archetype="steady_state",
        )
        enforce_alignment(s)
        for schema in s.schemas.values():
            assert schema["archetype"] == "turnaround"

    def test_violations_preserved_for_audit(self):
        s = _three_surface_session(
            bundle_archetype="growth_story",
            dash_archetype="risk_alert",
            pres_archetype="growth_story",
            memo_archetype="growth_story",
        )
        r = enforce_alignment(s)
        # Even though consistent=True post-enforcement, violations shows what was wrong
        assert len(r.violations) == 1
        assert r.violations[0].surface_archetype == "risk_alert"
        assert r.violations[0].expected_archetype == "growth_story"

    def test_no_bundle_is_noop(self):
        s = _session(bundle=None,
                     artifacts=[_artifact("dash-1")],
                     schemas={"dash-1": {"archetype": "risk_alert"}})
        r = enforce_alignment(s)
        assert r.consistent is True
        assert r.patched_ids == []
        assert s.schemas["dash-1"]["archetype"] == "risk_alert"   # untouched

    def test_missing_schema_artifact_not_in_patched(self):
        s = _session(
            bundle=_bundle("growth_story"),
            artifacts=[_artifact("dash-1"), _artifact("ghost-1")],
            schemas={"dash-1": {"archetype": "risk_alert"}},  # ghost-1 has no schema
        )
        r = enforce_alignment(s)
        assert "ghost-1" not in r.patched_ids
        assert "dash-1" in r.patched_ids

    def test_other_schema_fields_preserved_after_patch(self):
        s = _session(
            bundle=_bundle("growth_story"),
            artifacts=[_artifact("dash-1", "dashboard")],
            schemas={"dash-1": {"archetype": "risk_alert", "dashboardId": "dash-1",
                                "widgets": [1, 2, 3]}},
        )
        enforce_alignment(s)
        assert s.schemas["dash-1"]["dashboardId"] == "dash-1"
        assert s.schemas["dash-1"]["widgets"] == [1, 2, 3]

    def test_post_enforcement_check_is_consistent(self):
        s = _three_surface_session(
            bundle_archetype="turnaround",
            dash_archetype="growth_story",
            pres_archetype="steady_state",
            memo_archetype="risk_alert",
        )
        enforce_alignment(s)
        r2 = check_consistency(s)
        assert r2.consistent is True
        assert r2.violations == []


# ── Public API surface ────────────────────────────────────────────────────────

class TestPublicImports:
    def test_top_level_package_exports(self):
        from enterprise_narrative import (
            ConsistencyReport,
            ConsistencyViolation,
            check_consistency,
            enforce_alignment,
        )
        assert callable(check_consistency)
        assert callable(enforce_alignment)
        assert issubclass(ConsistencyReport, object)
        assert issubclass(ConsistencyViolation, object)
