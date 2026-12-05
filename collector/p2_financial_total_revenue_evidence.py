"""Separate total-revenue observations; never promote to generic revenue or PIT scores."""
import argparse,json,re,unicodedata
from decimal import Decimal
from pathlib import Path
from collections import Counter
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
PIN="68a900f532c8fcfa4ed85e32923ca48ef000bb66848c9ea80172ae05f820623b"
MEMBER="p2-financial-revenue-layout-triage.json"
AMOUNT=r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?"
ROW=re.compile(r"(?:一、)?营业总收入\s+("+AMOUNT+r")\s{2,}("+AMOUNT+r")\s*")
HEADING=re.compile(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.]?)?(?:合并|母公司)?(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)(?:\(续\))?")
def classify(x):
    headings=[(i,unicodedata.normalize("NFKC",s)) for i,s in x["headings"]]
    starts=[i for i,s in headings if re.fullmatch(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.]?)?合并(?:年初到报告期末)?利润表",re.sub(r"\s+","",s))]
    if len(starts)!=1:return dict(status="UNRESOLVED_SECTION")
    start=starts[0]
    end=min((i for i,s in headings if i>start and HEADING.fullmatch(re.sub(r"\s+","",s))),default=None)
    # A bounded consolidated statement is required. Never take parent rows.
    if end is None:return dict(status="UNRESOLVED_SECTION_BOUNDARY")
    rows=[(i,unicodedata.normalize("NFKC",s)) for i,s in x["revenue_rows"] if start<i<end]
    hits=[(i,ROW.fullmatch(s.strip())) for i,s in rows]
    hits=[(i,m) for i,m in hits if m]
    total_labels=[i for i,s in rows if re.match(r"^(?:一、)?营业总收入",s.strip())]
    if len(hits)!=1 or len(total_labels)!=1:return dict(status="UNRESOLVED_TOTAL_REVENUE")
    i,m=hits[0]
    # Preserve raw statement units and period order, without asserting CNY or cumulative period.
    return dict(status="TOTAL_REVENUE_OBSERVED_RESEARCH_ONLY",line=i,statement_start=start,statement_end=end,raw_amounts=[str(Decimal(v.replace(",",""))) for v in m.groups()],field="营业总收入",unit_verified=False,period_verified=False,generic_revenue_eligible=False)
def run(path):
    d,=read(path,PIN,[MEMBER]);safe(d)
    if d["requested"]!=173 or len(d["records"])!=173 or len({x["code"] for x in d["records"]})!=173:raise ValueError("wrong scope")
    rows=[x for x in d["records"] if x["reason"]=="ambiguous/missing row revenue"]
    if len(rows)!=58:raise ValueError("wrong revenue scope")
    records=[dict(code=x["code"],source=x["source"],source_sha256=x["source_sha256"],**classify(x)) for x in rows]
    return dict(asof=d["asof"],requested=58,counts=dict(Counter(x["status"] for x in records)),records=records,generic_promotions=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--triage",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.triage);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_TOTAL_REVENUE_EVIDENCE:",json.dumps({k:v for k,v in r.items() if k!="records"}))
