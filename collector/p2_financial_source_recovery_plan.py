"""Prepare a bounded source-recovery plan; never admit an unverified PDF."""
from collections import Counter
import re
from urllib.parse import urlsplit
from datetime import date

def candidate(row):
    if not isinstance(row, dict):
        return None
    if any(not isinstance(row.get(key), str) for key in ("announcement_id", "url", "raw_path", "index_date", "title")):
        return None
    if row.get("kind")!="reports" or row.get("publication_flag") is not False:
        return None
    ident=row["announcement_id"]
    if not isinstance(ident,str) or not re.fullmatch(r"\d+",ident):
        return None
    try:
        u=urlsplit(row["url"])
    except ValueError:
        return None
    if (u.scheme!="https" or u.netloc!="static.cninfo.com.cn" or
        u.query or u.fragment or row.get("host_matches") is not True or row.get("raw_path_matches") is not True):
        return None
    m=re.fullmatch(r"/finalpage/(\d{4}-\d{2}-\d{2})/"+ident+r"\.(?:PDF|pdf)",u.path)
    if not m or row["raw_path"]!=u.path[1:]:return None
    try:
        source_day=date.fromisoformat(m[1])
        index_day=date.fromisoformat(row["index_date"])
    except (ValueError,TypeError):return None
    if not date(2026,10,1)<=source_day<=date(2026,11,10) or not date(2026,10,1)<=index_day<=date(2026,11,10):
        return None
    if abs((source_day-index_day).days)>1:return None
    title=re.sub(r"\s+","",row["title"])
    if not re.fullmatch(r".*2026年?(?:第三季度|三季度)报告",title) or any(x in title for x in ("摘要","英文","修订","更正","补充","提示","说明","取消")):
        return None
    return dict(announcement_id=ident,url=row["url"],source_date=source_day.isoformat(),index_date=index_day.isoformat(),title=title,requires_pdf_identity_and_year_check=True,eligible_for_trading=False)

def plan(report):
    if not isinstance(report, dict) or report.get("asof")!="2026-11-25" or type(report.get("requested")) is not int or report.get("requested")!=22 or report.get("trade_gate")!="BLOCKED" or report.get("historical_PIT_verified") is not False:
        raise ValueError("wrong audit")
    rows=report.get("records")
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get("code"), str) or not r["code"] or not isinstance(r.get("category"), str) for r in rows):
        raise ValueError("wrong scope")
    if len(rows)!=22 or len({r["code"] for r in rows})!=22 or Counter(r["category"] for r in rows)!=dict(AMBIGUOUS_ANNOUNCEMENT=16,SOURCE_QUARANTINED=6):
        raise ValueError("wrong scope")
    results=[]
    for r in rows:
        options=r.get("candidates")
        chosen=None
        if r["category"]=="SOURCE_QUARANTINED" and isinstance(options, list) and len(options)==1:
            chosen=candidate(options[0])
        results.append(dict(code=r["code"],status="BOUNDED_PDF_RECOVERY_CANDIDATE" if chosen else "MANUAL_METADATA_REVIEW",candidate=chosen,eligible_for_trading=False))
    return dict(asof=report["asof"],requested=22,counts=dict(Counter(r["status"] for r in results)),records=results,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
