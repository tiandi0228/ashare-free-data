"""Reconcile the completed 75-issuer retry against the immutable 3042 baseline."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="48796422f0783274143fbed6b19421216749aa7525ebf194e657cffa996e6589"
AUDIT="48796422f0783274143fbed6b19421216749aa7525ebf194e657cffa996e6589"
PINS=(("dfa1ae20e5d2ca5cc983c623b401df58cb0e4a66dbe7a51850774e26bd23fa7b",range(1,3)),("1c1b4e832baca651ffd6671f16c704821df824d939e8dc6f0e29df08f248229a",range(3,5)))
def run(baseline,audit,paths):
    base,bq=read(baseline,BASE,["ledger.json","queue.json"])
    if build(base)!=bq:raise ValueError("baseline queue mismatch")
    old,q=read(audit,AUDIT,["ledger.json","queue.json"])
    for x in (base,old,q):safe(x)
    if build(old)!=q or q["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=77,review=0,values=3042):raise ValueError("wrong audit")
    if build(base)["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=77,review=0,values=3042) or old["asof"]!=base["asof"]:raise ValueError("wrong baseline")
    before={r["code"]:r for r in base["records"]}
    if any(before.get(r["code"])!=r for r in old["records"]):raise ValueError("prior evidence changed")
    batches={b["index"]:b["codes"] for b in q["retry_batches"]}
    planned=[c for v in batches.values() for c in v]
    missing=set(base["missing_attempted"])
    if len(planned)!=75 or len(set(planned))!=75 or set(planned)!=set(old["missing_attempted"]) or not set(planned)<=missing or len(paths)!=len(PINS):raise ValueError("retry scope mismatch")
    rows=[];seen=set();recovered=set();receipts=[]
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
            for i in indices:
                folder=f"p2-financial-remaining-missing-retry-{i}"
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
                    if vals is not None and (set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values())):raise ValueError("wrong fields")
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=x["source_sha256"],source=pin+":"+name,values=vals));recovered.add(c);n+=1;k+=vals is not None
                if n!=r["pdf_captured"] or n!=b["pdf_captured"] or k!=r["generic_extracted"] or k!=b["generic_extracted"]:raise ValueError("retry counts mismatch")
                receipts.append(dict(index=i,pdf=n,values=k))
    if seen!=set(planned) or len(recovered)!=2 or sum(r["values"] is not None for r in rows)!=2:raise ValueError("incomplete recovery")
    gains=merge(rows)
    if any(r["status"].endswith("REVIEW") for r in gains) or set(before)&recovered:raise ValueError("recovery conflicts")
    out={**base,"records":sorted(base["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":base["unique_pdf_issuers"]+2,"unique_value_issuers":3044,"missing_attempted":sorted(missing-recovered),"remaining_missing_recovery_receipts":receipts,"remaining_missing_recovery_audit_sha256":AUDIT}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=73,unattempted=0,parse_pending=77,review=0,values=3044):raise ValueError("wrong recovery partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.audit,a.archives);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    before,=read(a.baseline,BASE,["ledger.json"])
    print("P2_FINANCIAL_REMAINING_MISSING_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":sorted({r["code"] for r in l["records"]}-{r["code"] for r in before["records"]})}))
