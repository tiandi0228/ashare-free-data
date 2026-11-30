"""Research-only technical scoring, without fabricating sector or fundamental scores."""
import argparse,json,hashlib,csv
from decimal import Decimal as D
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_refresh_batch_replay import checked_bytes
from collector.p2_independent_bars import audit_csv
from collector.p4_curated_session_exit import sessions_between
END="2026-11-25"
def score(rows,asof=END):
    w=rows[-60:]
    if len(w)!=60 or w[-1]["date"]!=asof or [r["date"] for r in w]!=sessions_between(w[0]["date"],asof) or any(r["tradestatus"]!="1" or D(r["volume"])<=0 for r in w):return None
    c=[D(r["close"]) for r in w];v=[D(r["volume"]) for r in w]
    ma20=sum(c[-20:])/20;ma60=sum(c)/60
    ratio=v[-1]*20/sum(v[-21:-1])
    ret20=c[-1]/c[-21]-1
    draw=1-c[-1]/max(c[-20:])
    gaps=[abs(D(w[i]["open"])/c[i-1]-1) for i in range(40,60)]
    gap=max(gaps)
    trend=20*int(c[-1]>ma20)+20*int(ma20>ma60)+10*int(ret20>0)
    volume=20 if D("1.2")<=ratio<=D("3") else 10 if D("0.8")<=ratio<D("1.2") else 0
    risk=15*int(draw<=D(".08"))+15*int(gap<=D(".03"))
    return dict(technical_score=trend+volume+risk,trend_score=trend,volume_score=volume,risk_score=risk,return20_pct=str((ret20*100).quantize(D(".0001"))),max_abs_open_gap20_pct=str((gap*100).quantize(D(".0001"))),drawdown20_pct=str((draw*100).quantize(D(".0001"))))
def build(manifest,root,packages,aggregate,universe):
    safe(aggregate);safe(universe)
    if aggregate["target_asof"]!=END or universe["asof"]!=END or aggregate["full_universe_observed"] is not True:raise ValueError("wrong cutoff")
    by={r["code"]:r for r in aggregate["results"]}
    if len(by)!=3194 or len(aggregate["results"])!=3194:raise ValueError("wrong scope")
    ready=set(universe["research_ready_codes"])
    if len(ready)!=universe["feature_ready"] or ready!={k for k,r in by.items() if r["recovered_at_new_cutoff"] is True}:raise ValueError("ready scope mismatch")
    seen=set();result=[]
    for batch in manifest["batches"]:
        for t in batch["issuers"]:
            code=t["code"]
            if code in seen or code not in by:raise ValueError("duplicate issuer")
            seen.add(code)
            if code not in ready:continue
            f=code.replace(".","_")+".csv"
            a=checked_bytes(root/t["source_shard"]/f,t["original_csv_sha256"])
            b=checked_bytes(packages/f"p2-batch-{batch['index']:04d}"/f,by[code]["extension_sha256"])
            audit_csv(a,code);audit_csv(b,code)
            rows=list(csv.DictReader(a.decode("utf-8-sig").splitlines()))+list(csv.DictReader(b.decode("utf-8-sig").splitlines()))
            dates=[r["date"] for r in rows]
            if dates!=sorted(set(dates)) or dates[-1]>END:raise ValueError("bad chronology")
            s=score(rows)
            result.append(dict(code=code,extension_sha256=by[code]["extension_sha256"],status="SCORED_RESEARCH_ONLY" if s else "INSUFFICIENT_60_SESSION_WINDOW",**(s or {}),sector_score=None,fundamental_score=None,composite_score=None,eligible_for_trading=False))
    if seen!=set(by) or len(result)!=len(ready):raise ValueError("incomplete scope")
    ranked=sorted((r for r in result if r["status"]=="SCORED_RESEARCH_ONLY"),key=lambda r:(-r["technical_score"],r["code"]))
    for i,r in enumerate(ranked,1):r["technical_rank"]=i
    return dict(asof=END,universe=len(seen),feature_ready=len(ready),technical_scored=len(ranked),insufficient_window=len(ready)-len(ranked),sector_covered=0,fundamental_covered=0,composite_scored=0,score_weights=dict(trend=50,volume=20,risk=30),records=sorted(result,key=lambda r:r["code"]),historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("manifest","archive-epoch","packages","aggregate","universe","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_bytes())
    r=build(load(a.manifest),a.archive_epoch,a.packages,load(a.aggregate),load(a.universe));a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_TECHNICAL_SCORE:",json.dumps({k:v for k,v in r.items() if k!="records"}))
