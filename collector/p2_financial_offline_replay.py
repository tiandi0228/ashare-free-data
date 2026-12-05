"""Pinned original PDF replay; no provider calls and no PIT certification."""
import argparse,hashlib,json,subprocess,tempfile,zipfile,re
from pathlib import Path
from collector.p2_financial_parser_diagnostics import PIN
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_pdf_pilot import SOURCES,verify
from collector.p2_gap_disposition import safe
def run(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN:raise ValueError("artifact digest mismatch")
    with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory() as tmp:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
        pilot=json.loads(z.read("p2-financial-pilot/report.json"));batch=json.loads(z.read("p2-financial-batch/report.json"))
        for r in (pilot,batch):safe(r)
        known={r["code"]:r for r in pilot["records"] if r["status"]=="ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY"}
        records=[]
        for r in batch["records"]:
            if "source_sha256" not in r:continue
            code=r["code"];ident=r["announcement_id"]
            if not re.fullmatch(r"(?:sh|sz)\.\d{6}",code) or not re.fullmatch(r"\d+",ident):raise ValueError("invalid filename")
            name=f"p2-financial-batch/{code}-{ident}.pdf";info=z.getinfo(name)
            if info.file_size>8_000_000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("original digest mismatch")
            pdf=Path(tmp)/"report.pdf";pdf.write_bytes(raw)
            result=dict(code=code,announcement_id=ident,source_sha256=r["source_sha256"],first_publication_verified=False)
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                vals=extract(t,code)
                if code in known and known[code]["url"]==r["url"]:
                    if known[code]["source_sha256"]!=r["source_sha256"] or known[code]["values"]!=vals:raise ValueError("pilot crosscheck mismatch")
                    result["pilot_crosscheck"]=True
                result.update(status="GENERIC_EXTRACTED_RESEARCH_ONLY",values=vals)
            except (OSError,ValueError,subprocess.SubprocessError) as e:result.update(status="UNRESOLVED",reason=str(e)[:250])
            records.append(result)
        if len(records)!=batch["pdf_captured"]:raise ValueError("incomplete batch")
        return dict(asof=batch["asof"],source_sha256=PIN,pdf_replayed=len(records),generic_extracted=sum(r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();r=run(a.archive);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_FINANCIAL_OFFLINE_REPLAY:",json.dumps(r,ensure_ascii=False))
