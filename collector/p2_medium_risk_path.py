"""Daily-bar adverse excursion audit for medium horizon proxies, not fills."""
import argparse,csv,json
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_refresh_batch_replay import checked_bytes
from collector.p2_independent_bars import audit_csv
from collector.p4_curated_session_exit import sessions_between
from collector.p2_medium_proxy import END,HORIZONS,observe,medium_signals
from collector.p2_short_horizon_proxy import CAPITAL,SLIPPAGE,STAMP,commission
def path_risk(bars,days,qty):
    if not days or qty<=0 or qty%100:raise ValueError("invalid path")
    buy=D(bars[days[0]]["open"])*(1+SLIPPAGE);cost=buy*qty
    worst=D(0);first=None;entry_day_breach=False
    for i,d in enumerate(days):
        sell=D(bars[d]["low"])*(1-SLIPPAGE);proceeds=sell*qty
        net=proceeds-cost-commission(cost)-commission(proceeds)-proceeds*STAMP
        worst=min(worst,net/CAPITAL*100)
        if net<-CAPITAL*D(".03") and first is None:
            first=d;entry_day_breach=i==0
    return dict(worst_net_capital_proxy_pct=str(worst.quantize(D(".0001"))),first_budget_breach_day=first,entry_day_breach=entry_day_breach)
def run(manifest,root,packages,agg,baseline):
    safe(agg);safe(baseline)
    if agg["target_asof"]!=END or baseline["asof"]!=END or agg["accepted_issuers"]!=3194 or agg["full_universe_observed"] is not True or baseline["issuer_count"]!=3194 or baseline["execution_verified"] is not False:raise ValueError("wrong scope")
    by={r["code"]:r for r in agg["results"]}
    if len(by)!=3194 or len(agg["results"])!=3194:raise ValueError("duplicate issuer")
    expected={}
    for r in baseline["details"]:
        k=(r["code"],r["signal_day"],r["horizon_sessions"])
        if k in expected:raise ValueError("duplicate baseline")
        expected[k]=r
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
                    k=(c,day,h);r=dict(code=c,signal_day=day,horizon_sessions=h,**observe(day,bars,cal,h))
                    if expected.get(k)!=r:raise ValueError("baseline changed")
                    matched.add(k)
                    if r["status"]=="PRICED_VENDOR_PROXY":
                        i=cal.index(day);r.update(path_risk(bars,cal[i+1:i+1+h],r["shares"]))
                        details.append(r)
    if seen!=set(by) or matched!=set(expected):raise ValueError("incomplete scope")
    summary={}
    for h in HORIZONS:
        rows=[r for r in details if r["horizon_sessions"]==h]
        if len(rows)!=baseline["summary"][str(h)]["priced"]:raise ValueError("priced mismatch")
        summary[str(h)]=dict(priced=len(rows),budget_breaches=sum(r["first_budget_breach_day"] is not None for r in rows),entry_day_breaches=sum(r["entry_day_breach"] for r in rows),positive_exit_after_breach=sum(r["first_budget_breach_day"] is not None and D(r["net_capital_proxy_pct"])>0 for r in rows),worst_excursion_pct=min((D(r["worst_net_capital_proxy_pct"]) for r in rows),default=D(0)).to_eng_string())
    return dict(asof=END,summary=summary,details=details,portfolio_simulated=False,stop_execution_verified=False,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("manifest","archive-epoch","packages","aggregate","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes())
    r=run(load(a.manifest),a.archive_epoch,a.packages,load(a.aggregate),load(a.baseline));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_MEDIUM_RISK_PATH:",json.dumps({k:v for k,v in r.items() if k!="details"}))
