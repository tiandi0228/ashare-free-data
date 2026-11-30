"""Retrospective loss attribution, not realized portfolio performance."""
import argparse,json
from collections import Counter,defaultdict
from decimal import Decimal as D
from pathlib import Path
from collector.p2_alternative_signals import KINDS,END
def build(report):
    if report["asof"]!=END or report["issuer_count"]!=3194 or report["trade_gate"]!="BLOCKED" or report["orders"]!=[] or report["executable_candidates"]!=[] or report["historical_PIT_verified"] is not False or report["execution_verified"] is not False or report["selected_strategy"] is not None or report["independent_holdout_verified"] is not False:raise ValueError("unsafe report")
    seen=set();groups=defaultdict(list)
    for r in report["details"]:
        key=(r["code"],r["signal_day"],r["kind"])
        if key in seen or r["kind"] not in KINDS or not "2026-10-21"<=r["signal_day"]<=END:raise ValueError("invalid signal")
        seen.add(key);groups[r["kind"]].append(r)
    summary={}
    for kind in KINDS:
        rows=groups[kind];expected=report["summary"][kind]
        counts=dict(Counter(r["status"] for r in rows))
        if counts!=expected["status_counts"] or len(rows)!=expected["signals"]:raise ValueError("denominator mismatch")
        priced=[r for r in rows if r["status"]=="PRICED_EXIT_PROXY"]
        reasons=defaultdict(list)
        for r in priced:
            net=D(r["net_capital_return_pct"])
            if not net.is_finite() or r["execution_verified"] is not False or type(r["loss_budget_breached"]) is not bool:raise ValueError("invalid outcome")
            reasons[r["exit_reason"]].append(r)
        def metrics(items):
            v=[D(r["net_capital_return_pct"]) for r in items]
            return dict(count=len(v),positive=sum(x>0 for x in v),negative=sum(x<0 for x in v),mean_pct=str((sum(v)/len(v)).quantize(D(".0001"))) if v else None,sum_signal_pct=str(sum(v,D(0)).quantize(D(".0001"))),breaches=sum(r["loss_budget_breached"] for r in items))
        total=metrics(priced)
        if (total["count"],total["positive"],total["mean_pct"],total["breaches"])!=(expected["priced"],expected["positive"],expected["mean_net_capital_proxy_pct"],expected["loss_budget_breaches"]):raise ValueError("summary mismatch")
        summary[kind]=dict(total=total,exit_reasons={k:metrics(v) for k,v in sorted(reasons.items())},unpriced_statuses={k:v for k,v in counts.items() if k!="PRICED_EXIT_PROXY"})
    return dict(asof=END,summary=summary,portfolio_simulated=False,execution_verified=False,independent_holdout_verified=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--report",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=build(json.loads(a.report.read_bytes()));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_ALTERNATIVE_RISK_ATTRIBUTION:",json.dumps(r))
