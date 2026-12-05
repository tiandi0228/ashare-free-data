"""Inspect pinned candidate metadata for all 22 ambiguous or quarantined issuers."""
import argparse,hashlib,json,re,zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_remaining_missing_failure_audit import PINS
from collector.p2_gap_disposition import safe
BASE="c8fd98839ac9558077a86d09653d0ed6cefe9a8d23bd625ad71ea9e9a946d42a"
AUDIT="adc63c6a05dfa954afd736b72f0669394f83830a2c4799572f737c1e70cd0e92"
def run(baseline,audit,paths):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    a,=read(audit,AUDIT,["p2-missing-failure-audit.json"])
    for o in (ledger,q,a):safe(o)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=70,unattempted=0,parse_pending=77,review=0,values=3047):raise ValueError("wrong baseline")
    scope={r["code"]:r["category"] for r in a["records"] if r["category"] in ("AMBIGUOUS_ANNOUNCEMENT","SOURCE_QUARANTINED")}
    if len(scope)!=22 or not set(scope)<=set(ledger["missing_attempted"]) or Counter(scope.values())!=dict(AMBIGUOUS_ANNOUNCEMENT=16,SOURCE_QUARANTINED=6):raise ValueError("wrong scope")
    rows=[]
    if len(paths)!=len(PINS):raise ValueError("wrong archive count")
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            for i in indices:
                folder=f"p2-financial-remaining-missing-retry-{i}/discovery/"
                d=json.loads(z.read(folder+"report.json"));safe(d)
                for r in d["records"]:
                    c=r["code"]
                    if c not in scope:continue
                    raw_rows={}
                    for p in r["raw_pages"]:
                        name=p["filename"]
                        if not re.fullmatch(re.escape(c)+r"-page-[12]\.json",name):raise ValueError("invalid raw member")
                        raw=z.read(folder+name)
                        if len(raw)>1500000 or hashlib.sha256(raw).hexdigest()!=p["sha256"]:raise ValueError("raw page mismatch")
                        for e in json.loads(raw)["announcements"]:
                            if str(e.get("secCode",""))!=c[-6:]:continue
                            ident=str(e.get("announcementId",""))
                            item=dict(id=ident,title=str(e.get("announcementTitle",""))[:200],path=e.get("adjunctUrl"),timestamp=e.get("announcementTime"))
                            if ident in raw_rows and raw_rows[ident]!=item:raise ValueError("conflicting raw identity")
                            raw_rows[ident]=item
                    candidates=[]
                    for kind in ("reports","revisions"):
                        for x in r[kind]:
                            ident=x["announcement_id"];item=raw_rows.get(ident)
                            if not item:raise ValueError("candidate absent from raw index")
                            u=urlsplit(x["url"])
                            canonical=f"/finalpage/{x['index_date']}/{ident}.PDF"
                            candidates.append(dict(kind=kind,announcement_id=ident,title=x["title"],index_date=x["index_date"],url=x["url"],raw_path=item["path"],raw_timestamp=item["timestamp"],host_matches=u.scheme=="https" and u.netloc=="static.cninfo.com.cn",canonical_path_matches=u.path==canonical,raw_path_matches=u.path=="/"+str(item["path"]),publication_flag=x["first_publication_verified"],eligible_for_trading=False))
                    if not candidates:raise ValueError("empty candidate scope")
                    rows.append(dict(code=c,category=scope[c],candidates=candidates))
    if len(rows)!=22 or {r["code"] for r in rows}!=set(scope):raise ValueError("incomplete candidate scope")
    return dict(asof=ledger["asof"],requested=22,counts=dict(Counter(r["category"] for r in rows)),records=rows,baseline_sha256=BASE,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","audit","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();r=run(a.baseline,a.audit,a.archives);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print("P2_CANDIDATE_METADATA_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:print("P2_CANDIDATE_METADATA_SAMPLE:",json.dumps(x,ensure_ascii=False))
