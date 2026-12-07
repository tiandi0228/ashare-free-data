"""Offline replay of unresolved expansion and recovery PDFs, without network discovery."""
import argparse,hashlib,json,subprocess,tempfile,zipfile
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_pending_layouts import inspect
from collector.p2_financial_scale_layout_audit import profit_context
from collector.p2_financial_statement_extract import extract
BASE="8898a5c93f2584ef481004afd834b5ac34e931f8f6406284371a27878fffbf37"
from collector.p2_financial_full_market_broad_layout_audit import PINS as BROAD
from collector.p2_financial_scale_layout_audit import ALL_PINS,RETRY_PINS
from collector.p2_financial_1000_ledger import PINS as EXPANSION_1000
from collector.p2_financial_1000_retry_ledger import PINS as RETRY_1000
from collector.p2_financial_1000_final_ledger import PINS as FINAL_1000
from collector.p2_financial_2000_retry_ledger import PINS as RETRY_2000
PINS=ALL_PINS+RETRY_PINS+("66775d7a6f0f2c0932a7e280be6a92976d3e28b9eff8a26d52cbcfca50e9f16c",)+tuple(p for p,_ in EXPANSION_1000)+RETRY_1000+FINAL_1000+tuple(p for p,_ in RETRY_2000)
def run(baseline,paths):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    if build(ledger)!=q:raise ValueError("wrong queue")
    if build(ledger)["counts"]!=dict(missing_original=75,unattempted=0,parse_pending=178,review=0,values=2941):raise ValueError("wrong baseline")
    if len(paths)!=len(PINS):raise ValueError("archive count mismatch")
    records=[]
    with ExitStack() as stack:
        archives={}
        for path,pin in zip(paths,PINS):
            if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
            z=stack.enter_context(zipfile.ZipFile(path))
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            archives[pin]=z
        tmp=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for r in ledger["records"]:
            if r["status"]!="PDF_ONLY":continue
            if len(r["versions"])!=1:raise ValueError("unexpected version count")
            v=r["versions"][0]
            source=next((s for s in v["sources"] if s.endswith(".pdf") and s.split(":",1)[0] in archives),None)
            if source is None:continue
            if any(s.endswith(".pdf") and s.split(":",1)[0] in BROAD for s in v["sources"]):continue
            pin,name=source.split(":",1);z=archives[pin]
            if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("original digest mismatch")
            pdf=tmp/"original.pdf";pdf.write_bytes(raw)
            rec=dict(code=r["code"],announcement_id=v["announcement_id"],source=source,source_sha256=v["source_sha256"])
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2_000_000:raise ValueError("oversized text")
                rec.update(inspect(t),profit_context=profit_context(t))
                try:rec.update(status="NOW_EXTRACTABLE",values=extract(t,r["code"]))
                except ValueError as e:rec.update(status="UNRESOLVED",reason=str(e))
            except (ValueError,OSError,subprocess.SubprocessError) as e:rec.update(status="TEXT_UNAVAILABLE",reason=str(e)[:200])
            records.append(rec)
    expected={r["code"] for r in ledger["records"] if r["status"]=="PDF_ONLY" and any(s.endswith(".pdf") and s.split(":",1)[0] in PINS for v in r["versions"] for s in v["sources"]) and not any(s.endswith(".pdf") and s.split(":",1)[0] in BROAD for v in r["versions"] for s in v["sources"])}
    if len(expected)>60 or not expected or {r["code"] for r in records}!=expected or len(records)!=len(expected):raise ValueError("incomplete new gap coverage")
    return dict(asof=ledger["asof"],requested=len(expected),remaining_prior_pending=60-len(expected),counts=dict(Counter(r["status"] for r in records)),reasons=dict(Counter(r.get("reason","none") for r in records)),records=records,baseline_sha256=BASE,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--archives",nargs=len(PINS),type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_FULL_MARKET_EARLY_LAYOUT_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:
        if x.get("reason")=="ambiguous/missing row net_profit":print("P2_PROFIT_LAYOUT_SAMPLE:",json.dumps({"code":x["code"],"context":x.get("profit_context",[])},ensure_ascii=False))
