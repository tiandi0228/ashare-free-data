"""Reconcile ten accepted originals from two pinned recovery archives; quarantine unresolved PDFs."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
BASE="c8fd98839ac9558077a86d09653d0ed6cefe9a8d23bd625ad71ea9e9a946d42a"
PINS=("ac39b358928f925b51be10c6886aadb4e260226ebb78a907710ee753fc6a11ad","321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661")
SCOPES=(
{"sz.002213":"1225629369","sz.002230":"1225611744","sz.002232":"1225617513","sz.002286":"1225638700","sz.002320":"1225648861","sz.002900":"1225638159"},
{"sh.600325":"1225651110","sh.601318":"1225637017","sh.601398":"1225648464","sh.601992":"1225646798","sz.000488":"1225648697","sz.000539":"1225649842"})
UNRESOLVED={"sh.601318":"ambiguous/missing row revenue","sh.601398":"unverified PDF report year"}
def run(baseline,archives):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=70,unattempted=0,parse_pending=77,review=0,values=3047):raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"]);rows=[];quarantine=[]
    if len(archives)!=2 or not (set(SCOPES[0])|set(SCOPES[1]))<=missing:raise ValueError("wrong recovery scope")
    for path,pin,scope in zip(archives,PINS,SCOPES):
        r,=read(path,pin,["report.json"]);safe(r)
        if r["asof"]!=ledger["asof"] or r["requested"]!=6 or len(r["records"])!=6 or {x["code"] for x in r["records"]}!=set(scope):raise ValueError("wrong receipt scope")
        n=0
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            for x in r["records"]:
                c=x["code"];ident=scope[c];name=f"{c}-{ident}.pdf"
                if x["announcement_id"]!=ident or not re.fullmatch(r"https://static\.cninfo\.com\.cn/finalpage/2026-(?:10|11)-\d{2}/"+ident+r"\.(?:PDF|pdf)",x["url"]) or x["first_publication_verified"] is not False or x["eligible_for_trading"] is not False:raise ValueError("wrong source receipt")
                if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-"):raise ValueError("invalid PDF")
                digest=hashlib.sha256(raw).hexdigest()
                if c in UNRESOLVED:
                    if x["status"]!="UNRESOLVED" or x["reason"]!=UNRESOLVED[c] or "values" in x:raise ValueError("unexpected quarantine state")
                    quarantine.append(dict(code=c,announcement_id=ident,source=pin+":"+name,source_sha256=digest,reason=x["reason"],eligible_for_trading=False))
                    continue
                vals=x["values"]
                if x["status"]!="VALUES_RESEARCH_ONLY" or x["source_sha256"]!=digest or set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values()):raise ValueError("wrong recovered fields")
                rows.append(dict(code=c,announcement_id=ident,source_sha256=digest,source=pin+":"+name,values=vals));n+=1
        if r["values"]!=n:raise ValueError("wrong accepted count")
    expected=(set(SCOPES[0])|set(SCOPES[1]))-set(UNRESOLVED)
    if len(rows)!=10 or {r["code"] for r in rows}!=expected or len(quarantine)!=2:raise ValueError("wrong final recovery")
    gains=merge(rows)
    if {r["code"] for r in gains}!=expected or any(r["status"]!="VALUES_RESEARCH_ONLY" or r["eligible_for_trading"] is not False for r in gains):raise ValueError("wrong accepted gains")
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+10,"unique_value_issuers":3057,"missing_attempted":sorted(missing-expected),"candidate_recovery_codes":sorted(expected),"candidate_recovery_quarantine":quarantine,"candidate_recovery_archive_sha256":list(PINS)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=60,unattempted=0,parse_pending=77,review=0,values=3057):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archives);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_CANDIDATE_RECOVERY_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["candidate_recovery_codes"],"quarantine":l["candidate_recovery_quarantine"]}))
