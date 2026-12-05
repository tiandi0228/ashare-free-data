"""Capture all ten remaining revised report families without choosing a PIT version."""
import argparse,json,re,subprocess,unicodedata
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
from collector.p2_financial_1000_plan import read
from collector.p2_financial_batch_extract import download,verify_pdf
from collector.p2_financial_statement_extract import extract
from collector.p2_gap_disposition import safe
PIN="5261f489cf208e395a2ea1946e1b69ddbe1317c3aa82e17ab015116ef94b1ffe"
BASE="616e3600221d3b510606e98fde7744bb41dcbb8ac26548ac6f2c746988ad78d8"
EXPECTED={"sh.600865","sh.603289","sh.603728","sh.603956","sz.000722","sz.002026","sz.002107","sz.002481","sz.002687","sz.002783"}
def select(a,ledger):
    safe(a);safe(ledger)
    if a["asof"]!=ledger["asof"] or a["requested"]!=22 or len(a["records"])!=22 or not EXPECTED<=set(ledger["missing_attempted"]):raise ValueError("wrong audit scope")
    result=[]
    for r in a["records"]:
        c=r["code"]
        if c not in EXPECTED:continue
        if r["category"]!="AMBIGUOUS_ANNOUNCEMENT" or not 2<=len(r["candidates"])<=3 or not any(x["kind"]=="revisions" for x in r["candidates"]):raise ValueError("wrong version family")
        seen=set()
        for x in r["candidates"]:
            ident=x["announcement_id"];u=urlsplit(x["url"])
            if not re.fullmatch(r"\d+",ident) or ident in seen or u.scheme!="https" or u.netloc!="static.cninfo.com.cn" or u.query or u.fragment or not x["raw_path_matches"] or x["publication_flag"] is not False:raise ValueError("unsafe candidate")
            day=date.fromisoformat(x["index_date"])
            if not date(2026,10,1)<=day<=date(2026,11,10) or not re.fullmatch(r"/finalpage/"+day.isoformat()+"/"+ident+r"\.(?:PDF|pdf)",u.path) or x["raw_path"]!=u.path[1:]:raise ValueError("wrong source")
            seen.add(ident)
        result.append(r)
    if len(result)!=10 or {r["code"] for r in result}!=EXPECTED:raise ValueError("incomplete family scope")
    return result
def run(baseline,audit,index,out):
    ledger,=read(baseline,BASE,["ledger.json"])
    a,=read(audit,PIN,["p2-candidate-metadata-audit.json"])
    rows=sorted(select(a,ledger),key=lambda x:x["code"])[(index-1)*5:index*5]
    if len(rows)!=5:raise ValueError("wrong batch")
    out.mkdir(parents=True,exist_ok=False);records=[]
    for row in rows:
        c=row["code"];versions=[]
        for x in row["candidates"]:
            ident=x["announcement_id"];title=unicodedata.normalize("NFKC",x["title"])
            role="CORRECTION_NOTICE" if "更正公告" in title else "CORRECTED_REPORT" if "更正后" in title else "ORIGINAL_REPORT_CANDIDATE"
            v=dict(announcement_id=ident,url=x["url"],index_date=x["index_date"],title=title,role=role,first_publication_verified=False,eligible_for_trading=False)
            try:
                raw=download(x["url"]);digest=verify_pdf(raw)
                pdf=out/f"{c}-{ident}.pdf";pdf.write_bytes(raw)
                v.update(source_sha256=digest,status="PDF_CAPTURED_REVIEW_ONLY")
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2000000:raise ValueError("oversized text")
                v["identity_context"]=[z[:240] for z in t.splitlines()[:15] if z.strip()]
                if role!="CORRECTION_NOTICE":
                    if not re.search(r"2026年(?:第三季度|三季度)报告",re.sub(r"\s+","",t[:5000])):raise ValueError("unverified report year")
                    v.update(status="VALUES_VERSION_REVIEW_ONLY",values=extract(t,c))
            except (ValueError,OSError,subprocess.SubprocessError) as e:v.update(status="VERSION_UNRESOLVED",reason=str(e)[:200])
            versions.append(v)
        records.append(dict(code=c,versions=versions,selected_version=None,status="REVISION_RELATION_REVIEW_REQUIRED",eligible_for_trading=False))
    return dict(asof=ledger["asof"],requested=5,records=records,pdf_captured=sum("source_sha256" in v for r in records for v in r["versions"]),parsed_versions=sum(v["status"]=="VALUES_VERSION_REVIEW_ONLY" for r in records for v in r["versions"]),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--batch-index",type=int,choices=(1,2),required=True);a=p.parse_args()
    r=run(a.baseline,a.audit,a.batch_index,a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print("P2_REVISION_FAMILY_RECOVERY:",json.dumps(r,ensure_ascii=False))
