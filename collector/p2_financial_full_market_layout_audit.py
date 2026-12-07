"""Offline diagnosis of the 16 parse gaps introduced by full-market batches 1–20."""
import argparse,hashlib,json,subprocess,tempfile,zipfile
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_pending_layouts import inspect
from collector.p2_financial_scale_layout_audit import profit_context
from collector.p2_financial_statement_extract import extract
BASE="842f9c7915bad1d2be1135c72d4cbe5b8db7354220430a46bb34e2b347d350f5"
PINS=("eec36b7bb2f106278cbe72aaea613345be74c54feaad98fca00a9b34ab838e84","0b531607c66cc03aa5fb579ef90f10cc1898dc3f19db3fd77b477e21b79a93ec","e0eb834dad39c5b5a3f3cc774ec0312f98c001851985d305a01c2466334454a9","1f193d66602122c8b764d445ffd3ad1b6446037eb00c815d4f5b4226db43d388")
def run(baseline,paths):
    ledger,=read(baseline,BASE,["p2-financial-full-market-ledger.json"])
    if build(ledger)["counts"]!=dict(missing_original=202,unattempted=794,parse_pending=143,review=0,values=2055):raise ValueError("wrong baseline")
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
    if len(records)!=16 or len({r["code"] for r in records})!=16:raise ValueError("incomplete new gap coverage")
    return dict(asof=ledger["asof"],requested=16,remaining_prior_pending=127,counts=dict(Counter(r["status"] for r in records)),reasons=dict(Counter(r.get("reason","none") for r in records)),records=records,baseline_sha256=BASE,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--archives",nargs=4,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_FULL_MARKET_LAYOUT_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:
        if x.get("reason")=="ambiguous/missing row net_profit":print("P2_PROFIT_LAYOUT_SAMPLE:",json.dumps({"code":x["code"],"context":x.get("profit_context",[])},ensure_ascii=False))
