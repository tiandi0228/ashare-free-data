"""Classify all unresolved original acquisitions from immutable retry receipts."""
import argparse,hashlib,json,zipfile
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
BASE="8f2cbc595185aff202b9e2f6bfdfadf47dc75eb37fa10f137e4a6e35bb289107"
OLD="48796422f0783274143fbed6b19421216749aa7525ebf194e657cffa996e6589"
PINS=(("dfa1ae20e5d2ca5cc983c623b401df58cb0e4a66dbe7a51850774e26bd23fa7b",(1,2)),("1c1b4e832baca651ffd6671f16c704821df824d939e8dc6f0e29df08f248229a",(3,4)))
def run(baseline,paths):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    if build(ledger)!=q or q["counts"]!=dict(missing_original=73,unattempted=0,parse_pending=77,review=0,values=3044):
        raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"])
    recovered={"sh.603169","sz.002826"}
    seen=set(); rows=[]
    if len(paths)!=len(PINS):raise ValueError("archive count")
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate archive member")
            for i in indices:
                folder=f"p2-financial-remaining-missing-retry-{i}"
                r,d,b=[json.loads(z.read(folder+"/"+n)) for n in ("report.json","discovery/report.json","batch/report.json")]
                for obj in (r,d,b):safe(obj)
                codes=r["codes"]
                if r["audit_sha256"]!=OLD or r["batch_index"]!=i or len(codes)!=(15 if i==4 else 20) or len(codes)!=len(set(codes)) or seen&set(codes) or any(o["asof"]!=ledger["asof"] or o["requested"]!=len(codes) for o in (r,d,b)) or any([x["code"] for x in o["records"]]!=codes for o in (d,b)):
                    raise ValueError("receipt mismatch")
                seen.update(codes)
                for a,e in zip(d["records"],b["records"]):
                    c=a["code"]
                    if c in recovered:
                        if e["status"]!="GENERIC_EXTRACTED_RESEARCH_ONLY" or not e.get("source_sha256"):raise ValueError("wrong recovered receipt")
                        continue
                    if c not in missing or e.get("source_sha256"):raise ValueError("wrong missing receipt")
                    status=a["status"]
                    if status=="INDEX_UNAVAILABLE":category="INDEX_UNAVAILABLE"
                    elif status=="NO_MATCH_NOT_PROOF_OF_ABSENCE":category="INDEX_NO_MATCH"
                    elif status=="REVISION_OR_MULTIPLE_REPORTS_REVIEW":category="AMBIGUOUS_ANNOUNCEMENT"
                    elif status=="SINGLE_REPORT_DISCOVERED":
                        category="SOURCE_QUARANTINED" if e.get("reason")=="SOURCE_URL_OR_PUBLICATION_FLAG_MISMATCH" else "PDF_FETCH_FAILED"
                    else:raise ValueError("unknown discovery status")
                    rows.append(dict(code=c,category=category,discovery_status=status,extraction_status=e["status"],discovery_reason=a.get("reason"),extraction_reason=e.get("reason"),report_count=len(a["reports"]),revision_count=len(a["revisions"]),raw_page_count=len(a["raw_pages"]),source_archive_sha256=pin,batch_index=i,eligible_for_trading=False))
    if seen!=missing|recovered or len(rows)!=73 or {r["code"] for r in rows}!=missing:raise ValueError("incomplete scope")
    return dict(asof=ledger["asof"],requested=73,counts=dict(Counter(r["category"] for r in rows)),records=rows,baseline_sha256=BASE,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--archives",nargs=2,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print("P2_MISSING_FAILURE_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:print("P2_MISSING_FAILURE_SAMPLE:",json.dumps(x,ensure_ascii=False))
