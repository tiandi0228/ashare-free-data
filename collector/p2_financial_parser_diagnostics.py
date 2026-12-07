"""Bounded diagnostic evidence for parser failures; no inferred financial values."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
PIN="0494e05e4001c3186df7f16ade9760529b7188c1c172b1cf4b7fd9c486790f1d"
def inspect(text):
    lines=text.splitlines();hits=[]
    for i,line in enumerate(lines):
        s=re.sub(r"\s+","",line)
        if any(x in s for x in ("合并资产负债表","合并利润表","合并现金流量表","单位:","单位：","币种:","币种：")):
            hits.append(dict(line=i+1,text=line.strip()[:200]))
    return hits[:40]
def run(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN:raise ValueError("artifact digest mismatch")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError("duplicate members")
        records=[]
        for name in sorted(names):
            if not re.fullmatch(r"p2-financial-(?:pilot|batch)/(?:sh|sz)\.\d{6}(?:-\d+)?\.txt",name):continue
            if z.getinfo(name).file_size>2_000_000:raise ValueError("oversized text")
            records.append(dict(name=name,hits=inspect(z.read(name).decode("utf-8"))))
    if not records:raise ValueError("no pinned report texts")
    return dict(records=records,source_sha256=PIN,trade_gate="BLOCKED",orders=[],executable_candidates=[],historical_PIT_verified=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();r=run(a.archive);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2));print("P2_FINANCIAL_PARSER_DIAGNOSTICS:",json.dumps(r,ensure_ascii=False))
