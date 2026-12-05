"""Reconcile two newly extractable bank originals with the 3072 baseline."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="ded7dd5e2b90867508beececbba32a089b25907e0928dedef0ef5c3dda0e5700"
PIN="c4e1c4d28618bf9ebc21118afb4ad236f886d6e54552013e71c0dec157962d5f"
REPLAY_BASE="2e20978eb690cbc2e65b82f712b90fc5a417ab45ed39abecccba4f8636830444"
MEMBER="p2-financial-remaining-original-replay.json"
PRIOR={"sh.600016","sh.601166","sh.601169","sh.601988","sz.001227"}
EXPECTED={
"sz.000333":("1225645132","9c52a6175a6f41e4dec481127e278dfe3dc832901defd0e4ed053a47cc597805","ce2e24169c30415725ce61a62f038e0b3f32091f4a6b85d8c90785e07b487dea:p2-financial-scale-3/batch/sz.000333-1225645132.pdf",dict(revenue="367364936000.00",prior_revenue="363056751000.00",net_profit="41498562000.00",prior_net_profit="38637827000.00",operating_cash_flow="40187380000.00",assets="629110812000.00",liabilities="392706309000.00")),
"sz.000822":("1225639271","af0d09e5605bd27cd298981ae4cd1b13bd157d740672b23b4ea9975cb50e1333","eddb7187c0d011edef4655c8b753b0aefc0b5f25bb52e7634e4841c4d7742b8a:p2-financial-1000-6/batch/sz.000822-1225639271.pdf",dict(revenue="3094354250.82",prior_revenue="3563231111.56",net_profit="-500445591.73",prior_net_profit="-396141126.74",operating_cash_flow="-1131827919.01",assets="9160907125.59",liabilities="5863295556.98"))}
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=72,review=0,values=3072):raise ValueError("wrong baseline")
    r,=read(archive,PIN,[MEMBER]);safe(r)
    scope={x["code"] for x in l["records"] if x["status"]=="PDF_ONLY"}|PRIOR
    if len(scope)!=77 or len(r["records"])!=77 or {x["code"] for x in r["records"]}!=scope or r["baseline_sha256"]!=REPLAY_BASE or r["asof"]!=l["asof"] or r["counts"]!={"UNRESOLVED":70,"NOW_EXTRACTABLE":7}:raise ValueError("wrong replay")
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
    out={**l,"records":[updates.get(x["code"],x) for x in l["records"]],"unique_value_issuers":3074,"layout_fourth_replay_sha256":PIN,"layout_fourth_replay_codes":sorted(updates)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=70,review=0,values=3074):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_LAYOUT_FOURTH_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["layout_fourth_replay_codes"]}))
