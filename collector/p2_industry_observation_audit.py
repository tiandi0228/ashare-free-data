"""Audit observed sector snapshots without promoting them to historical membership."""
import argparse,json
from pathlib import Path
from collections import Counter
from datetime import date
def audit(inp,probe):
    for obj in (inp,probe):
        if obj["trade_gate"]!="BLOCKED" or obj["historical_PIT_verified"] is not False or obj["orders"]!=[] or obj["executable_candidates"]!=[]:raise ValueError("unsafe input")
    if inp["asof"]!=probe["asof"] or len(inp["universe"])!=3194 or len(set(inp["universe"]))!=3194 or probe["membership_certified"]!=0:raise ValueError("wrong scope")
    scope=set(inp["universe"]);reports=[]
    if [s["requested_date"] for s in probe["snapshots"]]!=["2026-10-20","2026-11-25"]:raise ValueError("wrong dates")
    for snap in probe["snapshots"]:
        if snap["publication_verified"] is not False:raise ValueError("unexpected publication claim")
        for standard,rows in sorted(snap.get("observations",{}).items()):
            if snap["status"]!="OBSERVED_UNVERIFIED" or not set(rows)<=scope or len(rows)!=snap["coverage_by_standard"][standard]:raise ValueError("wrong observed scope")
            counts=Counter()
            for code,r in rows.items():
                if not r["industry"].strip() or date.fromisoformat(r["update_date"])>date.fromisoformat(snap["requested_date"]):raise ValueError("invalid observation")
                counts[r["industry"]]+=1
            reports.append(dict(requested_date=snap["requested_date"],standard=standard,observed=len(rows),missing=sorted(scope-set(rows)),industry_counts=dict(sorted(counts.items())),source_sha256=snap["source_sha256"],publication_verified=False))
    return dict(asof=inp["asof"],universe_count=len(scope),snapshot_status=[dict(requested_date=s["requested_date"],status=s["status"],failure=s.get("failure")) for s in probe["snapshots"]],observations=reports,membership_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],rankings=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("input","probe","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=audit(json.loads(a.input.read_bytes()),json.loads(a.probe.read_bytes()));a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_INDUSTRY_OBSERVATION_AUDIT:",json.dumps({**r,"observations":[{k:v for k,v in x.items() if k not in ("missing","industry_counts")} for x in r["observations"]]},ensure_ascii=False))
