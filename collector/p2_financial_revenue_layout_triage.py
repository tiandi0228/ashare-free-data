"""Join immutable offline diagnoses to the current accepted pending queue."""
import argparse,json,re
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="fd4fd239673b813a2048f06a17aaa3fb5b6c754d3646cca341e21ec4924d8438"
DIAGS=(("8c9fae89270950e8337329c171a29895f0441bc4a06abc8bfd9d01708e701706","broad",122),("c5b214724d409da878949c127ef948e6aab48a5cf3925025dd1d0b313640ed28","early",60))
def run(baseline,paths):
    l,q=read(baseline,BASE,["ledger.json","queue.json"])
    safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=173,review=0,values=2946):raise ValueError("wrong baseline")
    pending={r["code"]:r for r in l["records"] if r["status"]=="PDF_ONLY"}
    if len(paths)!=2:raise ValueError("wrong diagnosis count")
    records=[];seen=set()
    for path,(pin,name,n) in zip(paths,DIAGS):
        d,=read(path,pin,[f"p2-financial-full-market-{name}-layout-audit.json"])
        safe(d)
        if d["asof"]!=l["asof"] or len(d["records"])!=n:raise ValueError("scope mismatch")
        for x in d["records"]:
            c=x["code"]
            if c in seen:raise ValueError("duplicate diagnosis")
            seen.add(c)
            if x["status"]=="NOW_EXTRACTABLE":
                if c in pending:raise ValueError("unmerged gain")
                continue
            r=pending[c]
            if len(r["versions"])!=1:raise ValueError("ambiguous original")
            v=r["versions"][0]
            if x["source_sha256"]!=v["source_sha256"] or x["announcement_id"]!=v["announcement_id"] or x["source"] not in v["sources"]:raise ValueError("original mismatch")
            reason=x["reason"]
            rows=[y for y in x.get("rows",[]) if re.search(r"营业(?:总)?收入",re.sub(r"\s+","",y[1]))]
            headings=x.get("headings",[])
            records.append(dict(code=c,reason=reason,revenue_rows=rows,headings=headings,source=x["source"],source_sha256=x["source_sha256"]))
    if {r["code"] for r in records}!=set(pending) or len(records)!=173:raise ValueError("incomplete triage")
    counts=dict(Counter(r["reason"] for r in records))
    if counts.get("ambiguous/missing row revenue")!=58 or counts.get("duplicate consolidated section")!=38 or counts.get("missing consolidated section")!=44:raise ValueError("unexpected category counts")
    return dict(asof=l["asof"],requested=173,counts=counts,records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--diagnostics",type=Path,nargs=2,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.diagnostics);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print("P2_REVENUE_LAYOUT_TRIAGE:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:
        if x["reason"]=="ambiguous/missing row revenue":print("P2_REVENUE_SAMPLE:",json.dumps(x,ensure_ascii=False))
        elif x["reason"] in ("duplicate consolidated section","missing consolidated section"):print("P2_HEADING_SAMPLE:",json.dumps({"code":x["code"],"reason":x["reason"],"headings":x["headings"]},ensure_ascii=False))
