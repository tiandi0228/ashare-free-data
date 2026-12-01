"""Accumulate independently accepted expansion artifacts without overwriting baseline evidence."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_2000_execute import PLAN_PIN
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE_PIN="1ce2a725b9e9b94dff67b41edbfe57f8fe843cc3ed2ff4944eb9083005f4f9ed"
PINS=(("11120ec28d6c10d7dc2ab5e8d1b762d15b05f183892c689275d47805e8a9363e",tuple(range(1,6))),("b7edb7756416c6f1f99c8751373fd2a7503e320da1058f6d12f0eeae69f7b1e8",tuple(range(6,11))),("f779a6f410cd3a025067200266f89cdb6ab554505636a219eda131934d2e9031",tuple(range(11,16))),("03834fe8536798c4206a206d372b8092d3284c1cccf4b7ac703a0716cd9969d2",tuple(range(16,21))),("8a94cfd6ee9c35a4ffd4b67412b7e0f2923658821581df6ba340da609224f06f",tuple(range(21,26))),("8e6cf812b3ac8c5d14f761ebde6cbd29b86c34858ff063b8f1a085075592c106",tuple(range(26,31))),("c52704de5d497d50aee4bb3d88cedd7112b4a0ce1161528f36ab7b222f075348",tuple(range(31,36))),("173996adf31f34a7e6de80f7c250a8aa1edf2f2b9ae83a93135077ac1a66ad17",tuple(range(36,41))),("75f091714937d16b6ced25ba29fdfe67c572a11bfb7d1e36f93fe97b5c174781",tuple(range(41,46))),("d61b999571eb8d6240c7dabf4f2898a166e2de8ab44bcee88bfee69974e4c484",tuple(range(46,51))))
def run(baseline,plan_archive,paths):
    base,q=read(baseline,BASE_PIN,["ledger.json","queue.json"])
    plan,=read(plan_archive,PLAN_PIN,["p2-financial-2000-plan.json"])
    for x in (base,q,plan):safe(x)
    if q["counts"]!=dict(missing_original=31,unattempted=0,parse_pending=57,review=0,values=912):raise ValueError("wrong baseline")
    prior=set(plan["prior_codes"])
    if len(prior)!=1000 or prior!=({r["code"] for r in base["records"]}|set(base["missing_attempted"])) or plan["asof"]!=base["asof"]:raise ValueError("baseline scope mismatch")
    batches={b["index"]:b["codes"] for b in plan["batches"]}
    planned=[c for b in batches.values() for c in b]
    if len(batches)!=50 or len(planned)!=1000 or len(set(planned))!=1000 or prior&set(planned):raise ValueError("invalid expansion")
    if len(paths)!=len(PINS):raise ValueError("archive count mismatch")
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
                folder=f"p2-financial-2000-{i}"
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
    result=dict(asof=base["asof"],target_issuers=2000,attempted_issuers=len(attempted),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),missing_attempted=sorted(missing),unattempted=sorted(set(planned)-attempted),records=records,batch_receipts=receipts,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--plan",type=Path,required=True);p.add_argument("--archives",nargs="*",type=Path,default=[]);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.plan,a.archives);a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_2000_LEDGER:",json.dumps({k:v for k,v in r.items() if k not in ("records","unattempted","missing_attempted")}))
