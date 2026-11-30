"""Fixed exploratory signals on already observed training data; no holdout selection."""
import argparse,csv,json
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from collector.p2_refresh_batch_replay import checked_bytes
from collector.p2_independent_bars import audit_csv
from collector.p4_curated_session_exit import sessions_between
from collector.p2_short_risk_proxy import observe
START="2026-10-21"
END="2026-11-25"
KINDS=("VOLUME_BREAKOUT","TREND_PULLBACK","LOW_REVERSAL")
def classify(w):
    if len(w)!=60 or [r["date"] for r in w]!=sessions_between(w[0]["date"],w[-1]["date"]) or any(r["tradestatus"]!="1" or D(r["volume"])<=0 for r in w):return []
    c=[D(r["close"]) for r in w];v=[D(r["volume"]) for r in w]
    ma=sum(c[-20:])/20;ma60=sum(c)/60
    prior=sum(v[-21:-1])/20
    found=[]
    prior_low=min(c[-21:-1]);prior_high=max(c[-21:-1])
    if prior_low<=prior_high*D(".85") and c[-2]<=prior_low*D("1.03") and c[-1]>=c[-2]*D("1.02") and c[-1]<ma and v[-1]>=prior*D("1.5"):found.append(KINDS[2])
    if not c[-1]>ma>ma60:return found
    if c[-1]>max(D(r["high"]) for r in w[-21:-1]) and v[-1]>=prior*D("1.5"):found.append(KINDS[0])
    prevma=sum(c[-21:-1])/20
    if prevma<=c[-2]<=prevma*D("1.03") and c[-1]>c[-2] and c[-1]<=ma*D("1.05") and v[-1]>=prior:found.append(KINDS[1])
    return found
def run(manifest,root,packages,report):
    if report["trade_gate"]!="BLOCKED" or report["historical_PIT_verified"] is not False or report["orders"]!=[] or report["executable_candidates"]!=[] or report["target_asof"]!=END or report["accepted_issuers"]!=3194 or report["full_universe_observed"] is not True:raise ValueError("unsafe scope")
    by={r["code"]:r for r in report["results"]}
    if len(by)!=3194 or len(report["results"])!=3194:raise ValueError("wrong universe")
    cal=sessions_between(START,END);seen=set();details=[]
    for batch in manifest["batches"]:
        for t in batch["issuers"]:
            code=t["code"]
            if code in seen or code not in by:raise ValueError("duplicate or unknown issuer")
            seen.add(code);f=code.replace(".","_")+".csv"
            a=checked_bytes(root/t["source_shard"]/f,t["original_csv_sha256"])
            b=checked_bytes(packages/f"p2-batch-{batch['index']:04d}"/f,by[code]["extension_sha256"])
            audit_csv(a,code);audit_csv(b,code)
            rows=list(csv.DictReader(a.decode("utf-8-sig").splitlines()))+list(csv.DictReader(b.decode("utf-8-sig").splitlines()))
            dates=[r["date"] for r in rows]
            if dates!=sorted(set(dates)) or dates[-1]>END:raise ValueError("invalid chronology")
            bars=dict(zip(dates,rows))
            for i,day in enumerate(dates):
                if day not in cal or i<59:continue
                for kind in classify(rows[i-59:i+1]):
                    details.append(dict(code=code,signal_day=day,kind=kind,**observe(day,bars,cal,D(".02"),D(".06"))))
    if seen!=set(by):raise ValueError("incomplete scope")
    summary={}
    for kind in KINDS:
        rows=[r for r in details if r["kind"]==kind];priced=[r for r in rows if r["status"]=="PRICED_EXIT_PROXY"]
        net=[D(r["net_capital_return_pct"]) for r in priced]
        summary[kind]=dict(signals=len(rows),status_counts=dict(Counter(r["status"] for r in rows)),priced=len(net),positive=sum(x>0 for x in net),mean_net_capital_proxy_pct=str((sum(net)/len(net)).quantize(D(".0001"))) if net else None,loss_budget_breaches=sum(r["loss_budget_breached"] for r in priced))
    return dict(asof=END,issuer_count=len(seen),summary=summary,selected_strategy=None,parameter_variant="A_FIXED_COMPARATOR",independent_holdout_verified=False,execution_verified=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],details=details)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("manifest","archive-epoch","packages","report","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.manifest.read_bytes()),a.archive_epoch,a.packages,json.loads(a.report.read_bytes()));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_ALTERNATIVE_SIGNALS:",json.dumps({k:v for k,v in r.items() if k!="details"}))
