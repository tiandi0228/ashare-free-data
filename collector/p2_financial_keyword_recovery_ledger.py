"""Reconcile the 41-issuer keyword recovery with the immutable 3046 baseline."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_keyword_recovery import plan,BASE
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
PINS=("a194fd6c8094e2a401888c6af76e2919bf940a51405d1a10ff65e267be0e9184","e0d7da2399a4ed0ba77e12f2fe6ecc2a527df25b9ae3ef1a52152dbe9bcd02ba","b75f08b7329f97566c53f503608cc7f31268be533c9417cabdc965f7c0ea0bab")
EXPECTED={"sh.605378"}
def run(baseline,audit,paths):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    if build(ledger)!=q:raise ValueError("wrong queue")
    batches=plan(baseline,audit)
    if len(paths)!=3 or [len(b) for b in batches]!=[15,15,11]:raise ValueError("wrong batches")
    missing=set(ledger["missing_attempted"]);seen=set();rows=[]
    for path,pin,codes in zip(paths,PINS,batches):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            d,b=[json.loads(z.read(n)) for n in ("discovery/report.json","batch/report.json")]
            for o in (d,b):
                safe(o)
                if o["asof"]!=ledger["asof"] or o["requested"]!=len(codes) or [r["code"] for r in o["records"]]!=codes:raise ValueError("scope mismatch")
            if seen&set(codes) or not set(codes)<=missing:raise ValueError("overlapping scope")
            seen.update(codes);n=0
            for a,r in zip(d["records"],b["records"]):
                c=r["code"]
                if not r.get("source_sha256"):continue
                ident=r["announcement_id"]
                if c not in EXPECTED or not re.fullmatch(r"\d+",ident) or a["status"]!="SINGLE_REPORT_DISCOVERED" or len(a["reports"])!=1 or a["revisions"]:raise ValueError("wrong original")
                p=a["reports"][0]
                if p["announcement_id"]!=ident or p["url"]!=r["url"] or p["first_publication_verified"] is not False or r["first_publication_verified"] is not False or r["eligible_for_trading"] is not False:raise ValueError("receipt mismatch")
                name=f"batch/{c}-{ident}.pdf"
                if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("wrong original digest")
                vals=r["values"]
                if r["status"]!="GENERIC_EXTRACTED_RESEARCH_ONLY" or set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values()):raise ValueError("wrong values")
                rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=vals));n+=1
            if b["pdf_captured"]!=n or b["generic_extracted"]!=n:raise ValueError("wrong recovery counts")
    if len(seen)!=41 or len(rows)!=1 or {r["code"] for r in rows}!=EXPECTED:raise ValueError("wrong final scope")
    gains=merge(rows)
    if len(gains)!=1 or gains[0]["status"]!="VALUES_RESEARCH_ONLY" or gains[0]["eligible_for_trading"] is not False:raise ValueError("wrong gain")
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+1,"unique_value_issuers":3047,"missing_attempted":sorted(missing-EXPECTED),"keyword_recovery_codes":sorted(EXPECTED),"keyword_recovery_archive_sha256":list(PINS)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=70,unattempted=0,parse_pending=77,review=0,values=3047):raise ValueError("wrong partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=3,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.audit,a.archives);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_KEYWORD_RECOVERY_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["keyword_recovery_codes"]}))
