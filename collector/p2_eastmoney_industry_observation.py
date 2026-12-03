"""Bounded Eastmoney current industry observation; never historical membership."""
import argparse,hashlib,json,re,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlencode,urlsplit,parse_qs
from collections import defaultdict
HOST="https://push2.eastmoney.com/api/qt/clist/get"
def validate_endpoint(url):
    p=urlsplit(url)
    # Exact API path and HTTPS provider host only; never accept an
    # arbitrary redirect or HTML landing page as a data source.
    host=p.hostname or ""
    if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or not (host=="push2delay.eastmoney.com" or re.fullmatch(r"(?:[0-9]{1,3}\.)?push2\.eastmoney\.com",host)) or p.path!="/api/qt/clist/get" or p.fragment or not p.query:
        raise ValueError("unexpected endpoint: "+p.scheme+"://"+host+p.path[:100])
class IndustryRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_endpoint(newurl)
        before=parse_qs(urlsplit(req.full_url).query)
        after=parse_qs(urlsplit(newurl).query)
        if any(after.get(k)!=before.get(k) for k in ("fs","pn","pz","fields")):
            raise ValueError("redirect changed observation scope")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(params):
    req=Request(HOST+"?"+urlencode(params),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
    with build_opener(IndustryRedirect()).open(req,timeout=12) as r:
        validate_endpoint(r.geturl())
        raw=r.read(4_000_001)
    if len(raw)>4_000_000:raise ValueError("oversized response")
    return raw
def parse(raw):
    x=json.loads(raw)
    if x.get("rc")!=0 or not isinstance(x.get("data"),dict):raise ValueError("unavailable provider data")
    d=x["data"];rows=d.get("diff");total=d.get("total")
    if type(total)is not int or not 0<=total<=10000:raise ValueError("invalid total")
    if isinstance(rows,dict):rows=list(rows.values())
    if not isinstance(rows,list) or len(rows)>200:raise ValueError("invalid rows")
    return total,rows
def run(inp,root,client=fetch):
    if inp["trade_gate"]!="BLOCKED" or inp["historical_PIT_verified"] is not False or inp["orders"] or inp["executable_candidates"]:raise ValueError("unsafe input")
    scope=set(inp["universe"])
    if len(scope)!=3194 or len(inp["universe"])!=3194:raise ValueError("wrong scope")
    root.mkdir(parents=True,exist_ok=False);sources=[];failures=[];boards={};members=defaultdict(set)
    def page(fs,n,label,fields):
        raw=client(dict(pn=n,pz=100,po=1,np=1,fltt=2,invt=2,fid="f12",fs=fs,fields=fields))
        name=label+"-"+str(n)+".json";(root/name).write_bytes(raw)
        sources.append(dict(file=name,sha256=hashlib.sha256(raw).hexdigest(),observed_at_utc=datetime.now(timezone.utc).isoformat()))
        return parse(raw)
    try:
        total=None
        for n in range(1,6):
            count,rows=page("m:90+t:2+f:!50",n,"boards","f12,f14")
            if total is None:total=count
            if count!=total:raise ValueError("changing board total")
            for r in rows:
                c=r.get("f12");name=r.get("f14")
                if not isinstance(c,str) or not re.fullmatch(r"BK\d{4}",c) or not isinstance(name,str) or not name.strip() or c in boards:raise ValueError("invalid board")
                boards[c]=name
            if len(boards)>=total:break
        if not boards or len(boards)!=total:raise ValueError("incomplete board list")
    except (ValueError,OSError) as e:
        failures.append(dict(scope="boards",reason=str(e)[:200]));boards={}
    completed=[]
    for c,name in sorted(boards.items()):
        try:
            seen=set();total=None;local=set()
            for n in range(1,11):
                count,rows=page("b:"+c+"+f:!50",n,c,"f12,f13,f14")
                if total is None:total=count
                if total!=count:raise ValueError("changing member total")
                for r in rows:
                    stock=r.get("f12");market=r.get("f13")
                    if not isinstance(stock,str) or not re.fullmatch(r"\d{6}",stock) or type(market)is not int or market not in (0,1,2):raise ValueError("invalid member")
                    key=(market,stock)
                    if key in seen:raise ValueError("duplicate member")
                    seen.add(key)
                    code=("sh." if market==1 else "sz.")+stock
                    if market in (0,1) and code in scope:local.add(code)
                if len(seen)>=total:break
            if len(seen)!=total:raise ValueError("incomplete membership")
            for code in local:members[code].add(c)
            completed.append(c)
        except (ValueError,OSError) as e:failures.append(dict(scope=c,reason=str(e)[:200]))
        if len(failures)>=5:break
        time.sleep(.15)
    unique={c:next(iter(v)) for c,v in members.items() if len(v)==1}
    conflicts={c:sorted(v) for c,v in members.items() if len(v)>1}
    return dict(asof=inp["asof"],observation_kind="CURRENT_SNAPSHOT_ONLY",potentially_delayed=True,real_time_verified=False,observed_at_utc=datetime.now(timezone.utc).isoformat(),universe_count=len(scope),boards_discovered=len(boards),boards_completed=len(completed),observed_unique=len(unique),observed_conflicts=len(conflicts),missing_codes=sorted(scope-set(unique)),records=[dict(code=c,sector=b,sector_name=boards[b],publication_verified=False) for c,b in sorted(unique.items())],conflicts=conflicts,source_files=sources,failures=failures,membership_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],rankings=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("input","root","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.input.read_bytes()),a.root);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_EASTMONEY_INDUSTRY:",json.dumps({k:v for k,v in r.items() if k not in ("records","missing_codes","conflicts","source_files")},ensure_ascii=False))
