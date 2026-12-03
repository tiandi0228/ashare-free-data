"""Replay three immutable originals against the 3066-issuer baseline."""
import argparse,hashlib,json,re,subprocess,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_gap_disposition import safe
from collector.p2_financial_evidence_ledger import FIELDS
from collector.p2_financial_statement_extract import extract
from collector.p2_financial_sector_replay import SCOPE
BASE="d22140d1159d03762cbf2cbd14a4383853f0b3ee8842d4506f9e49a678170b8f"
SOURCES=(
("321adbf6ea987d9c30645616ed5ad885d10fa90560e4c378eb57173ebc8f8661",[
("sh.601398",*SCOPE["sh.601398"],"ORIGINAL_REPORT_CANDIDATE")]),
("bd4ab8c5a245ce5d43c14dd99c6dfd509437b9797951ee2912bc963c63b92819",[
("sz.000722","1225626158","2ccd6be207b1f28d7051fe6c2daa1daf35aa5b80f22e49631d8a8b0c2c6b807c",dict(revenue="788636527.72",prior_revenue="657635363.29"),"ORIGINAL_REPORT_CANDIDATE"),
("sz.000722","1225632436","0f8cc9c18512d28d853156f1b6636ff2da44e9cdc71b172c7e6b4ff20c053c87",dict(revenue="788636527.72",prior_revenue="657635363.29"),"CORRECTED_REPORT")]))
def run(baseline,archives,out):
    l,q=read(baseline,BASE,["ledger.json","queue.json"]);safe(l);safe(q)
    if q["counts"]!=dict(missing_original=51,unattempted=0,parse_pending=77,review=0,values=3066) or not {"sh.601398","sz.000722"}<=set(l["missing_attempted"]):raise ValueError("wrong baseline")
    out.mkdir(parents=True,exist_ok=False);records=[]
    for path,(pin,scope) in zip(archives,SOURCES):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("wrong archive")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate member")
            for c,ident,digest,expected,role in scope:
                name=f"{c}-{ident}.pdf"
                if z.getinfo(name).file_size>8000000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("wrong original")
                pdf=out/name;pdf.write_bytes(raw)
                r=dict(code=c,announcement_id=ident,role=role,source_sha256=digest,first_publication_verified=False,eligible_for_trading=False)
                try:
                    t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                    if len(t)>2000000:raise ValueError("oversized text")
                    vals=extract(t,c)
                    if set(vals)!=FIELDS or any(type(v) is not str or not re.fullmatch(r"-?\d+\.\d{2}",v) for v in vals.values()):raise ValueError("incomplete values")
                    if any(vals[k]!=v for k,v in expected.items()):raise ValueError("observed amount mismatch")
                    r.update(status="VALUES_RESEARCH_ONLY",values=vals,cross_checked_fields=sorted(expected))
                except (ValueError,OSError,subprocess.SubprocessError) as e:r.update(status="UNRESOLVED",reason=str(e)[:200])
                records.append(r)
    bank=records[0];a,b=records[1:]
    matched=a["status"]==b["status"]=="VALUES_RESEARCH_ONLY" and a["values"]==b["values"]
    eligible=[bank["code"]] if bank["status"]=="VALUES_RESEARCH_ONLY" else []
    if matched:eligible.append(a["code"])
    return dict(asof=l["asof"],requested=2,pdf_count=3,records=records,version_fields_identical=matched,research_candidate_codes=eligible,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("baseline","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--archives",nargs=2,type=Path,required=True)
    a=p.parse_args();r=run(a.baseline,a.archives,a.out);(a.out/"report.json").write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_BOUNDARY_ORIGINAL_REPLAY:",json.dumps(r,ensure_ascii=False))
