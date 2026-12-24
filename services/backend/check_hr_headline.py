import asyncio
from data_connectors.models import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from runtime_query_engine import default_engine
from executive_metric_intelligence import classify_metric, score_business_importance, hierarchy_preferred_headline

cfg = ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/hr_data.csv", display_name="hr")
eng = default_engine.get_bundle(cfg)
ranking = build_metric_ranking(eng.model, eng.catalog)

for name in ["Payroll Cost", "Employee Attrition Rate"]:
    p = ranking.profile(name)
    if p is None:
        print(name, "-> no profile found")
        continue
    c = classify_metric(name, p, None)
    score = score_business_importance(name, p, None, None)
    print(name, "tier=", p.tier, "role=", p.role, "raw_score=", p.importance_score,
          "class=", c.metric_class, "biscore=", score.score)

default = ranking.profiles
default_name = "Payroll Cost"
replacement = hierarchy_preferred_headline(default, default_name, None)
print("replacement:", replacement)
