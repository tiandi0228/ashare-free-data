"""Merge immutable retry receipts into the 500 issuer research ledger."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_gap_retry import load,PIN
from collector.p2_financial_evidence_ledger import merge
from collector.p2_financial_scale_gap_queue import build
RETRY_PINS=("f5525ae57d3ae37c9057e0591b46d539e468edae119a755e0746c7c27afa3674","96e7568686b46d9a931154dd96e83ed9e5009977e03a554ad882e565188b55d6")
def run(audit,paths):
    base,q=load(audit)
    if len(paths)!=len(RETRY_PINS):raise ValueError("wrong archive count")
    rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    for path,pin in zip(paths,RETRY_PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive mismatch")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            for b in q["retry_batches"]:
                folder=f"p2-financial-scale-retry-{b['index']}"
                rec=json.loads(z.read(folder+"/report.json"));rpt=json.loads(z.read(folder+"/batch/report.json"));safe(rec);safe(rpt)
                codes=b["codes"]
                if rec["audit_sha256"]!=PIN or rec["batch_index"]!=b["index"] or rec["codes"]!=codes or rec["asof"]!=base["asof"] or rpt["asof"]!=base["asof"] or [r["code"] for r in rpt["records"]]!=codes or rec["requested"]!=len(codes) or rpt["requested"]!=len(codes):raise ValueError("wrong retry scope")
                n=0;k=0
                for r in rpt["records"]:
                    if "source_sha256" not in r:continue
                    c=r["code"];ident=r["announcement_id"]
                    if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
                    name=f"{folder}/batch/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("original mismatch")
                    vals=r["values"] if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=vals));n+=1;k+=vals is not None
                if n!=rec["pdf_captured"] or n!=rpt["pdf_captured"] or k!=rec["generic_extracted"] or k!=rpt["generic_extracted"]:raise ValueError("retry count mismatch")
    records=merge(rows)
    result={**base,"records":records,"unique_pdf_issuers":len(records),"unique_value_issuers":sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),"conflict_issuers":sum(r["status"].endswith("REVIEW") for r in records),"missing_attempted":sorted(set(base["missing_attempted"])-{r["code"] for r in records}),"retry_archive_sha256":list(RETRY_PINS)}
    return result,build(result)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);p.add_argument("--retries",nargs=2,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=run(a.audit,a.retries);a.out.mkdir(parents=True,exist_ok=True)
    for name,obj in (("ledger",l),("queue",q)):(a.out/(name+".json")).write_text(json.dumps(obj,indent=2))
    print("P2_FINANCIAL_SCALE_RETRY_LEDGER:",json.dumps({k:v for k,v in q.items() if k not in ("retry_batches","offline_batches","review_codes")}))
