"""
Phase 66A — Executive Intelligence Quality Assurance Engine.

A read-only audit tool over the existing reasoning pipeline. It creates no new reasoning engine,
recommendation engine, root-cause engine, narrator, or adapter — it calls the ones that already
ship (``intelligence_layer``, ``decision_intelligence``, ``analysis_planner``, ``risk_engine``,
``recommendation_engine``, ``enterprise_knowledge``) and scores what they returned against 7
quality checks (driver quality, recommendation quality, risk quality, forecast quality, executive
narrative completeness, consistency, traceability).

Usage (inside the backend container, EKL packs on disk)::

    python -m qa_engine.run_all

writes ``qa_engine/phase66a_results.json`` — the machine-readable scorecard input consumed to
produce ``EXECUTIVE_QUALITY_SCORECARD.md`` / ``QUALITY_DEFECT_REGISTER.md`` /
``PHASE_66A_EXECUTIVE_QA_REPORT.md`` at the repo root.

Meant to be re-run on future releases as the platform's objective quality baseline — not a
one-off script.
"""
