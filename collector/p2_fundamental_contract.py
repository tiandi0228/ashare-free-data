"""Research-only cumulative financial statement scoring; dates alone do not certify PIT."""
import argparse,hashlib,json,re
from datetime import date
from decimal import Decimal as D
from pathlib import Path
FIELDS=("revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities")
def evaluate(row,asof):
    cutoff=date.fromisoformat(asof)
    period=date.fromisoformat(row["period_end"]);published=date.fromisoformat(row["published_on"])
    if not re.fullmatch(r"(?:sh\.60[0-5]|sz\.00[0-3])[0-9]{3}",row["code"]):raise ValueError("invalid issuer")
    if period>published or published>=cutoff:return dict(status="PUBLICATION_NOT_AVAILABLE_BEFORE_CUTOFF",fundamental_score=None)
    if row.get("statement_scope")!="CONSOLIDATED_CUMULATIVE_YOY" or row.get("currency")!="CNY" or row.get("unit")!="CNY":raise ValueError("incompatible reporting basis")
    if not re.fullmatch(r"[0-9a-f]{64}",row["source_sha256"]):raise ValueError("missing source digest")
    if row.get("source_type")!="ISSUER_FINANCIAL_REPORT":raise ValueError("wrong source")
    if (cutoff-period).days>180:return dict(status="STALE_REPORT",fundamental_score=None)
    v={k:D(str(row[k])) for k in FIELDS}
    if any(not x.is_finite() for x in v.values()) or min(v["assets"],v["prior_revenue"],v["revenue"])<=0 or v["liabilities"]<0:raise ValueError("invalid financial values")
    if row.get("official_original_verified") is not True or row.get("first_publication_verified") is not True or row.get("extraction_verified") is not True:return dict(status="EVIDENCE_UNVERIFIED",fundamental_score=None)
    # Even accepted caller receipts do not independently authenticate original bytes.
    revenue=20*int(v["revenue"]>v["prior_revenue"])
    profit=20*int(v["net_profit"]>0)+20*int(v["net_profit"]>v["prior_net_profit"])
    cash=20*int(v["net_profit"]>0 and v["operating_cash_flow"]>=v["net_profit"])
    debt=20*int(v["liabilities"]/v["assets"]<=D(".6"))
    return dict(status="DECLARED_EVIDENCE_RESEARCH_ONLY",fundamental_score=revenue+profit+cash+debt,components=dict(revenue=revenue,profit=profit,cash=cash,debt=debt))
def build(rows,asof):
    date.fromisoformat(asof);seen=set();out=[]
    for r in rows:
        k=r["code"]
        if k in seen:raise ValueError("duplicate issuer; select latest eligible vintage upstream")
        seen.add(k)
        out.append(dict(code=k,**evaluate(r,asof),eligible_for_trading=False))
    return dict(asof=asof,issuer_count=len(out),declared_evidence_scored=sum(r["fundamental_score"] is not None for r in out),officially_certified=0,records=out,original_bytes_replayed=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--asof",required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();raw=a.input.read_bytes();r=build(json.loads(raw),a.asof);r["input_sha256"]=hashlib.sha256(raw).hexdigest();a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_FUNDAMENTAL_CONTRACT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
