"""Offline diagnosis of all 39 newly unresolved full-market expansion PDFs."""
import argparse,hashlib,json,subprocess,tempfile,zipfile
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_pending_layouts import inspect
from collector.p2_financial_scale_layout_audit import profit_context
from collector.p2_financial_statement_extract import extract
BASE="8ad339a97eca0b9031190c6635901f3db5a05068ba9618eb4da7961dbc244034"
PINS=("eec36b7bb2f106278cbe72aaea613345be74c54feaad98fca00a9b34ab838e84","0b531607c66cc03aa5fb579ef90f10cc1898dc3f19db3fd77b477e21b79a93ec","e0eb834dad39c5b5a3f3cc774ec0312f98c001851985d305a01c2466334454a9","1f193d66602122c8b764d445ffd3ad1b6446037eb00c815d4f5b4226db43d388","250ba29f28345c35b7867762b76aa0b98d463c0e37ba25a38fbb431a7e2addbb","a36213df5b84ae438e8badab050dc889ceaf796702081a6a40a65702c65263ff","ce119eb20c63560e0c56a83c69dc78b71e4bdbfce2c973f832df07865501e15d","51014531e7d2f1a582d394be9e864190d1c63f9dfb25efd685ed19cb7336ff8e","4396810696ee4788298ce2d4eb1b2db6f9bb8f49f267a3c0642ee9750790d707","f69e7770d173e95d03b8084a2ab295be87172c7b3b27e0b94f6c9f30d2f564c2")
def run(baseline,paths):
    ledger,=read(baseline,BASE,["p2-financial-full-market-ledger.json"])
    if build(ledger)["counts"]!=dict(missing_original=307,unattempted=194,parse_pending=166,review=0,values=2527):raise ValueError("wrong baseline")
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
    if len(records)!=39 or len({r["code"] for r in records})!=39:raise ValueError("incomplete new gap coverage")
    return dict(asof=ledger["asof"],requested=39,remaining_prior_pending=127,counts=dict(Counter(r["status"] for r in records)),reasons=dict(Counter(r.get("reason","none") for r in records)),records=records,baseline_sha256=BASE,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--archives",nargs=10,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_FULL_MARKET_EXTENDED_LAYOUT_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:
        if x.get("reason")=="ambiguous/missing row net_profit":print("P2_PROFIT_LAYOUT_SAMPLE:",json.dumps({"code":x["code"],"context":x.get("profit_context",[])},ensure_ascii=False))
