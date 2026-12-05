"""Bounded quarter-report keyword recovery for the 41 audited no-match issuers."""
import argparse,json,re,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
from collector.p3_real_target_index_probe import ENDPOINT
from collector.p2_financial_discovery import classify
from collector.p2_financial_batch_extract import run as extract_batch
BASE="fb52c1da51e30f826dfb5819b1cd85771c828ce115a0e8bc022f178b6d74fbe1"
AUDIT="34b5520861b07b0d9e4d1f67d8098c6b58c86e16291b37262c1b1bf9117d0a72"
def plan(baseline,audit):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    a,=read(audit,AUDIT,["p2-index-raw-audit.json"])
    for o in (ledger,q,a):safe(o)
    if q["counts"]!=dict(missing_original=71,unattempted=0,parse_pending=77,review=0,values=3046):raise ValueError("wrong baseline")
    codes=sorted(r["code"] for r in a["records"] if r["category"] in ("ISSUER_RESULTS_NO_QUARTER_TITLE","NO_ISSUER_RESULTS"))
    if len(codes)!=41 or len(set(codes))!=41 or not set(codes)<=set(ledger["missing_attempted"]):raise ValueError("wrong scope")
    return [codes[i:i+15] for i in range(0,len(codes),15)]
def discover(codes,out):
    out.mkdir(parents=True,exist_ok=False);records=[]
    for c in codes:
        if not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c):raise ValueError("wrong code")
        raw_pages=[];found={};foreign=0
        try:
            # An experimental index query, not verified exact-stock filtering.
            # Keep only exact issuer IDs and exact announcement file identities.
            for page in (1,2,3):
                params=dict(pageNum=page,pageSize=30,tabName="fulltext",column="sse" if c.startswith("sh.") else "szse",plate="sh" if c.startswith("sh.") else "sz",stock="",searchkey=c[-6:]+" 第三季度报告",category="",sortName="",sortType="",seDate="2026-10-01~2026-11-10")
                req=Request(ENDPOINT,data=urlencode(params).encode(),headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.cninfo.com.cn/","X-Requested-With":"XMLHttpRequest","Content-Type":"application/x-www-form-urlencoded"},method="POST")
                with urlopen(req,timeout=10) as resp:
                    if resp.geturl()!=ENDPOINT:raise ValueError("redirect")
                    raw=resp.read(1500001)
                if len(raw)>1500000:raise ValueError("oversized response")
                name=f"{c}-page-{page}.json";(out/name).write_bytes(raw);raw_pages.append(dict(filename=name,sha256=hashlib.sha256(raw).hexdigest()))
                data=json.loads(raw);entries=data.get("announcements")
                if not isinstance(entries,list) or len(entries)>30:raise ValueError("invalid index page")
                for e in entries:
                    if str(e.get("secCode",""))!=c[-6:]:foreign+=1;continue
                    ident=str(e.get("announcementId",""));path=e.get("adjunctUrl","")
                    if not re.fullmatch(r"\d+",ident) or not isinstance(path,str) or not re.fullmatch(r"finalpage/\d{4}-\d{2}-\d{2}/"+ident+r"\.PDF",path):continue
                    row=dict(announcement_id=ident,official_pdf_url="https://static.cninfo.com.cn/"+path,index_published_milliseconds_unverified=e.get("announcementTime"),announcement_title_unverified=str(e.get("announcementTitle",""))[:200])
                    if ident in found and found[ident]!=row:raise ValueError("conflicting index identity")
                    found[ident]=row
                if len(entries)<30 or data.get("hasMore") is False:break
            result=classify(list(found.values()))
        except (ValueError,OSError,OverflowError) as e:result=dict(status="INDEX_UNAVAILABLE",reason=str(e)[:200],reports=[],revisions=[])
        records.append(dict(code=c,raw_pages=raw_pages,foreign_rows=foreign,**result))
    return dict(asof="2026-11-25",requested=len(codes),single_report_discovered=sum(r["status"]=="SINGLE_REPORT_DISCOVERED" for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--batch-index",type=int,choices=(1,2,3),required=True);a=p.parse_args()
    codes=plan(a.baseline,a.audit)[a.batch_index-1]
    a.out.mkdir(parents=True,exist_ok=False)
    d=discover(codes,a.out/"discovery");(a.out/"discovery"/"report.json").write_text(json.dumps(d,ensure_ascii=False,indent=2))
    b=extract_batch(d,a.out/"batch",dict(asof=d["asof"],records=[],historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[]))
    (a.out/"batch"/"report.json").write_text(json.dumps(b,ensure_ascii=False,indent=2))
    print("P2_KEYWORD_RECOVERY:",json.dumps(dict(batch=a.batch_index,requested=len(codes),pdf_captured=b["pdf_captured"],generic_extracted=b["generic_extracted"],records=[dict(code=r["code"],status=r["status"],reason=r.get("reason")) for r in b["records"]],trade_gate="BLOCKED"),ensure_ascii=False))
