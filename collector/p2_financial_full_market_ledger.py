"""Accumulate independently accepted expansion artifacts without overwriting baseline evidence."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from collector.p2_financial_1000_plan import read
from collector.p2_financial_full_market_execute import PLAN_PIN
from collector.p2_financial_evidence_ledger import merge
from collector.p2_gap_disposition import safe
BASE_PIN="59a93c6e5e6018d476c4c91420e82c9d863725c59c9f2490fc02bc1491c57f39"
PINS=(("eec36b7bb2f106278cbe72aaea613345be74c54feaad98fca00a9b34ab838e84",tuple(range(1,6))),("0b531607c66cc03aa5fb579ef90f10cc1898dc3f19db3fd77b477e21b79a93ec",tuple(range(6,11))),("e0eb834dad39c5b5a3f3cc774ec0312f98c001851985d305a01c2466334454a9",tuple(range(11,16))),("1f193d66602122c8b764d445ffd3ad1b6446037eb00c815d4f5b4226db43d388",tuple(range(16,21))),("250ba29f28345c35b7867762b76aa0b98d463c0e37ba25a38fbb431a7e2addbb",tuple(range(21,26))),("a36213df5b84ae438e8badab050dc889ceaf796702081a6a40a65702c65263ff",tuple(range(26,31))),("ce119eb20c63560e0c56a83c69dc78b71e4bdbfce2c973f832df07865501e15d",tuple(range(31,36))),("51014531e7d2f1a582d394be9e864190d1c63f9dfb25efd685ed19cb7336ff8e",tuple(range(36,41))),("4396810696ee4788298ce2d4eb1b2db6f9bb8f49f267a3c0642ee9750790d707",tuple(range(41,46))),("f69e7770d173e95d03b8084a2ab295be87172c7b3b27e0b94f6c9f30d2f564c2",tuple(range(46,51))),("0d3932f7bc076937de0bced7e5f6165722c487cf050b733864bac68f40820fc4",tuple(range(51,56))),("a8ac0ad1fc4c16632132e1d9d8799865fa6ab782f6c48da9d80e1ff4c9872cd2",tuple(range(56,61))))
def run(baseline,plan_archive,paths):
    base,q=read(baseline,BASE_PIN,["ledger.json","queue.json"])
    plan,=read(plan_archive,PLAN_PIN,["p2-financial-full-market-plan.json"])
    for x in (base,q,plan):safe(x)
    if q["counts"]!=dict(missing_original=147,unattempted=0,parse_pending=127,review=0,values=1726):raise ValueError("wrong baseline")
    prior=set(plan["prior_codes"])
    if len(prior)!=2000 or prior!=({r["code"] for r in base["records"]}|set(base["missing_attempted"])) or plan["asof"]!=base["asof"]:raise ValueError("baseline scope mismatch")
    batches={b["index"]:b["codes"] for b in plan["batches"]}
    planned=[c for b in batches.values() for c in b]
    if len(batches)!=60 or len(planned)!=1194 or len(set(planned))!=1194 or prior&set(planned):raise ValueError("invalid expansion")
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
                folder=f"p2-financial-full-market-{i}"
                r=json.loads(z.read(folder+"/report.json"));b=json.loads(z.read(folder+"/batch/report.json"))
                safe(r);safe(b);codes=batches[i]
                if r["plan_archive_sha256"]!=PLAN_PIN or r["batch_index"]!=i or r["codes"]!=codes or r["asof"]!=plan["asof"] or b["asof"]!=plan["asof"] or r["requested"]!=len(codes) or b["requested"]!=len(codes) or [x["code"] for x in b["records"]]!=codes or attempted&set(codes):raise ValueError("batch scope mismatch")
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
    result=dict(asof=base["asof"],target_issuers=3194,attempted_issuers=len(attempted),unique_pdf_issuers=len(records),unique_value_issuers=sum(r["status"]=="VALUES_RESEARCH_ONLY" for r in records),missing_attempted=sorted(missing),unattempted=sorted(set(planned)-attempted),records=records,batch_receipts=receipts,officially_certified=0,historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--plan",type=Path,required=True);p.add_argument("--archives",nargs="*",type=Path,default=[]);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.plan,a.archives);a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_FULL_MARKET_LEDGER:",json.dumps({k:v for k,v in r.items() if k not in ("records","unattempted","missing_attempted")}))
