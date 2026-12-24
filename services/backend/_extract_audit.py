"""Flatten each generated artifact into the human-visible text an enterprise buyer sees."""
import json, os, glob

A = "/app/data/_audit"

def g(d, *path, default=None):
    for p in path:
        if isinstance(d, dict): d = d.get(p)
        else: return default
        if d is None: return default
    return d

def show_gov(d, out):
    if d.get("quarantined"):
        out.append(f"  ** QUARANTINED **  notice={d.get('governanceNotice')!r}")
    gv = d.get("governanceVerdict") or {}
    if gv:
        out.append(f"  governanceVerdict: ok={gv.get('ok')} score={gv.get('score')} reason={gv.get('reason')!r}")
    nc = d.get("narrativeConsistency") or {}
    if nc: out.append(f"  narrativeConsistency: score={nc.get('score')} archetype={nc.get('archetype')}")

def dump_dashboard(d, out):
    out.append(f"TITLE: {d.get('title')!r}")
    out.append(f"HEADLINE: {g(d,'headline','text') or d.get('headline')!r}")
    out.append(f"ARCHETYPE: {d.get('archetype')} | canonicalDecision: {json.dumps(d.get('canonicalDecision'))[:300]}")
    show_gov(d, out)
    es = d.get("executiveSummary") or {}
    if es:
        out.append(f"EXEC SUMMARY: {json.dumps(es)[:900]}")
    out.append("KPIs:")
    for w in (d.get("widgets") or []):
        if w.get("type") in ("kpi","metric") or "kpi" in str(w.get("type","")).lower():
            out.append(f"   - {w.get('title')!r} = {w.get('value')} {w.get('change') or w.get('delta') or ''} ({w.get('subtitle') or ''})")
    # quality
    q = d.get("quality") or {}
    if q: out.append(f"QUALITY: overall={q.get('overall')} renderable={q.get('renderable')}")
    ld = d.get("leadershipDecision") or d.get("decisionLayer") or {}
    if ld: out.append(f"DECISION: {json.dumps(ld)[:600]}")
    fc = d.get("forecast")
    if fc: out.append(f"FORECAST: {json.dumps(fc)[:500]}")

def dump_memo(d, out):
    out.append(f"TITLE: {d.get('title')!r}  SUBTITLE: {d.get('subtitle')!r}")
    out.append(f"HEADLINE: {g(d,'headline','text') or d.get('headline')!r}")
    out.append(f"ARCHETYPE: {d.get('archetype')}")
    show_gov(d, out)
    out.append(f"SUMMARY: {d.get('summary')!r}")
    out.append("METRICS:")
    for m in (d.get("metrics") or []):
        out.append(f"   - {m.get('label')}: {m.get('value')} {m.get('delta') or ''} {m.get('caption') or ''}")
    out.append("SECTIONS:")
    for s in (d.get("sections") or []):
        body = s.get("body") or s.get("content") or s.get("paragraphs") or ""
        if isinstance(body, list): body = " | ".join(str(x) for x in body)
        out.append(f"   [{s.get('heading') or s.get('title')}] {str(body)[:700]}")
    erc = d.get("entityRootCause") or {}
    if erc: out.append(f"ENTITY ROOT CAUSE: {json.dumps(erc)[:500]}")

def dump_pres(d, out):
    out.append(f"TITLE: {d.get('title')!r}  SUBTITLE: {d.get('subtitle')!r}")
    out.append(f"HEADLINE: {g(d,'headline','text') or d.get('headline')!r}")
    out.append(f"ARCHETYPE: {d.get('archetype')}  slideCount: {d.get('slideCount')}")
    show_gov(d, out)
    out.append("SLIDES:")
    for i, s in enumerate(d.get("slides") or []):
        bits = [s.get('title'), s.get('subtitle'), s.get('headline'), s.get('body'),
                s.get('label'), s.get('value'), s.get('context'), s.get('caption')]
        txt = " | ".join(str(b) for b in bits if b)
        # bullets / insights
        for k in ("bullets","points","insights","takeaways","items"):
            v = s.get(k)
            if isinstance(v, list):
                txt += " || " + " ; ".join(str(x.get('text') if isinstance(x,dict) else x) for x in v)
        out.append(f"   {i}. ({s.get('type')}) {txt[:600]}")

for f in sorted(glob.glob(f"{A}/*.json")):
    base = os.path.basename(f)
    if base.startswith("_"): continue
    d = json.load(open(f, encoding="utf-8"))
    out = [f"\n{'='*90}\n### {base}\n{'='*90}"]
    if "dashboard" in base: dump_dashboard(d, out)
    elif "memo" in base: dump_memo(d, out)
    elif "presentation" in base: dump_pres(d, out)
    txt = "\n".join(out)
    with open(f"{A}/TXT_{base}.txt", "w", encoding="utf-8") as fh:
        fh.write(txt)
print("extracted")
