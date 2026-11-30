"""Merge successful bounded retries into the existing notice ledger without double counting."""
import argparse,copy,json,hashlib,re
from pathlib import Path
from collector.p4_notice_ledger import safe

def merge(ledger,batches,roots):
    safe(ledger,ledger["asof"])
    if len(batches)!=len(roots):raise ValueError("batch/root mismatch")
    records=copy.deepcopy(ledger["records"])
    by={(r["code"],r["day"]):r for r in records}
    if len(records)!=23 or len(by)!=23:raise ValueError("invalid baseline scope")
    for r in records:
        if type(r["notice_original_verified"]) is not bool or any(r.get(k) is not False for k in ("official_limit_verified","first_publication_verified","fill_verified")):raise ValueError("unsafe baseline")
    missing={k for k,r in by.items() if not r["notice_original_verified"]}
    if len(missing)!=ledger["remaining_notice_tasks"] or 23-len(missing)!=ledger["notice_original_verified"] or missing!={(r["code"],r["day"]) for r in ledger["remaining"]}:raise ValueError("baseline count mismatch")
    seen=set();added=0
    for batch,root in zip(batches,roots):
        safe(batch,ledger["asof"])
        if not 1<=batch["attempted"]<=5 or len(batch["records"])!=batch["attempted"]:raise ValueError("invalid batch size")
        if sum(r["original_notice_verified"] is True for r in batch["records"])!=batch["original_notice_leads_added"]:raise ValueError("batch count mismatch")
        for r in batch["records"]:
            k=(r["code"],r["day"])
            if k not in missing or k in seen or r["extension_sha256"]!=by[k]["extension_sha256"]:raise ValueError("invalid retry scope")
            if type(r["original_notice_verified"]) is not bool or any(r.get(f) is not False for f in ("official_limit_verified","first_publication_verified","fill_verified")):raise ValueError("unsafe retry")
            seen.add(k);target=by[k]
            target["retry_attempts"]=r.get("attempts",[])
            if not r["original_notice_verified"]:continue
            name=r["file"];digest=r["source_sha256"]
            if Path(name).name!=name or not re.fullmatch(r"[a-f0-9]{64}",digest):raise ValueError("invalid receipt")
            raw=(root/name).read_bytes()
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("retry PDF mismatch")
            target.update(notice_original_verified=True,source_sha256=digest,url=r["url"],file=name,evidence_origin="EXTENDED_WINDOW_RETRY")
            added+=1
    if seen!=missing:raise ValueError("incomplete retry scope")
    remaining=[r for r in records if not r["notice_original_verified"]]
    return dict(ledger,records=records,remaining=remaining,remaining_notice_tasks=len(remaining),notice_original_verified=23-len(remaining),retry_added=added,retry_attempted=len(seen))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ledger",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batches",nargs="*",type=Path,default=[]);p.add_argument("--roots",nargs="*",type=Path,default=[])
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes());r=merge(load(a.ledger),[load(x) for x in a.batches],a.roots);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_RETRY_LEDGER:",json.dumps({k:v for k,v in r.items() if k!="records"}))
