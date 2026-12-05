"""Admit the one verified mixed-bank replay, preserving all existing evidence."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
PIN="81477cba5a2a677d4839995ca073edf5ee0bd99413cea053179f275b34ce55de"
CODE="sh.600016"
SOURCE="0494e05e4001c3186df7f16ade9760529b7188c1c172b1cf4b7fd9c486790f1d:p2-financial-batch/sh.600016-1225649836.pdf"
DIGEST="700222ae639c2177c0fdcc4c95b535767d84b95703c508079641095e6d2562a7"
EXPECTED=dict(revenue="110554000000.00",prior_revenue="108509000000.00",net_profit="24110000000.00",prior_net_profit="28539000000.00",operating_cash_flow="142948000000.00",assets="7860009000000.00",liabilities="7148350000000.00")
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=77,review=0,values=3067):raise ValueError("wrong baseline")
    r,=read(archive,PIN,["p2-financial-remaining-original-replay.json"]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":76,"NOW_EXTRACTABLE":1}:raise ValueError("wrong replay")
    gains=[x for x in r["records"] if x["status"]=="NOW_EXTRACTABLE"]
    if len(gains)!=1:raise ValueError("wrong gains")
    g=gains[0]
    if (g["code"],g["announcement_id"],g["source"],g["source_sha256"],g["values"])!=(CODE,"1225649836",SOURCE,DIGEST,EXPECTED):raise ValueError("wrong receipt")
    old=next(x for x in l["records"] if x["code"]==CODE)
    v,=old["versions"]
    if old["status"]!="PDF_ONLY" or v["announcement_id"]!=g["announcement_id"] or v["source_sha256"]!=DIGEST or SOURCE not in v["sources"] or v["value_versions"]:raise ValueError("wrong original provenance")
    rows=[dict(code=CODE,announcement_id=v["announcement_id"],source_sha256=DIGEST,source=src,values=None) for src in v["sources"]]
    rows.append(dict(code=CODE,announcement_id=v["announcement_id"],source_sha256=DIGEST,source=PIN+":p2-financial-remaining-original-replay.json",values=EXPECTED))
    new,=merge(rows)
    if new["status"]!="VALUES_RESEARCH_ONLY" or new["eligible_for_trading"] is not False:raise ValueError("unsafe result")
    out={**l,"records":[new if x["code"]==CODE else x for x in l["records"]],"unique_value_issuers":3068,"mixed_bank_replay_sha256":PIN,"mixed_bank_replay_codes":[CODE]}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=76,review=0,values=3068):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_MIXED_BANK_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":[CODE]}))
