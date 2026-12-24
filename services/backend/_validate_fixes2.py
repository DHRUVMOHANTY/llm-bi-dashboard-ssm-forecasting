"""Validate the 5 final BUY-readiness fixes."""
import json, re
A="/app/data/_audit"
def load(ds,k): return json.load(open(f"{A}/{ds}_{k}.json",encoding="utf-8"))
def alltext(o):
    out=[]
    def w(n):
        if isinstance(n,dict): [w(v) for v in n.values()]
        elif isinstance(n,list): [w(v) for v in n]
        elif isinstance(n,str): out.append(n)
    w(o); return " ".join(out)

for ds in ("chinook","northwind","superstore"):
    print("\n"+"="*58+f"\n{ds.upper()}\n"+"="*58)
    dash=load(ds,"dashboard"); memo=load(ds,"memo"); pres=load(ds,"presentation")
    blob=(alltext(dash)+" "+alltext(memo)+" "+alltext(pres))
    bl=blob.lower()
    # FIX1: meaningless dims
    bad_dims=[d for d in ("first name","last name","postal","zip","customer first name") if d in bl]
    print("FIX1 meaningless dims present:", bad_dims or "NONE")
    # FIX1: AVU spread insight
    avuspread = "average value per unit varies" in bl or "value per unit ranges" in bl
    print("FIX1 AVU-spread insight present:", "YES-BAD" if avuspread else "NO")
    # FIX5: impossible partition (count member >= total). Check dashboard insights for "Count ... N in X"
    imp=[]
    for w in dash.get("widgets",[]):
        if w.get("type")=="insight" and "count" in (w.get("title") or "").lower():
            imp.append(w.get("text"))
    print("FIX5 count-by-segment insights:", [str(x)[:80] for x in imp] or "none")
    # FIX2: BUILD scale-vs-build
    ld=dash.get("leadershipDecision") or {}
    act=(ld.get("recommendedAction") or "")
    recslide=[s for s in pres.get("slides",[]) if s.get("type")=="recommendation"]
    recs=[r.get("title") for r in (recslide[0].get("recommendations") if recslide else [])]
    print(f"DECISION={act!r} | REC slide={recs}")
    if "build" in act.lower():
        bad=[r for r in recs if re.search(r"scale|replicate|success model|expand", (r or "").lower())]
        print("  FIX2 build-vs-scale contradiction:", bad or "NONE")
    # FIX3: expand on small base
    sr=[s for s in memo.get("sections",[]) if "strategic recommendation" in s.get("title","").lower()]
    srtext=" ".join(sr[0].get("paragraphs",[])) if sr else ""
    expand_small = re.search(r"expand on[^.]*small base", srtext.lower())
    print("  FIX3 'expand on ...small base':", "YES-BAD" if expand_small else "NO")
    if "expand on" in srtext.lower(): print("     strat-rec:", srtext[:160].encode('ascii','replace').decode())
    # FIX4: no-time purity (only relevant if no dates)
    notetag = dash.get("trendAnalysisUnavailable")
    if notetag:
        temporal=[p for p in ("moved within recent ranges","period-to-period","forecast outlook","year-over-year","momentum") if p in bl]
        print("FIX4 (no-time) residual temporal language:", temporal or "NONE")
        fc_slides=[s.get("type") for s in pres.get("slides",[]) if s.get("type")=="forecast"]
        print("     forecast slides remaining:", fc_slides or "none")
    else:
        print("FIX4 dataset has time dimension (n/a)")
print("\nDONE")
