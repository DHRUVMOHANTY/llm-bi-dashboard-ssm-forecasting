"""UI/QA defect scan over the 12 generated artifacts: find what renders empty/null/duplicate/placeholder."""
import json, glob, os
A = "/app/data/_audit"

def scan_dashboard(name, d, R):
    # duplicate KPIs by computed value+sparkline
    seen = {}
    kpis = [w for w in (d.get("widgets") or []) if w.get("type") == "kpi"]
    for w in kpis:
        cd = w.get("computedData") or {}
        key = (cd.get("value"), tuple((cd.get("sparkline") or [])[:5]))
        if key in seen and key[0] is not None:
            R.append(("P1", f"{name} dashboard", f"DUPLICATE KPI: '{w.get('title')}' identical value+sparkline to '{seen[key]}' (value={cd.get('value')})"))
        else:
            seen[key] = w.get("title")
        # null/None computed value rendered
        if cd.get("value") is None:
            R.append(("P0", f"{name} dashboard", f"KPI '{w.get('title')}' computedData.value is NULL"))
        # changePercent present but no comparison label / context
        if cd.get("changePercent") is not None and not w.get("comparison"):
            pass
    # insight widgets empty text
    for w in (d.get("widgets") or []):
        if w.get("type") == "insight":
            if not (w.get("text") or "").strip():
                R.append(("P1", f"{name} dashboard", f"INSIGHT card '{w.get('title')}' has EMPTY body text"))
            if w.get("severity") and not (w.get("text") or ""):
                R.append(("P2", f"{name} dashboard", f"INSIGHT '{w.get('title')}' has severity='{w.get('severity')}' but no explanatory text"))
    # forecast cards present but not renderable
    for f in (d.get("forecast") or []):
        if f.get("renderable") is False:
            R.append(("P1", f"{name} dashboard", f"FORECAST block for '{f.get('selected_metric')}' renderable=false (quality {f.get('forecast_quality')}) — should collapse, reason='{f.get('reason')}'"))
    # unavailable field
    un = d.get("unavailable")
    if un:
        R.append(("P2", f"{name} dashboard", f"'unavailable' surfaced: {json.dumps(un, default=str)[:200]}"))
    # quality null but renderable true
    q = d.get("quality") or {}
    if q.get("overall") is None and q.get("renderable"):
        R.append(("P2", f"{name} dashboard", "quality.overall is NULL but renderable=true (score card would render blank)"))
    # canonical vs leadership decision conflict
    cdz = (d.get("canonicalDecision") or {})
    ld = (d.get("leadershipDecision") or d.get("decisionLayer") or {})
    if cdz and ld:
        ca = cdz.get("optionA") if cdz.get("chosen") == "A" else cdz.get("optionB")
        la = ld.get("recommendedAction")
        if ca and la and "insufficient" in (la or "").lower() and "insufficient" not in (ca or "").lower():
            R.append(("P0", f"{name} dashboard", f"DECISION CONFLICT: canonicalDecision='{ca}' but leadershipDecision='{la}'"))

def scan_memo(name, d, R):
    quar = bool(d.get("quarantined"))
    # paragraphs present despite quarantine
    nonempty = [s.get("title") for s in (d.get("sections") or []) if (s.get("paragraphs") or [])]
    if quar and nonempty:
        R.append(("P0", f"{name} memo", f"QUARANTINED but renders full narrative sections: {nonempty}"))
    # empty list items inside paragraphs / evidence
    for s in (d.get("sections") or []):
        paras = s.get("paragraphs") or []
        empties = [i for i, p in enumerate(paras) if not str(p).strip()]
        if empties:
            R.append(("P1", f"{name} memo", f"section '{s.get('title')}' has {len(empties)} EMPTY list item(s) (blank bullets)"))
        # numbered list with gaps e.g. '1. x 2.  3. y'
        joined = " ".join(paras)
        import re
        if re.search(r"\d+\.\s+\d+\.", joined) or re.search(r"\d+\.\s*$", joined.strip()):
            R.append(("P1", f"{name} memo", f"section '{s.get('title')}' numbered list has GAP/blank entry: {joined[:120]!r}"))
    # metric formatting anomalies
    for m in (d.get("metrics") or []):
        v = str(m.get("value") or "")
        if m.get("label") and "%" in v:
            R.append(("info", f"{name} memo", f"metric '{m.get('label')}' = {v}"))

def scan_pres(name, d, R):
    for i, s in enumerate(d.get("slides") or []):
        t = s.get("type")
        # decisionEvidence with 0 signals
        blob = json.dumps(s, default=str).lower()
        if t == "decisionevidence" and ("0 supporting" in blob or "traceability 0" in blob or "0/100" in blob):
            R.append(("P1", f"{name} pres", f"slide {i} 'Why We Believe This' renders with 0 signals / traceability 0/100 (empty evidence card)"))
        if t in ("decisionrecommendation","outcomescenarios","executionroadmap") and "insufficient evidence" in blob:
            R.append(("P1", f"{name} pres", f"slide {i} ({t}) renders a full decision/execution card around 'insufficient evidence' (should collapse)"))
        if t == "summary":
            # dataset size line
            import re
            for k in ("bullets","points","items","takeaways"):
                for b in (s.get(k) or []):
                    txt = b.get("text") if isinstance(b, dict) else b
                    if txt and "record" in str(txt).lower():
                        import re as _re2
                        m = _re2.search(r"([\d,]+)\s+records", str(txt))
                        n = int(m.group(1).replace(",", "")) if m else 0
                        if n < 100:  # only flag implausibly tiny/zero counts
                            R.append(("P0", f"{name} pres", f"Key Takeaways dataset line: {str(txt)!r}"))
                    if txt and re.search(r"\(\+?\d+%\)", str(txt)):
                        R.append(("P1", f"{name} pres", f"Key Takeaways presents a %-figure as a takeaway: {str(txt)!r}"))

R = []
for f in sorted(glob.glob(f"{A}/*.json")):
    base = os.path.basename(f)
    if base.startswith("_"): continue
    d = json.load(open(f, encoding="utf-8"))
    if "dashboard" in base: scan_dashboard(base.split("_")[0], d, R)
    elif "memo" in base: scan_memo(base.split("_")[0], d, R)
    elif "presentation" in base: scan_pres(base.split("_")[0], d, R)

order = {"P0":0,"P1":1,"P2":2,"info":3}
for sev, where, msg in sorted(R, key=lambda x: (order.get(x[0],9), x[1])):
    print(f"[{sev}] {where}: {msg}".encode("ascii","replace").decode())
