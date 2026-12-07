"""Reconcile eight version-invariant research records without claiming PIT certification."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
BASE="616e3600221d3b510606e98fde7744bb41dcbb8ac26548ac6f2c746988ad78d8"
PINS=("bd4ab8c5a245ce5d43c14dd99c6dfd509437b9797951ee2912bc963c63b92819","a7953704d31ea561ff0b13d29b2d985bf2e249e60e7e3df95239a2a72bd42fbe")
SCOPES=({"sh.600865","sh.603289","sh.603728","sh.603956","sz.000722"},{"sz.002026","sz.002107","sz.002481","sz.002687","sz.002783"})
EXPECTED=set.union(*SCOPES)-{"sz.000722","sz.002481"}
def run(baseline,archives):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=60,unattempted=0,parse_pending=77,review=0,values=3057):raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"])
    if len(archives)!=2 or not set.union(*SCOPES)<=missing:raise ValueError("wrong scope")
    rows=[];evidence=[];unresolved=[]
    for path,pin,scope,count,parsed in zip(archives,PINS,SCOPES,(15,13),(8,9)):
        r,=read(path,pin,["report.json"]);safe(r)
        if r["asof"]!=ledger["asof"] or r["requested"]!=5 or len(r["records"])!=5 or {x["code"] for x in r["records"]}!=scope or r["pdf_captured"]!=count or r["parsed_versions"]!=parsed:raise ValueError("wrong receipt")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            captured=0;complete=0
            for x in r["records"]:
                c=x["code"];versions=x["versions"]
                if x["selected_version"] is not None or x["eligible_for_trading"] is not False or not 2<=len(versions)<=3:raise ValueError("wrong version state")
                ids=set();receipts=[]
                for v in versions:
                    ident=v["announcement_id"]
                    if not re.fullmatch(r"\d+",ident) or ident in ids or v["eligible_for_trading"] is not False or v["first_publication_verified"] is not False:raise ValueError("wrong version identity")
                    ids.add(ident);name=f"{c}-{ident}.pdf"
                    if not re.fullmatch(r"https://static\.cninfo\.com\.cn/finalpage/"+re.escape(v["index_date"])+"/"+ident+r"\.(?:PDF|pdf)",v["url"]):raise ValueError("wrong source URL")
                    if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("wrong original digest")
                    captured+=1
                    if v["status"]=="VALUES_VERSION_REVIEW_ONLY":
                        vals=v["values"]
                        if set(vals)!=FIELDS or any(type(n) is not str or not re.fullmatch(r"-?\d+\.\d{2}",n) for n in vals.values()):raise ValueError("wrong values")
                        complete+=1
                    receipts.append(dict(announcement_id=ident,role=v["role"],index_date=v["index_date"],source_sha256=v["source_sha256"],source=pin+":"+name,status=v["status"],eligible_for_trading=False))
                if c not in EXPECTED:
                    unresolved.append(dict(code=c,versions=receipts,eligible_for_trading=False));continue
                originals=[v for v in versions if v["role"]=="ORIGINAL_REPORT_CANDIDATE"]
                corrected=[v for v in versions if v["role"]=="CORRECTED_REPORT"]
                if len(originals)!=1 or len(corrected)!=1:raise ValueError("wrong family roles")
                a,b=originals[0],corrected[0]
                if a["index_date"]>=b["index_date"] or a["status"]!="VALUES_VERSION_REVIEW_ONLY" or b["status"]!="VALUES_VERSION_REVIEW_ONLY" or a["values"]!=b["values"]:raise ValueError("version mismatch")
                rows.append(dict(code=c,announcement_id=a["announcement_id"],source_sha256=a["source_sha256"],source=pin+":"+f"{c}-{a['announcement_id']}.pdf",values=a["values"]))
                evidence.append(dict(code=c,versions=receipts,policy="IDENTICAL_SEVEN_FIELDS_RESEARCH_ONLY",first_publication_verified=False,eligible_for_trading=False))
            if captured!=count or complete!=parsed:raise ValueError("wrong archive counts")
    if len(rows)!=8 or {r["code"] for r in rows}!=EXPECTED or len(unresolved)!=2:raise ValueError("wrong gains")
    gains=merge(rows)
    if len(gains)!=8 or {r["code"] for r in gains}!=EXPECTED or any(r["status"]!="VALUES_RESEARCH_ONLY" or r["eligible_for_trading"] is not False for r in gains):raise ValueError("wrong merged gains")
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda r:r["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+8,"unique_value_issuers":3065,"missing_attempted":sorted(missing-EXPECTED),"revision_invariant_codes":sorted(EXPECTED),"revision_invariant_evidence":evidence,"revision_unresolved":unresolved,"revision_archive_sha256":list(PINS)}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=52,unattempted=0,parse_pending=77,review=0,values=3065):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archives);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_REVISION_INVARIANT_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["revision_invariant_codes"]}))
