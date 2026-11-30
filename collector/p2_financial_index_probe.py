"""Official index observations do not establish historical first-publication proof."""
import argparse,hashlib,json,re
from datetime import datetime,timedelta,date
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from collector.p2_financial_pdf_pilot import SOURCES
from collector.p3_real_target_index_probe import ENDPOINT,query
def match(rows,source):
    code,day,ident,*_=source
    expected=f"https://static.cninfo.com.cn/finalpage/{day}/{ident}.PDF"
    found=[r for r in rows if r["announcement_id"]==ident and r["official_pdf_url"]==expected]
    if len(found)!=1:return dict(status="INDEX_ID_NOT_MATCHED")
    r=found[0];ts=r["index_published_milliseconds_unverified"]
    if type(ts) is not int or not 0<ts<4102444800000:return dict(status="INDEX_DATE_INVALID")
    d=datetime.fromtimestamp(ts/1000,ZoneInfo("Asia/Shanghai")).date().isoformat()
    title=re.sub(r"<[^>]*>","",r["announcement_title_unverified"])
    title=re.sub(r"\s+","",title)
    if d!=day or "2026" not in title or not any(x in title for x in ("第三季度报告","三季度报告")) or any(x in title for x in ("更正","修订","摘要","提示","补充")):return dict(status="INDEX_METADATA_MISMATCH",observed_date=d,observed_title=title)
    return dict(status="INDEX_ID_DATE_TITLE_MATCHED",observed_date=d,observed_title=title,index_timestamp_ms=ts,announcement_id=ident)
def run(out):
    out.mkdir(parents=True,exist_ok=True);records=[]
    for source in SOURCES:
        code,day,ident,*_=source;pages=[]
        def fetch(params):
            req=Request(ENDPOINT,data=urlencode(params).encode(),headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.cninfo.com.cn/","X-Requested-With":"XMLHttpRequest","Content-Type":"application/x-www-form-urlencoded"},method="POST")
            with urlopen(req,timeout=18) as resp:
                if resp.geturl()!=ENDPOINT:raise ValueError("unexpected redirect")
                raw=resp.read(1500001)
            if len(raw)>1500000:raise ValueError("oversized response")
            name=f"{code}-page-{params['pageNum']}.json"
            (out/name).write_bytes(raw);pages.append(dict(filename=name,sha256=hashlib.sha256(raw).hexdigest()))
            return json.loads(raw)
        d=date.fromisoformat(day)
        try:
            rows=query(code,fetch_page=fetch,research_window=((d-timedelta(days=2)).isoformat(),(d+timedelta(days=2)).isoformat()))
            status=match(rows,source)
        except (OSError,ValueError,OverflowError) as e:status=dict(status="INDEX_UNAVAILABLE",reason=str(e)[:250])
        records.append(dict(code=code,source_path_date=day,raw_pages=pages,first_publication_verified=False,**status))
    return dict(asof="2026-11-25",requested=len(SOURCES),index_matched=sum(r["status"]=="INDEX_ID_DATE_TITLE_MATCHED" for r in records),first_publication_verified_count=0,records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args();r=run(a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n");print("P2_FINANCIAL_INDEX_PROBE:",json.dumps(r,ensure_ascii=False))
