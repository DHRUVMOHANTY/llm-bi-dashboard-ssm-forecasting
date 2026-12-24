"""Validate the 6 BUY-readiness fixes on the freshly generated packages."""
import json, re
A="/app/data/_audit"
def load(ds,k): return json.load(open(f"{A}/{ds}_{k}.json",encoding="utf-8"))

FORBID={"hold":("expand","scale","accelerate","double down","increase investment"),
        "insufficient":("expand","scale","accelerate","invest","double down")}

for ds in ("chinook","northwind","superstore"):
    print("\n"+"="*60+f"\n{ds.upper()}\n"+"="*60)
    dash=load(ds,"dashboard"); memo=load(ds,"memo"); pres=load(ds,"presentation")
    ld=dash.get("leadershipDecision") or {}
    action=(ld.get("recommendedAction") or "")
    cls = "insufficient" if "insufficient" in action.lower() else "hold" if "hold" in action.lower() else "build"
    print(f"DECISION: {action!r} | conf {ld.get('confidence')} {ld.get('confidenceLabel')} | class={cls}")
    forbid=FORBID.get(cls,())
    # FIX1/6: recommendations conform + dedup
    recslide=[s for s in pres.get("slides",[]) if s.get("type")=="recommendation"]
    recs=[r.get("title") for r in (recslide[0].get("recommendations") if recslide else [])]
    print("REC slide:",recs)
    viol=[r for r in recs if forbid and any(re.search(r"\b"+v,r.lower()) for v in forbid)]
    dups=[r for r in set(recs) if recs.count(r)>1]
    print("  FIX1 rec contradictions:",viol or "NONE","| FIX6 dups:",dups or "NONE")
    # memo strategic recs
    sr=[s for s in memo.get("sections",[]) if "strategic recommendation" in s.get("title","").lower()]
    srp=sr[0].get("paragraphs") if sr else []
    srv=[p for p in srp if forbid and any(re.search(r"\b"+v,str(p).lower()) for v in forbid)]
    print("  memo strat-recs contradictions:",srv or "NONE")
    # FIX2: confidence
    cc=dash.get("canonicalConfidence")
    fo=[s for s in memo.get("sections",[]) if s.get("title")=="Forecast Outlook"]
    fotext=" ".join(fo[0].get("paragraphs",[])) if fo else ""
    hi=re.search(r"confidence[^.]*?\bis\s+high",fotext,re.I)
    print(f"  FIX2 canonicalConfidence={cc} | forecast says 'confidence high'? {'YES-BAD' if hi else 'no'}")
    # FIX3: small base
    go=[s for s in memo.get("sections",[]) if s.get("title")=="Growth Opportunities"]
    gotext=" ".join(go[0].get("paragraphs",[])) if go else ""
    smallbase="small base" in gotext.lower()
    matvanity=re.search(r"\+\d{3,}%.*material base",gotext)
    print(f"  FIX3 growth-opp: {'small-base framing' if smallbase else 'no small-base'} | inflated-material? {'YES-BAD' if matvanity else 'no'}")
    print("     ",gotext[:140].encode('ascii','replace').decode())
    # FIX4: AVU
    kpis=[w.get("title") for w in dash.get("widgets",[]) if w.get("type")=="kpi"]
    avu=[k for k in kpis if "per unit" in (k or "").lower()]
    print(f"  FIX4 headline KPIs: {kpis}")
    print(f"       AVU in headline? {'YES-BAD' if avu else 'NO-GOOD'}")
    memmetrics=[m.get("label") for m in memo.get("metrics",[])]
    print(f"       memo metrics: {memmetrics} | AVU? {'YES-BAD' if any('per unit' in (m or '').lower() for m in memmetrics) else 'NO'}")
    # FIX5: no-time
    head=dash.get("headline")
    trend=re.search(r"standing still|growing|declining|momentum",str(head),re.I)
    print(f"  FIX5 headline={head!r} | trend-language? {'YES' if trend else 'no'} | note={'yes' if dash.get('trendAnalysisUnavailable') else 'no'}")
print("\nDONE")
