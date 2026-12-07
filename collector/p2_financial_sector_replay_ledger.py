"""Reconcile the single accepted insurer record from the pinned sector replay."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_evidence_ledger import merge,FIELDS
from collector.p2_gap_disposition import safe
BASE="07b5f1cd79daf5b383ad29371593449a395d8994230ba08af6d8b5c7498bc5ca"
PIN="ece15e1443bb953683f1c9794f359f6d0bae344501eee03a6dc3d334e061946d"
CODE="sh.601318"
ID="1225637017"
DIGEST="3646e5491b1a80f513ad4a19c91f5bd12f0ec811c776da53f6bd678424c5c18c"
EXPECTED=dict(revenue="728134000000.00",prior_revenue="832940000000.00",net_profit="118567000000.00",prior_net_profit="155067000000.00",operating_cash_flow="566872000000.00",assets="14455313000000.00",liabilities="12980243000000.00")
def run(baseline,archive):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=52,unattempted=0,parse_pending=77,review=0,values=3065):raise ValueError("wrong baseline")
    missing=set(ledger["missing_attempted"])
    if not {CODE,"sh.601398"}<=missing:raise ValueError("wrong scope")
    r,=read(archive,PIN,["report.json"]);safe(r)
    if r["asof"]!=ledger["asof"] or r["requested"]!=2 or r["values"]!=1 or len(r["records"])!=2 or {x["code"] for x in r["records"]}!={CODE,"sh.601398"}:raise ValueError("wrong replay")
    accepted=next(x for x in r["records"] if x["code"]==CODE)
    pending=next(x for x in r["records"] if x["code"]=="sh.601398")
    if pending["status"]!="UNRESOLVED" or pending["reason"]!="ambiguous/missing row operating_cash_flow" or "values" in pending:raise ValueError("unexpected unresolved result")
    if accepted["status"]!="VALUES_RESEARCH_ONLY" or accepted["announcement_id"]!=ID or accepted["source_sha256"]!=DIGEST or accepted["first_publication_verified"] is not False or accepted["eligible_for_trading"] is not False or accepted["values"]!=EXPECTED or set(EXPECTED)!=FIELDS:raise ValueError("wrong accepted receipt")
    if accepted["cross_checked_fields"]!=["prior_revenue","revenue"]:raise ValueError("wrong crosscheck")
    name=f"{CODE}-{ID}.pdf"
    with zipfile.ZipFile(archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()) or z.getinfo(name).file_size>8000000:raise ValueError("wrong archive")
        raw=z.read(name)
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError("wrong original")
    gains=merge([dict(code=CODE,announcement_id=ID,source_sha256=DIGEST,source=PIN+":"+name,values=EXPECTED)])
    if len(gains)!=1 or gains[0]["code"]!=CODE or gains[0]["status"]!="VALUES_RESEARCH_ONLY" or gains[0]["eligible_for_trading"] is not False:raise ValueError("wrong gain")
    quarantine=[x for x in ledger["candidate_recovery_quarantine"] if x["code"]!=CODE]
    if len(quarantine)!=1 or quarantine[0]["code"]!="sh.601398":raise ValueError("wrong quarantine")
    quarantine=[{**quarantine[0],"reason":pending["reason"]}]
    out={**ledger,"records":sorted(ledger["records"]+gains,key=lambda x:x["code"]),"unique_pdf_issuers":ledger["unique_pdf_issuers"]+1,"unique_value_issuers":3066,"missing_attempted":sorted(missing-{CODE}),"candidate_recovery_quarantine":quarantine,"financial_sector_replay_codes":[CODE],"financial_sector_replay_sha256":PIN}
    queue=build(out)
    if queue["counts"]!=dict(missing_original=51,unattempted=0,parse_pending=77,review=0,values=3066):raise ValueError("wrong final partition")
    return out,queue
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();l,q=run(a.baseline,a.archive);a.out.mkdir(parents=True,exist_ok=False)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_SECTOR_LEDGER:",json.dumps({"counts":q["counts"],"new_codes":l["financial_sector_replay_codes"]}))
