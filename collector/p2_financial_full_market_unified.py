"""Combine independently audited evidence branches on an immutable common ancestor."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="cc285983a8494f94cdf334951f6210ac2c677d6ec99dec0576ab6c1b86af6aba"
SCAN="8ad339a97eca0b9031190c6635901f3db5a05068ba9618eb4da7961dbc244034"
def combine(base,scan,recovery,repair):
    for l in (base,scan,recovery,repair):
        safe(l);build(l)
        if l["asof"]!=base["asof"] or l["target_issuers"]!=3194:raise ValueError("scope mismatch")
    def records(l):return {r["code"]:r for r in l["records"]}
    original=records(base);current=records(scan);rec=records(recovery);fix=records(repair)
    if any(current.get(c)!=r or rec.get(c)!=r for c,r in original.items()):raise ValueError("accepted original changed")
    if set(fix)!=set(original) or set(rec)-set(original)!=set(base["missing_attempted"])-set(recovery["missing_attempted"]):raise ValueError("unexpected evidence scope")
    recovered=set(rec)-set(original)
    repaired={c for c in original if fix[c]!=original[c]}
    if len(recovered)!=99 or len(repaired)!=5 or recovered&set(current) or not recovered<=set(scan["missing_attempted"]):raise ValueError("recovery overlap or wrong gain count")
    for c in repaired:
        a,b=original[c],fix[c]
        if a["status"]!="PDF_ONLY" or b["status"]!="VALUES_RESEARCH_ONLY" or len(a["versions"])!=1 or len(b["versions"])!=1:raise ValueError("invalid repair")
        v,w=a["versions"][0],b["versions"][0]
        if v["source_sha256"]!=w["source_sha256"] or v["announcement_id"]!=w["announcement_id"] or not set(v["sources"])<=set(w["sources"]) or v["value_versions"] or len(w["value_versions"])!=1:raise ValueError("repair provenance mismatch")
        current[c]=b
    for c in recovered:current[c]=rec[c]
    out={**scan,"records":[current[c] for c in sorted(current)],"unique_pdf_issuers":len(current),"unique_value_issuers":sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in current.values()),"missing_attempted":sorted(set(scan["missing_attempted"])-recovered),"recovered_codes":sorted(recovered),"repaired_codes":sorted(repaired)}
    q=build(out)
    if q["counts"]["review"] or out["unique_pdf_issuers"]!=scan["unique_pdf_issuers"]+99 or out["unique_value_issuers"]!=scan["unique_value_issuers"]+96:raise ValueError("unexpected unified partition")
    return out,q
def run(base,scan,recovery,repair,recovery_pin,repair_pin):
    b,=read(base,BASE,["p2-financial-full-market-ledger.json"])
    s,=read(scan,SCAN,["p2-financial-full-market-ledger.json"])
    r,rq=read(recovery,recovery_pin,["ledger.json","queue.json"])
    f,fq=read(repair,repair_pin,["ledger.json","queue.json"])
    if build(r)!=rq or build(f)!=fq:raise ValueError("audit queue mismatch")
    if build(b)["counts"]!=dict(missing_original=231,unattempted=594,parse_pending=150,review=0,values=2219) or build(s)["counts"]!=dict(missing_original=307,unattempted=194,parse_pending=166,review=0,values=2527):raise ValueError("wrong frozen baseline")
    return combine(b,s,r,f)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","scan","recovery","repair","out"):p.add_argument("--"+n,type=Path,required=True)
    for n in ("recovery-pin","repair-pin"):p.add_argument("--"+n,required=True)
    a=p.parse_args();l,q=run(a.base,a.scan,a.recovery,a.repair,a.recovery_pin,a.repair_pin);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_UNIFIED:",json.dumps(q["counts"]))
