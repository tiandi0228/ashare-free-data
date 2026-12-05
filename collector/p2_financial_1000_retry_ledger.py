"""Merge only verified missing originals; never count repeated captures twice."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE="25e118f109951857ee69174f940493a2a2e15cd3039e2d468fb38d2f95978a6b"
SCOPE="18b82b364d2c777fe740f9fe87789c3e0f21e98d455980452532ca6cecaafc38"
PINS=("e10a57c1a4cc3621f9c623bbb68f424e7e9610d6b04dc74d6e9bb471a111283c","09984046c41c0291ceaec801e9094219a914d8f376e2c3f32fd9257eb29995ab")
MEMBER="p2-financial-1000-ledger.json"
def run(base_path,scope_path,paths):
    base,=read(base_path,BASE,[MEMBER]);scope,=read(scope_path,SCOPE,[MEMBER])
    q=build(base);sq=build(scope)
    if q["counts"]!=dict(missing_original=106,unattempted=0,parse_pending=55,review=0,values=839) or sq["counts"]!=dict(missing_original=89,unattempted=100,parse_pending=51,review=0,values=760):raise ValueError("wrong baseline")
    if len(paths)!=2 or not set(scope["missing_attempted"])<=set(base["missing_attempted"]):raise ValueError("invalid scope")
    rows=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    captures=[];receipts=[]
    for path,pin in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("retry archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            for batch in sq["retry_batches"]:
                i=batch["index"];codes=batch["codes"];folder=f"p2-financial-1000-retry-{i}"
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
    if not new<=set(scope["missing_attempted"]) or len(records)!=894+len(new):raise ValueError("unexpected recovery scope")
    result={**base,"records":records,"missing_attempted":sorted(set(base["missing_attempted"])-new),"unique_pdf_issuers":len(records),"unique_value_issuers":sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),"conflict_issuers":sum(r["status"].endswith("REVIEW") for r in records),"retry_receipts":receipts}
    return result,build(result)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("baseline","scope","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True);a=p.parse_args();l,q=run(a.baseline,a.scope,a.archives);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_1000_RETRY_LEDGER:",json.dumps(q["counts"]))
