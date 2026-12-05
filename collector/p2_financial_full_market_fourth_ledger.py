"""Reconcile completed 89-issuer retry against the audited missing-original queue."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="269aab5bae564d345cc61d09d8cb861092ca5f4383e9f7b623b5812bdc0501fe"
AUDIT="049bed9b13993e1ef652fd4dc020f2675037ad1f68b18bbc7b5c5fbf5740e2a4"
PINS=(("0856255681443faef54d974adf031de67d8f2ebb26f4f2955a8f40ab77c9dc28",range(1,4)),("72a5436e1fa7e351c5c38b0772162c73424ea03e4bf5cdf03ead11df3316c820",range(4,6)))
def run(baseline,audit,paths):
    base,bq=read(baseline,BASE,["ledger.json","queue.json"])
    if build(base)!=bq:raise ValueError("baseline queue mismatch")
    old,q=read(audit,AUDIT,["ledger.json","queue.json"])
    for x in (base,old,q):safe(x)
    if build(old)!=q or q["counts"]!=dict(missing_original=89,unattempted=0,parse_pending=183,review=0,values=2922):raise ValueError("wrong audit")
    if build(base)["counts"]!=dict(missing_original=89,unattempted=0,parse_pending=182,review=0,values=2923) or old["asof"]!=base["asof"]:raise ValueError("wrong baseline")
    before={r["code"]:r for r in base["records"]}
    changed=[r for r in old["records"] if before.get(r["code"])!=r]
    if len(changed)!=1 or changed[0]["code"]!="sh.603786":raise ValueError("unexpected prior evidence change")
    r=changed[0];v=r["versions"][0];w=before[r["code"]]["versions"][0]
    if r["status"]!="PDF_ONLY" or before[r["code"]]["status"]!="VALUES_RESEARCH_ONLY" or v["source_sha256"]!=w["source_sha256"] or v["announcement_id"]!=w["announcement_id"] or not set(v["sources"])<=set(w["sources"]) or v["value_versions"] or len(w["value_versions"])!=1 or set(w["value_versions"][0])!=FIELDS:raise ValueError("offline repair mismatch")
    batches={b["index"]:b["codes"] for b in q["retry_batches"]}
    planned=[c for v in batches.values() for c in v]
    missing=set(base["missing_attempted"])
    if len(planned)!=89 or len(set(planned))!=89 or set(planned)!=set(old["missing_attempted"]) or not set(planned)<=missing or len(paths)!=len(PINS):raise ValueError("retry scope mismatch")
    rows=[];seen=set();recovered=set();receipts=[]
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
            for i in indices:
                folder=f"p2-financial-full-market-fourth-retry-{i}"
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
    if seen!=set(planned) or len(recovered)!=14 or sum(r["values"] is not None for r in rows)!=14:raise ValueError("incomplete recovery")
    gains=merge(rows)
    if any(r["status"].endswith("REVIEW") for r in gains) or set(before)&recovered:raise ValueError("recovery conflicts")
    out={**base,"records":sorted(base["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":3119,"unique_value_issuers":2937,"missing_attempted":sorted(missing-recovered),"fourth_recovery_receipts":receipts,"fourth_recovery_audit_sha256":AUDIT}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=182,review=0,values=2937):raise ValueError("wrong recovery partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.audit,a.archives);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_FOURTH_LEDGER:",json.dumps(q["counts"]))
