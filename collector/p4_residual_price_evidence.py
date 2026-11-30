"""Audit missing notice cases against original vendor prices; not official limit certification."""
import argparse,json,re
from decimal import Decimal as D,ROUND_HALF_UP
from pathlib import Path
from collector.p4_notice_ledger import safe
from collector.p4_flat_bar_risk import audit

def build(ledger,risk):
    for r in (ledger,risk):safe(r,ledger["asof"])
    if ledger["source_artifact_sha256"]!=risk["source_artifact_sha256"]:raise ValueError("source mismatch")
    if len(ledger["records"])!=23:raise ValueError("wrong ledger scope")
    missing=[r for r in ledger["records"] if r["notice_original_verified"] is False]
    if len(missing)!=ledger["remaining_notice_tasks"]:raise ValueError("count mismatch")
    by={}
    for r in risk["records"]:
        key=(r["code"],r["day"])
        if key in by:raise ValueError("duplicate risk")
        by[key]=r
    seen=set();records=[]
    for t in missing:
        k=(t["code"],t["day"])
        if k in seen or k not in by:raise ValueError("invalid missing target")
        seen.add(k);r=by[k]
        if r["extension_sha256"]!=t["extension_sha256"] or not re.fullmatch(r"[a-f0-9]{64}",r["extension_sha256"]):raise ValueError("vendor digest mismatch")
        prev=D(r["prior_vendor_close"]);price=D(r["flat_vendor_price"])
        if not prev.is_finite() or not price.is_finite() or min(prev,price)<=0:raise ValueError("invalid price")
        up=(prev*D("1.10")).quantize(D(".01"),rounding=ROUND_HALF_UP)
        down=(prev*D(".90")).quantize(D(".01"),rounding=ROUND_HALF_UP)
        side="UP" if price==up else "DOWN" if price==down else "OTHER"
        if side=="OTHER" or not any(h["side"]==side and D(h["assumed_band_pct"])==10 for h in r["hypotheses"]):raise ValueError("10 percent hypothesis mismatch")
        records.append(dict(code=k[0],day=k[1],prior_day=r["prior_day"],extension_sha256=r["extension_sha256"],prior_vendor_close=str(prev),flat_vendor_price=str(price),hypothetical_upper=str(up),hypothetical_lower=str(down),side=side,vendor_price_replayed=True,official_reference_price_verified=False,security_status_verified=False,corporate_action_verified=False,official_limit_verified=False,fill_verified=False,required_next=["OFFICIAL_DAILY_REFERENCE_PRICE","EFFECTIVE_SECURITY_STATUS","CORPORATE_ACTION_REFERENCE","EXCHANGE_LIMIT_PRICE"]))
    return dict(asof=ledger["asof"],source_artifact_sha256=risk["source_artifact_sha256"],remaining_notice_tasks=len(missing),vendor_price_replayed=len(records),records=records,official_limit_certified=0,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("ledger","artifact","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=build(json.loads(a.ledger.read_bytes()),audit(a.artifact));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_RESIDUAL_PRICE:",json.dumps(r))
