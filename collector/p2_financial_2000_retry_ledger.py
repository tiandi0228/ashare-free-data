"""Merge only verified missing originals; never count repeated captures twice."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="bb110572f7c0b7356f914a1c040bcc825aecb67f1750bde09d52f19d8613a706"
SCOPE=BASE
PINS=(("c9c5286e9f4ec6fb2614d1d2fa2a80031c70ff8d6b42d1f94cc37afd6b6a4d2f",(1,2,3)),("591736c61b8f85e8ae67ef87789be63dd75db91ba9e98fff8a7c5efb80b83461",(4,5,6)),("aa07d09348e58e5f0de56b3abe202c6afa11dd346da03ee767a34a5e8bcda4f2",(1,2,3)),("06ccc01200e0a42bae0be5009c02592f5cd2b779fbcad864c2037ef61f0fc775",(4,5,6)))
MEMBER="p2-financial-2000-ledger.json"
def run(base_path,scope_path,paths):
    base,=read(base_path,BASE,[MEMBER]);scope,=read(scope_path,SCOPE,[MEMBER])
    q=build(base);sq=build(scope)
    if q["counts"]!=dict(missing_original=111,unattempted=600,parse_pending=69,review=0,values=1220) or q!=sq:raise ValueError("wrong baseline")
    if len(paths)!=4 or not set(scope["missing_attempted"])<=set(base["missing_attempted"]):raise ValueError("invalid scope")
    rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    captures=[];receipts=[]
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("retry archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            for batch in sq["retry_batches"]:
                i=batch["index"]
                if i not in indices:continue
                codes=batch["codes"];folder=f"p2-financial-2000-retry-{i}"
                r=json.loads(z.read(folder+"/report.json"));b=json.loads(z.read(folder+"/batch/report.json"));safe(r);safe(b)
                if r["audit_sha256"]!=SCOPE or r["batch_index"]!=i or r["codes"]!=codes or r["requested"]!=len(codes) or b["requested"]!=len(codes) or [x["code"] for x in b["records"]]!=codes or r["asof"]!=base["asof"] or b["asof"]!=base["asof"]:raise ValueError("retry scope mismatch")
                n=k=0
                for x in b["records"]:
                    if not x.get("source_sha256"):continue
                    ident=x["announcement_id"];code=x["code"]
                    if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
                    member=f"{folder}/batch/{code}-{ident}.pdf"
                    if z.getinfo(member).file_size>8000000:raise ValueError("oversized PDF")
                    raw=z.read(member)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=x["source_sha256"]:raise ValueError("PDF mismatch")
                    vals=x["values"] if x["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                    if vals is not None and set(vals)!={"revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"}:raise ValueError("wrong fields")
                    rows.append(dict(code=code,announcement_id=ident,source_sha256=x["source_sha256"],source=pin+":"+member,values=vals));captures.append(code);n+=1;k+=vals is not None
                if n!=r["pdf_captured"] or n!=b["pdf_captured"] or k!=r["generic_extracted"] or k!=b["generic_extracted"]:raise ValueError("receipt mismatch")
                receipts.append(dict(archive=pin,index=i,pdf=n,values=k))
    records=merge(rows);after={r["code"]:r for r in records}
    if any(after[r["code"]]!=r for r in base["records"]):raise ValueError("existing baseline changed")
    new=set(captures)
    if not new<=set(scope["missing_attempted"]) or len(records)!=1289+len(new):raise ValueError("unexpected recovery scope")
    result={**base,"records":records,"missing_attempted":sorted(set(base["missing_attempted"])-new),"unique_pdf_issuers":len(records),"unique_value_issuers":sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),"conflict_issuers":sum(r["status"].endswith("REVIEW") for r in records),"retry_receipts":receipts}
    return result,build(result)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("baseline","scope","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--archives",nargs=4,type=Path,required=True);a=p.parse_args();l,q=run(a.baseline,a.scope,a.archives);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_2000_RETRY_LEDGER:",json.dumps(q["counts"]))
