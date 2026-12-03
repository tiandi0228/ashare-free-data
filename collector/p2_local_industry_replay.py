"""Replay a locally collected Eastmoney raw snapshot with explicit evidence checks."""
import argparse,hashlib,json,re,tempfile
from datetime import datetime,timezone
from pathlib import Path
from collector.p2_eastmoney_industry_observation import run

def replay(inp,report,root):
    if report.get("observation_kind")!="CURRENT_SNAPSHOT_ONLY" or report.get("membership_certified")!=0 or report.get("historical_PIT_verified") is not False or report.get("trade_gate")!="BLOCKED" or report.get("orders")!=[] or report.get("executable_candidates")!=[] or report.get("rankings")!=[]:raise ValueError("unsafe observation")
    if report.get("asof")!=inp["asof"] or report.get("universe_count")!=3194:raise ValueError("wrong scope")
    if report.get("failures") or not report.get("boards_discovered") or report["boards_completed"]!=report["boards_discovered"]:raise ValueError("incomplete observation")
    observed=datetime.fromisoformat(report["observed_at_utc"])
    if observed.tzinfo is None or observed>datetime.now(timezone.utc):raise ValueError("invalid observation timestamp")
    files=report["source_files"]
    if not isinstance(files,list) or not 1<=len(files)<=1000:raise ValueError("wrong file count")
    by={}
    for f in files:
        name=f["file"]
        if not re.fullmatch(r"(?:boards|BK[0-9]{4})-[1-9][0-9]*\.json",name) or name in by:raise ValueError("unsafe evidence path")
        p=root/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>4_000_000:raise ValueError("invalid evidence file")
        raw=p.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=f["sha256"]:raise ValueError("evidence SHA mismatch")
        t=datetime.fromisoformat(f["observed_at_utc"])
        if t.tzinfo is None or t>observed:raise ValueError("invalid evidence timestamp")
        by[name]=raw
    if {p.name for p in root.iterdir()}!=set(by):raise ValueError("unexpected evidence files")
    used=set()
    def client(params):
        fs=params["fs"]
        label="boards" if fs=="m:90+t:2+f:!50" else fs.split("+")[0].removeprefix("b:")
        name=label+"-"+str(params["pn"])+".json"
        if name not in by or name in used:raise ValueError("missing or duplicate evidence")
        used.add(name)
        return by[name]
    with tempfile.TemporaryDirectory() as tmp:
        rebuilt=run(inp,Path(tmp)/"replay",client)
    for k in ("boards_discovered","boards_completed","observed_unique","observed_conflicts","missing_codes","records","conflicts"):
        if rebuilt[k]!=report[k]:raise ValueError("replay mismatch: "+k)
    if rebuilt["failures"] or used!=set(by):raise ValueError("incomplete replay")
    return dict(asof=inp["asof"],observed_at_utc=report["observed_at_utc"],observation_kind="CURRENT_SNAPSHOT_ONLY",evidence_replayed=True,observed_unique=rebuilt["observed_unique"],observed_conflicts=rebuilt["observed_conflicts"],missing_codes=rebuilt["missing_codes"],records=rebuilt["records"],conflicts=rebuilt["conflicts"],source_files=files,membership_certified=0,historical_PIT_verified=False,real_time_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],rankings=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("input","report","root","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():raise ValueError("refusing overwrite")
    r=replay(json.loads(a.input.read_bytes()),json.loads(a.report.read_bytes()),a.root)
    a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print("P2_LOCAL_INDUSTRY_REPLAY:",json.dumps({k:v for k,v in r.items() if k not in ("records","missing_codes","conflicts","source_files")}))
