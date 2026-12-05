"""Inspect exact profit labels and duplicated section boundaries in pinned PDFs."""
import argparse,hashlib,json,re,subprocess,tempfile,zipfile,unicodedata
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
BASE="07b5f1cd79daf5b383ad29371593449a395d8994230ba08af6d8b5c7498bc5ca"
SOURCES=(
("321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661",(
("sh.601398","1225648464","28d66dd87cfc1e9b0258080ca85c5f65b877a3ea1947fe341b7e80e10f87454a"),
("sh.601318","1225637017","3646e5491b1a80f513ad4a19c91f5bd12f0ec811c776da53f6bd678424c5c18c"))),
("bd4ab8c5a245ce5d43c14dd99c6dfd509437b9797951ee2912bc963c63b92819",(
("sz.000722","1225626158","2ccd6be207b1f28d7051fe6c2daa1daf35aa5b80f22e49631d8a8b0c2c6b807c"),
("sz.000722","1225632436","0f8cc9c18512d28d853156f1b6636ff2da44e9cdc71b172c7e6b4ff20c053c87"))))
def run(baseline,archives):
    ledger,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(ledger);safe(q)
    if q["counts"]!=dict(missing_original=52,unattempted=0,parse_pending=77,review=0,values=3065):raise ValueError("wrong baseline")
    if len(archives)!=2 or not {"sh.601398","sh.601318","sz.000722"}<=set(ledger["missing_attempted"]):raise ValueError("wrong scope")
    records=[]
    for archive,(pin,scope) in zip(archives,SOURCES):
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=pin:raise ValueError("wrong archive")
        with zipfile.ZipFile(archive) as z,tempfile.TemporaryDirectory() as tmp:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate member")
            for code,ident,digest in scope:
                name=f"{code}-{ident}.pdf"
                if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("wrong original")
                pdf=Path(tmp)/name;pdf.write_bytes(raw)
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2000000:raise ValueError("oversized text")
                lines=unicodedata.normalize("NFKC",t).splitlines()
                compact=lambda s:re.sub(r"\s+","",s)
                headings=[];profit=[];revenue=[];totals=[]
                for i,line in enumerate(lines):
                    c=compact(line)
                    if len(c)<=85 and re.search(r"(?:合并|母公司|本行|银行)(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)",c):
                        headings.append(dict(line=i+1,text=line[:300],before=lines[max(0,i-3):i],after=lines[i+1:i+9]))
                    if re.search(r"净利润|净亏损|本期利润",c) and len(c)<=140:
                        profit.append(dict(line=i+1,text=line[:300],before=lines[max(0,i-2):i],after=lines[i+1:i+3]))
                    if re.search(r"营业收入|营业总收入|收入合计|收入总计",c) and len(c)<=140:
                        revenue.append(dict(line=i+1,text=line[:300],before=lines[max(0,i-2):i],after=lines[i+1:i+3]))
                    if re.search(r"资产总计|负债合计|经营活动产生的现金流量净额",c) and len(c)<=140:
                        totals.append(dict(line=i+1,text=line[:300],before=lines[max(0,i-2):i],after=lines[i+1:i+3]))
                records.append(dict(code=code,announcement_id=ident,source_sha256=digest,headings=headings[:50],profit=profit[:70],revenue=revenue[:45],totals=totals[:35],eligible_for_trading=False))
    return dict(asof=ledger["asof"],requested=3,pdf_count=4,records=records,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();r=run(a.baseline,a.archives);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print("P2_REMAINING_LAYOUT_DIAGNOSTIC:",json.dumps(dict(requested=r["requested"],pdf_count=r["pdf_count"],records=[dict(code=x["code"],announcement_id=x["announcement_id"],headings=len(x["headings"]),profit=len(x["profit"]),revenue=len(x["revenue"])) for x in r["records"]])))
    for x in r["records"]:
        print("P2_REMAINING_LAYOUT_SAMPLE:",json.dumps(x,ensure_ascii=False))
