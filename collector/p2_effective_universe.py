"""Reconcile feature availability without promoting retrospective status to PIT."""
import argparse,hashlib,json,re
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from collector.p2_gap_disposition import safe
ACTIONS={"WAIT_CONTIGUOUS_ACTIVE_WINDOW","WAIT_DELIST_DECISION","EXCLUDE_DELISTED"}
def index(rows):
    result={}
    for r in rows:
        code=r["code"]
        if code in result or not re.fullmatch(r"(?:sh\.60[0-5]|sz\.00[0-3])[0-9]{3}",code):raise ValueError("invalid or duplicate code")
        result[code]=r
    return result
def build(agg,disposition):
    safe(agg);safe(disposition)
    if agg["target_asof"]!=disposition["asof"]:raise ValueError("cutoff mismatch")
    if disposition["official_certified"]!=0:raise ValueError("unexpected certification")
    rows=index(agg["results"]);exclusions=index(disposition["records"])
    n=agg["universe_issuers"]
    if agg["full_universe_observed"] is not True or agg["unobserved_issuers"]!=0 or not n or len(rows)!=n or agg["accepted_issuers"]!=n or disposition["universe"]!=n:raise ValueError("incomplete universe")
    valid=set();gaps=set()
    for k,r in rows.items():
        flag=r["recovered_at_new_cutoff"]
        if type(flag) is not bool:raise ValueError("invalid feature flag")
        (valid if flag else gaps).add(k)
    if not set(exclusions)<=gaps:raise ValueError("exclusion of valid feature")
    if len(valid)!=agg["research_feature_issuers"] or len(gaps)!=agg["research_gap_issuers"] or disposition["feature_valid"]!=len(valid) or disposition["feature_invalid"]!=len(gaps):raise ValueError("feature counts mismatch")
    counts=Counter();records=[]
    for k,r in sorted(rows.items()):
        state="FEATURE_READY_RESEARCH_ONLY" if k in valid else "UNEXPLAINED_FEATURE_GAP"
        extra=None
        if k in exclusions:
            e=exclusions[k]
            if r["extension_sha256"]!=e["extension_sha256"] or e["action"] not in ACTIONS or e["feature_valid"] is not False or e["eligible_for_trading"] is not False or e["first_publication_verified"] is not False:raise ValueError("unsafe exclusion evidence")
            state=e["action"];extra=e["additional_active_sessions_needed"]
            if state=="WAIT_CONTIGUOUS_ACTIVE_WINDOW":
                if type(extra) is not int or not 0<=extra<=21:raise ValueError("invalid reentry wait")
            elif extra is not None:raise ValueError("invalid terminal state")
        counts[state]+=1
        records.append(dict(code=k,state=state,extension_sha256=r["extension_sha256"],feature_valid=k in valid,additional_active_sessions_needed=extra,eligible_for_trading=False))
    missing=len(gaps-set(exclusions))
    if disposition["retrospective_explained"]!=len(exclusions) or disposition["unexplained"]!=missing:raise ValueError("disposition mismatch")
    pct=lambda a,b:str((D(a)*100/D(b)).quantize(D(".0001"))) if b else None
    return dict(asof=agg["target_asof"],universe=n,feature_ready=len(valid),explained_exclusions=len(exclusions),unexplained_gaps=missing,raw_feature_coverage_pct=pct(len(valid),n),accounted_universe_coverage_pct=pct(n-missing,n),counts=dict(counts),research_ready_codes=sorted(valid),records=records,point_in_time_universe_verified=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("aggregate","disposition","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();raw=a.aggregate.read_bytes();d=a.disposition.read_bytes();r=build(json.loads(raw),json.loads(d))
    r.update(aggregate_sha256=hashlib.sha256(raw).hexdigest(),disposition_sha256=hashlib.sha256(d).hexdigest())
    a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_EFFECTIVE_UNIVERSE:",json.dumps({k:v for k,v in r.items() if k not in ("records","research_ready_codes")}))
