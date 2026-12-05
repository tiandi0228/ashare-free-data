"""Recover six explicitly identified reports from ambiguous issuer metadata."""
import argparse,json,re,subprocess
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_source_recovery_plan import candidate
from collector.p2_financial_batch_extract import download,verify_pdf
from collector.p2_financial_statement_extract import extract
from collector.p2_gap_disposition import safe
PIN="5261f489cf208e395a2ea1946e1b69ddbe1317c3aa82e17ab015116ef94b1ffe"
EXPECTED={
    "sh.600325":("1225651110","华发股份2026年第三季度报告"),
    "sh.601318":("1225637017","中国平安2026年第三季度报告"),
    "sh.601398":("1225648464","工商银行2026年第三季度报告"),
    "sh.601992":("1225646798","北京金隅集团股份有限公司2026年第三季度报告"),
    "sz.000488":("1225648697","2026年三季度报告"),
    "sz.000539":("1225649842","2026年三季度报告"),
}
def select(a):
    safe(a)
    if a["asof"]!="2026-11-25" or a["requested"]!=22 or len(a["records"])!=22:raise ValueError("wrong audit")
    rows=[]
    for r in a["records"]:
        c=r["code"]
        if c not in EXPECTED:continue
        ident,title=EXPECTED[c]
        if r["category"]!="AMBIGUOUS_ANNOUNCEMENT" or any(x["kind"]!="reports" for x in r["candidates"]):raise ValueError("revision or wrong category")
        matches=[x for x in r["candidates"] if x["announcement_id"]==ident and x["title"]==title]
        if len(matches)!=1:raise ValueError("wrong candidate identity")
        p=candidate(matches[0])
        if not p or p["index_date"]!=p["source_date"]:raise ValueError("unsafe source")
        rows.append((c,p))
    if len(rows)!=len(EXPECTED) or {c for c,_ in rows}!=set(EXPECTED):raise ValueError("incomplete scope")
    return rows
def run(archive,out):
    a,=read(archive,PIN,["p2-candidate-metadata-audit.json"])
    rows=select(a);out.mkdir(parents=True,exist_ok=False);records=[]
    for c,p in rows:
        ident=p["announcement_id"];url=p["url"]
        r=dict(code=c,announcement_id=ident,url=url,first_publication_verified=False,eligible_for_trading=False)
        try:
            raw=download(url);digest=verify_pdf(raw)
            pdf=out/f"{c}-{ident}.pdf";pdf.write_bytes(raw)
            t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
            if len(t)>2000000 or not re.search(r"2026年(?:第三季度|三季度)报告",re.sub(r"\s+","",t[:5000])):raise ValueError("unverified PDF report year")
            vals=extract(t,c)
            r.update(status="VALUES_RESEARCH_ONLY",source_sha256=digest,values=vals)
        except (ValueError,OSError,subprocess.SubprocessError) as e:r.update(status="UNRESOLVED",reason=str(e)[:200])
        records.append(r)
    return dict(asof=a["asof"],requested=len(EXPECTED),records=records,values=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.archive,a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_AMBIGUOUS_REPORT_RECOVERY:",json.dumps(r,ensure_ascii=False))
