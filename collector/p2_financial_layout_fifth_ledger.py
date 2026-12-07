"""Reconcile CCB with the verified 3074 baseline."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="6649bf177a5730ac2c3c294d0089fc8e22925ba05084f8e5ce1bb4429b403c66"
PIN="b7bd477935342f0275826bf144a4ceabfb5f8071656ae2d522f69df135da3982"
REPLAY_BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
MEMBER="p2-financial-remaining-original-replay.json"
PRIOR={"sh.600016","sh.601166","sh.601169","sh.601988","sz.001227","sz.000333","sz.000822"}
EXPECTED={
"sh.601939":("1225650076","437c1a4dde76ba561ef45f69a3f43b320f5c05e652ab78cdad898ace2707f4d7","3f6ebd60d4d8a8c8f846591118ed4c88f6579f7bb710471edf51571dd14f7eb2:p2-financial-full-market-retry-3/batch/sh.601939-1225650076.pdf",dict(revenue="638939000000.00",prior_revenue="573702000000.00",net_profit="275623000000.00",prior_net_profit="258446000000.00",operating_cash_flow="1264016000000.00",assets="48725437000000.00",liabilities="44756028000000.00"))}
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=70,review=0,values=3074):raise ValueError("wrong baseline")
    r,=read(archive,PIN,[MEMBER]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}|PRIOR
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=REPLAY_BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":69,"NOW_EXTRACTABLE":8}:raise ValueError("wrong replay")
    gains={x["code"]:x for x in r["records"] if x["status"]=="NOW_EXTRACTABLE"}
    if set(gains)!=set(EXPECTED)|PRIOR:raise ValueError("wrong gains")
    old={x["code"]:x for x in l["records"]}
    for code in sorted(PRIOR):
        existing=old[code];v,=existing["versions"];g=gains[code]
        if existing["status"]!="VALUES_RESEARCH_ONLY" or v["value_versions"]!=[g["values"]] or v["announcement_id"]!=g["announcement_id"] or v["source_sha256"]!=g["source_sha256"] or g["source"] not in v["sources"]:raise ValueError("previous gain changed")
    updates={}
    for code,(ident,digest,source,values) in EXPECTED.items():
        g=gains[code]
        if (g["announcement_id"],g["source_sha256"],g["source"],g["values"])!=(ident,digest,source,values):raise ValueError("wrong receipt")
        prior=old[code];v,=prior["versions"]
        if prior["status"]!="PDF_ONLY" or v["announcement_id"]!=ident or v["source_sha256"]!=digest or source not in v["sources"] or v["value_versions"]:raise ValueError("wrong original provenance")
        rows=[dict(code=code,announcement_id=ident,source_sha256=digest,source=src,values=None) for src in v["sources"]]
        rows.append(dict(code=code,announcement_id=ident,source_sha256=digest,source=PIN+":"+MEMBER,values=values))
        new,=merge(rows)
        if new["status"]!="VALUES_RESEARCH_ONLY" or new["eligible_for_trading"] is not False:raise ValueError("unsafe result")
        updates[code]=new
    out={**l,"records":[updates.get(x["code"],x) for x in l["records"]],"unique_value_issuers":3075,"layout_fifth_replay_sha256":PIN,"layout_fifth_replay_codes":sorted(updates)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=69,review=0,values=3075):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_LAYOUT_FIFTH_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["layout_fifth_replay_codes"]}))
