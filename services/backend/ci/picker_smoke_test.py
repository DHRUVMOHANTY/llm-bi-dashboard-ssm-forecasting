"""Standalone smoke test for the Smart KPI & Chart Picker endpoint (UX Sprint). Not wired into
any production path — creates a session, generates a dashboard, then calls the new picker
function directly (no HTTP) to verify it returns a sane KPI list."""
from __future__ import annotations

import json

from data_connectors.models import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session

CFG = ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/hr_data.csv", display_name="HR")


def main():
    session = create_session(CFG)
    turn = apply_message(session, "build a dashboard on payroll cost")
    dash = next(a for a in session.artifacts if a.kind == "dashboard")

    from api.dashboard import _picker_options_semantic, register_semantic_dashboard
    # register_semantic_dashboard already ran during generation via orchestrator._generate,
    # so _SEM_DASHBOARDS should already carry this dashboard id.
    result = _picker_options_semantic(dash.id)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
