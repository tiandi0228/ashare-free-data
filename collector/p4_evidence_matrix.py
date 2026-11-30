"""Join notice and cross-vendor evidence without treating either as official limits."""
import argparse,json,hashlib,re
from pathlib import Path
from collector.p4_notice_ledger import safe
from collector.p4_residual_cross_vendor import compare

def build(ledger,prices,cross,root):
    for r in (ledger,prices,cross):safe(r,"2026-11-25")
    if ledger["source_artifact_sha256"]!=prices["source_artifact_sha256"]:raise ValueError("source mismatch")
    def index(rows):
        by={(r["code"],r["day"]):r for r in rows}
        if len(by)!=len(rows):raise ValueError("duplicate key")
        return by
    allrows=index(ledger["records"]);p=index(prices["records"]);c=index(cross["records"])
    missing={k for k,r in allrows.items() if r["notice_original_verified"] is False}
    if len(allrows)!=23 or len(missing)!=ledger["remaining_notice_tasks"] or set(p)!=missing or set(c)!=missing:raise ValueError("scope mismatch")
    if len(p)!=prices["vendor_price_replayed"] or len(c)!=cross["attempted"]:raise ValueError("count mismatch")
    records=[];matches=0
    for k,t in allrows.items():
        if type(t["notice_original_verified"]) is not bool:raise ValueError("invalid notice flag")
        r=dict(code=k[0],day=k[1],extension_sha256=t["extension_sha256"],notice_original_verified=t["notice_original_verified"],cross_vendor_verified=False,official_limit_verified=False,fill_verified=False)
        if k in missing:
            a,b=p[k],c[k]
            if a["extension_sha256"]!=t["extension_sha256"] or b["extension_sha256"]!=t["extension_sha256"] or a["vendor_price_replayed"] is not True:raise ValueError("provenance mismatch")
            if any(x["official_limit_verified"] is not False or x["fill_verified"] is not False for x in (a,b)):raise ValueError("unsafe promotion")
            if b["status"] in ("MATCH","MISMATCH"):
                if not re.fullmatch(r"sz\.[0-9]{6}",k[0]) or not re.fullmatch(r"2026-[0-9]{2}-[0-9]{2}",k[1]):raise ValueError("bad key")
                raw=(root/(k[0]+"-"+k[1]+".json")).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=b["sha256"]:raise ValueError("cross vendor SHA mismatch")
                observed=compare(raw,a)
                if any(b.get(field)!=value for field,value in observed.items()) or observed["both_match"]!=(b["status"]=="MATCH"):raise ValueError("receipt mismatch")
                r["cross_vendor_verified"]=observed["both_match"];matches+=int(observed["both_match"])
            elif b["status"]!="UNAVAILABLE":raise ValueError("invalid status")
        r["research_evidence_available"]=r["notice_original_verified"] or r["cross_vendor_verified"]
        records.append(r)
    if matches!=cross["cross_vendor_matches"]:raise ValueError("cross count mismatch")
    return dict(asof=ledger["asof"],priority_targets=23,notice_original_verified=23-len(missing),residual_cross_vendor_matches=matches,research_evidence_covered=sum(r["research_evidence_available"] for r in records),official_limit_certified=0,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],records=records)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("ledger","prices","cross","root","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes());r=build(load(a.ledger),load(a.prices),load(a.cross),a.root);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_EVIDENCE_MATRIX:",json.dumps({k:v for k,v in r.items() if k!="records"}))
