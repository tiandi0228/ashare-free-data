"""Reconcile Zheshang with the verified 3075 baseline."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="6b58927440335487ffafef59562e77534fa380c2ad5002cf26b72102abe103ea"
PIN="eee12d3e09ca3742144365d7da4ac8a43024294e74c2fa389b22173b05dcb380"
REPLAY_BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
MEMBER="p2-financial-remaining-original-replay.json"
PRIOR={"sh.600016","sh.601166","sh.601169","sh.601988","sz.001227","sz.000333","sz.000822","sh.601939"}
EXPECTED={
"sh.601916":("1225649541","ab51d6780278b3f09e9811092b9cfe7cdb1cef54f763b988163354c8a8c9f3fe","75f091714937d16b6ced25ba29fdfe67c572a11bfb7d1e36f93fe97b5c174781:p2-financial-2000-44/batch/sh.601916-1225649541.pdf",dict(revenue="49000000000.00",prior_revenue="48931000000.00",net_profit="12260000000.00",prior_net_profit="12157000000.00",operating_cash_flow="90889000000.00",assets="3703550000000.00",liabilities="3459831000000.00"))}
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=69,review=0,values=3075):raise ValueError("wrong baseline")
    r,=read(archive,PIN,[MEMBER]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}|PRIOR
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=REPLAY_BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":68,"NOW_EXTRACTABLE":9}:raise ValueError("wrong replay")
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
    out={**l,"records":[updates.get(x["code"],x) for x in l["records"]],"unique_value_issuers":3076,"layout_sixth_replay_sha256":PIN,"layout_sixth_replay_codes":sorted(updates)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=68,review=0,values=3076):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_LAYOUT_SIXTH_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["layout_sixth_replay_codes"]}))
