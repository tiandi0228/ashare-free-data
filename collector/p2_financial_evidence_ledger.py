"""Merge immutable financial evidence across fixed runs, without PIT certification."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
PINS=("0494e05e4001c3186df7f16ade9760529b7188c1c172b1cf4b7fd9c486790f1d","0cdea330e0138294b89c3d7e65e6036cb11100e3f2eaab2b979272a10d1c5da6","ea2cf93fb853d4d2dd72345cfb8f3a1fcfbf76a94a8fa6e77505671de1cb89ae")
FIELDS={"revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"}
def extend(ledger,archive,plan,*,pin="a6b0d586d27e9532a7cb239c7bd88375cdefc9c8aed5ff2abae97042b464adbf",batch_index=1):
    safe(ledger);safe(plan)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=pin:raise ValueError("expansion archive digest mismatch")
    rows=[]
    for r in ledger["records"]:
        for v in r["versions"]:
            for src in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=src,values=vals))
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive names")
        folder=f"p2-financial-expansion-{batch_index}/batch"
        report=json.loads(z.read(folder+"/report.json"));safe(report)
        receipt=json.loads(z.read(f"p2-financial-expansion-{batch_index}/report.json"));safe(receipt)
        matches=[b for b in plan["batches"] if b["index"]==batch_index]
        if len(matches)!=1:raise ValueError("wrong batch index")
        codes=matches[0]["codes"]
        if report["asof"]!=ledger["asof"] or receipt["asof"]!=ledger["asof"] or receipt["batch_index"]!=batch_index or receipt["codes"]!=codes or [r["code"] for r in report["records"]]!=codes or set(codes)&set(plan["existing_codes"]):raise ValueError("wrong expansion scope")
        n=0
        for r in report["records"]:
            if "source_sha256" not in r:continue
            c=r["code"];ident=r["announcement_id"]
            if not re.fullmatch(r"(?:sh|sz)\.\d{6}",c) or not re.fullmatch(r"\d+",ident):raise ValueError("invalid identity")
            name=f"{folder}/{c}-{ident}.pdf"
            if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized original")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("original digest mismatch")
            vals=r.get("values") if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
            rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=vals));n+=1
        if n!=report["pdf_captured"] or n!=receipt["pdf_captured"]:raise ValueError("capture count mismatch")
    records=merge(rows)
    return dict(asof=ledger["asof"],archive_count=len({s.split(":")[0] for r in records for v in r["versions"] for s in v["sources"]}),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),conflict_issuers=sum(r["status"].endswith("REVIEW") for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
def merge(rows):
    by={}
    for r in rows:
        k=(r["code"],r["announcement_id"],r["source_sha256"])
        v=by.setdefault(k,dict(code=k[0],announcement_id=k[1],source_sha256=k[2],sources=[],value_versions=[]))
        if r["source"] not in v["sources"]:v["sources"].append(r["source"])
        vals=r.get("values")
        if vals is not None:
            if set(vals)!=FIELDS:raise ValueError("wrong financial fields")
            if vals not in v["value_versions"]:v["value_versions"].append(vals)
    grouped={}
    for v in by.values():grouped.setdefault(v["code"],[]).append(v)
    records=[]
    for code,versions in sorted(grouped.items()):
        status="MULTIPLE_ORIGINALS_REVIEW" if len(versions)!=1 else "VALUE_CONFLICT_REVIEW" if len(versions[0]["value_versions"])>1 else "VALUES_RESEARCH_ONLY" if versions[0]["value_versions"] else "PDF_ONLY"
        records.append(dict(code=code,status=status,versions=versions,first_publication_verified=False,eligible_for_trading=False))
    return records
def run(paths):
    if len(paths)!=len(PINS):raise ValueError("wrong archive count")
    rows=[]
    for path,pin in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError("duplicate members")
            for folder in ("p2-financial-pilot","p2-financial-batch"):
                report=json.loads(z.read(folder+"/report.json"));safe(report)
                if report["asof"]!="2026-11-25":raise ValueError("wrong cutoff")
                for r in report["records"]:
                    if "source_sha256" not in r:continue
                    c=r["code"];ident=r.get("announcement_id") or r["url"].rsplit("/",1)[-1].split(".")[0]
                    if not re.fullmatch(r"(?:sh|sz)\.\d{6}",c) or not re.fullmatch(r"\d+",ident):raise ValueError("invalid identity")
                    if not re.fullmatch(r"https://static\.cninfo\.com\.cn/finalpage/2026-\d{2}-\d{2}/"+ident+r"\.PDF",r["url"]):raise ValueError("invalid URL")
                    name=f"{folder}/{c}.pdf" if folder.endswith("pilot") else f"{folder}/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized original")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("original digest mismatch")
                    vals=r.get("values") if r["status"] in ("ORIGINAL_ROWS_MATCHED_RESEARCH_ONLY","GENERIC_EXTRACTED_RESEARCH_ONLY") else None
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=vals))
            # The offline replay is tied to the first fixed archive, not the latest downloads.
            if "p2-financial-offline-replay.json" in z.namelist():
                report=json.loads(z.read("p2-financial-offline-replay.json"));safe(report)
                if report["source_sha256"]!=PINS[0] or report["asof"]!="2026-11-25":raise ValueError("wrong replay source")
                for r in report["records"]:
                    if r["status"]!="GENERIC_EXTRACTED_RESEARCH_ONLY":continue
                    if not any((x["code"],x["announcement_id"],x["source_sha256"])==(r["code"],r["announcement_id"],r["source_sha256"]) and x["source"].startswith(PINS[0]+":") for x in rows):raise ValueError("replay lacks original")
                    rows.append(dict(code=r["code"],announcement_id=r["announcement_id"],source_sha256=r["source_sha256"],source=pin+":p2-financial-offline-replay.json",values=r["values"]))
    records=merge(rows)
    return dict(asof="2026-11-25",archive_count=len(paths),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),conflict_issuers=sum(r["status"].endswith("REVIEW") for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archives",nargs=3,type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();r=run(a.archives);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_FINANCIAL_LEDGER:",json.dumps({k:v for k,v in r.items() if k!="records"}))
