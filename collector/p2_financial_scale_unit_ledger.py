"""Reconcile the second offline parser pass against the 445-value baseline."""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read,LEDGER_PIN
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
DIAG_PIN="1d0ce822c939048a60529ac5aaf10b4d408425055658a15288c90449e860b0bf"
def run(baseline,diagnostic):
    base,q=read(baseline,LEDGER_PIN,["ledger.json","queue.json"])
    d,=read(diagnostic,DIAG_PIN,["p2-financial-scale-layout-audit.json"])
    safe(base);safe(q);safe(d)
    if build(base)!=q or q["counts"]!=dict(missing_original=14,unattempted=0,parse_pending=41,review=0,values=445):raise ValueError("wrong baseline")
    if d["asof"]!=base["asof"] or d["requested"]!=189 or len(d["records"])!=189 or len({r["code"] for r in d["records"]})!=189:raise ValueError("wrong diagnosis scope")
    lookup={r["code"]:r for r in base["records"]};rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    gains=matches=unresolved=0
    pending={c for b in q["offline_batches"] for c in b["codes"]}
    if not pending<={r["code"] for r in d["records"]}:raise ValueError("missing pending issuers")
    for r in d["records"]:
        old=lookup[r["code"]]
        if len(old["versions"])!=1:raise ValueError("ambiguous original")
        v=old["versions"][0]
        if r["source"] not in v["sources"] or r["source_sha256"]!=v["source_sha256"]:raise ValueError("source mismatch")
        if r["status"]=="NOW_EXTRACTABLE":
            vals=r["values"]
            if set(vals)!={"revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"}:raise ValueError("wrong fields")
            if old["status"]=="VALUES_RESEARCH_ONLY":
                if v["value_versions"]!=[vals]:raise ValueError("prior extracted values changed")
                matches+=1
            elif old["status"]=="PDF_ONLY":
                rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=r["source"],values=vals));gains+=1
            else:raise ValueError("unexpected baseline status")
        elif r["status"]=="UNRESOLVED" and old["status"]=="PDF_ONLY":unresolved+=1
        else:raise ValueError("parser regression or unexpected status")
    records=merge(rows);after={r["code"]:r for r in records}
    if any(after[r["code"]]!=r for r in base["records"] if r["status"]=="VALUES_RESEARCH_ONLY"):raise ValueError("accepted evidence changed")
    if (gains,matches,unresolved)!=(6,148,35) or len(records)!=486 or sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records)!=451 or any(r["status"].endswith("REVIEW") for r in records):raise ValueError("unexpected totals")
    result={**base,"records":records,"unique_value_issuers":451,"unit_repair_archive_sha256":DIAG_PIN}
    return result,build(result),matches
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("baseline","diagnostic","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();l,q,m=run(a.baseline,a.diagnostic);a.out.mkdir(parents=True,exist_ok=True)
    for name,obj in (("ledger",l),("queue",q)):(a.out/(name+".json")).write_text(json.dumps(obj,indent=2))
    print("P2_FINANCIAL_SCALE_UNIT_LEDGER:",json.dumps({"counts":q["counts"],"matched_previous_repairs":m,"new_values":6}))
