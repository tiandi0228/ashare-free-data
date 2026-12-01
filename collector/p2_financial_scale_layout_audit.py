"""Offline layout audit of unresolved 500-issuer financial statements."""
import argparse,hashlib,json,subprocess,tempfile,zipfile,re,unicodedata
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_scale_gap_retry import load
from collector.p2_financial_pending_layouts import PINS,inspect
from collector.p2_financial_full_replay import EXTRA
from collector.p2_financial_statement_extract import extract
SCALE_PINS=("9b84e9e2d242946232dfa2cf35a2cad7962268235420ad1fe8dc3d5040d92b20","ce2e24169c30415725ce61a62f038e0b3f32091f4a6b85d8c90785e07b487dea","a31a86529183d049d043a4a6d01766714205aabeed517173eb802e1321412f98","8ac82de810af69b3313cff7fd2c8b14367a75847d76e0c8e6663c3cd19f89a6a","8f22dce9c49a2e6ca12e44f65941ad49e796e1a527002821b32de914bdeeaf34")
from collector.p2_financial_scale_retry_ledger import RETRY_PINS
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
ALL_PINS=PINS+EXTRA+SCALE_PINS
RECONCILED_PIN='77bb587739b965d88989c6df28d75ce10778050e10c7992ceb75d6ecbd1096bf'
def load_reconciled(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=RECONCILED_PIN:raise ValueError('wrong reconciled archive')
    with zipfile.ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('duplicate members')
        l=json.loads(z.read('ledger.json'));q=json.loads(z.read('queue.json'))
    safe(l);safe(q)
    if build(l)!=q or l['unique_pdf_issuers']!=481 or l['unique_value_issuers']!=292:raise ValueError('wrong reconciled scope')
    return l,q
def profit_context(t):
    lines=unicodedata.normalize('NFKC',t).splitlines();result=[];active=False
    for i,line in enumerate(lines):
        s=re.sub(r'\s+','',line)
        if re.fullmatch(r'(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?合并(?:年初到报告期末)?利润表',s):active=True;continue
        if active and re.fullmatch(r'(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?(?:合并|母公司)(?:年初到报告期末)?(?:现金流量表|资产负债表|利润表)',s):active=False
        if active and '净利润' in s:
            result.append(dict(line=i+1,context=[x[:240] for x in lines[max(0,i-1):i+3]]))
    return result[:12]
def run(audit,paths,reconciled=False):
    ledger,queue=load_reconciled(audit) if reconciled else load(audit)
    pins=ALL_PINS+RETRY_PINS if reconciled else ALL_PINS
    if len(paths)!=len(pins):raise ValueError("archive count mismatch")
    pending={c for b in queue["offline_batches"] for c in b["codes"]}
    records=[]
    with ExitStack() as stack:
        archives={}
        for p,pin in zip(paths,pins):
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
                rec.update(inspect(t),profit_context=profit_context(t))
                try:
                    rec.update(status="NOW_EXTRACTABLE",values=extract(t,r["code"]))
                except ValueError as e:rec.update(status="UNRESOLVED",reason=str(e))
            except (ValueError,OSError,subprocess.SubprocessError) as e:rec.update(status="TEXT_UNAVAILABLE",reason=str(e)[:200])
            records.append(rec)
    if {r["code"] for r in records}!=pending or len(records)!=len(pending):raise ValueError("incomplete audit")
    counts=dict(Counter(r["status"] for r in records));reasons=dict(Counter(r.get("reason","none") for r in records))
    return dict(asof=ledger["asof"],requested=len(pending),counts=counts,reasons=reasons,records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);p.add_argument("--archives",nargs="+",type=Path,required=True);p.add_argument("--reconciled",action="store_true");p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.audit,a.archives,a.reconciled);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_SCALE_LAYOUT_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))

    samples=[x for x in r["records"] if x.get("reason")=="ambiguous/missing row net_profit"]
    for x in samples[:12]:print("P2_PROFIT_LAYOUT_SAMPLE:",json.dumps({"code":x["code"],"context":x.get("profit_context",[])},ensure_ascii=False))
