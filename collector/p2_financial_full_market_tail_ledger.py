"""Verify immutable tail retry evidence and append only previously missing originals."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
from collector.p2_financial_full_market_tail_retry import load,BASE,SCAN
UNIFIED="2b1e389ecb63a137bf31d2d241ec912d727d0aff1ebf5d652836e38eeb69b7c2"
RETRY="69f0690eb391411ec241035f8d1d0868fd14fb1f6fbdcd583f3ff9dbd3ea4c85"
def run(unified,baseline,scan,retry):
    ledger,q=read(unified,UNIFIED,["ledger.json","queue.json"])
    safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=242,unattempted=0,parse_pending=173,review=0,values=2779):raise ValueError("wrong unified ledger")
    plan=load(baseline,scan)
    missing=set(ledger["missing_attempted"])
    rows=[];seen=set();recovered=set()
    if hashlib.sha256(retry.read_bytes()).hexdigest()!=RETRY:raise ValueError("retry digest mismatch")
    with zipfile.ZipFile(retry) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
        for batch in plan["batches"]:
            i=batch["index"];codes=batch["codes"];folder=f"p2-financial-full-market-tail-retry-{i}"
            r=json.loads(z.read(folder+"/report.json"));b=json.loads(z.read(folder+"/batch/report.json"))
            safe(r);safe(b)
            if r["baseline_sha256"]!=BASE or r["scan_sha256"]!=SCAN or r["batch_index"]!=i or r["codes"]!=codes or r["asof"]!=ledger["asof"] or b["asof"]!=ledger["asof"] or r["requested"]!=len(codes) or b["requested"]!=len(codes) or [x["code"] for x in b["records"]]!=codes or seen&set(codes) or not set(codes)<=missing:raise ValueError("retry scope mismatch")
            seen.update(codes);n=k=0
            for x in b["records"]:
                if not x.get("source_sha256"):continue
                c=x["code"];ident=x["announcement_id"]
                if c in recovered or not re.fullmatch(r"\d+",ident):raise ValueError("wrong identity")
                name=f"{folder}/batch/{c}-{ident}.pdf"
                if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=x["source_sha256"]:raise ValueError("PDF digest mismatch")
                vals=x["values"] if x["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                if vals is not None and set(vals)!=FIELDS:raise ValueError("wrong fields")
                rows.append(dict(code=c,announcement_id=ident,source_sha256=x["source_sha256"],source=RETRY+":"+name,values=vals));recovered.add(c);n+=1;k+=vals is not None
            if n!=r["pdf_captured"] or n!=b["pdf_captured"] or k!=r["generic_extracted"] or k!=b["generic_extracted"]:raise ValueError("receipt count mismatch")
    if len(seen)!=34 or len(recovered)!=21 or sum(r["values"] is not None for r in rows)!=21:raise ValueError("unexpected recovery")
    gains=merge(rows)
    if any(r["status"]!="VALUES_RESEARCH_ONLY" for r in gains) or recovered&{r["code"] for r in ledger["records"]}:raise ValueError("overlap or conflict")
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":2973,"unique_value_issuers":2800,"missing_attempted":sorted(missing-recovered),"tail_recovered_codes":sorted(recovered),"tail_retry_sha256":RETRY}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=221,unattempted=0,parse_pending=173,review=0,values=2800):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("unified","baseline","scan","retry","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.unified,a.baseline,a.scan,a.retry);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_FULL_MARKET_TAIL_LEDGER:",json.dumps(q["counts"]))
