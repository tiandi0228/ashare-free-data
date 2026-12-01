"""Offline layout audit of unresolved 500-issuer financial statements."""
import argparse,hashlib,json,subprocess,tempfile,zipfile
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_scale_gap_retry import load
from collector.p2_financial_pending_layouts import PINS,inspect
from collector.p2_financial_full_replay import EXTRA
from collector.p2_financial_statement_extract import extract
SCALE_PINS=("9b84e9e2d242946232dfa2cf35a2cad7962268235420ad1fe8dc3d5040d92b20","ce2e24169c30415725ce61a62f038e0b3f32091f4a6b85d8c90785e07b487dea","a31a86529183d049d043a4a6d01766714205aabeed517173eb802e1321412f98","8ac82de810af69b3313cff7fd2c8b14367a75847d76e0c8e6663c3cd19f89a6a","8f22dce9c49a2e6ca12e44f65941ad49e796e1a527002821b32de914bdeeaf34")
ALL_PINS=PINS+EXTRA+SCALE_PINS
def run(audit,paths):
    ledger,queue=load(audit)
    if len(paths)!=len(ALL_PINS):raise ValueError("archive count mismatch")
    pending={c for b in queue["offline_batches"] for c in b["codes"]}
    records=[]
    with ExitStack() as stack:
        archives={}
        for p,pin in zip(paths,ALL_PINS):
            if hashlib.sha256(p.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
            z=stack.enter_context(zipfile.ZipFile(p))
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            archives[pin]=z
        tmp=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for r in ledger["records"]:
            if r["code"] not in pending:continue
            if r["status"]!="PDF_ONLY" or len(r["versions"])!=1:raise ValueError("wrong pending scope")
            v=r["versions"][0];source=next((s for s in v["sources"] if s.endswith(".pdf") and s.split(":",1)[0] in archives),None)
            if not source:raise ValueError("missing original")
            pin,name=source.split(":",1);z=archives[pin]
            if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("original digest mismatch")
            pdf=tmp/"original.pdf";pdf.write_bytes(raw)
            rec=dict(code=r["code"],source=source,source_sha256=v["source_sha256"])
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2_000_000:raise ValueError("oversized text")
                rec.update(inspect(t))
                try:
                    rec.update(status="NOW_EXTRACTABLE",values=extract(t,r["code"]))
                except ValueError as e:rec.update(status="UNRESOLVED",reason=str(e))
            except (ValueError,OSError,subprocess.SubprocessError) as e:rec.update(status="TEXT_UNAVAILABLE",reason=str(e)[:200])
            records.append(rec)
    if {r["code"] for r in records}!=pending or len(records)!=len(pending):raise ValueError("incomplete audit")
    counts=dict(Counter(r["status"] for r in records));reasons=dict(Counter(r.get("reason","none") for r in records))
    return dict(asof=ledger["asof"],requested=len(pending),counts=counts,reasons=reasons,records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);p.add_argument("--archives",nargs=13,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.audit,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_SCALE_LAYOUT_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
