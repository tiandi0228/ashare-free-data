"""Replay PDF-only issuers from explicitly pinned historical or current baselines."""
import argparse,hashlib,json,subprocess,tempfile,zipfile
from collections import Counter
from pathlib import Path
from contextlib import ExitStack
from collector.p2_financial_1000_plan import read
from collector.p2_financial_scale_gap_queue import build
from collector.p2_financial_pending_layouts import inspect
from collector.p2_financial_scale_layout_audit import profit_context
from collector.p2_financial_statement_extract import extract
import re,unicodedata

def duplicate_context(t):
    lines=unicodedata.normalize("NFKC",t).splitlines()
    found=[]
    for i,line in enumerate(lines):
        s=re.sub(r"\s+","",line)
        if re.fullmatch(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.]?)?(?:合并|母公司|公司)?(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)",s):
            found.append(dict(line=i+1,heading=s,before=[x[:240] for x in lines[max(0,i-12):i]],after=[x[:240] for x in lines[i+1:i+12]]))
    return found[:20]

def revenue_context(t):
    lines=unicodedata.normalize("NFKC",t).splitlines()
    return [dict(line=i+1,row=line[:300],before=[x[:300] for x in lines[max(0,i-2):i]],after=[x[:300] for x in lines[i+1:i+3]]) for i,line in enumerate(lines) if re.search(r"营业(?:总)?收入",re.sub(r"\s+","",line))][:40]

