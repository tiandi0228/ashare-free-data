"""Bounded Eastmoney unadjusted daily cross-check of residual risk dates."""
import argparse,hashlib,json,re,subprocess
from datetime import date,datetime,timezone
from decimal import Decimal as D
from pathlib import Path
from urllib.parse import urlencode
from collector.p4_notice_ledger import safe
from collector.eastmoney_daily_triangulation import price,FIELDS1,FIELDS2,MAX_BYTES
TARGETS={("sz.002861","2026-11-11"),("sz.002081","2026-11-05"),("sz.002209","2026-11-11"),("sz.002575","2026-11-20"),("sz.002535","2026-11-20"),("sz.000826","2026-11-19")}
HOST="https://push2his.eastmoney.com/api/qt/stock/kline/get"
def parse(raw,code,lo,hi):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("invalid response size")
    body=json.loads(raw)
    entry=body.get("data") if body.get("rc")==0 else None
    if not isinstance(entry,dict) or entry.get("code")!=code[3:] or entry.get("market")!=0:raise ValueError("wrong security")
    rows=entry.get("klines")
    if not isinstance(rows,list) or len(rows)!=2:raise ValueError("expected two sessions")
    out={}
    for row in rows:
        c=row.split(",");day=c[0]
        if len(c)<6 or day not in (lo,hi) or day in out:raise ValueError("unexpected row")
        op,cl,h,l=map(price,c[1:5])
        if l>min(op,cl) or h<max(op,cl):raise ValueError("invalid OHLC")
        out[day]=(op,cl,h,l)
    if list(out)!=[lo,hi]:raise ValueError("wrong chronology")
    return out
def compare(raw,t):
    bars=parse(raw,t["code"],t["prior_day"],t["day"])
    previous=bars[t["prior_day"]][1];current=bars[t["day"]]
    return dict(previous_close=str(previous),ohlc=[str(x) for x in current],vendor_previous_close_match=previous==D(t["prior_vendor_close"]),vendor_flat_ohlc_match=all(x==D(t["flat_vendor_price"]) for x in current),both_match=previous==D(t["prior_vendor_close"]) and all(x==D(t["flat_vendor_price"]) for x in current))
def run(report,root):
    safe(report,"2026-11-25")
    if len(report["records"])!=report["vendor_price_replayed"] or len(report["records"])>6:raise ValueError("bad scope")
    root.mkdir(parents=True,exist_ok=True);seen=set();records=[]
    for t in report["records"]:
        key=(t["code"],t["day"])
        if key not in TARGETS or key in seen or t["vendor_price_replayed"] is not True or t["official_limit_verified"] is not False:raise ValueError("bad target")
        seen.add(key);lo=date.fromisoformat(t["prior_day"]);hi=date.fromisoformat(t["day"])
        if not 1<=(hi-lo).days<=7:raise ValueError("bad interval")
        url=HOST+"?"+urlencode(dict(secid="0."+t["code"][3:],fields1=FIELDS1,fields2=FIELDS2,klt=101,fqt=0,beg=lo.strftime("%Y%m%d"),end=hi.strftime("%Y%m%d"),lmt=2))
        p=root/(t["code"]+"-"+t["day"]+".json");r=dict(code=t["code"],day=t["day"],extension_sha256=t["extension_sha256"],url=url,observed_at_utc=datetime.now(timezone.utc).isoformat(),status="UNAVAILABLE",official_limit_verified=False,fill_verified=False)
        try:
            subprocess.run(["curl","--fail","--silent","--show-error","--connect-timeout","5","--max-time","12","--max-filesize",str(MAX_BYTES),"-H","Referer: https://quote.eastmoney.com/","--output",str(p),url],check=True,capture_output=True)
            raw=p.read_bytes();r["sha256"]=hashlib.sha256(raw).hexdigest();r.update(compare(raw,t));r["status"]="MATCH" if r["both_match"] else "MISMATCH"
        except (OSError,ValueError,TypeError,KeyError,ArithmeticError,subprocess.SubprocessError) as e:r["failure"]=str(e)[:200]
        records.append(r)
    return dict(asof=report["asof"],attempted=len(records),cross_vendor_matches=sum(r["status"]=="MATCH" for r in records),records=records,official_limit_certified=0,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("report","root","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.report.read_bytes()),a.root);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_CROSS_VENDOR:",json.dumps(r))
