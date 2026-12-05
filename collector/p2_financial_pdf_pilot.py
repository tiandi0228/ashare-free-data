"""Bounded official report pilot; original disclosure index/time remains unverified."""
import argparse,hashlib,json,re,subprocess,urllib.request
from pathlib import Path
SOURCES=(
("sh.600066","2026-10-15","1225604484","宇通客车",("25,815,871,584.91","26,365,917,793.54"),("3,207,993,641.99","3,364,090,966.47"),"8,004,418,053.31","32,986,980,342.58","18,431,366,765.11"),
("sz.000651","2026-10-27","1225627217","格力电器",("126,075,079,046.57","137,180,093,143.85"),("17,395,447,139.44","21,576,908,418.30"),"24,062,864,126.50","388,173,682,284.00","233,784,999,558.47"))
def verify(text,s):
    code,day,ident,name,rev,profit,cash,assets,debt=s
    compact=re.sub(r"\s+","",text)
    if code[3:] not in compact or name not in compact or "2026年第三季度报告" not in compact:raise ValueError("wrong report identity")
    lines=[re.sub(r"\s+","",x) for x in text.splitlines()]
    def row(label,values):
        if not any(label in x and all(v in x for v in values) for x in lines):raise ValueError("missing expected row: "+label)
    row("营业收入",rev);row("五、净利润",profit);row("经营活动产生的现金流量净额",(cash,));row("资产总计",(assets,));row("负债合计",(debt,))
    return dict(zip(("revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"),[x.replace(",","") for x in (*rev,*profit,cash,assets,debt)]))
def run(out):
    out.mkdir(parents=True,exist_ok=True);records=[]
    for s in SOURCES:
        code,day,ident,*_=s
        url=f"https://static.cninfo.com.cn/finalpage/{day}/{ident}.PDF"
        r=dict(code=code,url=url,source_path_date=day,period_end="2026-09-30",first_publication_verified=False,eligible_for_trading=False)
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"StockMate public report research"})
            with urllib.request.urlopen(req,timeout=30) as resp:
                if resp.geturl()!=url:raise ValueError("unexpected redirect")
                raw=resp.read(8_000_001)
            if len(raw)>8_000_000 or not raw.startswith(b"%PDF-"):raise ValueError("invalid PDF")
            pdf=out/(code+".pdf");pdf.write_bytes(raw);r["source_sha256"]=hashlib.sha256(raw).hexdigest()
            t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
            (out/(code+".txt")).write_text(t)
            r.update(values=verify(t,s),status="ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY")
        except (OSError,ValueError,subprocess.SubprocessError) as e:r.update(status="UNVERIFIED",reason=str(e)[:300])
        records.append(r)
    return dict(asof="2026-11-25",requested=len(SOURCES),original_rows_matched=sum(r["status"]=="ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY" for r in records),officially_certified=0,records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.out);(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n");print("P2_FINANCIAL_PDF_PILOT:",json.dumps(r,ensure_ascii=False))
