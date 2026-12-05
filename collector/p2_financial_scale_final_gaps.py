"""Final bounded gap recovery using immutable 440-value research ledger."""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collections import Counter
from collector.p2_gap_disposition import safe
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_scale_gap_retry import run
PIN="2160d1a950d654671b2a0898a8aea7b00de2e110fac0c844662d5adbd8accd8e"
DIAG="1d9ee247f8fa12d1ad81d0e7dab9365010f8bddc4c62ec44abc7f9f0fd5c795d"
def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN:raise ValueError("wrong repaired ledger archive")
    with zipfile.ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        l=json.loads(z.read("ledger.json"));q=json.loads(z.read("queue.json"))
    safe(l);safe(q)
    if build(l)!=q or q["counts"]!=dict(missing_original=19,unattempted=0,parse_pending=41,review=0,values=440):raise ValueError("wrong scope")
    return l,q
def diagnose(l,q,path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=DIAG:raise ValueError("wrong diagnostic archive")
    with zipfile.ZipFile(path) as z:
        d=json.loads(z.read("p2-financial-scale-layout-audit.json"))
    safe(d)
    pending={c for b in q["offline_batches"] for c in b["codes"]}
    lookup={r["code"]:r for r in l["records"]}
    rows=[r for r in d["records"] if r["code"] in pending and r["status"]=="UNRESOLVED"]
    if len(rows)!=41 or {r["code"] for r in rows}!=pending or d["asof"]!=l["asof"]:raise ValueError("diagnostic scope mismatch")
    for r in rows:
        v=lookup[r["code"]]["versions"][0]
        if r["source_sha256"]!=v["source_sha256"] or r["source"] not in v["sources"]:raise ValueError("diagnostic provenance mismatch")
    return dict(asof=l["asof"],counts=dict(Counter(r["reason"] for r in rows)),records=rows,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ledger",type=Path,required=True);p.add_argument("--diagnosis",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    l,q=load(a.ledger);a.out.mkdir(parents=True,exist_ok=True)
    d=diagnose(l,q,a.diagnosis)
    (a.out/"residual-layouts.json").write_text(json.dumps(d,indent=2,ensure_ascii=False))
    print("P2_FINAL_LAYOUT_COUNTS:",json.dumps(d["counts"]))
    for reason in sorted(d["counts"]):
        for row in [r for r in d["records"] if r["reason"]==reason][:2]:
            print("P2_FINAL_LAYOUT_SAMPLE:",json.dumps({k:row.get(k) for k in ("code","reason","headings","rows","profit_context")},ensure_ascii=False))
    out=a.out/"retry"
    r=run(l,q,1,out);r["audit_sha256"]=PIN
    (out/"report.json").write_text(json.dumps(r,indent=2))
    print("P2_FINAL_GAP_RETRY:",json.dumps(r))
