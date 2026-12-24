import json, sys
sys.path.insert(0, "/app")
from golden_set import GOLDEN_SET
from analytics_evaluation.dashboard_loader import scan_registry
from analytics_evaluation.dashboard_parser import parse_dashboard
from analytics_evaluation.headline_evaluator import evaluate_headline
from analytics_evaluation.recommendation_evaluator import evaluate_recommendations
from analytics_evaluation.duplication_evaluator import evaluate_duplication
from analytics_evaluation.business_objective_evaluator import evaluate_business_objectives
from analytics_evaluation.money_bias_detector import findings_for, money_bias_score
from analytics_evaluation.confidence_evaluator import evaluate_confidence
from analytics_evaluation.forecast_evaluator import evaluate_forecasts
from analytics_evaluation.metric_selection_evaluator import evaluate_metric_selection

files = {f.file_name: f for f in scan_registry()}

out = {}
for domain, fname in GOLDEN_SET:
    raw = files.get(fname)
    if raw is None:
        out[fname] = {"error": "missing"}
        continue
    dash = parse_dashboard(raw)
    hq, hf = evaluate_headline(dash)
    rv, rf = evaluate_recommendations(dash)
    dp, df = evaluate_duplication(dash)
    oa, of = evaluate_business_objectives(dash)
    mb_findings = findings_for(dash)
    mb_score = money_bias_score(dash)
    cr, cf = evaluate_confidence(dash)
    fq, ff = evaluate_forecasts(dash)
    ms_score, msf = evaluate_metric_selection(dash)
    out[fname] = {
        "domain": domain,
        "headline_quality": hq, "headline_findings": [f_.code for f_ in hf],
        "rec_validity_pct": rv, "rec_findings": [f_.code for f_ in rf],
        "duplication_pct": dp, "duplication_findings": [f_.code for f_ in df],
        "objective_alignment_pct": oa, "objective_findings": [f_.code for f_ in of],
        "money_bias_findings": [f_.code for f_ in mb_findings], "money_bias_score": mb_score,
        "confidence_reliability_pct": cr, "confidence_findings": [f_.code for f_ in cf],
        "forecast_quality_pct": fq, "forecast_findings": [f_.code for f_ in ff],
        "metric_selection_money_share": ms_score, "metric_selection_findings": [f_.code for f_ in msf],
    }

with open("/app/evaluator_outputs.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, default=str)
print("wrote", len(out))
