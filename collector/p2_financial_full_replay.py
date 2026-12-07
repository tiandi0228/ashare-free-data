"""Immutable pilot-wide financial replay; research only."""
import argparse,hashlib,json,re,subprocess,tempfile,zipfile
from pathlib import Path
from collector.p2_gap_disposition import safe
from collector.p2_financial_evidence_ledger import merge
from collector.p2_financial_pilot_closeout import gaps
from collector.p2_financial_pending_layouts import PINS
from collector.p2_financial_statement_extract import extract
EXTRA=("2b452f5cb6d17f9d1c3415b11d7312366f4eb4bba581c2c99624e47244f85391","d469516a290d47f7ab778842dbe8919a31b9873a90e8c4909589905350c1b827","517da6d2349cd56cac961dd844a946e96b8f6ee02c52b018210c7efc04236d6f")
def run(plan,ledger,paths):
    base=gaps(plan,ledger)
    if len(paths)!=len(PINS)+len(EXTRA):raise ValueError("wrong archives")
    lookup={}
    for path,pin in zip(paths,PINS+EXTRA):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
        lookup[pin]=path
    rows=[]
    for r in ledger["records"]:
        for v in r["versions"]:
            for src in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=src,values=vals))
    scopes={"p2-financial-batch":plan["existing_codes"],"p2-financial-gap-retry/batch":base["missing_pdf"]}
    scopes.update({f"p2-financial-expansion-{b['index']}/batch":b["codes"] for b in plan["batches"]})
    for pin in EXTRA:
        with zipfile.ZipFile(lookup[pin]) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
            for folder,codes in scopes.items():
                report=json.loads(z.read(folder+"/report.json"));safe(report)
                if report["asof"]!=plan["asof"] or set(r["code"] for r in report["records"])!=set(codes) or len(report["records"])!=len(codes):raise ValueError("wrong report scope")
                captured=0
                for r in report["records"]:
                    if "source_sha256" not in r:continue
                    c=r["code"];ident=r["announcement_id"]
                    if not re.fullmatch(r"(?:sh|sz)\.\d{6}",c) or not re.fullmatch(r"\d+",ident):raise ValueError("invalid identity")
                    name=f"{folder}/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized original")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("original mismatch")
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=r["source_sha256"],source=pin+":"+name,values=r.get("values") if r["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None));captured+=1
                if captured!=report["pdf_captured"]:raise ValueError("capture count mismatch")
    before=merge(rows);outcomes=[]
    with tempfile.TemporaryDirectory() as tmp:
        pdf=Path(tmp)/"original.pdf"
        for r in before:
            for v in r["versions"]:
                source=next((s for s in v["sources"] if s.endswith(".pdf") and s.split(":",1)[0] in lookup),None)
                if not source:raise ValueError("missing original source")
                pin,name=source.split(":",1)
                with zipfile.ZipFile(lookup[pin]) as z:
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized")
                    raw=z.read(name)
                if hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("original digest mismatch")
                pdf.write_bytes(raw)
                rec=dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"])
                try:
                    t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                    vals=extract(t,r["code"])
                    rec.update(status="MATCH" if vals in v["value_versions"] else "NEW_VALUES" if not v["value_versions"] else "VALUE_CONFLICT",values=vals)
                    rows.append(dict(**{k:rec[k] for k in ("code","announcement_id","source_sha256")},source=source,values=vals))
                except (OSError,ValueError,subprocess.SubprocessError) as e:rec.update(status="UNRESOLVED",reason=str(e)[:250])
                outcomes.append(rec)
    records=merge(rows)
    result=dict(asof=plan["asof"],archive_count=len(lookup),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),conflict_issuers=sum(r["status"].endswith("REVIEW") for r in records),records=records,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    return result,gaps(plan,result),outcomes
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("plan","ledger","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--archives",nargs=8,type=Path,required=True)
    a=p.parse_args();l,g,r=run(json.loads(a.plan.read_bytes()),json.loads(a.ledger.read_bytes()),a.archives)
    a.out.mkdir(parents=True,exist_ok=True)
    for name,data in (("ledger",l),("gaps",g),("replay",r)):(a.out/(name+".json")).write_text(json.dumps(data,indent=2))
    print("P2_FINANCIAL_FULL_REPLAY:",json.dumps(dict(gaps=g,outcomes={s:sum(x["status"]==s for x in r) for s in sorted(set(x["status"] for x in r))})))
