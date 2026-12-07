"""Merge offline parser gains into the immutable retry ledger."""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collector.p2_financial_scale_layout_audit import load_reconciled
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
PIN="1d9ee247f8fa12d1ad81d0e7dab9365010f8bddc4c62ec44abc7f9f0fd5c795d"
def run(base_archive,repair_archive):
    base,q=load_reconciled(base_archive)
    if hashlib.sha256(repair_archive.read_bytes()).hexdigest()!=PIN:raise ValueError("repair digest mismatch")
    with zipfile.ZipFile(repair_archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        repair=json.loads(z.read("p2-financial-scale-layout-audit.json"))
    safe(repair)
    pending={c for b in q["offline_batches"] for c in b["codes"]}
    if repair["asof"]!=base["asof"] or repair["requested"]!=189 or len(repair["records"])!=189 or {r["code"] for r in repair["records"]}!=pending:raise ValueError("repair scope mismatch")
    lookup={r["code"]:r for r in base["records"]}
    rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    gains=0
    for r in repair["records"]:
        old=lookup[r["code"]]
        if old["status"]!="PDF_ONLY" or len(old["versions"])!=1:raise ValueError("not pending")
        v=old["versions"][0]
        if r["source"] not in v["sources"] or r["source_sha256"]!=v["source_sha256"]:raise ValueError("source mismatch")
        if r["status"]=="NOW_EXTRACTABLE":
            vals=r["values"]
            if set(vals)!={"revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"}:raise ValueError("wrong values")
            rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=r["source"],values=vals));gains+=1
        elif r["status"]!="UNRESOLVED":raise ValueError("unexpected repair status")
    records=merge(rows)
    after={r["code"]:r for r in records}
    for c,r in lookup.items():
        if r["status"]=="VALUES_RESEARCH_ONLY" and after[c]!=r:raise ValueError("existing values changed")
    if gains!=148 or len(records)!=481 or sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records)!=440 or any(r["status"].endswith("REVIEW") for r in records):raise ValueError("unexpected repair totals")
    result={**base,"records":records,"unique_value_issuers":440,"repair_archive_sha256":PIN}
    return result,build(result)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",type=Path,required=True);p.add_argument("--repair",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=run(a.base,a.repair);a.out.mkdir(parents=True,exist_ok=True)
    for name,obj in (("ledger",l),("queue",q)):(a.out/(name+".json")).write_text(json.dumps(obj,indent=2))
    print("P2_FINANCIAL_SCALE_REPAIR_LEDGER:",json.dumps(q["counts"]))
