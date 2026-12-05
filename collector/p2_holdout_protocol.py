"""Freeze a prospective research protocol; no claim of independent data or fills."""
import argparse,hashlib,json
from pathlib import Path
from collector.p2_short_parameter_grid import GRID
from collector.p4_curated_session_exit import sessions_between
TRAIN_END="2026-11-25"
# Freeze after the known development run, not immediately after the old data cutoff.
FREEZE_DAY="2026-11-30"
START="2026-12-01"
END="2026-12-31"
def build(grid):
    if grid["asof"]!=TRAIN_END or grid["trade_gate"]!="BLOCKED" or grid["orders"]!=[] or grid["executable_candidates"]!=[] or grid["historical_PIT_verified"] is not False or grid["selected_variant"] is not None:raise ValueError("unsafe grid")
    rows=grid["grid"]
    if [(r["variant"],r["stop"],r["target"]) for r in rows]!=list(GRID):raise ValueError("grid changed")
    if any(r["mean_capital_proxy_pct"] is not None and float(r["mean_capital_proxy_pct"])>=0 for r in rows):raise ValueError("unexpected baseline")
    days=sessions_between(START,END)
    signal_days=days[:-5]
    return dict(training_end=TRAIN_END,protocol_freeze_day=FREEZE_DAY,holdout_start=START,holdout_end=END,signal_days=signal_days,outcome_buffer_days=days[-5:],variants=[dict(variant=n,stop=s,target=t) for n,s,t in GRID],selected_variant=None,selection_policy="REPORT_ALL_FIXED_VARIANTS_NO_POST_HOC_SELECTION",signal="MA20_CROSS_UP_RESEARCH",min_priced_signals=100,require_positive_net_mean=True,require_no_unresolved_outcomes_for_promotion=True,independent_holdout_verified=False,execution_verified=False,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--grid",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();raw=a.grid.read_bytes();r=build(json.loads(raw));r["training_grid_sha256"]=hashlib.sha256(raw).hexdigest();a.out.write_text(json.dumps(r,indent=2)+"\n");print("P2_HOLDOUT_PROTOCOL:",json.dumps(r))
