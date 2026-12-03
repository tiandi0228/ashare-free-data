"""Admit the Hunan revision-invariant research record; preserve 3066 existing records."""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
BASE="d22140d1159d03762cbf2cbd14a4383853f0b3ee8842d4506f9e49a678170b8f"
PIN="b748f3e4ca0a9b43e3b004c7c7ecac6aad3aa6db899c81032630661923465e57"
CODE="sz.000722"
VERSIONS={"1225626158":("ORIGINAL_REPORT_CANDIDATE","2ccd6be207b1f28d7051fe6c2daa1daf35aa5b80f22e49631d8a8b0c2c6b807c"),"1225632436":("CORRECTED_REPORT","0f8cc9c18512d28d853156f1b6636ff2da44e9cdc71b172c7e6b4ff20c053c87")}
EXPECTED=dict(revenue="788636527.72",prior_revenue="657635363.29",net_profit="296622911.92",prior_net_profit="176322402.33",operating_cash_flow="586385843.48",assets="6527021436.95",liabilities="1654838520.22")
def run(baseline,archive):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=51,unattempted=0,parse_pending=77,review=0,values=3066):raise ValueError("wrong baseline")
    missing=set(l["missing_attempted"])
    if not {CODE,"sh.601398"}<=missing:raise ValueError("wrong scope")
    r,=read(archive,PIN,["report.json"]);safe(r)
    if r["asof"]!=l["asof"] or r["requested"]!=2 or r["pdf_count"]!=3 or len(r["records"])!=3 or r["version_fields_identical"] is not True or r["research_candidate_codes"]!=[CODE]:raise ValueError("wrong replay")
    bank=[x for x in r["records"] if x["code"]=="sh.601398"]
    if len(bank)!=1 or bank[0]["status"]!="UNRESOLVED" or bank[0]["reason"]!="ambiguous/missing row operating_cash_flow" or "values" in bank[0]:raise ValueError("wrong quarantine")
    records=[x for x in r["records"] if x["code"]==CODE]
    if len(records)!=2 or {x["announcement_id"] for x in records}!=set(VERSIONS):raise ValueError("wrong versions")
    receipts=[]
    with zipfile.ZipFile(archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        for x in records:
            ident=x["announcement_id"];role,digest=VERSIONS[ident];name=f"{CODE}-{ident}.pdf"
            if x["role"]!=role or x["source_sha256"]!=digest or x["status"]!="VALUES_RESEARCH_ONLY" or x["values"]!=EXPECTED or set(EXPECTED)!=FIELDS or x["first_publication_verified"] is not False or x["eligible_for_trading"] is not False:raise ValueError("wrong receipt")
            if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("wrong original")
            receipts.append(dict(announcement_id=ident,role=role,source_sha256=digest,source=PIN+":"+name,status=x["status"],first_publication_verified=False,eligible_for_trading=False))
    ident="1225626158";digest=VERSIONS[ident][1]
    gains=merge([dict(code=CODE,announcement_id=ident,source_sha256=digest,source=PIN+":"+f"{CODE}-{ident}.pdf",values=EXPECTED)])
    if len(gains)!=1 or gains[0]["code"]!=CODE or gains[0]["status"]!="VALUES_RESEARCH_ONLY" or gains[0]["eligible_for_trading"] is not False:raise ValueError("wrong gain")
    unresolved=[x for x in l["revision_unresolved"] if x["code"]!=CODE]
    if len(unresolved)!=1 or unresolved[0]["code"]!="sz.002481":raise ValueError("wrong remaining revisions")
    evidence=dict(code=CODE,versions=receipts,policy="IDENTICAL_SEVEN_FIELDS_RESEARCH_ONLY",first_publication_verified=False,eligible_for_trading=False)
    out={**l,"records":sorted(l["records"]+gains,key=lambda x:x["code"]),"unique_pdf_issuers":l["unique_pdf_issuers"]+1,"unique_value_issuers":3067,"missing_attempted":sorted(missing-{CODE}),"revision_invariant_codes":sorted(l["revision_invariant_codes"]+[CODE]),"revision_invariant_evidence":l["revision_invariant_evidence"]+[evidence],"revision_unresolved":unresolved,"boundary_replay_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=50,unattempted=0,parse_pending=77,review=0,values=3067):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_BOUNDARY_REPLAY_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":[CODE]}))
