"""Reconcile completed 121-issuer retry against the audited missing-original queue."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="775612609497909f2a943dde1d02a02142ef93400f42012431f83e846710d10c"
AUDIT="775612609497909f2a943dde1d02a02142ef93400f42012431f83e846710d10c"
PINS=(("2e6dae131fb34a6a426d2790cd919029619a576f7e12f96dbcd1ecced9c7829a",range(1,5)),("aeb538642f81c5e8700d908917f44d3325a18fee6911516684be1112c2a361b7",range(5,8)))
def run(baseline,audit,paths):
    base,bq=read(baseline,BASE,["ledger.json","queue.json"])
    if build(base)!=bq:raise ValueError("baseline queue mismatch")
    old,q=read(audit,AUDIT,["ledger.json","queue.json"])
    for x in (base,old,q):safe(x)
    if build(old)!=q or q["counts"]!=dict(missing_original=121,unattempted=0,parse_pending=179,review=0,values=2894):raise ValueError("wrong audit")
    if build(base)["counts"]!=dict(missing_original=121,unattempted=0,parse_pending=179,review=0,values=2894) or old["asof"]!=base["asof"]:raise ValueError("wrong baseline")
    before={r["code"]:r for r in base["records"]}
    if any(before.get(r["code"])!=r for r in old["records"]):raise ValueError("prior evidence changed")
    batches={b["index"]:b["codes"] for b in q["retry_batches"]}
    planned=[c for v in batches.values() for c in v]
    missing=set(base["missing_attempted"])
    if len(planned)!=121 or len(set(planned))!=121 or set(planned)!=set(old["missing_attempted"]) or not set(planned)<=missing or len(paths)!=len(PINS):raise ValueError("retry scope mismatch")
    rows=[];seen=set();recovered=set();receipts=[]
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
            for i in indices:
                folder=f"p2-financial-full-market-third-retry-{i}"
                r=json.loads(z.read(folder+"/report.json"));b=json.loads(z.read(folder+"/batch/report.json"))
                safe(r);safe(b);codes=batches[i]
                if r["audit_sha256"]!=AUDIT or r["batch_index"]!=i or r["codes"]!=codes or r["asof"]!=base["asof"] or b["asof"]!=base["asof"] or r["requested"]!=len(codes) or b["requested"]!=len(codes) or [x["code"] for x in b["records"]]!=codes or seen&set(codes):raise ValueError("retry receipt mismatch")
                seen.update(codes);n=k=0
                for x in b["records"]:
                    if not x.get("source_sha256"):continue
                    c=x["code"];ident=x["announcement_id"]
                    if c not in missing or c in recovered or not re.fullmatch(r"\d+",ident):raise ValueError("wrong recovery identity")
                    name=f"{folder}/batch/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=x["source_sha256"]:raise ValueError("wrong original digest")
                    vals=x["values"] if x["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                    if vals is not None and set(vals)!=FIELDS:raise ValueError("wrong fields")
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=x["source_sha256"],source=pin+":"+name,values=vals));recovered.add(c);n+=1;k+=vals is not None
                if n!=r["pdf_captured"] or n!=b["pdf_captured"] or k!=r["generic_extracted"] or k!=b["generic_extracted"]:raise ValueError("retry counts mismatch")
                receipts.append(dict(index=i,pdf=n,values=k))
    if seen!=set(planned) or len(recovered)!=32 or sum(r["values"] is not None for r in rows)!=28:raise ValueError("incomplete recovery")
    gains=merge(rows)
    if any(r["status"].endswith("REVIEW") for r in gains) or set(before)&recovered:raise ValueError("recovery conflicts")
    out={**base,"records":sorted(base["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":3105,"unique_value_issuers":2922,"missing_attempted":sorted(missing-recovered),"third_recovery_receipts":receipts,"third_recovery_audit_sha256":AUDIT}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=89,unattempted=0,parse_pending=183,review=0,values=2922):raise ValueError("wrong recovery partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.audit,a.archives);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_THIRD_LEDGER:",json.dumps(q["counts"]))
