"""Bounded BaoStock industry observation; updateDate is not publication proof."""
import argparse,csv,hashlib,io,json,re
from collections import Counter
from datetime import date,datetime,timezone
from pathlib import Path
FIELDS=["updateDate","code","code_name","industry","industryClassification"]
DATES=("2026-10-20","2026-11-25")
def inspect(raw,day,universe):
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if not rows or len(rows)>10000:raise ValueError("invalid row count")
    seen=set();covered={};counts=Counter()
    for r in rows:
        code=r["code"];key=(code,r["industryClassification"])
        if key in seen:raise ValueError("duplicate classification")
        seen.add(key)
        if code not in universe:continue
        try:update=date.fromisoformat(r["updateDate"])
        except ValueError:counts["invalid_update_date"]+=1;continue
        if update>date.fromisoformat(day):counts["future_update_date"]+=1;continue
        if not r["industry"].strip() or not r["industryClassification"].strip():counts["missing_classification"]+=1;continue
        covered.setdefault(r["industryClassification"],{})[code]=dict(industry=r["industry"],update_date=str(update))
    return dict(rows=len(rows),coverage_by_standard={k:len(v) for k,v in sorted(covered.items())},issues=dict(counts),observations=covered)
def unavailable(inp,reason,attempts):
    return dict(asof=inp["asof"],snapshots=[dict(requested_date=d,status="UNAVAILABLE",publication_verified=False,failure=reason) for d in DATES],comparison={},login_attempts=attempts,membership_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])

def run(inp,root,client):
    if inp["trade_gate"]!="BLOCKED" or inp["historical_PIT_verified"] is not False or inp["orders"]!=[] or inp["executable_candidates"]!=[] or inp["asof"]!=DATES[-1]:raise ValueError("unsafe input")
    universe=set(inp["universe"])
    if len(universe)!=3194 or len(inp["universe"])!=3194:raise ValueError("wrong universe")
    root.mkdir(parents=True,exist_ok=False);reports=[]
    attempts=[]
    try:
        login=client.login()
        attempts.append(dict(error_code=str(login.error_code),error_msg=str(getattr(login,"error_msg",""))[:200]))
    except (OSError,RuntimeError) as e:
        attempts.append(dict(error_type=type(e).__name__,error_msg=str(e)[:200]))
        return unavailable(inp,"provider login exception",attempts)
    if login.error_code!="0":return unavailable(inp,"provider login failed",attempts)
    try:
        for day in DATES:
            r=dict(requested_date=day,observed_at_utc=datetime.now(timezone.utc).isoformat(),publication_verified=False,status="UNAVAILABLE")
            try:
                q=client.query_stock_industry(date=day)
                if q.error_code!="0" or list(q.fields)!=FIELDS:raise ValueError("unexpected provider schema")
                rows=[]
                while q.next():
                    row=list(q.get_row_data())
                    if len(row)!=len(FIELDS) or len(rows)>=10000:raise ValueError("invalid provider row")
                    rows.append(row)
                if q.error_code!="0":raise ValueError("partial response")
                stream=io.StringIO(newline="");w=csv.writer(stream,lineterminator="\n");w.writerow(FIELDS);w.writerows(rows)
                raw=stream.getvalue().encode();(root/(day+".csv")).write_bytes(raw)
                r.update(source_sha256=hashlib.sha256(raw).hexdigest(),**inspect(raw,day,universe));r["status"]="OBSERVED_UNVERIFIED"
            except (ValueError,OSError,RuntimeError) as e:r["failure"]=str(e)[:200]
            reports.append(r)
    finally:client.logout()
    common={}
    if all(r["status"]=="OBSERVED_UNVERIFIED" for r in reports):
        a,b=[r["observations"] for r in reports]
        for s in sorted(set(a)&set(b)):
            keys=set(a[s])&set(b[s]);common[s]=dict(overlap=len(keys),changed=sum(a[s][k]["industry"]!=b[s][k]["industry"] for k in keys))
    return dict(asof=inp["asof"],snapshots=reports,comparison=common,login_attempts=attempts,membership_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    import baostock
    p=argparse.ArgumentParser()
    for x in ("input","root","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.input.read_bytes()),a.root,baostock);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n");print("P2_INDUSTRY_PROBE:",json.dumps(dict(r,snapshots=[{k:v for k,v in x.items() if k!="observations"} for x in r["snapshots"]]),ensure_ascii=False))
