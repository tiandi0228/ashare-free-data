"""Retry only audited missing financial originals; never certify PIT."""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_discovery import run_codes
from collector.p2_financial_batch_extract import run as extract
PIN="85af4c2ce40a10eae3737fed0cf30810cf91df869bd954e47b81dd3f6ad73e78"
def load(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("archive digest mismatch")
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
        ledger=json.loads(z.read("p2-financial-scale-ledger.json"));queue=json.loads(z.read("p2-financial-scale-gap-queue.json"))
    safe(ledger);safe(queue)
    if build(ledger)!=queue or ledger["attempted_issuers"]!=500 or ledger["unique_pdf_issuers"]!=421 or ledger["unique_value_issuers"]!=255:raise ValueError("wrong audit receipt")
    return ledger,queue
def run(ledger,queue,index,out,discover=run_codes,parse=extract):
    if build(ledger)!=queue:raise ValueError("queue mismatch")
    batches=[b for b in queue["retry_batches"] if b["index"]==index]
    if type(index)!=int or len(batches)!=1:raise ValueError("bad batch")
    codes=batches[0]["codes"]
    if not 1<=len(codes)<=20 or len(codes)!=len(set(codes)) or set(codes)&{r["code"] for r in ledger["records"]}:raise ValueError("unsafe retry scope")
    out.mkdir(parents=True,exist_ok=True)
    d=discover(codes,out/"discovery");safe(d)
    if d["asof"]!=ledger["asof"] or d["requested"]!=len(codes) or [r["code"] for r in d["records"]]!=codes:raise ValueError("discovery scope mismatch")
    (out/"discovery"/"report.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    p=dict(asof=ledger["asof"],records=[],historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    b=parse(d,out/"batch",p);safe(b)
    if b["asof"]!=ledger["asof"] or b["requested"]!=len(codes) or [r["code"] for r in b["records"]]!=codes:raise ValueError("extraction scope mismatch")
    (out/"batch"/"report.json").write_text(json.dumps(b,indent=2,ensure_ascii=False))
    return dict(asof=ledger["asof"],batch_index=index,requested=len(codes),codes=codes,pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],audit_sha256=PIN,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--batch-index",type=int,required=True);a=p.parse_args()
    l,q=load(a.archive);r=run(l,q,a.batch_index,a.out)
    (a.out/"report.json").write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_SCALE_GAP_RETRY:",json.dumps(r))
