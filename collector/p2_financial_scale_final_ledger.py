"""Verify final missing-original retry and preserve existing research values."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_final_gaps import load,PIN
from collector.p2_financial_evidence_ledger import merge
from collector.p2_financial_scale_gap_queue import build
FINAL_PIN="66775d7a6f0f2c0932a7e280be6a92976d3e28b9eff8a26d52cbcfca50e9f16c"
def run(base_archive,retry_archive):
    base,q=load(base_archive)
    if hashlib.sha256(retry_archive.read_bytes()).hexdigest()!=FINAL_PIN:raise ValueError("retry digest mismatch")
    rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    with zipfile.ZipFile(retry_archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        folder="final-gaps/retry"
        rec=json.loads(z.read(folder+"/report.json"));rpt=json.loads(z.read(folder+"/batch/report.json"))
        safe(rec);safe(rpt)
        codes=q["retry_batches"][0]["codes"]
        if len(codes)!=19 or rec["audit_sha256"]!=PIN or rec["batch_index"]!=1 or rec["codes"]!=codes or rec["asof"]!=base["asof"] or rpt["asof"]!=base["asof"] or [r["code"] for r in rpt["records"]]!=codes or rec["requested"]!=19 or rpt["requested"]!=19:raise ValueError("wrong retry scope")
        n=k=0
        for r in rpt["records"]:
            if "source_sha256" not in r:continue
            c=r["code"];ident=r["announcement_id"]
            if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
            name=f"{folder}/batch/{c}-{ident}.pdf"
            if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("source mismatch")
            vals=r["values"] if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
            rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=FINAL_PIN+":"+name,values=vals));n+=1;k+=vals is not None
        if n!=5 or k!=5 or n!=rec["pdf_captured"] or n!=rpt["pdf_captured"] or k!=rec["generic_extracted"] or k!=rpt["generic_extracted"]:raise ValueError("unexpected retry totals")
    records=merge(rows);after={r["code"]:r for r in records}
    if any(after[r["code"]]!=r for r in base["records"]):raise ValueError("existing evidence changed")
    if len(records)!=486 or sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records)!=445 or any(r["status"].endswith("REVIEW") for r in records):raise ValueError("unexpected totals")
    result={**base,"records":records,"unique_pdf_issuers":486,"unique_value_issuers":445,"missing_attempted":sorted(set(base["missing_attempted"])-set(after)),"final_retry_archive_sha256":FINAL_PIN}
    return result,build(result)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",type=Path,required=True);p.add_argument("--retry",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=run(a.base,a.retry);a.out.mkdir(parents=True,exist_ok=True)
    for name,obj in (("ledger",l),("queue",q)):(a.out/(name+".json")).write_text(json.dumps(obj,indent=2))
    print("P2_FINANCIAL_SCALE_FINAL_LEDGER:",json.dumps(q["counts"]))
