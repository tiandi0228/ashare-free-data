"""Offline inspect raw announcement pages for the 43 no-match issuers."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collections import Counter
from collector.p2_financial_1000_plan import read
from collector.p2_financial_remaining_missing_failure_audit import PINS,BASE
from collector.p2_gap_disposition import safe
AUDIT="adc63c6a05dfa954afd736b72f0669394f83830a2c4799572f737c1e70cd0e92"
def run(audit,paths):
    a,=read(audit,AUDIT,["p2-missing-failure-audit.json"])
    safe(a)
    if a["baseline_sha256"]!=BASE or a["counts"]!=dict(AMBIGUOUS_ANNOUNCEMENT=16,INDEX_UNAVAILABLE=8,INDEX_NO_MATCH=43,SOURCE_QUARANTINED=6):raise ValueError("wrong audit")
    scope={r["code"] for r in a["records"] if r["category"]=="INDEX_NO_MATCH"}
    rows=[]
    if len(paths)!=len(PINS):raise ValueError("wrong archives")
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
                    matching=[];other=0;total=0
                    for p in r["raw_pages"]:
                        name=p["filename"]
                        if not re.fullmatch(re.escape(c)+r"-page-[12]\.json",name):raise ValueError("wrong raw page")
                        raw=z.read(folder+name)
                        if len(raw)>1500000 or hashlib.sha256(raw).hexdigest()!=p["sha256"]:raise ValueError("raw page mismatch")
                        data=json.loads(raw)
                        for e in data["announcements"]:
                            total+=1
                            if str(e.get("secCode",""))!=c[-6:]:
                                other+=1;continue
                            matching.append(dict(title=str(e.get("announcementTitle",""))[:200],announcement_id=str(e.get("announcementId",""))[:40],path=str(e.get("adjunctUrl",""))[:250],timestamp=e.get("announcementTime")))
                    candidates=[x for x in matching if re.search(r"第三季度|三季度|三季报|季度报告",x["title"])]
                    category="TITLE_OR_METADATA_REVIEW" if candidates else "ISSUER_RESULTS_NO_QUARTER_TITLE" if matching else "NO_ISSUER_RESULTS"
                    rows.append(dict(code=c,category=category,total_index_rows=total,other_issuer_rows=other,issuer_rows=len(matching),quarter_candidates=candidates,titles=[x["title"] for x in matching][:30]))
    if len(rows)!=43 or {r["code"] for r in rows}!=scope:raise ValueError("incomplete scope")
    return dict(asof=a["asof"],requested=43,counts=dict(Counter(r["category"] for r in rows)),records=rows,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);p.add_argument("--archives",nargs=2,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.audit,a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print("P2_INDEX_RAW_AUDIT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:print("P2_INDEX_RAW_SAMPLE:",json.dumps(x,ensure_ascii=False))
