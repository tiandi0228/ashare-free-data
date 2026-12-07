"""Reconcile two newly extractable bank originals with the 3068 baseline."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="087c1c39caae518534b0d24d6b12ce1a68d6f5ef8a7a3370e1baa8d3ed0d54a0"
PIN="20d87adac5a4c200373055fc5cc3731d23f8bc12f7ad4506c2992eac7840fa49"
REPLAY_BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
MEMBER="p2-financial-remaining-original-replay.json"
SOURCE_PIN="c52704de5d497d50aee4bb3d88cedd7112b4a0ce1161528f36ab7b222f075348"
EXPECTED={
"sh.601166":("1225643700","a0e378385bf2e942f3d246d552ce3037e4d06f146e80bc95f7c44f4392203920",dict(revenue="161582000000.00",prior_revenue="161234000000.00",net_profit="60839000000.00",prior_net_profit="63344000000.00",operating_cash_flow="-327214000000.00",assets="11267447000000.00",liabilities="10291635000000.00")),
"sh.601169":("1225649745","63f379647aee39a364f42851b24f2d1091fd46f69635498eb019b16f042cbaa5",dict(revenue="54815000000.00",prior_revenue="51588000000.00",net_profit="22386000000.00",prior_net_profit="21105000000.00",operating_cash_flow="68855000000.00",assets="4765644000000.00",liabilities="4333068000000.00"))}
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=76,review=0,values=3068):raise ValueError("wrong baseline")
    r,=read(archive,PIN,[MEMBER]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}|{"sh.600016"}
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=REPLAY_BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":74,"NOW_EXTRACTABLE":3}:raise ValueError("wrong replay")
    gains={x["code"]:x for x in r["records"] if x["status"]=="NOW_EXTRACTABLE"}
    if set(gains)!=set(EXPECTED)|{"sh.600016"}:raise ValueError("wrong gains")
    old={x["code"]:x for x in l["records"]}
    existing=old["sh.600016"]
    v,=existing["versions"]
    if existing["status"]!="VALUES_RESEARCH_ONLY" or v["value_versions"]!=[gains["sh.600016"]["values"]] or v["announcement_id"]!=gains["sh.600016"]["announcement_id"] or v["source_sha256"]!=gains["sh.600016"]["source_sha256"]:raise ValueError("previous gain changed")
    updates={}
    for code,(ident,digest,values) in EXPECTED.items():
        g=gains[code];source=SOURCE_PIN+f":p2-financial-2000-31/batch/{code}-{ident}.pdf"
        if (g["announcement_id"],g["source_sha256"],g["source"],g["values"])!=(ident,digest,source,values):raise ValueError("wrong receipt")
        prior=old[code];v,=prior["versions"]
        if prior["status"]!="PDF_ONLY" or v["announcement_id"]!=ident or v["source_sha256"]!=digest or source not in v["sources"] or v["value_versions"]:raise ValueError("wrong original provenance")
        rows=[dict(code=code,announcement_id=ident,source_sha256=digest,source=src,values=None) for src in v["sources"]]
        rows.append(dict(code=code,announcement_id=ident,source_sha256=digest,source=PIN+":"+MEMBER,values=values))
        new,=merge(rows)
        if new["status"]!="VALUES_RESEARCH_ONLY" or new["eligible_for_trading"] is not False:raise ValueError("unsafe result")
        updates[code]=new
    out={**l,"records":[updates.get(x["code"],x) for x in l["records"]],"unique_value_issuers":3070,"mixed_bank_second_replay_sha256":PIN,"mixed_bank_second_replay_codes":sorted(updates)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=74,review=0,values=3070):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_MIXED_BANK_SECOND_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["mixed_bank_second_replay_codes"]}))
