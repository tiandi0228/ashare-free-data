"""Bounded quarterly PDF extraction; local reuse is tied to issuer and announcement."""
import argparse,hashlib,json,re,subprocess,urllib.request
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_statement_extract import extract
MAX_BYTES=8_000_000
def target(r):
    code=r["code"]
    if not re.fullmatch(r"(?:sh\.(?:600|601|603|605)|sz\.(?:000|001|002|003))\d{3}",code):raise ValueError("invalid issuer")
    if r["status"]!="SINGLE_REPORT_DISCOVERED":return None
    if len(r["reports"])!=1 or r["revisions"]:raise ValueError("ambiguous report")
    p=r["reports"][0];ident=p["announcement_id"];day=p["index_date"]
    if not re.fullmatch(r"\d+",ident) or not "2026-10-01"<=day<="2026-11-10":raise ValueError("invalid target")
    url=f"https://static.cninfo.com.cn/finalpage/{day}/{ident}.PDF"
    if p["url"]!=url or p["first_publication_verified"] is not False:raise ValueError("wrong source")
    return code,ident,url
def download(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=20) as resp:
        if resp.geturl()!=url:raise ValueError("unexpected redirect")
        return resp.read(MAX_BYTES+1)
def verify_pdf(raw):
    if len(raw)>MAX_BYTES or not raw.startswith(b"%PDF-"):raise ValueError("invalid PDF")
    return hashlib.sha256(raw).hexdigest()
def run(discovery,out,pilot,fetch=download):
    safe(discovery);safe(pilot)
    if discovery["asof"]!="2026-11-25" or pilot["asof"]!=discovery["asof"] or not 1<=discovery["requested"]<=20 or len(discovery["records"])!=discovery["requested"]:raise ValueError("wrong scope")
    out.mkdir(parents=True,exist_ok=True);records=[];seen=set();ids=set();source_rejected=0
    known={r["code"]:r for r in pilot["records"]}
    for row in discovery["records"]:
        c=row["code"]
        if c in seen:raise ValueError("duplicate issuer")
        seen.add(c)
        try:
            t=target(row)
        except ValueError as e:
            if str(e)!="wrong source" or row["status"]!="SINGLE_REPORT_DISCOVERED":raise
            # Preserve the original discovery receipt, but never fetch a mismatched URL.
            source_rejected+=1
            records.append(dict(code=c,status="DISCOVERY_UNRESOLVED",reason="SOURCE_URL_OR_PUBLICATION_FLAG_MISMATCH",eligible_for_trading=False))
            continue
        if t is None:
            records.append(dict(code=c,status="DISCOVERY_UNRESOLVED"));continue
        c,ident,url=t
        if ident in ids:raise ValueError("duplicate announcement")
        ids.add(ident);r=dict(code=c,announcement_id=ident,url=url,first_publication_verified=False,eligible_for_trading=False)
        try:
            old=known.get(c,{})
            cached=out/(c+"-"+ident+".pdf");receipt=cached.with_suffix(".json")
            if cached.exists() and receipt.exists():
                meta=json.loads(receipt.read_bytes());raw=cached.read_bytes()
                if meta!={"code":c,"url":url,"sha256":verify_pdf(raw)}:raise ValueError("cache receipt mismatch")
                mode="LOCAL_RECEIPT_REUSE"
            else:
                raw=fetch(url);mode="DOWNLOAD"
            digest=verify_pdf(raw);cached.write_bytes(raw);receipt.write_text(json.dumps(dict(code=c,url=url,sha256=digest)))
            r.update(source_sha256=digest,acquisition=mode)
            if old.get("url")==url and old.get("status")=="ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY" and digest!=old.get("source_sha256"):raise ValueError("pilot PDF changed")
            txt=subprocess.run(["pdftotext","-layout",str(cached),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
            cached.with_suffix(".txt").write_text(txt)
            values=extract(txt,c)
            if old.get("url")==url and old.get("status")=="ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY" and values!=old.get("values"):raise ValueError("pilot values mismatch")
            r.update(status="GENERIC_EXTRACTED_RESEARCH_ONLY",values=values)
        except (OSError,ValueError,subprocess.SubprocessError) as e:r.update(status="EXTRACTION_UNRESOLVED",reason=str(e)[:250])
        records.append(r)
    if len(ids)+source_rejected!=discovery["single_report_discovered"]:raise ValueError("discovery count mismatch")
    return dict(asof=discovery["asof"],requested=len(records),pdf_captured=sum("source_sha256" in r for r in records),generic_extracted=sum(r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" for r in records),records=records,source_rejected=source_rejected,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("discovery","pilot","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();r=run(json.loads(a.discovery.read_bytes()),a.out,json.loads(a.pilot.read_bytes()));(a.out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_BATCH_EXTRACT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
