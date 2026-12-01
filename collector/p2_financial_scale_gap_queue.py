"""Partition attempted scale issuers without re-downloading available PDFs."""
import argparse,json
from pathlib import Path
from collector.p2_gap_disposition import safe
def build(ledger):
    safe(ledger)
    target=ledger.get("target_issuers",500)
    if type(target)!=int or target not in (500,1000,2000,3194):raise ValueError("unsupported target")
    records={r["code"]:r for r in ledger["records"]}
    if len(records)!=len(ledger["records"]):raise ValueError("duplicate ledger issuer")
    missing=ledger["missing_attempted"];unattempted=ledger["unattempted"]
    groups={"missing_original":missing,"unattempted":unattempted,"parse_pending":sorted(c for c,r in records.items() if r["status"]=="PDF_ONLY"),"review":sorted(c for c,r in records.items() if r["status"].endswith("REVIEW")),"values":sorted(c for c,r in records.items() if r["status"]=="VALUES_RESEARCH_ONLY")}
    flat=[c for g in groups.values() for c in g]
    if len(flat)!=target or len(set(flat))!=target or len(records)!=ledger["unique_pdf_issuers"] or len(groups["values"])!=ledger["unique_value_issuers"] or len(groups["review"])!=ledger.get("conflict_issuers",0) or target-len(unattempted)!=ledger["attempted_issuers"]:raise ValueError("ledger partition mismatch")
    retry=[dict(index=i//20+1,codes=missing[i:i+20]) for i in range(0,len(missing),20)]
    offline=[dict(index=i//20+1,codes=groups["parse_pending"][i:i+20]) for i in range(0,len(groups["parse_pending"]),20)]
    return dict(asof=ledger["asof"],target_issuers=target,attempted_issuers=ledger["attempted_issuers"],counts={k:len(v) for k,v in groups.items()},retry_batches=retry,offline_batches=offline,review_codes=groups["review"],historical_PIT_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ledger",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=build(json.loads(a.ledger.read_bytes()));a.out.write_text(json.dumps(r,indent=2));print("P2_FINANCIAL_SCALE_GAP_QUEUE:",json.dumps({k:v for k,v in r.items() if k not in ("retry_batches","offline_batches","review_codes")}))
