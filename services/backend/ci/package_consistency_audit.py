"""
READ-ONLY audit script — Full Package vs Single Artifact Consistency Audit.

Not wired into any production path. Creates independent studio sessions on the SAME
dataset/config and drives Dashboard-only, Memo-only, Presentation-only, and Full Package
generation, then dumps:
  - the CanonicalExecutiveAnalysis fields built for each run
  - the persisted surface schemas' intelligence-relevant fields

...to JSON for offline diffing. Makes NO changes to production modules.
"""
from __future__ import annotations

import json
import sys

from data_connectors.models import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session

CFG = ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/hr_data.csv", display_name="HR")


def _kpi_values(schema: dict) -> dict:
    out = {}
    for w in (schema.get("widgets") or []):
        if isinstance(w, dict) and w.get("type") == "kpi":
            out[w.get("title")] = {
                "value": w.get("value"), "displayValue": w.get("displayValue"),
                "delta": w.get("delta") or w.get("deltaPct"),
                "semanticType": w.get("semanticType"),
            }
    for m in (schema.get("metrics") or []):
        if isinstance(m, dict):
            out[m.get("label")] = {"value": m.get("value"), "delta": m.get("delta_pct")}
    return out


def _rendered_figures(schema: dict) -> list:
    return [
        {"figure_id": e.get("figure_id"), "metric": e.get("metric"), "role": e.get("role"),
         "value": e.get("value"), "delta_pct": e.get("delta_pct"),
         "forecast_value": e.get("forecast_value"), "forecast_growth": e.get("forecast_growth"),
         "forecast_horizon": e.get("forecast_horizon")}
        for e in (schema.get("renderedFigures") or [])
    ]


def _forecast_narrative(schema: dict):
    return schema.get("forecastNarrative")


def _recs(schema: dict) -> list:
    out = []
    for r in (schema.get("recommendations") or []):
        if isinstance(r, dict):
            out.append({"action": r.get("action"), "rationale_len": len(r.get("rationale") or "")})
    return out


def _risks(schema: dict) -> list:
    risks = schema.get("risks") or schema.get("riskFlags") or []
    return [r.get("title") if isinstance(r, dict) else r for r in risks]


def _drivers(schema: dict) -> list:
    d = schema.get("drivers") or []
    return [x.get("name") if isinstance(x, dict) else x for x in d]


def _decision_layer(schema: dict):
    return schema.get("decisionLayer")


def _leadership_decision(schema: dict):
    return schema.get("leadershipDecision")


def _governance(schema: dict):
    return schema.get("governanceVerdict")


def _consistency(schema: dict):
    return schema.get("consistency")


def _analytics_consistency(schema: dict):
    return schema.get("analyticsConsistency")


def _cross_dataset(schema: dict):
    return schema.get("crossDatasetAudit")


def _story_thesis(schema: dict):
    return schema.get("storyThesis")


def snapshot_schema(schema: dict) -> dict:
    return {
        "title": schema.get("title"),
        "archetype": schema.get("archetype"),
        "kpis": _kpi_values(schema),
        "renderedFigures": _rendered_figures(schema),
        "forecastNarrative": _forecast_narrative(schema),
        "recommendations": _recs(schema),
        "risks": _risks(schema),
        "drivers": _drivers(schema),
        "decisionLayer": _decision_layer(schema),
        "leadershipDecision": _leadership_decision(schema),
        "governanceVerdict": _governance(schema),
        "consistency": _consistency(schema),
        "analyticsConsistency": _analytics_consistency(schema),
        "crossDatasetAudit": _cross_dataset(schema),
        "storyThesis": _story_thesis(schema),
        "bundleId": schema.get("bundleId"),
        "datasetId": schema.get("datasetId"),
        "executiveInsights": schema.get("executiveInsights"),
    }


