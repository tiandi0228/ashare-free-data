"""Reconcile the two pinned yearless report originals without changing existing records."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
BASE="8f2cbc595185aff202b9e2f6bfdfadf47dc75eb37fa10f137e4a6e35bb289107"
PIN="02aaa0f5980447c6eab97635a51ef984985c88bd6adbcecf21f8348f097da67d"
EXPECTED={"sh.601179":("1225614154","2026-10-22","f98d02b1fa39dd960a84bea7c5e64aadcf555338e8d7c13a5ef1564e8bdb4779"),"sh.603887":("1225649230","2026-10-31","6386b93c29e614b7445ec71f5ccee115b43aa0ca6632ff9279280992336eb7a8")}
def run(baseline,archive):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    report,=read(archive,PIN,["report.json"])
    for o in (ledger,q,report):safe(o)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=73,unattempted=0,parse_pending=77,review=0,values=3044):raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"])
    if not set(EXPECTED)<=missing or report["asof"]!=ledger["asof"] or report["requested"]!=2 or report["values"]!=2 or len(report["records"])!=2 or {r["code"] for r in report["records"]}!=set(EXPECTED):raise ValueError("wrong recovery scope")
    rows=[]
    with zipfile.ZipFile(archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        for r in report["records"]:
            c=r["code"];ident,day,digest=EXPECTED[c]
            name=f"{c}-{ident}.pdf"
            if r["announcement_id"]!=ident or r["url"]!=f"https://static.cninfo.com.cn/finalpage/{day}/{ident}.PDF" or r["source_sha256"]!=digest or r["status"]!="VALUES_RESEARCH_ONLY" or r["first_publication_verified"] is not False or r["eligible_for_trading"] is not False:raise ValueError("wrong receipt")
            if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("wrong original digest")
            vals=r["values"]
            if set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values()):raise ValueError("wrong fields")
            rows.append(dict(code=c,announcement_id=ident,source_sha256=digest,source=PIN+":"+name,values=vals))
    gains=merge(rows)
    if {r["code"] for r in gains}!=set(EXPECTED) or any(r["status"]!="VALUES_RESEARCH_ONLY" or r["eligible_for_trading"] is not False for r in gains) or set(EXPECTED)&{r["code"] for r in ledger["records"]}:raise ValueError("recovery conflict")
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+2,"unique_value_issuers":3046,"missing_attempted":sorted(missing-set(EXPECTED)),"yearless_recovery_codes":sorted(EXPECTED),"yearless_recovery_archive_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=71,unattempted=0,parse_pending=77,review=0,values=3046):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_YEARLESS_RECOVERY_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["yearless_recovery_codes"]}))
