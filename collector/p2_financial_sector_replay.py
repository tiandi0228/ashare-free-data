"""Replay two pinned financial-sector reports without admitting partial records."""
import argparse,hashlib,json,re,subprocess,zipfile
from pathlib import Path
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
from collector.p2_financial_evidence_ledger import FIELDS
BASE="07b5f1cd79daf5b383ad29371593449a395d8994230ba08af6d8b5c7498bc5ca"
PIN="321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661"
SCOPE={
"sh.601398":("1225648464","28d66dd87cfc1e9b0258080ca85c5f65b877a3ea1947fe341b7e80e10f87454a",dict(revenue="695947000000.00",prior_revenue="640028000000.00",net_profit="288278000000.00",prior_net_profit="271882000000.00",operating_cash_flow="1544650000000.00",assets="57823437000000.00",liabilities="53423272000000.00")),
"sh.601318":("1225637017","3646e5491b1a80f513ad4a19c91f5bd12f0ec811c776da53f6bd678424c5c18c",dict(revenue="728134000000.00",prior_revenue="832940000000.00"))}
def run(baseline,archive,out):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if q["counts"]!=dict(missing_original=52,unattempted=0,parse_pending=77,review=0,values=3065) or not set(SCOPE)<=set(l["missing_attempted"]):raise ValueError("wrong baseline")
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("wrong archive")
    out.mkdir(parents=True,exist_ok=False);records=[]
    with zipfile.ZipFile(archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        for c,(ident,digest,expected) in SCOPE.items():
            name=f"{c}-{ident}.pdf"
            if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("wrong original")
            pdf=out/name;pdf.write_bytes(raw)
            r=dict(code=c,announcement_id=ident,source_sha256=digest,first_publication_verified=False,eligible_for_trading=False)
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2000000:raise ValueError("oversized text")
                vals=extract(t,c)
                if set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values()):raise ValueError("incomplete fields")
                if any(vals[k]!=v for k,v in expected.items()):raise ValueError("observed amount mismatch")
                r.update(status="VALUES_RESEARCH_ONLY",values=vals,cross_checked_fields=sorted(expected))
            except (ValueError,OSError,subprocess.SubprocessError) as e:r.update(status="UNRESOLVED",reason=str(e)[:200])
            records.append(r)
    return dict(asof=l["asof"],requested=2,records=records,values=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=run(a.baseline,a.archive,a.out);(a.out/"report.json").write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_FINANCIAL_SECTOR_REPLAY:",json.dumps(r,ensure_ascii=False))
