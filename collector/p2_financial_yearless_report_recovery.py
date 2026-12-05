"""Recover two yearless Q3 report candidates from pinned raw index audit."""
import argparse,json,re,subprocess
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_batch_extract import download,verify_pdf
from collector.p2_financial_statement_extract import extract
from collector.p2_gap_disposition import safe
PIN="34b5520861b07b0d9e4d1f67d8098c6b58c86e16291b37262c1b1bf9117d0a72"
EXPECTED={"sh.601179":("1225614154","2026-10-22","中国西电第三季度报告"),"sh.603887":("1225649230","2026-10-31","上海城地香江数据科技股份有限公司第三季度报告")}
def run(archive,out):
    a,=read(archive,PIN,["p2-index-raw-audit.json"]);safe(a)
    if a["asof"]!="2026-11-25" or a["counts"]!=dict(TITLE_OR_METADATA_REVIEW=2,ISSUER_RESULTS_NO_QUARTER_TITLE=25,NO_ISSUER_RESULTS=16):raise ValueError("wrong audit")
    rows=[r for r in a["records"] if r["category"]=="TITLE_OR_METADATA_REVIEW"]
    if len(rows)!=2 or {r["code"] for r in rows}!=set(EXPECTED):raise ValueError("wrong scope")
    out.mkdir(parents=True,exist_ok=False);records=[]
    for r in rows:
        c=r["code"];ident,day,title=EXPECTED[c]
        path=f"finalpage/{day}/{ident}.PDF"
        candidates=[x for x in r["quarter_candidates"] if x["title"]==title and x["announcement_id"]==ident and x["path"]==path]
        if len(candidates)!=1:raise ValueError("wrong candidate")
        url="https://static.cninfo.com.cn/"+path
        rec=dict(code=c,announcement_id=ident,url=url,first_publication_verified=False,eligible_for_trading=False)
        try:
            raw=download(url);digest=verify_pdf(raw)
            pdf=out/f"{c}-{ident}.pdf";pdf.write_bytes(raw)
            t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
            # A yearless index title is not enough: the PDF must explicitly
            # identify the 2026 Q3 report and pass the existing issuer checks.
            if len(t)>2000000 or not re.search(r"2026年第三季度报告",re.sub(r"\s+","",t[:5000])):raise ValueError("unverified PDF report year")
            vals=extract(t,c)
            rec.update(status="VALUES_RESEARCH_ONLY",source_sha256=digest,values=vals)
        except (ValueError,OSError,subprocess.SubprocessError) as e:
            rec.update(status="UNRESOLVED",reason=str(e)[:200])
        records.append(rec)
    return dict(asof=a["asof"],requested=2,records=records,values=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.archive,a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_YEARLESS_REPORT_RECOVERY:",json.dumps(r,ensure_ascii=False))