BASE="135441ec7f9a29c8c5c39dbe7ca2ce386ada1abc46479e5441f7cd6bf166b06a"
PINS=("eec36b7bb2f106278cbe72aaea613345be74c54feaad98fca00a9b34ab838e84","0b531607c66cc03aa5fb579ef90f10cc1898dc3f19db3fd77b477e21b79a93ec","e0eb834dad39c5b5a3f3cc774ec0312f98c001851985d305a01c2466334454a9","1f193d66602122c8b764d445ffd3ad1b6446037eb00c815d4f5b4226db43d388","250ba29f28345c35b7867762b76aa0b98d463c0e37ba25a38fbb431a7e2addbb","a36213df5b84ae438e8badab050dc889ceaf796702081a6a40a65702c65263ff","ce119eb20c63560e0c56a83c69dc78b71e4bdbfce2c973f832df07865501e15d","51014531e7d2f1a582d394be9e864190d1c63f9dfb25efd685ed19cb7336ff8e","4396810696ee4788298ce2d4eb1b2db6f9bb8f49f267a3c0642ee9750790d707","f69e7770d173e95d03b8084a2ab295be87172c7b3b27e0b94f6c9f30d2f564c2")
from collector.p2_financial_full_market_ledger import PINS as EXPANSION
from collector.p2_financial_2000_ledger import PINS as PRIOR_EXPANSION
from collector.p2_financial_full_market_recovery_ledger import PINS as FIRST_RETRY
from collector.p2_financial_full_market_second_ledger import PINS as SECOND_RETRY
from collector.p2_financial_full_market_third_ledger import PINS as THIRD_RETRY
PINS=tuple(p for p,_ in EXPANSION+PRIOR_EXPANSION+FIRST_RETRY+SECOND_RETRY+THIRD_RETRY)
from collector.p2_financial_full_market_early_layout_audit import PINS as EARLY
PINS=PINS+EARLY
TRIAGE="68a900f532c8fcfa4ed85e32923ca48ef000bb66848c9ea80172ae05f820623b"
def run(baseline,paths,latest=False):
    pin="633636e104278e154996631afa4ca2fc8304a2e0ca8281b1b9df04042061c63c" if latest else BASE
    ledger,q=read(baseline,pin,["ledger.json","queue.json"])
    if build(ledger)!=q:raise ValueError("wrong queue")
    expected_counts=dict(missing_original=50,unattempted=0,parse_pending=65,review=0,values=3079) if latest else dict(missing_original=75,unattempted=0,parse_pending=81,review=0,values=3038)
    if build(ledger)["counts"]!=expected_counts:raise ValueError("wrong baseline")
    baseline_pin=pin
    if len(paths)!=len(PINS):raise ValueError("archive count mismatch")
    scope={c for batch in q["offline_batches"] for c in batch["codes"]}
    if len(scope)!=expected_counts["parse_pending"] or scope!={r["code"] for r in ledger["records"] if r["status"]=="PDF_ONLY"}:raise ValueError("wrong remaining scope")
    records=[]
    with ExitStack() as stack:
        archives={}
        for path,pin in zip(paths,PINS):
            if hashlib.sha256(path.read_bytes()).hexdigest()!=pin:raise ValueError("archive digest mismatch")
            z=stack.enter_context(zipfile.ZipFile(path))
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
            archives[pin]=z
        tmp=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for r in ledger["records"]:
            if r["code"] not in scope:continue
            if r["status"]!="PDF_ONLY":raise ValueError("wrong pending status")
            if len(r["versions"])!=1:raise ValueError("unexpected version count")
            v=r["versions"][0]
            source=next((s for s in v["sources"] if s.endswith(".pdf") and s.split(":",1)[0] in archives),None)
            if source is None:raise ValueError("missing original")
            pin,name=source.split(":",1);z=archives[pin]
            if z.getinfo(name).file_size>8_000_000:raise ValueError("oversized PDF")
            raw=z.read(name)
            if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest()!=v["source_sha256"]:raise ValueError("original digest mismatch")
            pdf=tmp/"original.pdf";pdf.write_bytes(raw)
            rec=dict(code=r["code"],announcement_id=v["announcement_id"],source=source,source_sha256=v["source_sha256"])
            try:
                t=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=30).stdout.decode("utf-8")
                if len(t)>2_000_000:raise ValueError("oversized text")
                rec.update(heading_context=duplicate_context(t),revenue_context=revenue_context(t))
                try:rec.update(status="NOW_EXTRACTABLE",values=extract(t,r["code"]))
                except ValueError as e:
                    rec.update(status="UNRESOLVED",reason=str(e))
                    if str(e) in ("missing consolidated section","wrong report identity","duplicate consolidated section","unverified statement unit","unverified mixed statement columns"):
                        lines=unicodedata.normalize("NFKC",t).splitlines()
                        rec["identity_context"]=[x[:240] for x in lines[:35] if x.strip()]
                        # A bare statement title is not proof of group scope.
                        # Retain explicit scope declarations for review, not
                        # as an automatic admission rule.
                        rec["scope_declarations"]=[
                            dict(line=i+1,row=line[:300],before=[x[:300] for x in lines[max(0,i-2):i]],after=[x[:300] for x in lines[i+1:i+4]])
                            for i,line in enumerate(lines)
                            if re.search(r"无子公司|没有子公司|不存在子公司|未设立子公司|不编制合并|无需编制合并|无合并报表|合并范围|纳入合并|母公司财务报表|母公司报表|合并财务报表|本公司财务报表",re.sub(r"\s+","",line))
                        ][:40]
                        rec["statement_title_candidates"]=[
                            dict(line=i+1,title=line[:240],before=[x[:240] for x in lines[max(0,i-5):i]],after=[x[:240] for x in lines[i+1:i+19]])
                            for i,line in enumerate(lines)
                            if len(re.sub(r"\s+","",line))<=65 and re.search(r"资产负债表|利润表|现金流量表|损益表",re.sub(r"\s+","",line))
                        ][:60]

                    # Inspect the verified cash statement for split labels,
                    # without treating summary rows as statement evidence.
                    if r["code"]=="sh.601916" and str(e)=="ambiguous/missing row operating_cash_flow":
                        lines=unicodedata.normalize("NFKC",t).splitlines()
                        starts=[i for i,line in enumerate(lines) if re.fullmatch(r"合并及银行现金流量表(?:\(续\))?",re.sub(r"\s+","",line))]
                        if starts:
                            start=starts[0]
                            end=min(len(lines),start+260)
                            rec["zheshang_cash_context"]=[
                                dict(line=i+1,row=lines[i][:300],before=[x[:300] for x in lines[max(start,i-3):i]],after=[x[:300] for x in lines[i+1:min(end,i+5)]])
                                for i in range(start,end)
                                if re.search(r"经营活动|现金流量净额|现金净额|现金流量小计|现金流入小计|现金流出小计|现金净流",re.sub(r"\s+","",lines[i]))
                            ][:35]
                    # BOCOM's exact cash net label was absent from the generic
                    # context. Keep only bounded, numbered lines from verified
                    # original cash pages; this is diagnostic, never admission.
                    if r["code"]=="sh.601328" and str(e)=="ambiguous/missing row operating_cash_flow":
                        lines=unicodedata.normalize("NFKC",t).splitlines()
                        starts=[i for i,line in enumerate(lines) if re.fullmatch(r"合并现金流量表和现金流量表(?:\(续\))?",re.sub(r"\s+","",line))]
                        pages=[]
                        for start in starts[:8]:
                            end=next((j for j in range(start+1,min(len(lines),start+180))
                                      if re.fullmatch(r"合并现金流量表和现金流量表(?:\(续\))?",re.sub(r"\s+","",lines[j]))),min(len(lines),start+180))
                            rows=[]
                            for j in range(start+1,end):
                                compact=re.sub(r"\s+","",lines[j])
                                if re.search(r"经营活动|现金流量|现金净|现金流入|现金流出|净额|净流入|净流出|小计",compact):
                                    rows.append(dict(line=j+1,row=lines[j][:300],
                                        before=[x[:300] for x in lines[max(start,j-2):j]],
                                        after=[x[:300] for x in lines[j+1:min(end,j+3)]]))
                            pages.append(dict(title_line=start+1,header=[x[:300] for x in lines[start:start+10]],rows=rows[:40]))
                        rec["bocom_cash_context"]=pages
                    # Collect only bounded financial row context from the
                    # same verified originals, without changing extraction.
                    key=str(e).removeprefix("ambiguous/missing row ")
                    pattern={"net_profit":r"净利润|净亏损",
                             "operating_cash_flow":r"经营活动产生的现金流量净额|经营活动.*现金流量净额",
                             "assets":r"资产总计|资产总额|资产合计|总资产|流动资产合计|负债合计|负债总额|负债总计|权益合计|权益总计","liabilities":r"负债合计|负债总额|负债总计|总负债|流动负债合计|资产总计|资产总额|资产合计|股东权益合计|所有者权益合计",
                             "revenue":r"营业(?:总)?收入"}.get(key)
                    if key in ("assets","liabilities"):
                        # Preserve bounded original balance headings and totals
                        # even with label aliases and two-panel print layouts.
                        lines=unicodedata.normalize("NFKC",t).splitlines()
                        rec["balance_title_context"]=[
                            dict(line=i+1,title=line[:300],before=[x[:300] for x in lines[max(0,i-4):i]],
                                 after=[x[:300] for x in lines[i+1:i+13]])
                            for i,line in enumerate(lines)
                            if len(re.sub(r"\s+","",line))<=80 and re.search(r"资产负债表",re.sub(r"\s+","",line))
                        ][:20]
                    if pattern:
                        lines=unicodedata.normalize("NFKC",t).splitlines()
                        rec["failed_row_context"]=[
                            dict(line=i+1,row=line[:300],
                                 before=[x[:300] for x in lines[max(0,i-(18 if key=='revenue' else 5 if key in ('assets','liabilities') else 3)):i]],
                                 after=[x[:300] for x in lines[i+1:i+4]])
                            for i,line in enumerate(lines)
                            if re.search(pattern,re.sub(r"\s+","",line))
                        ][:40]
            except (ValueError,OSError,subprocess.SubprocessError) as e:rec.update(status="TEXT_UNAVAILABLE",reason=str(e)[:200])
            records.append(rec)
    expected=scope
    if not expected or {r["code"] for r in records}!=expected or len(records)!=len(expected):raise ValueError("incomplete new gap coverage")
    return dict(asof=ledger["asof"],requested=len(expected),counts=dict(Counter(r["status"] for r in records)),reasons=dict(Counter(r.get("reason","none") for r in records)),records=records,baseline_sha256=baseline_pin,historical_PIT_verified=False,officially_certified=0,trade_gate="BLOCKED",orders=[],executable_candidates=[])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path,required=True);p.add_argument("--archives",nargs=len(PINS),type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--latest",action="store_true");a=p.parse_args()
    r=run(a.baseline,a.archives,latest=a.latest);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False));print("P2_REMAINING_ORIGINAL_CONTEXT:",json.dumps({k:v for k,v in r.items() if k!="records"}))
    for x in r["records"]:print("P2_REMAINING_ORIGINAL_SAMPLE:",json.dumps(x,ensure_ascii=False))
