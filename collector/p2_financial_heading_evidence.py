"""Classify observed heading layouts without selecting ambiguous financial columns."""
import argparse,json,re,unicodedata
from collections import Counter
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
PIN="68a900f532c8fcfa4ed85e32923ca48ef000bb66848c9ea80172ae05f820623b"
TYPES=("资产负债表","利润表","现金流量表")
def classify(x):
    lines=[(i,re.sub(r"\s+","",unicodedata.normalize("NFKC",s))) for i,s in x["headings"]]
    combined=[];dated=[];plain=[];unqualified=[];continuations=[]
    for i,s in lines:
        if not any(t in s for t in TYPES):continue
        if s.endswith("(续)"):continuations.append(i);continue
        if re.fullmatch(r"合并及(?:银行|公司|母公司)(?:资产负债表|利润表|现金流量表)",s) or re.fullmatch(r"合并(资产负债表|利润表|现金流量表)(?:及|和)\1",s):combined.append(i)
        elif re.fullmatch(r"(?:\([一二三四五六七八九十]+\))?(?:截至2026年9月30日和2025年12月31日的合并资产负债表|2026年1-9月和2025年1-9月的合并(?:利润表|现金流量表))",s):dated.append(i)
        elif re.fullmatch(r"(?:[一二三四五六七八九十\d]+[、.]?)?合并(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)",s):plain.append((i,next(t for t in TYPES if s.endswith(t))))
        elif re.fullmatch(r"(?:资产负债表|利润表|现金流量表)",s):unqualified.append(i)
    repeated=[t for t,n in Counter(t for _,t in plain).items() if n>1]
    if combined:kind="COMBINED_COLUMNS_REQUIRE_MAPPING"
    elif repeated:kind="REPEATED_STATEMENTS_REQUIRE_PERIOD_PROOF"
    elif dated:kind="DATED_CONSOLIDATED_HEADINGS"
    elif unqualified:kind="UNQUALIFIED_SCOPE_REQUIRE_PROOF"
    else:kind="OTHER_LAYOUT"
    return dict(layout=kind,combined_lines=combined,dated_lines=dated,repeated_sections=repeated,unqualified_lines=unqualified,continuation_lines=continuations,eligible_for_promotion=False)
def run(path):
    d,=read(path,PIN,["p2-financial-revenue-layout-triage.json"]);safe(d)
    if len(d["records"])!=173 or len({x["code"] for x in d["records"]})!=173:raise ValueError("wrong scope")
    rows=[x for x in d["records"] if x["reason"] in ("missing consolidated section","duplicate consolidated section")]
    if len(rows)!=82:raise ValueError("wrong heading scope")
    records=[dict(code=x["code"],reason=x["reason"],source=x["source"],source_sha256=x["source_sha256"],**classify(x)) for x in rows]
    return dict(asof=d["asof"],requested=82,counts=dict(Counter(x["layout"] for x in records)),records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--triage",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.triage);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_HEADING_EVIDENCE:",json.dumps({k:v for k,v in r.items() if k!="records"}))
