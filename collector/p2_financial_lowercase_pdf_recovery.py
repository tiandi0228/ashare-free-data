"""Recover six audited lowercase-extension originals, with strict PDF identity."""
import argparse,json,re,subprocess
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_source_recovery_plan import plan
from collector.p2_financial_batch_extract import download,verify_pdf
from collector.p2_financial_statement_extract import extract
from collector.p2_gap_disposition import safe
PIN="5261f489cf208e395a2ea1946e1b69ddbe1317c3aa82e17ab015116ef94b1ffe"
EXPECTED={"sz.002213","sz.002230","sz.002232","sz.002286","sz.002320","sz.002900"}
def run(archive,out):
    a,=read(archive,PIN,["p2-candidate-metadata-audit.json"]);safe(a)
    q=plan(a);safe(q)
    rows=[r for r in q["records"] if r["status"]=="BOUNDED_PDF_RECOVERY_CANDIDATE"]
    if len(rows)!=6 or {r["code"] for r in rows}!=EXPECTED:raise ValueError("wrong recovery scope")
    out.mkdir(parents=True,exist_ok=False);records=[]
    for r in rows:
        c=r["code"];p=r["candidate"];ident=p["announcement_id"];url=p["url"]
        if not url.endswith(".pdf") or p["source_date"]!=p["index_date"]:raise ValueError("unexpected candidate")
        rec=dict(code=c,announcement_id=ident,url=url,first_publication_verified=False,eligible_for_trading=False)
        try:
            raw=download(url);digest=verify_pdf(raw)
            pdf=out/f"{c}-{ident}.pdf";pdf.write_bytes(raw)
            t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
            if len(t)>2000000 or not re.search(r"2026年(?:第三季度|三季度)报告",re.sub(r"\s+","",t[:5000])):raise ValueError("unverified PDF report year")
            vals=extract(t,c)
            rec.update(status="VALUES_RESEARCH_ONLY",source_sha256=digest,values=vals)
        except (ValueError,OSError,subprocess.SubprocessError) as e:
            rec.update(status="UNRESOLVED",reason=str(e)[:200])
        records.append(rec)
    return dict(asof=a["asof"],requested=6,records=records,values=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.archive,a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_LOWERCASE_PDF_RECOVERY:",json.dumps(r,ensure_ascii=False))