def snapshot_ca(ca) -> dict:
    def _fc(v):
        try:
            return {"model": getattr(v, "model", None), "forecast": list(getattr(v, "forecast", []) or [])[:3],
                    "horizon": getattr(v, "horizon", None)}
        except Exception:
            return None

    forecasts = {}
    try:
        for k, v in (ca.forecasts or {}).items():
            forecasts[k] = _fc(v)
    except Exception:
        pass

    ranking_top = []
    try:
        profs = sorted(ca.ranking.profiles, key=lambda p: (-p.importance_score, p.name))[:5]
        ranking_top = [{"name": p.name, "tier": p.tier, "score": round(p.importance_score, 4)} for p in profs]
    except Exception:
        pass

    dp = ca.decision_package
    dp_snap = None
    if dp is not None:
        dp_snap = {
            "recommended_action": getattr(dp, "recommended_action", None),
            "sufficient": getattr(dp, "sufficient", None),
            "confidence": getattr(dp, "confidence", None),
        }

    eg = ca.evidence_graph
    eg_snap = None
    if eg is not None:
        eg_snap = {"nodes": len(getattr(eg, "nodes", []) or []),
                   "edges": len(getattr(eg, "edges", []) or []),
                   "traceability_score": getattr(eg, "traceability_score", None)}

    om = ca.outcome_model
    om_snap = None
    if om is not None:
        scen = getattr(om, "scenario", None)
        om_snap = {"expected_outcome": getattr(scen, "expected_outcome", None) if scen else None,
                   "confidence": getattr(scen, "confidence", None) if scen else None,
                   "uncertain": getattr(om, "uncertain", None)}

    ep = ca.execution_plan
    ep_snap = None
    if ep is not None:
        ep_snap = {"owner_type": getattr(ep, "owner_type", None),
                   "validation_first": getattr(ep, "validation_first", None),
                   "n_actions": len(getattr(ep, "actions", []) or [])}

    na = ca.narrative_authority
    na_snap = None
    if na is not None:
        na_snap = {"archetype": getattr(na, "archetype", None), "headline": getattr(na, "headline", None)}

    plaus = ca.plausibility
    plaus_snap = None
    if plaus is not None:
        plaus_snap = {"score": getattr(plaus, "score", None) or getattr(plaus, "overall_score", None)}

    reasoning = ca.reasoning
    reasoning_snap = None
    if reasoning is not None:
        reasoning_snap = {"objective": getattr(reasoning, "objective", None),
                          "n_contradictions": len(getattr(reasoning, "contradictions", []) or [])}

    return {
        "metric": ca.metric,
        "ranking_top5": ranking_top,
        "forecasts": forecasts,
        "narrative_authority": na_snap,
        "decision_package": dp_snap,
        "evidence_graph": eg_snap,
        "outcome_model": om_snap,
        "execution_plan": ep_snap,
        "plausibility": plaus_snap,
        "reasoning": reasoning_snap,
        "story_thesis_headline": (ca.story_thesis or {}).get("headline") if ca.story_thesis else None,
    }


def run_mode(label: str, message: str) -> dict:
    session = create_session(CFG)
    apply_message(session, message)
    ca = session.canonical_analysis
    result = {
        "label": label, "message": message,
        "canonical_analysis": snapshot_ca(ca) if ca is not None else None,
        "surfaces": {},
    }
    for art in session.artifacts:
        schema = session.schemas.get(art.id) or {}
        result["surfaces"][art.kind] = snapshot_schema(schema)
    return result


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "package_consistency_result.json"
    runs = {
        "dashboard_only": run_mode("dashboard_only", "build a dashboard on payroll cost"),
        "memo_only": run_mode("memo_only", "build a memo on payroll cost"),
        "presentation_only": run_mode("presentation_only", "build a presentation on payroll cost"),
        "full_package": run_mode("full_package", "build the full package on payroll cost"),
    }
    with open(out_path, "w") as f:
        json.dump(runs, f, indent=2, default=str)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
