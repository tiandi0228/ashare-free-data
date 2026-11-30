"""Development-only comparison using information available through each signal close."""
import argparse,csv,json
from collections import Counter,defaultdict
from decimal import Decimal as D
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_refresh_batch_replay import checked_bytes
from collector.p2_independent_bars import audit_csv
from collector.p4_curated_session_exit import sessions_between
from collector.p2_alternative_signals import classify,START,END
from collector.p2_short_risk_proxy import observe
from collector.p2_technical_score import score
def gap_ok(w):
    if len(w)<21:return False
    return max(abs(D(w[i]["open"])/D(w[i-1]["close"])-1) for i in range(len(w)-20,len(w)))<=D(".03")
def breadth_ok(positive,valid,total):
    return total>0 and valid>0 and D(valid)/total>=D(".98") and D(positive)/valid>=D(".4")
def run(manifest,root,packages,agg,baseline):
    safe(agg);safe(baseline)
    if agg["target_asof"]!=END or baseline["asof"]!=END or agg["full_universe_observed"] is not True or agg["accepted_issuers"]!=3194:raise ValueError("wrong scope")
    by={r["code"]:r for r in agg["results"]}
    if len(by)!=3194 or len(agg["results"])!=3194:raise ValueError("duplicate scope")
    cal=sessions_between(START,END);breadth=defaultdict(Counter);seen=set();signals=[]
    for batch in manifest["batches"]:
        for t in batch["issuers"]:
            c=t["code"]
            if c in seen or c not in by:raise ValueError("bad issuer")
            seen.add(c);f=c.replace(".","_")+".csv"
            a=checked_bytes(root/t["source_shard"]/f,t["original_csv_sha256"])
            b=checked_bytes(packages/f"p2-batch-{batch['index']:04d}"/f,by[c]["extension_sha256"])
            audit_csv(a,c);audit_csv(b,c)
            rows=list(csv.DictReader(a.decode("utf-8-sig").splitlines()))+list(csv.DictReader(b.decode("utf-8-sig").splitlines()))
            dates=[r["date"] for r in rows]
            if dates!=sorted(set(dates)) or dates[-1]>END:raise ValueError("invalid dates")
            bars=dict(zip(dates,rows))
            for i,d in enumerate(dates):
                if d not in cal or i<20:continue
                w=rows[i-20:i+1]
                if [r["date"] for r in w]==sessions_between(w[0]["date"],d) and all(r["tradestatus"]=="1" and D(r["volume"])>0 for r in w):
                    breadth[d]["valid"]+=1
                    breadth[d]["positive"]+=int(D(w[-1]["close"])>D(w[0]["close"]))
                if i>=59 and "TREND_PULLBACK" in classify(rows[i-59:i+1]):
                    s=score(rows[i-59:i+1],d)
                    if s is None:raise ValueError("signal score unavailable")
                    signals.append(dict(code=c,signal_day=d,gap_ok=gap_ok(w),technical_score=s["technical_score"],**observe(d,bars,cal,D(".02"),D(".06"))))
    if seen!=set(by):raise ValueError("incomplete universe")
    expected={(r["code"],r["signal_day"]):{k:v for k,v in r.items() if k!="kind"} for r in baseline["details"] if r["kind"]=="TREND_PULLBACK"}
    actual={(r["code"],r["signal_day"]):{k:v for k,v in r.items() if k not in ("gap_ok","technical_score")} for r in signals}
    if len(actual)!=len(signals) or len(expected)!=baseline["summary"]["TREND_PULLBACK"]["signals"] or actual!=expected:raise ValueError("baseline mismatch")
    daily={d:dict(breadth[d],allowed=breadth_ok(breadth[d]["positive"],breadth[d]["valid"],len(seen))) for d in cal}
    result={}
    for name in ("BASE","GAP_ONLY","BREADTH_ONLY","BOTH"):
        kept=[r for r in signals if (name not in ("GAP_ONLY","BOTH") or r["gap_ok"]) and (name not in ("BREADTH_ONLY","BOTH") or daily[r["signal_day"]]["allowed"])]
        priced=[r for r in kept if r["status"]=="PRICED_EXIT_PROXY"];net=[D(r["net_capital_return_pct"]) for r in priced]
        result[name]=dict(signals=len(kept),excluded=len(signals)-len(kept),priced=len(net),positive=sum(x>0 for x in net),mean_pct=str((sum(net)/len(net)).quantize(D(".0001"))) if net else None,breaches=sum(r["loss_budget_breached"] for r in priced),status_counts=dict(Counter(r["status"] for r in kept)))
    strata={}
    for low,high in ((0,59),(60,79),(80,100)):
        group=[r for r in signals if low<=r["technical_score"]<=high]
        priced=[r for r in group if r["status"]=="PRICED_EXIT_PROXY"];net=[D(r["net_capital_return_pct"]) for r in priced]
        strata[f"{low}-{high}"]=dict(signals=len(group),priced=len(net),positive=sum(x>0 for x in net),mean_pct=str((sum(net)/len(net)).quantize(D(".0001"))) if net else None,breaches=sum(r["loss_budget_breached"] for r in priced))
    if sum(r["signals"] for r in strata.values())!=len(signals):raise ValueError("score strata mismatch")
    return dict(asof=END,summary=result,score_strata=strata,daily_breadth=daily,selected_filter=None,historical_PIT_verified=False,independent_holdout_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("manifest","archive-epoch","packages","aggregate","baseline","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes())
    r=run(load(a.manifest),a.archive_epoch,a.packages,load(a.aggregate),load(a.baseline));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_PULLBACK_FILTERS:",json.dumps({k:v for k,v in r.items() if k!="daily_breadth"}))
