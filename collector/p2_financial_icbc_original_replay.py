"""Replay the pinned ICBC original; cross-check cumulative revenue and profit."""
import argparse,hashlib,json,re,subprocess,unicodedata,zipfile
from pathlib import Path
from collector.p2_financial_statement_extract import extract
PIN="321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661"
DIGEST="28d66dd87cfc1e9b0258080ca85c5f65b877a3ea1947fe341b7e80e10f87454a"
CODE="sh.601398"
ID="1225648464"
def run(archive,out):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("wrong archive")
    name=f"{CODE}-{ID}.pdf"
    with zipfile.ZipFile(archive) as z:
        if len(set(z.namelist()))!=len(z.namelist()) or z.getinfo(name).file_size>8000000:raise ValueError("invalid archive")
        raw=z.read(name)
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError("wrong original")
    out.mkdir(parents=True,exist_ok=False);pdf=out/name;pdf.write_bytes(raw)
    text=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
    if len(text)>2000000:raise ValueError("oversized text")
    t=unicodedata.normalize("NFKC",text);cover=re.sub(r"\s+","",t[:5000])
    if not re.search(r"证券代码[:：]601398证券简称[:：]工商银行中国工商银行股份有限公司二〇二六年第三季度报告\(A股\)",cover):raise ValueError("wrong cover")
    r=dict(code=CODE,announcement_id=ID,source_sha256=DIGEST,eligible_for_trading=False,first_publication_verified=False)
    try:
        vals=extract(text,CODE)
        expected=dict(revenue="695947000000.00",prior_revenue="640028000000.00",net_profit="288278000000.00",prior_net_profit="271882000000.00")
        if any(vals[k]!=v for k,v in expected.items()):raise ValueError("cumulative statement cross-check mismatch")
        r.update(status="VALUES_RESEARCH_ONLY",values=vals)
    except ValueError as e:r.update(status="UNRESOLVED",reason=str(e))
    return dict(asof="2026-11-25",requested=1,records=[r],values=int(r["status"]=="VALUES_RESEARCH_ONLY"),historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.archive,a.out);(a.out/"report.json").write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_ICBC_ORIGINAL_REPLAY:",json.dumps(r,ensure_ascii=False))
