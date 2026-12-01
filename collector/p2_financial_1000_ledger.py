"""Accumulate independently accepted expansion artifacts without overwriting baseline evidence."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_1000_execute import PLAN_PIN
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE_PIN="65c8a6c27b1b92ea0c0b085d57f732ee3bb3cd9f33e5cebb2cb1a50c7f676be6"
PINS=(("a3f426a95df94b82181f08d0cddc8ea01166c80804f659d3a70f9f858e081778",tuple(range(1,6))),("eddb7187c0d011edef4655c8b753b0aefc0b5f25bb52e7634e4841c4d7742b8a",tuple(range(6,11))),("ffe626994e9b2253e2a487153cba5f377ff62ff1bb24e69357e8597071ef7111",tuple(range(11,16))),("7029a4dad526f317bcc59c1b1e214e8d7879c06d0dff0cbf426f7826e6b1e35c",tuple(range(16,21))),("3035e3b7aab671f53ccd32024f864c8b8dcae5a23e262fe7a685d261fb76a3c2",tuple(range(21,26))))
def run(baseline,plan_archive,paths):
    base,q=read(baseline,BASE_PIN,["ledger.json","queue.json"])
    plan,=read(plan_archive,PLAN_PIN,["p2-financial-1000-plan.json"])
    for x in (base,q,plan):safe(x)
    if q["counts"]!=dict(missing_original=14,unattempted=0,parse_pending=35,review=0,values=451):raise ValueError("wrong baseline")
    prior=set(plan["prior_codes"])
    if len(prior)!=500 or prior!=({r["code"] for r in base["records"]}|set(base["missing_attempted"])) or plan["asof"]!=base["asof"]:raise ValueError("baseline scope mismatch")
    batches={b["index"]:b["codes"] for b in plan["batches"]}
    planned=[c for b in batches.values() for c in b]
    if len(batches)!=25 or len(planned)!=500 or len(set(planned))!=500 or prior&set(planned):raise ValueError("invalid expansion")
    if not 1<=len(paths)<=len(PINS):raise ValueError("archive count mismatch")
    rows=[];attempted=set(prior);missing=set(base["missing_attempted"]);receipts=[]
    for r in base["records"]:
        for v in r["versions"]:
            for s in v["sources"]:
                for vals in v["value_versions"] or [None]:
                    rows.append(dict(code=r["code"],announcement_id=v["announcement_id"],source_sha256=v["source_sha256"],source=s,values=vals))
    for path,(pin,indices) in zip(paths,PINS):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("artifact mismatch")
        with zipfile.ZipFile(path) as z:
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            for i in indices:
                folder=f"p2-financial-1000-{i}"
                r=json.loads(z.read(folder+"/report.json"));b=json.loads(z.read(folder+"/batch/report.json"))
                safe(r);safe(b);codes=batches[i]
                if r["plan_archive_sha256"]!=PLAN_PIN or r["batch_index"]!=i or r["codes"]!=codes or r["asof"]!=plan["asof"] or b["asof"]!=plan["asof"] or r["requested"]!=20 or b["requested"]!=20 or [x["code"] for x in b["records"]]!=codes or attempted&set(codes):raise ValueError("batch scope mismatch")
                n=k=0;attempted.update(codes)
                for x in b["records"]:
                    c=x["code"]
                    if not x.get("source_sha256"):
                        missing.add(c);continue
                    ident=x["announcement_id"]
                    if not re.fullmatch(r"\d+",ident):raise ValueError("invalid announcement")
                    name=f"{folder}/batch/{c}-{ident}.pdf"
                    if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
                    raw=z.read(name)
                    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=x["source_sha256"]:raise ValueError("PDF mismatch")
                    vals=x["values"] if x["status"]=="GENERIC_EXTRACTED_RESEARCH_ONLY" else None
                    if vals is not None and set(vals)!={"revenue","prior_revenue","net_profit","prior_net_profit","operating_cash_flow","assets","liabilities"}:raise ValueError("wrong fields")
                    rows.append(dict(code=c,announcement_id=ident,source_sha256=x["source_sha256"],source=pin+":"+name,values=vals));n+=1;k+=vals is not None
                if n!=r["pdf_captured"] or n!=b["pdf_captured"] or k!=r["generic_extracted"] or k!=b["generic_extracted"]:raise ValueError("receipt mismatch")
                receipts.append(dict(index=i,pdf=n,values=k))
    records=merge(rows);after={r["code"]:r for r in records}
    if any(after[r["code"]]!=r for r in base["records"]):raise ValueError("baseline changed")
    if set(after)&missing or set(after)|missing!=attempted or any(r["status"].endswith("REVIEW") for r in records):raise ValueError("inconsistent ledger")
    result=dict(asof=base["asof"],target_issuers=1000,attempted_issuers=len(attempted),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),missing_attempted=sorted(missing),unattempted=sorted(set(planned)-attempted),records=records,batch_receipts=receipts,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--plan",type=Path,required=True);p.add_argument("--archives",nargs="+",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.plan,a.archives);a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_1000_LEDGER:",json.dumps({k:v for k,v in r.items() if k not in ("records","unattempted","missing_attempted")}))
