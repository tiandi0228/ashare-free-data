"""Retrospective notice leads only; source bytes captured on explicit PR CI, not PIT."""
import argparse,hashlib,json,subprocess,re,zipfile
from pathlib import Path
LEADS=(
 ("sz.000525","2026-11-02","2026-11-10","2026-061","https://static.cninfo.com.cn/finalpage/2026-11-10/1225664234.PDF","11月2日"),
 ("sh.601599","2026-11-03","2026-11-04","2026-041","https://static.cninfo.com.cn/finalpage/2026-11-04/1225656149.PDF","11月3日"),
 ("sh.600892","2026-11-03","2026-11-05","2026-060","https://static.cninfo.com.cn/finalpage/2026-11-05/1225658168.PDF","2026年11月3日"),
 ("sh.603030","2026-11-18","2026-11-20","2026-046","https://big5.sse.com.cn/site/cht/www.sse.com.cn/disclosure/listedinfo/announcement/c/new/2026-11-20/603030_20261120_5NAS.pdf","2026年11月18日"),
 ("sh.603396","2026-11-11","2026-11-16","2026-069","https://static.cninfo.com.cn/finalpage/2026-11-16/1225672373.PDF","2026年11月11日"),
)
PIN="80591c22caad1ebafa5db11efcd34a3970aa3ed41e44e3ddd45dae99f36f7719"
def load_pinned(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=PIN:raise ValueError("prior archive SHA mismatch")
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate archive members")
        report=json.loads(z.read("p4-limit-notice-leads.json"))
        if report["trade_gate"]!="BLOCKED" or report["official_limit_certified"]!=0 or report["historical_PIT_verified"] is not False or report["orders"]!=[] or report["executable_candidates"]!=[]:raise ValueError("unsafe prior")
        by={(r["code"],r["day"]):r for r in report["records"]}
        if len(by)!=len(report["records"]) or set(by)!={(c,d) for c,d,*_ in LEADS}:raise ValueError("prior scope mismatch")
        result={}
        for code,day,pub,number,url,token in LEADS:
            r=by[code,day];name=code+"-"+day+".pdf"
            if r["url"]!=url or r["file"]!=name or r["notice_number"]!=number or r["notice_date"]!=pub or any(r.get(k) is not False for k in ("official_limit_verified","first_publication_verified","fill_verified")):raise ValueError("prior identity mismatch")
            raw=z.read("p4-notice-originals/"+name)
            if hashlib.sha256(raw).hexdigest()!=r["source_sha256"]:raise ValueError("prior PDF SHA mismatch")
            result[code,day]=raw
        return result
def assess(queue,root,archive=None):
    if queue["trade_gate"]!="BLOCKED" or queue["orders"]!=[] or queue["executable_candidates"]!=[] or queue["official_limit_certified"]!=0 or queue["historical_PIT_verified"] is not False:raise ValueError("unsafe source")
    keys={(r["code"],r["day"]) for r in queue["tasks"] if r["priority"]=="P1_DIRECTIONAL"}
    if len(keys)!=23:raise ValueError("unexpected queue")
    root.mkdir(parents=True,exist_ok=True);records=[]
    pinned=load_pinned(archive) if archive is not None else None
    for code,day,pub,number,url,token in LEADS:
        if (code,day) not in keys or pub<=day:raise ValueError("wrong retrospective target")
        p=root/(code+"-"+day+".pdf")
        if pinned is not None:p.write_bytes(pinned[code,day])
        else:subprocess.run(["curl","--fail","--silent","--show-error","--location","--max-time","30","--max-filesize","5000000","--output",str(p),url],check=True)
        raw=p.read_bytes()
        if not raw.startswith(b"%PDF-") or len(raw)>5000000:raise ValueError("not PDF")
        s=subprocess.check_output(["pdftotext","-layout",str(p),"-"],timeout=30).decode("utf-8")
        s=re.sub(r"\s+","",s).replace("－","-").replace("–","-").replace("—","-")
        if not all(t in s for t in (code.split(".")[1],number,token,"涨幅偏离值")) or not any(t in s for t in ("股票交易风险提示公告","股票交易异常波动公告","股票交易异常波动暨风险提示的公告")):raise ValueError("document identity mismatch")
        if code=="sz.000525" and not all(t in s for t in ("2026-060","10月30日","11月2日")):raise ValueError("missing earlier notice reference")
        records.append(dict(code=code,day=day,notice_date=pub,notice_number=number,url=url,source_sha256=hashlib.sha256(raw).hexdigest(),file=p.name,evidence_type="LATER_NOTICE_REFERENCES_EARLIER_EVENT" if code=="sz.000525" else "RETROSPECTIVE_MULTI_DAY_ABNORMAL_MOVE_NOTICE",official_limit_verified=False,first_publication_verified=False,fill_verified=False))
    return dict(asof=queue["asof"],priority_targets=len(keys),original_notice_leads=len(records),official_limit_certified=0,historical_PIT_verified=False,execution_verified=False,trade_gate="BLOCKED",orders=[],executable_candidates=[],records=records)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("queue","root","out"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--archive",type=Path)
    a=p.parse_args();r=assess(json.loads(a.queue.read_bytes()),a.root,a.archive);a.out.write_text(json.dumps(r,indent=2)+"\n");print("P4_NOTICE_LEADS:",json.dumps(r))
