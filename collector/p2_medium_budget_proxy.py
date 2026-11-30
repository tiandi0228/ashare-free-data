"""Fixed medium risk sizing experiment; not a fill model or independent holdout."""
import argparse,csv,json
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_refresh_batch_replay import checked_bytes
from collector.p2_independent_bars import audit_csv
from collector.p4_curated_session_exit import sessions_between
from collector.p2_medium_proxy import END,HORIZONS,medium_signals
from collector.p2_short_risk_proxy import budget,pnl
from collector.p2_short_horizon_proxy import CAPITAL,SLIPPAGE
STOP=D(".05")
TARGET=D(".15")
def observe(day,bars,calendar,h):
    if h not in HORIZONS:raise ValueError("invalid horizon")
    i=calendar.index(day);future=calendar[i+1:i+1+h]
    if not future:return dict(status="RIGHT_CENSORED")
    entry=bars.get(future[0])
    if not entry or entry["tradestatus"]!="1" or D(entry["volume"])<=0:return dict(status="ENTRY_UNAVAILABLE")
    if D(entry["high"])==D(entry["low"]):return dict(status="ENTRY_FLAT_BAR_UNRESOLVED")
    b=budget(D(entry["open"]),STOP,TARGET)
    if b is None:return dict(status="RISK_BUDGET_REJECTED")
    q,buy,stop,target,loss,reward=b
    def finish(d,price,reason):
        net=pnl(buy,price*(1-SLIPPAGE),q)
        return dict(status="PRICED_EXIT_PROXY",exit_reason=reason,shares=q,entry_day=future[0],exit_day=d,planned_loss_cny=str(loss.quantize(D(".01"))),planned_reward_cny=str(reward.quantize(D(".01"))),net_capital_proxy_pct=str((net/CAPITAL*100).quantize(D(".0001"))),loss_budget_breached=net<-CAPITAL*D(".03"),execution_verified=False)
    for j,d in enumerate(future):
        r=bars.get(d)
        if not r or r["tradestatus"]!="1" or D(r["volume"])<=0:return dict(status="EXIT_WINDOW_UNAVAILABLE")
        if j==0:continue
        o,hi,lo,c=(D(r[k]) for k in ("open","high","low","close"))
        due=j==h-1
        if hi==lo and (o<=stop or o>=target or due):return dict(status="EXIT_FLAT_BAR_UNRESOLVED")
        if o<=stop:return finish(d,o,"GAP_BELOW_STOP")
        if o>=target:return finish(d,o,"GAP_ABOVE_TARGET")
        if lo<=stop and hi>=target:return dict(status="AMBIGUOUS_DUAL_TOUCH")
        if lo<=stop:return finish(d,stop,"STOP_TOUCH")
        if hi>=target:return finish(d,target,"TARGET_TOUCH")
        if due:return finish(d,c,"HORIZON_CLOSE")
    return dict(status="RIGHT_CENSORED")
def run(manifest,root,packages,agg,baseline):
    safe(agg);safe(baseline)
    if agg["target_asof"]!=END or baseline["asof"]!=END or agg["full_universe_observed"] is not True or agg["accepted_issuers"]!=3194 or baseline["issuer_count"]!=3194 or baseline["execution_verified"] is not False:raise ValueError("wrong scope")
    by={r["code"]:r for r in agg["results"]}
    if len(by)!=3194 or len(agg["results"])!=3194:raise ValueError("duplicate issuer")
    expected={(r["code"],r["signal_day"],r["horizon_sessions"]) for r in baseline["details"]}
    if len(expected)!=len(baseline["details"]) or len(expected)!=baseline["signal_count"]*len(HORIZONS):raise ValueError("invalid baseline scope")
    cal=sessions_between("2026-01-01",END);seen=set();matched=set();details=[]
    for batch in manifest["batches"]:
        for t in batch["issuers"]:
            c=t["code"]
            if c in seen or c not in by:raise ValueError("wrong issuer")
            seen.add(c);f=c.replace(".","_")+".csv"
            a=checked_bytes(root/t["source_shard"]/f,t["original_csv_sha256"])
            b=checked_bytes(packages/f"p2-batch-{batch['index']:04d}"/f,by[c]["extension_sha256"])
            audit_csv(a,c);audit_csv(b,c)
            rows=list(csv.DictReader(a.decode("utf-8-sig").splitlines()))+list(csv.DictReader(b.decode("utf-8-sig").splitlines()))
            dates=[r["date"] for r in rows]
            if dates!=sorted(set(dates)) or dates[-1]>END:raise ValueError("bad chronology")
            rows=[r for r in rows if r["date"]>="2026-01-01"];bars={r["date"]:r for r in rows}
            for day in medium_signals(rows,cal):
                for h in HORIZONS:
                    k=(c,day,h)
                    if k not in expected:raise ValueError("unexpected signal")
                    matched.add(k);details.append(dict(code=c,signal_day=day,horizon_sessions=h,**observe(day,bars,cal,h)))
    if seen!=set(by) or matched!=expected or len(details)!=len(expected):raise ValueError("incomplete scope")
    summary={}
    for h in HORIZONS:
        rows=[r for r in details if r["horizon_sessions"]==h];priced=[r for r in rows if r["status"]=="PRICED_EXIT_PROXY"];net=[D(r["net_capital_proxy_pct"]) for r in priced]
        summary[str(h)]=dict(signals=len(rows),statuses=dict(Counter(r["status"] for r in rows)),priced=len(net),positive=sum(x>0 for x in net),mean_pct=str((sum(net)/len(net)).quantize(D(".0001"))) if net else None,breaches=sum(r["loss_budget_breached"] for r in priced),exit_reasons=dict(Counter(r["exit_reason"] for r in priced)))
    return dict(asof=END,stop_pct=str(STOP),target_pct=str(TARGET),summary=summary,details=details,selected_strategy=None,portfolio_simulated=False,execution_verified=False,independent_holdout_verified=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("manifest","archive-epoch","packages","aggregate","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes())
    r=run(load(a.manifest),a.archive_epoch,a.packages,load(a.aggregate),load(a.baseline));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_MEDIUM_BUDGET_PROXY:",json.dumps({k:v for k,v in r.items() if k!="details"}))
