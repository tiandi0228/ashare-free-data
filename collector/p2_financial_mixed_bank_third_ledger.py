"""Reconcile two newly extractable bank originals with the 3070 baseline."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="82258035ca353605dca944771dfc78d287cca30900e9c415e2a9e9d554520368"
PIN="c45a3c6d12080b323939f1d8815fb381d74d1e66650e7c900bdcde7f8b0e6cb2"
REPLAY_BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
MEMBER="p2-financial-remaining-original-replay.json"
PRIOR={"sh.600016","sh.601166","sh.601169"}
EXPECTED={
"sh.601988":("1225648756","ee429c806db2e4223941871523fc3413f1de75148da173937197b1581a5ceed5","d61b999571eb8d6240c7dabf4f2898a166e2de8ab44bcee88bfee69974e4c484:p2-financial-2000-46/batch/sh.601988-1225648756.pdf",dict(revenue="526365000000.00",prior_revenue="491204000000.00",net_profit="199232000000.00",prior_net_profit="189589000000.00",operating_cash_flow="547838000000.00",assets="41108449000000.00",liabilities="37780244000000.00")),
"sz.001227":("1225637615","7f5cc9d7dd59bef7265ed72e177abc7014ede40f87231f7a3601a4adae8ce2bb","7029a4dad526f317bcc59c1b1e214e8d7879c06d0dff0cbf426f7826e6b1e35c:p2-financial-1000-20/batch/sz.001227-1225637615.pdf",dict(revenue="6306547500.72",prior_revenue="5923380260.13",net_profit="1406671397.29",prior_net_profit="1542800958.18",operating_cash_flow="15441637688.54",assets="534817001940.85",liabilities="497826453215.29"))}
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=74,review=0,values=3070):raise ValueError("wrong baseline")
    r,=read(archive,PIN,[MEMBER]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}|PRIOR
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=REPLAY_BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":72,"NOW_EXTRACTABLE":5}:raise ValueError("wrong replay")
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
    out={**l,"records":[updates.get(x["code"],x) for x in l["records"]],"unique_value_issuers":3072,"mixed_bank_third_replay_sha256":PIN,"mixed_bank_third_replay_codes":sorted(updates)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=72,review=0,values=3072):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_MIXED_BANK_THIRD_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["mixed_bank_third_replay_codes"]}))
