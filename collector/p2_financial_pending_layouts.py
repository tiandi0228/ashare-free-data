"""Offline diagnosis of pending issuer statement layouts; no network or new values."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
PINS=("0494e05e4001c3186df7f16ade9760529b7188c1c172b1cf4b7fd9c486790f1d","0cdea330e0138294b89c3d7e65e6036cb11100e3f2eaab2b979272a10d1c5da6","ea2cf93fb853d4d2dd72345cfb8f3a1fcfbf76a94a8fa6e77505671de1cb89ae","a6b0d586d27e9532a7cb239c7bd88375cdefc9c8aed5ff2abae97042b464adbf","9b811f9f69e58dbaee29c4777fb23892f650d45d6bf6a14858b71c8a38090dc4")
def inspect(text):
    rows=[];headings=[]
    for i,line in enumerate(text.splitlines(),1):
        s=re.sub(r"\s+","",line)
        if re.search(r"(?:资产负债表|利润表|现金流量表|单位[:：])",s) and len(s)<110:headings.append([i,line.strip()[:160]])
        if re.search(r"^(?:[一二三四五六七八九十]+[、.．]|其中[:：])?(?:营业(?:总)?收入|净利润|资产总计|负债合计|经营活动产生的现金流量净额)",s):rows.append([i,line.strip()[:200]])
    return dict(headings=headings[:35],rows=rows[:35])
def run(ledger,paths):
    safe(ledger)
    if ledger["asof"]!="2026-11-25" or len(paths)!=len(PINS):raise ValueError("wrong scope")
    lookup={}
    for p,pin in zip(paths,PINS):
        if hashlib.sha256(p.read_bytes()).hexdigest()!=pin:raise ValueError("archive mismatch")
        lookup[pin]=p
    records=[]
    for r in ledger["records"]:
        if r["status"]!="PDF_ONLY":continue
        if len(r["versions"])!=1:raise ValueError("ambiguous original")
        v=r["versions"][0];found=None
        for source in v["sources"]:
            pin,name=source.split(":",1)
            if pin not in lookup or not name.endswith(".pdf"):continue
            if not re.fullmatch(r"p2-financial-(?:pilot|batch|expansion-[1-4]/batch)/(?:sh|sz)\.\d{6}(?:-\d+)?\.pdf",name):raise ValueError("invalid member")
            with zipfile.ZipFile(lookup[pin]) as z:
                if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized")
                raw=z.read(name)
                if hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("original mismatch")
                tname=name[:-4]+".txt"
                if tname not in z.namelist():continue
                if z.getinfo(tname).file_size>2_000_000:raise ValueError("oversized text")
                found=dict(code=r["code"],source=source,source_sha256=v["source_sha256"],**inspect(z.read(tname).decode("utf-8")))
                break
        records.append(found or dict(code=r["code"],status="TEXT_UNAVAILABLE"))
    return dict(asof=ledger["asof"],requested=len(records),inspected=sum("headings" in r for r in records),records=records,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ledger",type=Path,required=True);p.add_argument("--archives",nargs=5,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(json.loads(a.ledger.read_bytes()),a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print("P2_PENDING_LAYOUTS:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for r in r["records"]:
        if r["code"] in ("sz.000069","sz.002249","sz.002511","sh.600008","sh.600011"):print("P2_PENDING_LAYOUT_SAMPLE:",json.dumps(r,ensure_ascii=False))
