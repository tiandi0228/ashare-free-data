"""Offline diagnosis of the two pinned quarantined report originals."""
import argparse,hashlib,json,re,subprocess,tempfile,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_statement_extract import extract
from collector.p2_gap_disposition import safe
BASE="616e3600221d3b510606e98fde7744bb41dcbb8ac26548ac6f2c746988ad78d8"
PIN="321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661"
EXPECTED={"sh.601318":("1225637017","3646e5491b1a80f513ad4a19c91f5bd12f0ec811c776da53f6bd678424c5c18c"),"sh.601398":("1225648464","28d66dd87cfc1e9b0258080ca85c5f65b877a3ea1947fe341b7e80e10f87454a")}
def run(baseline,archive):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"])
    safe(ledger);safe(q)
    if build(ledger)!=q or q["counts"]!=dict(missing_original=60,unattempted=0,parse_pending=77,review=0,values=3057):raise ValueError("wrong baseline")
    rows=ledger["candidate_recovery_quarantine"]
    if len(rows)!=2 or {x["code"] for x in rows}!=set(EXPECTED) or not set(EXPECTED)<=set(ledger["missing_attempted"]):raise ValueError("wrong quarantine scope")
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("wrong archive")
    results=[]
    with zipfile.ZipFile(archive) as z,tempfile.TemporaryDirectory() as tmp:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
        for r in rows:
            c=r["code"];ident,digest=EXPECTED[c];name=f"{c}-{ident}.pdf"
            if r["announcement_id"]!=ident or r["source_sha256"]!=digest or r["source"]!=PIN+":"+name or r["eligible_for_trading"] is not False:raise ValueError("wrong receipt")
            if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("invalid original")
            pdf=Path(tmp)/name;pdf.write_bytes(raw)
            rec=dict(code=c,source_sha256=digest,previous_reason=r["reason"],eligible_for_trading=False)
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2000000:raise ValueError("oversized text")
                lines=t.splitlines();compact=lambda x:re.sub(r"\s+","",x)
                rec["identity_context"]=[x[:300] for x in lines[:60] if x.strip()]
                rec["year_title_match"]=bool(re.search(r"2026年(?:第三季度|三季度)报告",compact(t[:5000])))
                rec["statement_context"]=[dict(line=i+1,text=x[:300],after=[v[:300] for v in lines[i+1:i+9]]) for i,x in enumerate(lines) if len(compact(x))<=80 and re.search(r"资产负债表|利润表|现金流量表|损益表",compact(x))][:35]
                rec["revenue_context"]=[dict(line=i+1,text=x[:300],before=[v[:300] for v in lines[max(0,i-5):i]],after=[v[:300] for v in lines[i+1:i+4]]) for i,x in enumerate(lines) if re.search(r"营业(?:总)?收入|保险服务收入|利息净收入|营业收益",compact(x))][:25]
                try:
                    vals=extract(t,c)
                    rec.update(parser_status="EXTRACTABLE_DIAGNOSTIC_ONLY",diagnostic_fields=sorted(vals))
                except ValueError as e:rec.update(parser_status="UNRESOLVED",reason=str(e)[:200])
            except (ValueError,OSError,subprocess.SubprocessError) as e:rec.update(parser_status="TEXT_UNAVAILABLE",reason=str(e)[:200])
            results.append(rec)
    return dict(asof=ledger["asof"],requested=2,records=results,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","archive","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=run(a.baseline,a.archive);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print("P2_QUARANTINE_PDF_DIAGNOSTIC:",json.dumps(r,ensure_ascii=False))
