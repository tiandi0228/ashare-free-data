"""Import licensed/user-provided historical industry intervals, research only."""
import argparse,csv,hashlib,io,json,re
from datetime import date
from pathlib import Path
FIELDS=("ts_code","l1_code","l1_name","in_date","out_date")
def day(s):
    if not re.fullmatch(r"[0-9]{8}",s):raise ValueError("bad date")
    return date(int(s[:4]),int(s[4:6]),int(s[6:]))
def inspect(raw,universe,asof):
    if len(raw)>20_000_000:raise ValueError("oversized input")
    scope=set(universe)
    if len(scope)!=len(universe):raise ValueError("duplicate universe")
    cutoff=date.fromisoformat(asof)
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not set(FIELDS)<=set(reader.fieldnames or []):raise ValueError("missing fields")
    intervals={};seen=set()
    for row in reader:
        ts=row["ts_code"]
        if not re.fullmatch(r"[0-9]{6}\.(SH|SZ)",ts):raise ValueError("bad security")
        code=ts[-2:].lower()+"."+ts[:6]
        if code not in scope:continue
        start=day(row["in_date"]);end=day(row["out_date"]) if row["out_date"] else None
        if end is not None and end<=start:raise ValueError("bad interval")
        sector=row["l1_code"];name=row["l1_name"]
        if not sector or not name:raise ValueError("missing sector")
        key=(code,start,end,sector)
        if key in seen:raise ValueError("duplicate interval")
        seen.add(key)
        if start<=cutoff and (end is None or cutoff<end):
            if code in intervals:raise ValueError("overlapping active intervals")
            intervals[code]=dict(code=code,sector=sector,sector_name=name,effective_from=start.isoformat(),effective_to=end.isoformat() if end else None,publication_verified=False,published_at=None)
    digest=hashlib.sha256(raw).hexdigest()
    return dict(asof=asof,classification="SW2021_L1_DECLARED_BY_INPUT",source_sha256=digest,observed_membership=len(intervals),missing_codes=sorted(scope-set(intervals)),records=[dict(r,source_sha256=digest) for _,r in sorted(intervals.items())],membership_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("csv","input","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();i=json.loads(a.input.read_bytes())
    if i["trade_gate"]!="BLOCKED" or i["historical_PIT_verified"] is not False or i["orders"]!=[] or i["executable_candidates"]!=[]:raise ValueError("unsafe input")
    r=inspect(a.csv.read_bytes(),i["universe"],i["asof"]);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n")
