"""Research-only scale ledger from digest-pinned artifact originals."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_evidence_ledger import merge
PIN="9b84e9e2d242946232dfa2cf35a2cad7962268235420ad1fe8dc3d5040d92b20"
def run(archive,extra=()):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("archive digest mismatch")
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
        raw=z.read("p2-financial-full-replay/ledger.json")
        base=json.loads(raw);plan=json.loads(z.read("p2-financial-scale-plan.json"))
        safe(base);safe(plan)
        sha=hashlib.sha256(raw).hexdigest()
        if plan["ledger_sha256"]!=sha or base["asof"]!=plan["asof"]:raise ValueError("base receipt mismatch")
        pilot=set(plan["original_pilot_codes"])
        codes=[c for b in plan["batches"] for c in b["codes"]]
        if len(pilot)!=100 or len(codes)!=400 or len(set(codes))!=400 or set(codes)&pilot:raise ValueError("invalid scale scope")
        rows=[]
        for r in base["records"]:
            if r["code"] not in pilot:raise ValueError("base out of scope")
            for v in r["versions"]:
                for src in v["sources"]:
                    for vals in v["value_versions"] or [None]:
                        rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=src,values=vals))
        attempted=set(pilot)
        for i in (1,2):
            folder=f"p2-financial-scale-{i}"
            receipt=json.loads(z.read(folder+"/report.json"));report=json.loads(z.read(folder+"/batch/report.json"))
            safe(receipt);safe(report)
            expected=plan["batches"][i-1]["codes"]
            if receipt["ledger_sha256"]!=sha or receipt["batch_index"]!=i or receipt["codes"]!=expected or [r["code"] for r in report["records"]]!=expected or report["asof"]!=plan["asof"] or receipt["asof"]!=plan["asof"]:raise ValueError("batch scope mismatch")
            if attempted&set(expected):raise ValueError("overlap")
            attempted.update(expected);n=0
            for r in report["records"]:
                if "source_sha256" not in r:continue
                c=r["code"];ident=r["announcement_id"]
                if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
                name=f"{folder}/batch/{c}-{ident}.pdf"
                if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                raw=z.read(name)
                if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("source mismatch")
                rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=PIN+":"+name,values=r.get("values") if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None));n+=1
            if n!=report["pdf_captured"] or n!=receipt["pdf_captured"]:raise ValueError("count mismatch")
    completed=[1,2]
    for extra_path,pin,indexes in extra:
        if not re.fullmatch(r"[0-9a-f]{64}",pin) or hashlib.sha256(extra_path.read_bytes()).hexdigest()!=pin:raise ValueError("extra archive digest mismatch")
        with zipfile.ZipFile(extra_path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
            if json.loads(z.read("p2-financial-scale-plan.json"))!=plan:raise ValueError("scale plan changed")
            for i in indexes:
                if type(i)!=int or not 3<=i<=20 or i in completed:raise ValueError("invalid or repeated batch")
                folder=f"p2-financial-scale-{i}"
                receipt=json.loads(z.read(folder+"/report.json"));report=json.loads(z.read(folder+"/batch/report.json"))
                safe(receipt);safe(report)
                expected=plan["batches"][i-1]["codes"]
                if receipt["ledger_sha256"]!=sha or receipt["batch_index"]!=i or receipt["codes"]!=expected or [r["code"] for r in report["records"]]!=expected or report["asof"]!=plan["asof"] or receipt["asof"]!=plan["asof"]:raise ValueError("batch scope mismatch")
                if attempted&set(expected):raise ValueError("overlap")
                attempted.update(expected);n=0;vcount=0
                for r in report["records"]:
                    if "source_sha256" not in r:continue
                    c=r["code"];ident=r["announcement_id"]
                    if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
                    name=f"{folder}/batch/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("source mismatch")
                    vals=r["values"] if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=vals));n+=1;vcount+=vals is not None
                if n!=report["pdf_captured"] or n!=receipt["pdf_captured"] or vcount!=report["generic_extracted"] or vcount!=receipt["generic_extracted"]:raise ValueError("count mismatch")
                completed.append(i)
    records=merge(rows)
    result=dict(asof=plan["asof"],target_issuers=500,base_ledger_sha256=sha,attempted_issuers=len(attempted),completed_batches=sorted(completed),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),missing_attempted=sorted(attempted-{r["code"] for r in records}),unattempted=sorted(set(codes)-attempted),conflict_issuers=sum(r["status"].endswith("REVIEW") for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.archive);a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_SCALE_LEDGER:",json.dumps({k:v for k,v in r.items() if k not in ("records","unattempted")}))
