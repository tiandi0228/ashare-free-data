"""Combine pinned first-pass and recovered issuer evidence; fail closed on overlap."""
import argparse,json
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_gap_disposition import safe
FIRST="d5e6d7dc454e7865e1638d18b0adf604dc3231bb36a1bedc9ba4246b09d86f05"
RETRY="b306ae896626f5d6baefe7ab82677f2b2233dd3abd798293585e016845c06172"
SCOPE="bb110572f7c0b7356f914a1c040bcc825aecb67f1750bde09d52f19d8613a706"
MEMBER="p2-financial-2000-ledger.json"
def run(first_path,retry_path,scope_path):
    first,=read(first_path,FIRST,[MEMBER])
    retry,q=read(retry_path,RETRY,["ledger.json","queue.json"])
    scope,=read(scope_path,SCOPE,[MEMBER])
    for x in (first,retry,scope,q):safe(x)
    if build(retry)!=q:raise ValueError("recovery queue mismatch")
    if build(first)["counts"]!=dict(missing_original=141,unattempted=400,parse_pending=83,review=0,values=1376):raise ValueError("first baseline mismatch")
    if build(scope)["counts"]!=dict(missing_original=111,unattempted=600,parse_pending=69,review=0,values=1220) or q["counts"]!=dict(missing_original=43,unattempted=600,parse_pending=72,review=0,values=1285):raise ValueError("recovery baseline mismatch")
    if any(x["asof"]!=first["asof"] or x["target_issuers"]!=2000 for x in (scope,retry)):raise ValueError("scope mismatch")
    old={r["code"]:r for r in scope["records"]}
    a={r["code"]:r for r in first["records"]}
    b={r["code"]:r for r in retry["records"]}
    if any(a.get(c)!=r or b.get(c)!=r for c,r in old.items()):raise ValueError("prior evidence modified")
    new=set(b)-set(old)
    if len(new)!=68 or not new<=set(scope["missing_attempted"]) or not new<=set(first["missing_attempted"]) or new&set(a):raise ValueError("unsafe recovery overlap")
    if set(retry["missing_attempted"])!=set(scope["missing_attempted"])-new or retry["unattempted"]!=scope["unattempted"]:raise ValueError("recovery partition changed")
    a.update({c:b[c] for c in new})
    records=[a[c] for c in sorted(a)]
    out={**first,"records":records,"unique_pdf_issuers":len(records),"unique_value_issuers":sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),"conflict_issuers":sum(r["status"].endswith("REVIEW") for r in records),"missing_attempted":sorted(set(first["missing_attempted"])-new),"retry_receipts":retry["retry_receipts"],"unified_source_archives":[FIRST,RETRY,SCOPE]}
    gap=build(out)
    if gap["counts"]!=dict(missing_original=73,unattempted=400,parse_pending=86,review=0,values=1441):raise ValueError("unexpected unified counts")
    return out,gap
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("first","retry","scope","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();l,q=run(a.first,a.retry,a.scope);a.out.mkdir(parents=True,exist_ok=True)
    for n,o in (("ledger",l),("queue",q)):(a.out/(n+".json")).write_text(json.dumps(o,indent=2))
    print("P2_FINANCIAL_2000_UNIFIED_LEDGER:",json.dumps(q["counts"]))
