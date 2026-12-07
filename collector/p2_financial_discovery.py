"""Bounded financial report discovery, not proof of publication or completeness."""
import argparse,json,re,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from collector.p3_real_target_index_probe import ENDPOINT,query
from collector.p2_gap_disposition import safe
CUTOFF="2026-11-25"
WINDOW=("2026-10-01","2026-11-10")
LIMIT=20
def select(agg):
    safe(agg)
    if agg["target_asof"]!=CUTOFF or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True:raise ValueError("wrong universe")
    codes=[r["code"] for r in agg["results"]]
    if len(codes)!=3194 or len(set(codes))!=3194:raise ValueError("duplicate universe")
    priority=["sh.600066","sz.000651","sz.002249","sz.000069","sz.002511"]
    return list(dict.fromkeys([c for c in priority if c in codes]+sorted(codes)))[:LIMIT]
def classify(rows):
    seen=set();reports=[];revisions=[]
    for r in rows:
        title=re.sub(r"<[^>]*>","",r["announcement_title_unverified"])
        title=re.sub(r"\s+","",title)
        if "2026" not in title or not any(x in title for x in ("第三季度报告","三季度报告")):continue
        ident=r["announcement_id"]
        if ident in seen:raise ValueError("duplicate announcement")
        seen.add(ident)
        ts=r["index_published_milliseconds_unverified"]
        if type(ts) is not int or not 0<ts<4102444800000:continue
        day=datetime.fromtimestamp(ts/1000,ZoneInfo("Asia/Shanghai")).date().isoformat()
        if not WINDOW[0]<=day<=WINDOW[1] or day>=CUTOFF:continue
        row=dict(announcement_id=ident,url=r["official_pdf_url"],index_date=day,title=title,first_publication_verified=False)
        if any(x in title for x in ("更正","修订","补充","更新","取消")):revisions.append(row)
        elif not any(x in title for x in ("提示","摘要","英文","说明","董事会")):reports.append(row)
    state="SINGLE_REPORT_DISCOVERED" if len(reports)==1 and not revisions else "REVISION_OR_MULTIPLE_REPORTS_REVIEW" if reports or revisions else "NO_MATCH_NOT_PROOF_OF_ABSENCE"
    return dict(status=state,reports=reports,revisions=revisions)
def run(agg,out):
    return run_codes(select(agg),out)
def run_codes(codes,out):
    if not 1<=len(codes)<=LIMIT or len(set(codes))!=len(codes) or any(not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",c) for c in codes):raise ValueError("invalid bounded issuer queue")
    out.mkdir(parents=True,exist_ok=True);records=[]
    for code in codes:
        pages=[]
        def fetch(params):
            req=Request(ENDPOINT,data=urlencode(params).encode(),headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.cninfo.com.cn/","X-Requested-With":"XMLHttpRequest","Content-Type":"application/x-www-form-urlencoded"},method="POST")
            with urlopen(req,timeout=10) as resp:
                if resp.geturl()!=ENDPOINT:raise ValueError("redirect")
                raw=resp.read(1500001)
            if len(raw)>1500000:raise ValueError("oversized")
            name=f"{code}-page-{params['pageNum']}.json";(out/name).write_bytes(raw)
            pages.append(dict(filename=name,sha256=hashlib.sha256(raw).hexdigest()))
            return json.loads(raw)
        try:result=classify(query(code,fetch_page=fetch,max_pages=2,research_window=WINDOW))
        except (OSError,ValueError,OverflowError) as e:result=dict(status="INDEX_UNAVAILABLE",reason=str(e)[:200],reports=[],revisions=[])
        records.append(dict(code=code,raw_pages=pages,**result))
    return dict(asof=CUTOFF,requested=len(records),single_report_discovered=sum(r["status"]=="SINGLE_REPORT_DISCOVERED" for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--aggregate",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(json.loads(a.aggregate.read_bytes()),a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n");print("P2_FINANCIAL_DISCOVERY:",json.dumps(r,ensure_ascii=False))
