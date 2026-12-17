"""Conservative extraction of consolidated cumulative statement rows; not PIT proof."""
import re,unicodedata
from decimal import Decimal
NUM=re.compile(r"(?<![\w.,])[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?(?![\d.,])")
LABELS={"revenue":("营业收入","其中:营业收入","其中：营业收入"),"net_profit":("五、净利润","四、净利润","三、净利润","净利润"),"operating_cash_flow":("经营活动产生的现金流量净额","经营活动产生/(使用)的现金流量净额"),"assets":("资产总计",),"liabilities":("负债合计",)}
# Match the complete accounting label, including only the known explanatory suffix.
PROFIT_LABEL=re.compile(r"""净利润(?:\((?:净亏损|亏损|损失)以?[“”"‘’']?(?:[-−—–]|\(\))[”"’']?(?:号填列|列示)\))?""")
PROFIT_PREFIXES=tuple("净利润("+loss+"以"+q1+dash+q2+"号填列)" for loss in ("净亏损","亏损","损失") for q1,q2 in (("",""),("“","”"),("”","”"),('"','"'),("‘","’"),("'","'")) for dash in ("-","−","—","–","()"))
HEADINGS={"balance":"合并资产负债表","income":"合并利润表","cash":"合并现金流量表"}
def extract(text,code):
    text=unicodedata.normalize("NFKC",text)
    compact=re.sub(r"\s+","",text)
    # ICBC's pinned A-share cover uses Chinese numeral year, not a
    # different accounting period. Require the observed cover identity.
    cover=re.sub(r"\s+","",text[:5000])
    icbc=code=="sh.601398" and bool(re.search(r"证券代码[:：]601398证券简称[:：]工商银行中国工商银行股份有限公司二〇二六年第三季度报告\(A股\)",cover))
    if code[-6:] not in compact or not (icbc or any(x in compact for x in ("2026年第三季度报告","2026年三季度报告"))):raise ValueError("wrong report identity")
    lines=text.splitlines();sections={};active=None;section_titles={}
    # Only exclude the explicit year-opening adjustment appendix after all
    # three consolidated statements. A matching three-column adjustment
    # header is required; never choose the first of two competing reports.
    adjustment_title=re.compile(r"\(三\)2026年起首次执行新会计准则或准则解释等涉及调整首次执行当年年初的财务报表")
    adjustment_header=re.compile(r"项目2025年12月31日2026年1月1日调整数")
    cut=[]
    for i,line in enumerate(lines):
        if not adjustment_title.fullmatch(re.sub(r"\s+","",line)):continue
        for j in range(i+1,min(i+80,len(lines))):
            if re.sub(r"\s+","",lines[j])!="合并资产负债表":continue
            if any(adjustment_header.fullmatch(re.sub(r"\s+","",h)) for h in lines[j+1:j+8]):
                # Reject if another consolidated title intervenes.
                if not any(re.fullmatch(r"(?:合并(?:年初到报告期末)?)(?:资产负债表|利润表|现金流量表)",re.sub(r"\s+","",h)) for h in lines[i+1:j]):
                    cut.append(i)
            break
    if len(cut)==1:
        prefix=lines[:cut[0]]
        tail=lines[cut[0]:]
        # Only the observed opening-balance appendix is eligible. Do not
        # discard subsequent consolidated income/cash flow statements.
        if not any(re.fullmatch(r"(?:[一二三四五六七八九十\d]+[、.]?)?合并(?:年初到报告期末)?(?:利润表|现金流量表)",re.sub(r"\s+","",h)) for h in tail):
            lines=prefix
    def analysis_header(header_lines):
        # Explicit comparative columns, not commentary text or numeric rows.
        rates=r"(?:变动率|变动比率|变动比例|变动幅度|增减幅度|波动比例|增减率|变化率|同比增减)"
        reasons=r"(?:主要变动原因说明|变动原因说明|变动原因|主要原因|变动说明|原因分析|原因$)"
        labels=r"(?:报表项目|科目名称|主要财务指标|项目|科目|资产)"
        for i,h in enumerate(header_lines):
            for width in (1,2,3):
                parts=header_lines[i:i+width]
                if len(parts)!=width or any(re.search(r"\d[,.]\d{2}|\d%",p) for p in parts):continue
                s="".join(parts)
                if len(s)>=160 or not re.search(labels,s):continue
                if re.search(rates,s) and (re.search(reasons,s) or "变动金额" in s):return True
                # Observed percentage-only comparative tables. Require the
                # exact period pair plus explicit comparative column.
                if width==3:
                    p0,p1,p2=parts
                    if p1.startswith("项目") and ((p0=="本报告期比期初增减" and p2=="(%)" and p1=="项目2026年9月30日2026年1月1日") or (p0=="本报告期比上年同期" and p2=="增减(%)" and p1=="项目2026年1-9月2025年1-9月")):return True
                    if p0=="本报告期末比" and p2=="上年度末增减" and p1 in ("科目2026年9月30日2025年12月31日说明","科目2026年1-9月2025年1-9月说明"):return True

                # Exact split change-rate header, with explicit amount and reason.
                if width==3 and parts[0]=="变动幅" and parts[2]=="度" and "变动金额" in parts[1] and "变动原因" in parts[1]:return True
        return False
    # A management discussion can reuse all three statement titles.
    # Exclude earlier titles only when their local header explicitly has
    # both change-rate and change-reason columns and a unique formal
    # quarterly statement chapter follows.
    compact_lines=[re.sub(r"\s+","",line) for line in lines]
    chapter=[i for i,s in enumerate(compact_lines) if re.fullmatch(r"[一二三四五六七八九十]+、季度财务报表",s)]
    if len(chapter)==1:
        boundary=chapter[0]
        title_pattern=r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.]?)?合并(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)"
        earlier=[i for i,s in enumerate(compact_lines[:boundary]) if re.fullmatch(title_pattern,s)]
        later=[s for s in compact_lines[boundary+1:] if re.fullmatch(title_pattern,s)]
        if earlier and all(analysis_header(compact_lines[i+1:min(i+12,earlier[k+1] if k+1<len(earlier) else boundary)]) for k,i in enumerate(earlier)) and all(any(s.endswith(v) or s.endswith(v.replace("合并","合并年初到报告期末")) for s in later) for v in HEADINGS.values()):
            lines=lines[boundary+1:]
    # A numbered section title may precede the actual title with only
    # the exact report issuer name between them. Infer that name only
    # from an unambiguous report identity line, never arbitrary prose.
    issuers=set()
    for line in text.splitlines():
        m=re.fullmatch(r"(.{2,80}?(?:股份有限公司|有限责任公司|有限公司))2026年(?:第三季度|三季度)报告",re.sub(r"\s+","",line))
        if m:issuers.add(m.group(1))
    if len(issuers)==1:
        issuer=next(iter(issuers))
        skip=set()
        for i,line in enumerate(lines):
            s=re.sub(r"\s+","",line)
            m=re.fullmatch(r"\d+[、.](合并(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表))",s)
            if not m:continue
            title=m.group(1).replace("年初到报告期末","")
            for j in range(i+1,min(i+7,len(lines))):
                if re.sub(r"\s+","",lines[j])!=title:continue
                between=[re.sub(r"\s+","",x) for x in lines[i+1:j] if x.strip()]
                if between==[issuer]:skip.add(i)
                break
        lines=[line for i,line in enumerate(lines) if i not in skip]
    def bocom_header(section,raw,standalone=False):
        h=[re.sub(r"\s+","",x) for x in raw[:16] if x.strip()]
        unit="(除特别注明外,金额单位为人民币百万元)"
        years="2026年2025年2026年2025年"
        period="2026年1月1日至9月30日止期间"
        if section=="balance":
            expected=["2026年9月30日",unit,"本集团本行",years,"9月30日12月31日9月30日12月31日"]
        elif section=="income":
            expected=[period,unit,"本行" if standalone else "本集团","7月1日至9月30日止3个月期间1月1日至9月30日止9个月期间",years]
        else:
            expected=[period,unit,"本集团本行","2026年1月1日至2025年1月1日至2026年1月1日至2025年1月1日至","9月30日止期间"*4]
        return h[:len(expected)]==expected
    def abc_header(section,raw):
        h=[re.sub(r"\s+","",x) for x in raw[:16] if x.strip()]
        unit="(除另有注明外,金额单位均为人民币百万元)"
        years="2026年2025年2026年2025年"
        period="2026年1月1日至9月30日止期间"
        if section=="balance":
            expected=["2026年9月30日",unit,"本集团本行",years,"9月30日12月31日9月30日12月31日"]
        elif section=="income":
            expected=[period,unit,"截至9月30日止3个月截至9月30日止9个月",years]
        else:
            expected=[period,unit,"本集团本行","截至9月30日止9个月"*2,years]
        return h[:len(expected)]==expected
    def china_life_header(section, raw):
        h=[re.sub(r"\s+","",x) for x in raw[:15] if x.strip()]
        unit="(除特别注明外,金额单位为人民币百万元)"
        period="2026年9月30日2025年12月31日" if section=="balance" else "2026年1-9月2025年1-9月"
        owners="本集团本集团本公司本公司"
        allowed=("资产","负债及股东权益") if section=="balance" else ("项目",)
        return bool(h and h[0]==unit and (
            h[1:3]==["项目"+period*2,owners] and section=="income"
            or len(h)>=4 and h[1]==period*2 and h[2] in allowed and h[3]==owners))
    # Exact original statement headers for PSBC, CQRC and Xi'an banks.
    # Validate every continuation and bank-only boundary before accepting rows.
    def new_bank_header(section, raw, standalone=False, continuation=False):
        h=[re.sub(r"\s+","",x) for x in raw[:16] if x.strip()]
        years="2026年2025年2026年2025年"
        if code=="sh.601658":
            unit="(除特别注明外,金额单位均为人民币百万元)"
            if section=="balance":
                expected=["2026年9月30日",unit,"合并银行",years,"9月30日12月31日9月30日12月31日","(未经审计)(经审计)"*2]
            else:
                owners=("银行银行" if standalone else "合并合并") if section=="income" else "合并银行"
                expected=["截至2026年9月30日止9个月期间",unit,owners,years,("7-9月"*2+"1-9月"*2) if section=="income" else "1-9月"*4,"(未经审计)"*4]
        elif code=="sh.601963":
            unit="(除另有注明外,所有金额均以人民币千元列示)"
            if section=="balance":
                expected=["2026年9月30日",unit,("负债:" if continuation else "资产:")+"2026年2025年","9月30日12月31日","(未经审计)(经审计)"]
            else:
                expected=["2026年1月1日至9月30日期间",unit,"截至9月30日止九个月","2026年2025年","(未经审计)(未经审计)"]
        else:
            if section=="balance":
                expected=["2026年9月30日人民币千元",("负债" if continuation else "资产")+"本集团本行",years,"9月30日12月31日9月30日12月31日","未经审计经审计"*2]
            else:
                expected=["截至2026年9月30日止九个月期间人民币千元","本集团本行","截至9月30日止九个月期间"*2,years,"未经审计"*4]
        return h[:len(expected)]==expected
    for i,line in enumerate(lines):
        s=re.sub(r"\s+","",line)
        if code in ("sh.601658","sh.601963","sh.600928"):
            prefix="合并及银行" if code=="sh.601658" else "合并及公司" if code=="sh.600928" else "合并"
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(("合并" if code=="sh.601658" and k=="income" else prefix)+v[2:]+r"(?:\(续\))?",s)),None)
            standalone=next((k for k,v in HEADINGS.items() if re.fullmatch("银行"+v[2:]+r"(?:\(续\))?",s)),None) if code!="sh.600928" else None
            if dual or standalone:
                cont=s.endswith("(续)")
                if not new_bank_header(dual or standalone,lines[i+1:i+17],bool(standalone),cont):
                    raise ValueError("unverified bank statement header")
                if standalone:
                    if standalone not in sections or active not in (standalone,None) or (cont and active is not None):
                        raise ValueError("unverified bank standalone boundary")
                    active=None
                    continue
                if cont:
                    if active!=dual or dual not in sections:raise ValueError("unverified bank continuation")
                    continue
        # Pinned Ping An Bank original labels separate statements without
        # a parent-company prefix. Require the observed issuer, date,
        # currency and exact period columns, not the bare title alone.
        separate={
            "balance":("资产负债表","2026年9月30日",r"资产2026年9月30日2025年12月31日"),
            "income":("利润表","2026年1-9月",r"项目2026年7[-—–]9月2025年7[-—–]9月2026年1[-—–]9月2025年1[-—–]9月"),
            "cash":("现金流量表","2026年1-9月",r"项目2026年1[-—–]9月2025年1[-—–]9月"),
        }.get(active)
        if code=="sz.000001" and separate and s==separate[0]:
            before=[re.sub(r"\s+","",x) for x in lines[max(0,i-3):i] if x.strip()]
            after=[re.sub(r"\s+","",x) for x in lines[i+1:i+7] if x.strip()]
            if (before and before[-1]=="平安银行股份有限公司"
                and len(after)>=3 and after[0]==separate[1]
                and after[1] in ("货币单位:人民币百万元","货币单位：人民币百万元")
                and re.fullmatch(separate[2],after[2])):
                active=None
                continue
        # Ningbo Bank: pinned Q3 original places the standalone income
        # statement after the consolidated one, with identical period columns.
        if code=="sz.002142" and active=="income" and s=="利润表":
            before=[re.sub(r"\s+","",x) for x in lines[max(0,i-4):i] if x.strip()]
            after=[re.sub(r"\s+","",x) for x in lines[i+1:i+5] if x.strip()]
            if (before and before[-1]=="宁波银行股份有限公司2026年第三季度财务报表"
                and len(after)>=2
                and after[0]=="编制单位:宁波银行股份有限公司(未经审计)金额单位:人民币百万元"
                and after[1]=="项目2026年7-9月2025年7-9月2026年1-9月2025年1-9月"):
                active=None
                continue
        heading=next((k for k,v in HEADINGS.items() if re.fullmatch(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?"+(v if k=="balance" else v.replace("合并","合并(?:年初到报告期末)?")),s)),None)
        # Exact CAS-qualified ICBC statement headings and continuations.
        if icbc:
            qualified=next((k for k,v in HEADINGS.items() if re.fullmatch(v+r"[-–—]按中国会计准则编制(?:\(续\))?",s)),None)
            if qualified:
                if s.endswith("(续)"):
                    if active!=qualified or qualified not in sections:raise ValueError("unverified ICBC continuation")
                    continue
                heading=qualified
            if re.fullmatch(r"(?:本行|银行|母公司)(?:资产负债表|利润表|现金流量表)[-–—]按中国会计准则编制(?:\(续\))?",s):
                active=None
                continue
        # Exact dated consolidated headings observed in the 2026 Q3
        # originals. Do not accept quarterly-only or mixed company tables.
        dated=next((k for k,v in HEADINGS.items() if re.fullmatch(r"(?:\([一二三四五六七八九十]+\))?"+("截至2026年9月30日和2025年12月31日的" if k=="balance" else "2026年1-9月和2025年1-9月的")+v,s)),None)
        if dated:heading=dated
        # Pinned CITIC Bank and Bank of Zhengzhou use repeated statement
        # names, not the shorter "合并及银行" heading. Validate each page
        # independently before canonicalizing its heading.
        if code in ("sh.601998","sz.002936"):
            connector="及" if code=="sh.601998" else "和"
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(v+connector+v[2:]+r"(?:\(续\))?",s)),None)
            if dual:
                h=[re.sub(r"\s+","",x) for x in lines[i+1:i+16] if x.strip()]
                years="2026年2025年2026年2025年"
                if dual=="balance":
                    expected=["本集团本行",years,"9月30日12月31日9月30日12月31日"]
                    verified=bool(h) and h[0]=="2026年9月30日"
                    quarter=False
                elif code=="sh.601998":
                    quarter=bool(h) and h[0]=="截至2026年9月30日止3个月期间"
                    expected=["本集团本行",years,("7-9月" if quarter else "1-9月")*4]
                    verified=bool(h) and (quarter or h[0]=="截至2026年9月30日止9个月期间")
                else:
                    quarter=bool(h) and h[0]=="2026年7-9月3个月期间"
                    month="7" if quarter else "1"
                    expected=["本集团本行",f"自2026年{month}月自2025年{month}月自2026年{month}月自2025年{month}月","1日至2026年1日至2025年1日至2026年1日至2025年","9月30日止"*4,("3个月期间" if quarter else "9个月期间")*4]
                    verified=bool(h) and (quarter or h[0]=="截至2026年9月30日止9个月期间")
                if not verified or not any(h[j:j+len(expected)]==expected for j in range(len(h)-len(expected)+1)):
                    raise ValueError("unverified mixed statement columns")
                if quarter:
                    if dual!="income" or dual not in sections:raise ValueError("unverified quarter boundary")
                    active=None
                    continue
                if s.endswith("(续)"):
                    if active!=dual or dual not in sections:raise ValueError("unverified mixed continuation")
                    continue
                heading=dual
                s="合并及银行"+HEADINGS[dual][2:]
        # Bank of Communications: explicitly verified group/bank columns,
        # including each continuation and the standalone income boundary.
        if code=="sh.601328":
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(
                (v if k=="income" else v+"和"+v[2:])+r"(?:\(续\))?",s)),None)
            standalone=bool(re.fullmatch(r"利润表(?:\(续\))?",s))
            if dual or standalone:
                before=[re.sub(r"\s+","",x) for x in lines[max(0,i-4):i] if x.strip()]
                if not before or before[-1]!="交通银行股份有限公司" or not bocom_header(dual or "income",lines[i+1:i+17],standalone):
                    raise ValueError("unverified BOCOM statement header")
                if standalone:
                    if "income" not in sections or active not in ("income",None):
                        raise ValueError("unverified BOCOM standalone boundary")
                    active=None
                    continue
                if s.endswith("(续)"):
                    if active!=dual or dual not in sections:raise ValueError("unverified BOCOM continuation")
                    continue
                heading=dual
                if dual!="income":s="合并及银行"+HEADINGS[dual][2:]
        # New China Life: dated mixed statements with the continuation
        # marker on a separate line. Require the exact ownership/date
        # sequence on every page, including the continuation.
        if code=="sh.601336":
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(("2026年9月30日" if k=="balance" else "截至2026年9月30日止9个月期间")+"合并及公司"+v[2:]+r"\(未经审计\)",s)),None)
            if dual:
                h=[re.sub(r"\s+","",x) for x in lines[i+1:i+15] if x.strip()]
                continuation=bool(h) and h[0]=="(续)"
                expected=["2026年2025年2026年2025年",("负债及股东权益" if continuation else "")+"9月30日12月31日9月30日12月31日","合并合并公司公司"] if dual=="balance" else ["截至2026年截至2025年截至2026年截至2025年","9月30日止"*4,"9个月期间"*4,"合并合并公司公司"]
                if not any(h[j:j+len(expected)]==expected for j in range(len(h)-len(expected)+1)):
                    raise ValueError("unverified mixed statement columns")
                if continuation:
                    if active!=dual or dual not in sections:raise ValueError("unverified mixed continuation")
                    continue
                heading=dual
                s="合并及公司"+HEADINGS[dual][2:]
        # China Life's dated original explicitly labels all four group/company
        # columns even though the title omits 合并. Validate every page.
        if code=="sh.601628":
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(
                ("2026年9月30日" if k=="balance" else "2026年三季度")+v[2:]+r"\(未经审计\)(?:\(续\))?",s)),None)
            if dual:
                if not china_life_header(dual,lines[i+1:i+16]):
                    raise ValueError("unverified mixed statement columns")
                if s.endswith("(续)"):
                    if active!=dual or dual not in sections or not section_titles[dual].startswith("合并及"):
                        raise ValueError("unverified mixed continuation")
                    continue
                heading=dual
                s="合并及公司"+HEADINGS[dual][2:]
        # ABC report uses mixed balance/cash pages and separate income.
        # Verify every observed page, particularly each continuation.
        if code=="sh.601288":
            dual=next((k for k,v in HEADINGS.items() if re.fullmatch(
                (v if k=="income" else "合并及银行"+v[2:])+r"(?:\(续\))?",s)),None)
            bank=bool(re.fullmatch(r"银行利润表(?:\(续\))?",s))
            if dual or bank:
                before=[re.sub(r"\s+","",x) for x in lines[max(0,i-4):i] if x.strip()]
                if not before or before[-1]!="中国农业银行股份有限公司" or not abc_header(dual or "income",lines[i+1:i+17]):
                    raise ValueError("unverified ABC bank income boundary" if bank else "unverified ABC statement header")
                if bank:
                    if "income" not in sections or active not in ("income",None) or (s.endswith("(续)") and active is not None):
                        raise ValueError("unverified ABC bank income boundary")
                    active=None
                    continue
                if s.endswith("(续)"):
                    if active!=dual or dual not in sections:raise ValueError("unverified ABC continuation")
                    continue
                heading=dual
        # CMB's balance continuation is explicitly scoped to the same
        # reporting dates and currency; a bank-only title cannot extend it.
        if code=="sh.600036" and s=="未经审计合并资产负债表(续)":
            h=[re.sub(r"\s+","",x) for x in lines[i+1:i+10] if x.strip()]
            if (active!="balance" or section_titles.get("balance")!="未经审计合并资产负债表"
                or h[:3]!=["(除特别注明外,货币单位均以人民币百万元列示)",
                           "项目2026年9月30日2025年12月31日","负债"]):
                raise ValueError("unverified CMB balance continuation")
            continue
        # Explicit mixed group/company titles require a verified four-column
        # ownership and date header before any values may be extracted.
        mixed=next((k for k,v in HEADINGS.items() if re.fullmatch(
            r"合并及(?:银行|公司|母公司)"+v[2:]+r"(?:\(未经审计\))?(?:\(续\))?",s)),None)
        if mixed:
            if s.endswith("(续)"):
                if active!=mixed or mixed not in sections or not section_titles[mixed].startswith("合并及"):
                    raise ValueError("unverified mixed continuation")
                continue
            heading=mixed
        # Observed standalone consolidated titles with explicit audit
        # qualifiers or cumulative periods. Do not accept mixed group/bank
        # tables, bare titles, continuation pages, or quarterly-only titles.
        # Exact Shenzhen inline-unit title from the pinned 000822 report.
        # Preserve the unit as header evidence rather than deleting it.
        inline=next((k for k,v in HEADINGS.items() if re.fullmatch(r"\d+[.、]合并年初到报告期末"+v[2:]+r"单位:元",s)),None) if code=="sz.000822" else None
        if inline and inline in ("income","cash"):
            if inline in sections:raise ValueError("duplicate consolidated section")
            active=inline;sections[active]=["单位:元"];section_titles[active]="合并年初到报告期末"+HEADINGS[inline][2:]
            continue
        if not heading:
            for k,v in HEADINGS.items():
                numbered=r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?"
                if re.fullmatch(numbered+r"(?:未经审计"+v+"|"+v+r"\(未经审计\))",s):
                    heading=k
                    break
                if k=="income" and re.fullmatch(numbered+v+r"\(年初至本季度\)",s):
                    heading=k
                    break
                if k in ("income","cash") and re.fullmatch(numbered+v+r"2026年1[-—–]9月",s):
                    heading=k
                    break
        # Explicit standalone unaudited statements end consolidated scope.
        if active and re.fullmatch(r"未经审计(?:资产负债表|利润表|现金流量表)",s):
            active=None
            continue
        if active and re.fullmatch(r"(?:\([一二三四五六七八九十]+\))?(?:截至2026年9月30日和2025年12月31日的|2026年1-9月和2025年1-9月的)母公司(?:资产负债表|利润表|现金流量表)",s):
            active=None
            continue
        if heading:
            if heading in sections:
                # A consecutive duplicate title with only whitespace between
                # contains no statement evidence. Never discard a populated
                # section or merge across another statement boundary.
                if active!=heading or any(x.strip() for x in sections[heading]):
                    raise ValueError("duplicate consolidated section")
            active=heading;sections[active]=[];section_titles[active]=s;continue
        if re.fullmatch(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?母公司(?:年初到报告期末)?(?:资产负债表|利润表|现金流量表)",s):active=None
        # ICBC non-consolidated statements may have bare titles. Require
        # the exact CAS-qualified heading and observed issuer immediately
        # above, plus an explicit reporting period below.
        if icbc and re.fullmatch(r"(?:公司)?(?:资产负债表|利润表|现金流量表)[-–—]按中国会计准则编制(?:\(续\))?",s):
            before=[re.sub(r"\s+","",x) for x in lines[max(0,i-3):i] if x.strip()]
            after=[re.sub(r"\s+","",x) for x in lines[i+1:i+5] if x.strip()]
            if before and before[-1]=="中国工商银行股份有限公司" and after and after[0] in ("2026年9月30日","截至2026年9月30日止九个月期间"):
                active=None
                continue
        if active:sections[active].append(line)
    if set(sections)!=set(HEADINGS):raise ValueError("missing consolidated section")
    def row(section,key,n):
        src=sections[section]
        # Explicit statement units only; normalize to CNY without guessing.
        header="".join(re.sub(r"\s+","",x) for x in src[:15])
        units=re.findall(r"单位[:：](?:人民币)?(亿元|百万元|万元|千元|百元|元)",header)
        # Exact currency declarations observed in the verified originals.
        # Keep the header scope and reject conflicting declarations.
        unit_names=r"(亿元|百万元|万元|千元|百元|元)"
        for line in src[:15]:
            h=re.sub(r"\s+","",line)
            units.extend(re.findall(
                r"\(除(?:特别|另有)注明外,(?:(?:金额单位均?为|货币单位均以|所有金额均以|以)人民币"
                +unit_names+r"(?:列示)?|金额单位均?为人民币"+unit_names+r")\)",h
            ))
        # The alternation above can produce tuple captures; only retain the
        # explicitly matched denomination, never infer from numeric size.
        units=[next(x for x in u if x) if isinstance(u,tuple) else u for u in units]
        units.extend(re.findall(r"单位[:：]\(人民币\)"+unit_names,header))
        if code=="sh.601998":
            units.extend(re.findall(r"\(金额单位为人民币(百万元)\)",header))
        if code=="sh.600928":
            if not new_bank_header(section,src):
                raise ValueError("unverified statement unit")
            units.append("千元")
        # These two original cash statements declare units immediately
        # after the closing cash balance rather than in the header.
        if code in ("sh.603207","sz.000153") and section=="cash":
            hs=[re.sub(r"\s+","",x) for x in src[:15] if x.strip()]
            expected=["2026年1—9月","编制单位:上海小方制药股份有限公司","2026年前三季度2025年前三季度","项目","(1-9月)(1-9月)"] if code=="sh.603207" else ["项目本期发生额上期发生额","一、经营活动产生的现金流量:"]
            footer="单位:元币种:人民币审计类型:未经审计" if code=="sh.603207" else "单位:元"
            nonblank=[x for x in src if x.strip()]
            declarations=[(i,re.sub(r"\s+","",x)) for i,x in enumerate(nonblank) if re.search(r"(?<!编制)单位[:：]",x)]
            if (hs[:len(expected)]!=expected or len(declarations)!=1
                or declarations[0][1]!=footer or declarations[0][0]<1
                or not re.fullmatch(r"六、期末现金及现金等价物余额\s*[\d,]+\.\d{2}\s+[\d,]+\.\d{2}",nonblank[declarations[0][0]-1].strip())):
                raise ValueError("unverified statement unit")
            units.append("元")
        if not units or len(set(units))!=1:raise ValueError("unverified statement unit")
        scale=Decimal({"亿元":100000000,"百万元":1000000,"万元":10000,"千元":1000,"百元":100,"元":1}[units[0]])
        # Observed bank income statements list quarterly current/prior,
        # then cumulative current/prior. Require the exact four-period
        # header, never infer column order from the number of amounts.
        four_periods = section == "income" and any(
            re.fullmatch(r"(?:项目)?2026年7[-—–]9月2025年7[-—–]9月2026年1[-—–]9月2025年1[-—–]9月",
                         re.sub(r"\s+","",line))
            for line in src[:10])
        # Exact multi-line Nanjing Bank header, observed in the pinned
        # Q3 original. The two cumulative columns follow the quarter pair.
        compact_header=[re.sub(r"\s+","",line) for line in src[:10] if line.strip()]
        split_header=[
            "年初至报告期上年年初至报告期",
            "本期金额上期金额",
            "项目(7-9月)(7-9月)",
            "期末金额期末金额",
            "(1-9月)(1-9月)",
        ]
        if section=="income" and any(
            compact_header[i:i+len(split_header)]==split_header
            for i in range(len(compact_header)-len(split_header)+1)):
            four_periods=True
        # Explicit split four-period headers from verified Q3 originals.
        # Normalize the period order only, never infer it from amounts.
        period_pair=None
        if section=="income":
            ph=[re.sub(r"\s+","",x).replace("—","-").replace("–","-") for x in src[:15] if x.strip()]
            patterns=[
                (["截至9月30日止3个月截至9月30日止9个月","2026年2025年2026年2025年"],(2,3)),
                (["截至9月30日止截至9月30日止","项目1-9月期间7-9月期间","2026年2025年2026年2025年"],(0,1)),
                (["合并合并","2026年2025年2026年2025年","7-9月7-9月1-9月1-9月"],(2,3)),
                (["本期金额上期金额","项目","7-9月1-9月7-9月1-9月"],(1,3)),
            ]
            if code=="sh.601328" and bocom_header("income",src):
                patterns.append((["本集团","7月1日至9月30日止3个月期间1月1日至9月30日止9个月期间","2026年2025年2026年2025年"],(2,3)))
            if icbc:
                patterns.append((["2026年2026年2025年2025年","7至9月1至9月7至9月1至9月"],(1,3)))
            found={pair for header,pair in patterns if any(ph[i:i+len(header)]==header for i in range(len(ph)-len(header)+1))}
            if len(found)>1 or (four_periods and found and found!={(2,3)}):
                raise ValueError("conflicting income period headers")
            if found:period_pair=next(iter(found))
        mixed_layout=section_titles.get(section,"").startswith("合并及")
        group_pair=False
        mixed_pair=(0,1)
        mixed_width=4
        if mixed_layout:
            # Limit recognition to the observed ownership and period pairs.
            hs=[re.sub(r"\s+","",x).replace("—","-").replace("–","-") for x in src[:15] if x.strip()]
            owners=any(re.fullmatch(r"(?:本集团|集团)(?:本银行|本行|本公司|公司|母公司)|合并合并公司公司",x) for x in hs)
            period=r"2026年9月30日2025年12月31日" if section=="balance" else r"2026年1-9月2025年1-9月"
            dates=any(re.fullmatch(r"(?:项目|资产)?"+period+period,x) for x in hs)
            # Exact split year/date layouts observed in the bank originals.
            # Match adjacent ownership/year/date rows, not numeric values.
            years=r"(?:项目)?2026年2025年2026年2025年"
            balance_dates=r"9月30日12月31日9月30日12月31日"
            cumulative_dates=r"(?:项目)?(?:1-9月){4}"
            owner_pattern=r"(?:本集团|集团)(?:本银行|本行)"
            if code in ("sh.600016","sh.601166","sh.601169","sh.601916","sh.601939","sh.601988"):
                if code=="sh.601988":owner_pattern=r"中国银行集团中国银行"
                for j,h in enumerate(hs):
                    if not re.fullmatch(owner_pattern,h):continue
                    tail=hs[j+1:j+6]
                    if section=="balance" and len(tail)>=2 and re.fullmatch(years,tail[0]) and re.fullmatch(balance_dates,tail[1]):
                        dates=True;owners=True
                    if section!="balance":
                        direct=any(re.fullmatch(years,x) and k+1<len(tail) and re.fullmatch(cumulative_dates,tail[k+1]) for k,x in enumerate(tail))
                        nine_month=r"截至9月30日止(?:9|九)个月(?:期间)?"
                        reverse=len(tail)>=2 and re.fullmatch(nine_month+nine_month,tail[0]) and re.fullmatch(years,tail[1])
                        explicit=any(re.fullmatch(r"2026年1-9月|截至2026年9月30日止(?:9|九)个月(?:期间)?",x) for x in hs[:j])
                        # The title-level period is corroborated by the
                        # explicit four year columns and group ownership.
                        scoped=explicit and bool(tail) and re.fullmatch(years,tail[0]) and not any(re.search(r"7[-至]9月|三个月|3个月",x) for x in tail[:2])
                        if direct or reverse or scoped:
                            dates=True;owners=True
            # Bank of China explicitly lists eight income columns:
            # group quarter pair, group cumulative pair, then bank pairs.
            if code=="sh.601988" and section=="income":
                expected=["中国银行集团中国银行","2026年2025年2026年2025年2026年2025年2026年2025年","7-9月7-9月1-9月1-9月7-9月7-9月1-9月1-9月"]
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
                    mixed_pair=(2,3)
                    mixed_width=8
            # Lanzhou Bank groups ownership within each explicit period.
            if code=="sz.001227":
                ownership=r"(?:项目)?本集团本行本集团本行"
                period_header=r"期末余额上期期末余额" if section=="balance" else r"2026年1-9月2025年1-9月"
                if any(re.fullmatch(period_header,hs[j]) and j+1<len(hs) and re.fullmatch(ownership,hs[j+1]) for j in range(len(hs))):
                    owners=dates=True
                    mixed_pair=(0,2)
            # Midea cash-flow header splits the final two month suffixes
            # across lines. Require the exact observed order and owner row.
            if code=="sz.000333" and section=="cash":
                expected=["2026年1-92025年1-9","2026年1-9月2025年1-9月","项目月月","合并合并公司公司"]
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
            # Zheshang: explicitly paired cumulative periods over two lines.
            if code=="sh.601916" and section in ("income","cash"):
                expected=["本集团本行","自1月1日至自1月1日至","9月30日止期间9月30日止期间","2026年2025年2026年2025年"]
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
            # CCB: group cumulative pair precedes group quarter pair;
            # the bank-only columns repeat both periods.
            if code=="sh.601939" and section=="income":
                expected=["本集团本行","截至自7月1日截至自7月1日","9月30日止九个月至9月30日止三个月9月30日止九个月至9月30日止三个月","2026年2025年2026年2025年2026年2025年2026年2025年"]
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
                    mixed_pair=(0,1)
                    mixed_width=8
            if code in ("sh.601998","sz.002936"):
                expected=["本集团本行","2026年2025年2026年2025年","9月30日12月31日9月30日12月31日"] if section=="balance" else (["本集团本行","2026年2025年2026年2025年","1-9月"*4] if code=="sh.601998" else ["本集团本行","自2026年1月自2025年1月自2026年1月自2025年1月","1日至2026年1日至2025年1日至2026年1日至2025年","9月30日止"*4,"9个月期间"*4])
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
            if code=="sh.601336":
                expected=["2026年2025年2026年2025年","9月30日12月31日9月30日12月31日","合并合并公司公司"] if section=="balance" else ["截至2026年截至2025年截至2026年截至2025年","9月30日止"*4,"9个月期间"*4,"合并合并公司公司"]
                if any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
            # Ningbo Bank's original balance and cash statements explicitly
            # group the first two columns under 合并 and the last two under 银行.
            if code=="sz.002142" and section in ("balance","cash"):
                expected=["合并银行","项目",period+period]
                issuer="编制单位:宁波银行股份有限公司(未经审计)金额单位:人民币百万元"
                if hs and hs[0]==issuer and any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1)):
                    owners=dates=True
            if code=="sh.601628":
                owners=dates=china_life_header(section,src)
            if code=="sh.601328":
                owners=dates=bocom_header(section,src)
            if code=="sh.601288":
                owners=dates=abc_header(section,src)
            if code in ("sh.601658","sh.600928"):
                owners=dates=new_bank_header(section,src)
            group_pair=owners and dates
            if not group_pair or four_periods or period_pair is not None:
                raise ValueError("unverified mixed statement columns")
        def exact_amount_row(raw,label,width):
            # Full-row tokens only, with signed accounting parentheses.
            tok=r"(?:\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)|[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)"
            m=re.fullmatch(r"\s*"+re.escape(label)+r"\s{2,}"+r"\s{2,}".join(["("+tok+")"]*width)+r"\s*",raw)
            if not m:return None
            return tuple(Decimal((("-"+v[1:-1]) if v.startswith("(") else v).replace(",","").replace("−","-")) for v in m.groups())
        if code=="sh.601658" and key=="revenue":
            if not new_bank_header("income",src) or period_pair!=(2,3) or scale!=Decimal(1000000):
                raise ValueError("ambiguous/missing row revenue")
            blocks=[re.sub(r"\s+","",x) for x in src]
            starts=[i for i,x in enumerate(blocks) if x=="一、营业收入"]
            ends=[i for i,x in enumerate(blocks) if x=="二、营业支出"]
            if len(starts)!=1 or len(ends)!=1 or starts[0]>=ends[0]:raise ValueError("ambiguous/missing row revenue")
            area=src[starts[0]+1:ends[0]]
            def unique(label):
                rows=[exact_amount_row(x,label,4) for x in area if re.match(r"^\s*"+re.escape(label)+r"(?=\s)",x)]
                if len(rows)!=1 or rows[0] is None:raise ValueError("ambiguous/missing row revenue")
                return rows[0]
            interest,expense,net,fees,feeexpense,netfees,investment,fair,fx,other,total=map(unique,("利息收入","利息支出","利息净收入","手续费及佣金收入","手续费及佣金支出","手续费及佣金净收入","投资收益/(损失)","公允价值变动收益/(损失)","汇兑收益/(损失)","其他业务收入","小计"))
            if net!=tuple(map(sum,zip(interest,expense))) or netfees!=tuple(map(sum,zip(fees,feeexpense))) or total!=tuple(map(sum,zip(net,netfees,investment,fair,fx,other))):
                raise ValueError("ambiguous/missing row revenue")
            return [format(total[j]*scale,".2f") for j in (2,3)]
        if code in ("sh.603207","sz.000153") and key=="operating_cash_flow":
            # Footer scope is corroborated by both signed operating cash
            # subtotals, and the unique net must precede investing activity.
            labels=("经营活动现金流入小计","经营活动现金流出小计","经营活动产生的现金流量净额")
            found=[(j,lab,exact_amount_row(x,lab,2)) for j,x in enumerate(src) for lab in labels if re.match(r"^\s*"+lab+r"(?=\s)",x)]
            if [v[1] for v in found]!=list(labels) or any(v[2] is None for v in found):
                raise ValueError("ambiguous/missing row operating_cash_flow")
            a,b,c=[v[2] for v in found]
            if min(a+b)<0 or c!=tuple(x-y for x,y in zip(a,b)) or any(re.match(r"^\s*二、投资活动",x) for x in src[:found[-1][0]]):
                raise ValueError("ambiguous/missing row operating_cash_flow")
            return [format(v*scale,".2f") for v in c]
        if code=="sh.600928" and key=="operating_cash_flow":
            def unique(lab):
                vals=[exact_amount_row(x,lab,4) for x in src if re.match(r"^\s*"+re.escape(lab)+r"(?=\s)",x)]
                if len(vals)!=1 or vals[0] is None:raise ValueError("ambiguous/missing row operating_cash_flow")
                return vals[0]
            ins=unique("经营活动现金流入小计");outs=unique("经营活动现金流出小计")
            positions=[i for i,x in enumerate(src) if re.sub(r"\s+","",x)=="经营活动产生/(使用)的现金流量净"]
            if len(positions)!=1 or positions[0]+1>=len(src):raise ValueError("ambiguous/missing row operating_cash_flow")
            net=exact_amount_row(src[positions[0]+1],"额",4)
            if net is None or min(ins)<0 or max(outs)>0 or net!=tuple(map(sum,zip(ins,outs))):
                raise ValueError("ambiguous/missing row operating_cash_flow")
            return [format(v*scale,".2f") for v in net[:2]]
        # Q3 originals with line-wrapped net profit labels. Read signed
        # values from the document, not a hard-coded issuer amount table.
        # Require both accounting identities and the repeated continuing
        # profit pair, plus exact labels/period order and row boundaries.
        split_issuers={
            "sh.600029":("中国南方航空股份有限公司","百万元"),
            "sh.600217":("中再资源环境股份有限公司","元"),
            "sh.601798":("甘肃蓝科石化高新装备股份有限公司","元"),
        }
        if section=="income" and key=="net_profit" and code in split_issuers:
            issuer,unit=split_issuers[code]
            compact=lambda x:re.sub(r"\s+","",x)
            start_label="五、净利润(净亏损以“-”号填"
            starts=[i for i,x in enumerate(src) if compact(x).startswith(start_label)]
            # Leave existing complete-row extraction unchanged, but never
            # let a malformed split row fall through to a looser heuristic.
            if any(not compact(src[i]).startswith(start_label+"列)") for i in starts):
                def fail():
                    raise ValueError("ambiguous/missing row net_profit")
                hs=[compact(x) for x in src[:15] if x.strip()]
                expected=["2026年1—9月","编制单位:"+issuer,
                          "单位:"+unit+"币种:人民币审计类型:未经审计",
                          "2026年前三季度2025年前三季度","项目","(1-9月)(1-9月)"]
                if mixed_layout or period_pair is not None or four_periods or hs[:6]!=expected:
                    fail()
                # A single consecutive block, bounded by total profit and
                # other comprehensive income. Do not scan across sections.
                raw=[x for x in src if x.strip()]
                total_start="四、利润总额(亏损总额以“-”"
                total_idx=[i for i,x in enumerate(raw) if compact(x).startswith(total_start)]
                net_idx=[i for i,x in enumerate(raw) if compact(x).startswith("五、净利润")]
                owner_idx=[i for i,x in enumerate(raw) if compact(x)=="(二)按所有权归属分类"]
                tax_idx=[i for i,x in enumerate(raw) if compact(x).startswith("减:所得税费用")]
                if not all(len(v)==1 for v in (total_idx,net_idx,owner_idx,tax_idx)):
                    fail()
                a=total_idx[0]
                ends=[i for i in range(a+1,min(a+30,len(raw))) if compact(raw[i]).startswith("六、其他综合收益的税后净额")]
                if len(ends)!=1:
                    fail()
                block=raw[a:ends[0]]
                # Exactly one observed page header interruption is permitted
                # for CSA; consume it only between the net row and suffix.
                if code=="sh.600029":
                    break_idx=[i for i,x in enumerate(block) if re.fullmatch(r"\d+/\d+",compact(x))]
                    if len(break_idx)==1:
                        j=break_idx[0]
                        if (j!=4 or j+2>=len(block) or compact(block[j+1])!=issuer+"2026年第三季度报告"
                            or compact(block[j+2])!="列)"):
                            fail()
                        del block[j:j+2]
                    elif break_idx:
                        fail()
                # Full matching of labels and numeric-only lines. Decimal
                # values retain signs. For the vertically split cases, the
                # prior column is on the label line and current is below;
                # the continuing/ownership pairs must independently agree.
                def values(line,label,width):
                    result=exact_amount_row(line,label,width) if label else exact_amount_row("金额  "+line.strip(),"金额",width)
                    if result is None:
                        fail()
                    return result
                def label(line,expected):
                    if compact(line)!=expected:
                        fail()
                try:
                    if code=="sh.600029":
                        if len(block)!=15:
                            fail()
                        total=values(block[0],total_start,2)
                        label(block[1],"号填列)")
                        tax=values(block[2],"减:所得税费用",2)
                        net=values(block[3],start_label,2)
                        label(block[4],"列)")
                        label(block[5],"(一)按经营持续性分类")
                        continued=values(block[6],"1.持续经营净利润(净亏",2)
                        label(block[7],"损以“-”号填列)")
                        label(block[8],"2.终止经营净利润(净亏")
                        label(block[9],"损以“-”号填列)")
                        label(block[10],"(二)按所有权归属分类")
                        owner=values(block[11],"1.归属于母公司股东的净",2)
                        label(block[12],"利润(净亏损以“-”号填列)")
                        minority=values(block[13],"2.少数股东损益(净亏损",2)
                        label(block[14],"以“-”号填列)")
                    else:
                        # 中再 has a two-column total value row below its
                        # label, while 蓝科's prior/current columns split.
                        total_prefix=total_start+"号"
                        if code=="sh.600217":
                            label(block[0],total_prefix)
                            total=values(block[1],"",2)
                        else:
                            prior=values(block[0],total_prefix,1)[0]
                            total=(values(block[1],"",1)[0],prior)
                        label(block[2],"填列)")
                        tax=values(block[3],"减:所得税费用",2)
                        prior=values(block[4],start_label,1)[0]
                        net=(values(block[5],"",1)[0],prior)
                        label(block[6],"列)")
                        label(block[7],"(一)按经营持续性分类")
                        label(block[8],"1.持续经营净利润(净亏损")
                        continued=values(block[9],"",2)
                        label(block[10],"以“-”号填列)")
                        label(block[11],"2.终止经营净利润(净亏损")
                        label(block[12],"以“-”号填列)")
                        label(block[13],"(二)按所有权归属分类")
                        label(block[14],"1.归属于母公司股东的净利")
                        owner=values(block[15],"",2)
                        label(block[16],"润(净亏损以“-”号填列)")
                        label(block[17],"2.少数股东损益(净亏损以")
                        minority=values(block[18],"",2)
                        label(block[19],"“-”号填列)")
                        if len(block)!=20:
                            fail()
                except IndexError:
                    fail()
                if (net!=continued or net!=tuple(a-b for a,b in zip(total,tax))
                    or net!=tuple(a+b for a,b in zip(owner,minority))):
                    fail()
                return [format(v*scale,".2f") for v in net]
        # Five additional Q3 split-label layouts. The original layout
        # determines the row structure; the numbers must come from the
        # statement and reconcile in both cumulative periods.
        wrapped_profit={
            "sh.603055":("浙江台华新材料集团股份有限公司","9/18"),
            "sh.603062":("麦加芯彩新材料科技(上海)股份有限公司",None),
            "sh.603879":("永悦科技股份有限公司","10/13"),
            "sz.000757":("四川浩物机电股份有限公司","9"),
            "sz.002176":("江西特种电机股份有限公司","8"),
        }
        if section=="income" and key=="net_profit" and code in wrapped_profit:
            issuer,page=wrapped_profit[code]
            cp=lambda x:re.sub(r"\s+","",x)
            raw=[x for x in src if x.strip()]
            net_prefix="五、净利润(净亏损以“-”号"
            total_prefix="四、利润总额(亏损总额以“-”"
            starts=[j for j,x in enumerate(raw) if cp(x).startswith("五、净利润")]
            split=any(cp(raw[j]).startswith(net_prefix) and not cp(raw[j]).startswith(net_prefix+"填列)") for j in starts)
            if split:
                def fail_wrap():
                    raise ValueError("ambiguous/missing row net_profit")
                sh=code.startswith("sh.")
                title=section_titles["income"]
                hs=[cp(x) for x in raw[:8]]
                if sh:
                    header=["2026年1—9月","编制单位:"+issuer,
                            "单位:元币种:人民币审计类型:未经审计",
                            "2026年前三季度2025年前三季度","项目","(1-9月)(1-9月)"]
                    header_ok=title=="合并利润表" and hs[:6]==header
                else:
                    header=["单位:元","项目本期发生额上期发生额"]
                    # Jiangte's first statement page breaks within its
                    # header; require the actual issuer at that boundary.
                    if code=="sz.002176":
                        header=["单位:元","7",issuer+"2026年第三季度报告",header[1]]
                    header_ok=title=="2、合并年初到报告期末利润表" and hs[:len(header)]==header
                if not header_ok or mixed_layout or period_pair is not None or four_periods or scale!=Decimal(1):
                    fail_wrap()
                totals=[j for j,x in enumerate(raw) if cp(x).startswith(total_prefix)]
                taxes=[j for j,x in enumerate(raw) if cp(x).startswith("减:所得税费用")]
                owners=[j for j,x in enumerate(raw) if cp(x)=="(二)按所有权归属分类"]
                if not all(len(v)==1 for v in (starts,totals,taxes,owners)):
                    fail_wrap()
                a=totals[0]
                ends=[j for j in range(a+1,min(a+32,len(raw))) if cp(raw[j]).startswith("六、其他综合收益的税后净额")]
                if len(ends)!=1 or not a<taxes[0]<starts[0]<owners[0]<ends[0]:
                    fail_wrap()
                block=raw[a:ends[0]]
                k=0
                def take():
                    nonlocal k
                    if k>=len(block):
                        fail_wrap()
                    line=block[k]
                    k+=1
                    return line
                def expect(label):
                    if cp(take())!=label:
                        fail_wrap()
                def amounts(label="",width=2):
                    line=take()
                    pair=exact_amount_row(line,label,width) if label else exact_amount_row("金额  "+line.strip(),"金额",width)
                    if pair is None:
                        fail_wrap()
                    return pair
                def page_break():
                    expect(page)
                    expect(issuer+"2026年第三季度报告")
                def total_split(prefix,suffix):
                    expect(prefix)
                    pair=amounts()
                    expect(suffix)
                    return pair
                if code=="sh.603062":
                    prior=amounts(total_prefix+"号",1)[0]
                    total=(amounts(width=1)[0],prior)
                    expect("填列)")
                elif code=="sz.000757":
                    total=total_split(total_prefix+"号填","列)")
                elif code=="sz.002176":
                    total=total_split(total_prefix+"号","填列)")
                else:
                    total=total_split(total_prefix,"号填列)")
                tax=amounts("减:所得税费用")
                if code=="sh.603062":
                    prior=amounts(net_prefix+"填",1)[0]
                    net=(amounts(width=1)[0],prior)
                    expect("列)")
                elif sh:
                    net=total_split(net_prefix,"填列)")
                else:
                    net=amounts(net_prefix+"填")
                    page_break()
                    expect("列)")
                expect("(一)按经营持续性分类")
                continuing_suffix={"sh.603062":("净亏损","以“-”号填列)"),
                                   "sh.603055":("净亏","损以“-”号填列)"),
                                   "sh.603879":("净亏","损以“-”号填列)")}
                loss,suffix=continuing_suffix.get(code,("净亏损以","“-”号填列)"))
                expect("1.持续经营净利润("+loss)
                continuing=amounts()
                expect(suffix)
                expect("2.终止经营净利润("+loss)
                expect(suffix)
                if code=="sh.603879":
                    page_break()
                expect("(二)按所有权归属分类")
                if code in ("sh.603055","sh.603879"):
                    expect("1.归属于母公司股东的")
                    owner=amounts()
                    expect("净利润(净亏损以“-”号填列)")
                    if code=="sh.603055":
                        page_break()
                    expect("2.少数股东损益(净亏损")
                    minority=amounts()
                    expect("以“-”号填列)")
                elif code=="sh.603062":
                    expect("1.归属于母公司股东的净利")
                    owner=amounts()
                    expect("润(净亏损以“-”号填列)")
                    expect("2.少数股东损益(净亏损以")
                    expect("“-”号填列)")
                    # The row is explicitly present with no values. This
                    # case is accepted only if owner equals total net.
                    minority=(Decimal(0),Decimal(0))
                else:
                    expect("1.归属于母公司股东的净利润")
                    owner=amounts()
                    expect("(净亏损以“-”号填列)")
                    if code=="sz.000757":
                        expect("2.少数股东损益(净亏损以")
                        expect("“-”号填列)")
                        minority=(Decimal(0),Decimal(0))
                    else:
                        expect("2.少数股东损益(净亏损以“-”")
                        minority=amounts()
                        expect("号填列)")
                if (k!=len(block) or net!=continuing or net!=tuple(x-y for x,y in zip(total,tax))
                    or net!=tuple(x+y for x,y in zip(owner,minority))):
                    fail_wrap()
                return [format(v*scale,".2f") for v in net]
        # Two Q3 banks repeat net profit on a continuation page. Do
        # not deduplicate merely because the visible two amounts match:
        # verify the cumulative header, both full rows, signed tax and
        # ownership decomposition (including the standalone bank columns).
        if section=="income" and key=="net_profit" and code in ("sh.601825","sh.601998"):
            def bank_fail():
                raise ValueError("ambiguous/missing row net_profit")
            raw=[x for x in src if x.strip()]
            cp=lambda x:re.sub(r"\s+","",x)
            shanghai=code=="sh.601825"
            width=2 if shanghai else 4
            hs=[cp(x) for x in raw[:12]]
            if shanghai:
                h=["2026年1-9月","编制单位:上海农村商业银行股份有限公司",
                   "单位:人民币千元","2026年1月1日至2025年1月1日至",
                   "项目9月30日止期间9月30日止期间","(未经审计)(未经审计)"]
                if (section_titles["income"]!="合并利润表" or mixed_layout or four_periods
                    or period_pair is not None or scale!=Decimal(1000) or hs[:6]!=h):
                    bank_fail()
            else:
                h=["本集团本行","2026年2025年2026年2025年","1-9月"*4]
                if (section_titles["income"]!="合并及银行利润表" or not group_pair
                    or mixed_pair!=(0,1) or mixed_width!=4 or scale!=Decimal(1000000)
                    or hs[0]!="截至2026年9月30日止9个月期间"
                    or not any(hs[j:j+3]==h for j in range(len(hs)-2))):
                    bank_fail()
            pos=[j for j,x in enumerate(raw) if cp(x).startswith("五、净利润")]
            total_pos=[j for j,x in enumerate(raw) if cp(x).startswith("四、利润总额")]
            tax_pos=[j for j,x in enumerate(raw) if cp(x).startswith("减:所得税费用")]
            if len(pos)!=2 or len(total_pos)!=1 or len(tax_pos)!=1:
                bank_fail()
            a,b=pos
            if a<2 or total_pos!=[a-2] or tax_pos!=[a-1] or not 3<=b-a<=30:
                bank_fail()
            def amt(j,label,w=width):
                if j>=len(raw):
                    bank_fail()
                v=exact_amount_row(raw[j],label,w)
                if v is None:
                    bank_fail()
                return v
            total=amt(a-2,"四、利润总额")
            tax=amt(a-1,"减:所得税费用")
            first,second=amt(a,"五、净利润"),amt(b,"五、净利润")
            if first!=second or any(x>0 for x in tax) or first!=tuple(x+y for x,y in zip(total,tax)):
                bank_fail()
            between=[cp(x) for x in raw[a+1:b]]
            if shanghai:
                if (not between or between[0]!="(续)" or between.count("(续)")!=1
                    or between[-3:]!=h[-3:] or b+7>=len(raw)
                    or cp(raw[b+1])!="(一)按经营持续性分类:"
                    or cp(raw[b+3])!="2.终止经营净利润--"
                    or cp(raw[b+4])!="(二)按所有权归属分类:"
                    or not cp(raw[b+7]).startswith("六、其他综合收益的税后净额")):
                    bank_fail()
                continuing=amt(b+2,"1.持续经营净利润")
                owner=amt(b+5,"1.归属于母公司股东的净利润")
                minority=amt(b+6,"2.少数股东损益")
            else:
                if (between.count("截至2026年9月30日止9个月期间")!=1
                    or not any(between[j:j+3]==h for j in range(len(between)-2))
                    or between[-2:]!=["1-9月"*4,"(未经审计)"*4]
                    or b+5>=len(raw) or cp(raw[b+2])!="归属于:"
                    or not cp(raw[b+5]).startswith("六、其他综合收益税后净额")):
                    bank_fail()
                continuing=amt(b+1,"持续经营净利润")
                owner=amt(b+3,"本行股东的净利润")
                # The two bank-only minority columns are explicit dashes,
                # while the consolidated minority columns must be numbers.
                m=re.fullmatch(r"(.*)\s{2,}-\s{2,}-\s*",raw[b+4])
                if not m:
                    bank_fail()
                pair=exact_amount_row(m[1],"少数股东损益",2)
                if pair is None:
                    bank_fail()
                minority=pair+(Decimal(0),Decimal(0))
            if continuing!=first or first!=tuple(x+y for x,y in zip(owner,minority)):
                bank_fail()
            return [format(v*scale,".2f") for v in first[:2]]
        # Four Q3 operating cash-flow originals with signed, split or
        # alternate net labels. Require the observed consolidated cumulative
        # title/header and all component/subtotal identities for both periods.
        # Do not infer a missing net value from subtotals.
        cash_issuers={
            "sh.601618":"中国冶金科工股份有限公司",
            "sh.601668":"中国建筑股份有限公司",
            "sz.000002":"万科企业股份有限公司",
            "sz.000750":"国海证券股份有限公司",
        }
        if section=="cash" and key=="operating_cash_flow" and code in cash_issuers:
            def cash_fail():
                raise ValueError("ambiguous/missing row operating_cash_flow")
            raw=[x for x in src if x.strip()]
            cp=lambda x:re.sub(r"\s+","",x)
            hs=[cp(x) for x in raw[:8]]
            title=section_titles["cash"]
            issuer=cash_issuers[code]
            if code.startswith("sh."):
                period="(1-9月)(1-9月)"+("(经重述)" if code=="sh.601668" else "")
                header=["2026年1—9月","编制单位:"+issuer,
                        "单位:千元币种:人民币审计类型:未经审计",
                        "2026年前三季度2025年前三季度","项目",period]
                verified=title=="合并现金流量表" and scale==Decimal(1000)
            elif code=="sz.000002":
                header=["单位:元","项目本期发生额上期发生额"]
                verified=title=="3、合并年初到报告期末现金流量表" and scale==Decimal(1)
            else:
                header=["编制单位:"+issuer+"单位:人民币元","项目2026年1-9月2025年1-9月"]
                verified=title=="合并现金流量表(未经审计)" and scale==Decimal(1)
            if not verified or mixed_layout or hs[:len(header)]!=header:
                cash_fail()
            starts=[j for j,x in enumerate(raw) if cp(x)=="一、经营活动产生的现金流量:"]
            ends=[j for j,x in enumerate(raw) if cp(x)=="二、投资活动产生的现金流量:"]
            inflow=[j for j,x in enumerate(raw) if cp(x).startswith("经营活动现金流入小计")]
            outflow=[j for j,x in enumerate(raw) if cp(x).startswith("经营活动现金流出小计")]
            nets=[j for j,x in enumerate(raw) if cp(x).startswith(("经营活动产生的现金流量净","经营活动产生/使用的现金流量净"))]
            if (not all(len(z)==1 for z in (starts,ends,inflow,outflow,nets))
                or starts[0]!=len(header) or not starts[0]<inflow[0]<outflow[0]<nets[0]<ends[0]):
                cash_fail()
            a,b,c,d,e=starts[0],inflow[0],outflow[0],nets[0],ends[0]
            recv=["销售商品、提供劳务收到的现金","收到的税费返还","收到其他与经营活动有关的现金"]
            paid=["购买商品、接受劳务支付的现金","支付给职工及为职工支付的现金",
                  "支付的各项税费","支付其他与经营活动有关的现金"]
            if code=="sz.000002":
                recv.remove("收到的税费返还")
                paid[1]="支付给职工以及为职工支付的现金"
            if code=="sz.000750":
                recv=["收取利息、手续费及佣金的现金","回购业务资金净增加额","融出资金净减少额",
                      "代理买卖证券收到的现金净额","收到其他与经营活动有关的现金"]
                paid=["为交易目的而持有的金融工具净增加额","支付利息、手续费及佣金的现金",
                      "拆入资金净减少额","融出资金净增加额","支付给职工以及为职工支付的现金",
                      "支付的各项税费","支付其他与经营活动有关的现金"]
            def subtotal(j,label):
                result=exact_amount_row(raw[j],label,2)
                if result is None or any(v<0 for v in result):
                    cash_fail()
                return result
            def components(start,end,labels):
                if end-start!=len(labels):
                    cash_fail()
                amounts=[]
                for line,label in zip(raw[start:end],labels):
                    # Only component lines can contain a printed dash,
                    # signifying no amount; subtotal and net must be numeric.
                    if code=="sz.000750":
                        line=re.sub(r"(?<=\s)-(?=\s|$)","0",line)
                    pair=exact_amount_row(line,label,2)
                    if pair is None or any(v<0 for v in pair):
                        cash_fail()
                    amounts.append(pair)
                return tuple(sum(v) for v in zip(*amounts))
            inc=subtotal(b,"经营活动现金流入小计")
            out=subtotal(c,"经营活动现金流出小计")
            if inc!=components(a+1,b,recv) or out!=components(b+1,c,paid):
                cash_fail()
            if code=="sh.601668":
                if d!=c+1 or e!=d+3 or cp(raw[d])!="经营活动产生的现金流量净" or cp(raw[d+2])!="额":
                    cash_fail()
                net=exact_amount_row("金额  "+raw[d+1].strip(),"金额",2)
            else:
                if d!=c+1 or e!=d+1:
                    cash_fail()
                label="经营活动产生/使用的现金流量净额" if code=="sz.000750" else "经营活动产生的现金流量净额"
                net=exact_amount_row(raw[d],label,2)
            if net is None or net!=tuple(x-y for x,y in zip(inc,out)):
                cash_fail()
            return [format(v*scale,".2f") for v in net]
        # Exact original balance layouts. Keep all values in Decimal and
        # validate both reporting dates, complete amounts, and accounting
        # identities before selecting either consolidated total.
        if section=="balance" and key in ("assets","liabilities"):
            hs=[re.sub(r"\s+","",x) for x in src[:15] if x.strip()]
            title=section_titles.get("balance","")
            def unique_total(label,width):
                selected=[exact_amount_row(x,label,width) for x in src if re.match(r"^\s*"+re.escape(label)+r"(?=\s)",x)]
                return selected[0] if len(selected)==1 else None
            def checked_balance(assets,debt,equity,combined=None):
                if any(v is None for v in (assets,debt,equity)) or any(v<0 for v in assets+debt+equity):
                    raise ValueError("ambiguous/missing row "+key)
                if tuple(a+b for a,b in zip(debt,equity))!=assets or (combined is not None and combined!=assets):
                    raise ValueError("ambiguous/missing row "+key)
                return assets if key=="assets" else debt
            pair=None
            if code=="sh.600036" and title=="未经审计合并资产负债表":
                if hs[:3]!=["(除特别注明外,货币单位均以人民币百万元列示)","项目2026年9月30日2025年12月31日","资产"] or scale!=Decimal(1000000):
                    raise ValueError("unverified CMB balance header")
                a,d,e,c=[unique_total(l,2) for l in ("资产合计","负债合计","股东权益合计","负债及股东权益总计")]
                if c is None:raise ValueError("ambiguous/missing row "+key)
                pair=checked_balance(a,d,e,c)
            if code=="sh.601997" and title=="合并及母公司资产负债表":
                if hs[:4]!=["贵阳银行股份有限公司","单位:人民币千元","本集团本行","2026年9月30日2025年12月31日2026年9月30日2025年12月31日"] or not group_pair or scale!=Decimal(1000):
                    raise ValueError("unverified Guiyang balance header")
                a,d,e,c=[unique_total(l,4) for l in ("资产合计","负债合计","股东权益合计","负债及股东权益总计")]
                if c is None:raise ValueError("ambiguous/missing row "+key)
                pair=checked_balance(a,d,e,c)[:2]
            if code=="sz.002966" and title=="1、合并资产负债表":
                if hs[:4]!=["编制单位:苏州银行股份有限公司","单位:人民币元","2026年9月30日2025年12月31日","项目"] or scale!=Decimal(1):
                    raise ValueError("unverified Suzhou balance header")
                a,d,e=[unique_total(l,2) for l in ("资产总计","负债总计","股东权益合计")]
                pair=checked_balance(a,d,e)
            if code=="sh.601212" and key=="assets" and title=="合并资产负债表" and scale==Decimal(1):
                expected=["2026年9月30日","编制单位:白银有色集团股份有限公司","单位:元币种:人民币审计类型:未经审计","项目2026年9月30日2025年12月31日"]
                # Restore a dropped trailing zero only when both exact
                # subtotals and the separately printed summary agree.
                if hs[:4]==expected:
                    matches=[x for x in src if re.match(r"^\s*资产总计(?=\s)",x)]
                    if len(matches)==1 and exact_amount_row(matches[0],"资产总计",2) is None:
                        m=re.fullmatch(r"\s*资产总计\s{2,}([\d,]+\.\d{2})\s{2,}([\d,]+\.\d)\s*",matches[0])
                        cur=unique_total("流动资产合计",2);noncur=unique_total("非流动资产合计",2)
                        if not m or cur is None or noncur is None:raise ValueError("ambiguous/missing row "+key)
                        total=tuple(a+b for a,b in zip(cur,noncur))
                        printed=tuple(Decimal(v.replace(",","")) for v in m.groups())
                        summaries=[]
                        for line in text.splitlines()[:150]:
                            v=re.fullmatch(r"\s*总资产\s{2,}([\d,]+\.\d{2})\s{2,}([\d,]+\.\d{2})\s{2,}(-?\d+\.\d{2})\s*",line)
                            if v:summaries.append((tuple(Decimal(x.replace(",","")) for x in v.groups()[:2]),Decimal(v[3])))
                        if (printed!=total or min(total)<=0 or summaries!=[(total,((total[0]/total[1]-1)*100).quantize(Decimal("0.01")))]):
                            raise ValueError("ambiguous/missing row "+key)
                        pair=total
            if code=="sz.000601" and title=="合并资产负债表" and scale==Decimal(1):
                expected=["编制单位:广东韶能集团股份有限公司单位:元币种:人民币","项目2026-9-302025-12-31项目2026-9-302025-12-31","流动资产:流动负债:"]
                if hs[:3]==expected:
                    labels_left={"流动资产合计","非流动资产合计","资产总计"}
                    labels_right={"流动负债合计","非流动负债合计","负债合计","股东权益合计","负债和股东权益总计"}
                    token=r"(?:[\d,]+\.\d{2}|-)"
                    panel=r"([\u4e00-\u9fff]+)\s{2,}("+token+r")\s{2,}("+token+r")"
                    collected={}
                    for raw in src:
                        found=re.fullmatch(r"\s*"+panel+r"(?:\s{2,}"+panel+r")?\s*",raw)
                        if not found:
                            if any(re.search(r"(?<!\S)"+lab+r"(?=\s)",raw) for lab in labels_left|labels_right):
                                raise ValueError("ambiguous/missing row "+key)
                            continue
                        groups=found.groups()
                        for offset in (0,3):
                            lab,x,y=groups[offset:offset+3]
                            if lab not in labels_left|labels_right:continue
                            # A single right-panel row must have its original
                            # visible indentation. Two-panel rows obey order.
                            if (lab in labels_left and offset!=0) or (lab in labels_right and offset==0 and (groups[3] is not None or len(raw)-len(raw.lstrip())<40)):
                                raise ValueError("ambiguous/missing row "+key)
                            if lab in collected or "-" in (x,y):raise ValueError("ambiguous/missing row "+key)
                            collected[lab]=tuple(Decimal(v.replace(",","")) for v in (x,y))
                    if set(collected)!=labels_left|labels_right:raise ValueError("ambiguous/missing row "+key)
                    a,d,e,c=[collected[l] for l in ("资产总计","负债合计","股东权益合计","负债和股东权益总计")]
                    if a!=tuple(map(sum,zip(collected["流动资产合计"],collected["非流动资产合计"]))) or d!=tuple(map(sum,zip(collected["流动负债合计"],collected["非流动负债合计"]))):
                        raise ValueError("ambiguous/missing row "+key)
                    pair=checked_balance(a,d,e,c)
            if pair is not None:return [format(v*scale,".2f") for v in pair]
        hits=[]
        # Pinned 600874 original: the total's numeric row precedes its label.
        # Require both period sums to agree with unique explicit subtotals.
        if code=="sh.600874" and section=="balance" and key=="liabilities" and not mixed_layout and n==2:
            def exact_pair(payload):
                tok=r"(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}"
                m=re.fullmatch(r"\s*("+tok+r")\s{2,}("+tok+r")\s*",payload)
                return tuple(Decimal(v.replace(",","")) for v in m.groups()) if m else None
            def subtotal(label):
                matches=[exact_pair(re.sub(r"^\s*"+label,r"",x)) for x in src if re.match(r"^\s*"+label+r"\s+",x)]
                return matches[0] if len(matches)==1 else None
            current=subtotal("流动负债合计")
            noncurrent=subtotal("非流动负债合计")
            for j in range(2,len(src)):
                if re.sub(r"\s+","",src[j])!="负债合计":continue
                if not re.match(r"^\s*非流动负债合计\s+",src[j-2]):continue
                pair=exact_pair(src[j-1])
                if pair is not None and current is not None and noncurrent is not None and pair==tuple(a+b for a,b in zip(current,noncurrent)):
                    hits.append([format(v*scale,".2f") for v in pair])
        total_revenue_hits=[]
        pending=None
        for i,line in enumerate(src):
            # A wrapped ownership sub-row is not consolidated net profit.
            # Exclude only an explicit preceding ownership label; do not
            # suppress other duplicate totals.
            if key=="net_profit" and i>0:
                previous=re.sub(r"\s+","",src[i-1])
                current=re.sub(r"\s+","",line)
                if re.fullmatch(r"(?:\d+[.、])?归属于母公司(?:股东|所有者)的",previous) and current.startswith("净利润"):
                    pending=None
                    continue
            # Observed three-line layout: label prefix, both ordered
            # numeric columns on the same line, then exact label suffix.
            # Do not infer the order of values split across different lines.
            if key=="net_profit" and i+2<len(src):
                prefix=re.sub(r"\s+","",line)
                prefix=re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])","",prefix)
                tail=re.sub(r"\s+","",src[i+2])
                middle=src[i+1].strip()
                tokens=list(NUM.finditer(middle))
                if not mixed_layout and period_pair is None and prefix.startswith("净利润(") and not PROFIT_LABEL.fullmatch(prefix) and PROFIT_LABEL.fullmatch(prefix+tail) and len(tokens)==n and not NUM.sub("",middle).strip() and all(len(middle[a.end():b.start()])>=2 for a,b in zip(tokens,tokens[1:])):
                    hits.append([format(Decimal(t.group().replace(",","").replace("−","-"))*scale,".2f") for t in tokens])
                    pending=None
                    continue
            # Separate exact row label from numeric columns; permit explicit
            # accounting numbering and a known profit/loss explanatory suffix.
            # Strip only a known accounting item number, not a data column.
            line=re.sub(r"^\s*\d+[、.]\s*(?=[\u4e00-\u9fff])","",line)
            m=NUM.search(line)
            if not m:
                label=re.sub(r"\s+","",line)
                label=re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])","",label)
                if key=="net_profit":
                    joined=(pending or "")+label
                    if any(x.startswith(joined) for x in PROFIT_PREFIXES) and joined!="净利润":
                        pending=joined;continue
                pending=label if label in ("营业收入","其中:营业收入","净利润","经营活动产生的现金流量净额","资产总计","负债合计") else None
                continue
            label=re.sub(r"\s+","",line[:m.start()])
            if key=="net_profit" and label.endswith("("):label=label[:-1]
            if pending is not None and (not label or (key=="net_profit" and PROFIT_LABEL.fullmatch(pending+label))):label=pending+label
            if key=="net_profit" and pending and not PROFIT_LABEL.fullmatch(label) and label==pending and i+1<len(src):
                tail=re.sub(r"\s+","",src[i+1])
                if PROFIT_LABEL.fullmatch(label+tail):label+=tail
            if key=="net_profit" and i+1<len(src):
                bare=re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])","",label)
                tail=re.sub(r"\s+","",src[i+1])
                if not PROFIT_LABEL.fullmatch(bare) and PROFIT_LABEL.fullmatch(bare+tail):label=bare+tail
            # Some originals wrap the final explanatory suffix across a
            # page break. Require an exact bounded suffix and two complete
            # amounts on the original row; never infer split amount columns.
            if key=="net_profit" and not mixed_layout and period_pair is None and not four_periods:
                bare=re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])","",label)
                if bare.startswith("净利润(") and not PROFIT_LABEL.fullmatch(bare):
                    suffixes=[]
                    for nxt in src[i+1:i+8]:
                        tail=re.sub(r"\s+","",nxt)
                        if not tail or re.fullmatch(r"\d+/\d+",tail):
                            continue
                        if PROFIT_LABEL.fullmatch(bare+tail):
                            suffixes.append(tail)
                        break
                    payload=line[m.start():]
                    nums=list(NUM.finditer(payload))
                    if len(suffixes)==1 and len(nums)==2 and not NUM.sub("",payload).strip() and len(payload[nums[0].end():nums[1].start()])>=2:
                        label=bare+suffixes[0]
            pending=None
            label=re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])","",label)
            if key=="net_profit":
                label="净利润" if PROFIT_LABEL.fullmatch(label) or (icbc and label=="本期净利润") else label
            # Fallback for financial-sector statements that disclose only
            # an explicit operating revenue total. Never override a unique
            # ordinary revenue row or choose among competing totals.
            if key=="revenue" and (label=="营业总收入" or (code in ("sh.601318","sz.002936","sh.600036") and label=="营业收入合计")):
                vals=NUM.findall(line[m.start():])
                # CMB's exact consolidated subtotal: reconcile net interest,
                # net fees and other net income in every displayed period.
                if code=="sh.600036":
                    tok=r"(?:\d{1,3}(?:,\d{3})+|\d+)"
                    def amounts(payload,width):
                        match=re.fullmatch(r"\s*"+r"\s{2,}".join(["("+tok+")"]*width)+r"\s*",payload)
                        return tuple(Decimal(v.replace(",","")) for v in match.groups()) if match else None
                    total=amounts(line[m.start():],4)
                    pieces=[]
                    for part in ("净利息收入","净手续费及佣金收入","其他净收入小计"):
                        matched=[amounts(x[part_match.end():],4) for x in src[:i]
                                 if (part_match:=re.match(r"^\s*"+part+r"(?=\s)",x))]
                        if len(matched)!=1 or matched[0] is None:break
                        pieces.append(matched[0])
                    if (label!="营业收入合计" or period_pair!=(0,1) or scale!=Decimal(1000000)
                        or len(pieces)!=3 or total is None or total!=tuple(map(sum,zip(*pieces)))):
                        raise ValueError("ambiguous/missing row revenue")
                if group_pair and len(vals)==mixed_width and not re.search(r"[()]",line[m.start():]):
                    vals=[vals[j] for j in mixed_pair]
                elif mixed_layout:
                    continue
                elif period_pair is not None or four_periods:
                    if len(vals)!=4 or re.search(r"[()]",line[m.start():]):continue
                    pair=period_pair or (2,3)
                    vals=[vals[j] for j in pair]
                if len(vals)==n:
                    total_revenue_hits.append([format(Decimal(v.replace(",","").replace("−","-"))*scale,".2f") for v in vals])
                continue
            if code=="sh.601166" and key=="operating_cash_flow" and group_pair and label=="经营活动(使用)/产生的现金流量净额(":
                payload="("+line[m.start():]
                tok=r"(?:\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)|[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)"
                match=re.fullmatch(r"\s*("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s*",payload)
                if match:
                    vals=[("-"+v[1:-1]) if v.startswith("(") else v for v in match.groups()]
                    hits.append([format(Decimal(v.replace(",","").replace("−","-"))*scale,".2f") for v in vals[:2]])
                continue
            # This split-label layout is independently verified for two issuers.
            # For BOCOM the section builder above has also verified every
            # continuation's issuer, period, units and group/bank columns.
            if code in ("sh.601916","sh.601328") and section=="cash" and key=="operating_cash_flow" and group_pair and mixed_width==4 and mixed_pair==(0,1) and label=="现金流量净额" and i>0 and re.sub(r"\s+","",src[i-1])=="经营活动产生/(使用)的":
                tok=r"(?:\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)|[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)"
                def signed_four(payload):
                    match=re.fullmatch(r"\s*("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s*",payload)
                    if not match:return None
                    return [Decimal((("-"+v[1:-1]) if v.startswith("(") else v).replace(",","").replace("−","-")) for v in match.groups()]
                net=signed_four(line[m.start():])
                subtotals={}
                subtotal_order=[]
                for row in (src if code=="sh.601328" else src[:i]):
                    found=re.fullmatch(r"\s*(经营活动现金流[入出]小计)\s{2,}(.*)",row)
                    if found:
                        subtotal_order.append(found[1])
                        subtotals.setdefault(found[1],[]).append(signed_four(found[2]))
                ins=subtotals.get("经营活动现金流入小计",[])
                outs=subtotals.get("经营活动现金流出小计",[])
                ordered=True
                if code=="sh.601328":
                    preceding=[re.sub(r"\s+","",row) for row in src[:i]]
                    positions=[j for j,row in enumerate(preceding)
                               if re.match(r"^经营活动现金流[入出]小计",row)]
                    ordered=(subtotal_order==["经营活动现金流入小计","经营活动现金流出小计"]
                             and len(positions)==2 and positions[-1]<i-1
                             and not any(re.match(r"^[二三]、(?:投资|筹资)活动",row)
                                         for row in preceding))
                if ordered and net is not None and len(ins)==len(outs)==1 and ins[0] is not None and outs[0] is not None and all(v>=0 for v in ins[0]) and all(v<=0 for v in outs[0]) and all(x+y==z for x,y,z in zip(ins[0],outs[0],net)):
                    hits.append([format(v*scale,".2f") for v in net[:2]])
                elif code=="sh.601328":
                    raise ValueError("ambiguous/missing row operating_cash_flow")
                continue
            if label not in tuple(re.sub(r"^[一二三四五六七八九十]+、","",x) for x in LABELS[key]):continue
            vals=NUM.findall(line[m.start():])
            # Jiangyin Bank's prior-year operating cash flow is negative
            # in accounting parentheses. Require ordered unique subtotals,
            # cumulative dates and the exact signed reconciliation.
            if code=="sz.002807" and section=="cash" and key=="operating_cash_flow" and (section_titles.get("cash")=="合并现金流量表2026年1-9月" or "(" in line[m.start():]):
                hs=[re.sub(r"\s+","",x) for x in src[:15] if x.strip()]
                if (section_titles.get("cash")!="合并现金流量表2026年1-9月" or scale!=Decimal(1000)
                    or hs[:2]!=["(除特别注明外,金额单位均为人民币千元)","项目本期金额上期金额"] or mixed_layout):
                    raise ValueError("ambiguous/missing row operating_cash_flow")
                net=exact_amount_row(line,"经营活动产生的现金流量净额",2)
                found=[(j,x,lab) for j,x in enumerate(src) for lab in ("经营活动现金流入小计","经营活动现金流出小计") if re.match(r"^\s*"+lab+r"(?=\s)",x)]
                if len(found)!=2 or [v[2] for v in found]!=["经营活动现金流入小计","经营活动现金流出小计"] or not found[0][0]<found[1][0]<i:
                    raise ValueError("ambiguous/missing row operating_cash_flow")
                a,b=[exact_amount_row(x,lab,2) for _,x,lab in found]
                if net is None or a is None or b is None or min(a+b)<0 or net!=tuple(x-y for x,y in zip(a,b)):
                    raise ValueError("ambiguous/missing row operating_cash_flow")
                hits.append([format(v*scale,".2f") for v in net])
                continue
            if code=="sh.601988" and section=="cash" and key=="operating_cash_flow" and group_pair and mixed_width==4 and mixed_pair==(0,1):
                # Validate all four signed tokens, including the bank-only
                # negative value, before selecting the consolidated pair.
                tok=r"(?:\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)|[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)"
                match=re.fullmatch(r"\s*("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s{2,}("+tok+r")\s*",line[m.start():])
                if match:
                    signed=[("-"+v[1:-1]) if v.startswith("(") else v for v in match.groups()]
                    hits.append([format(Decimal(v.replace(",","").replace("−","-"))*scale,".2f") for v in signed[:2]])
                continue
            if group_pair:
                if len(vals)==mixed_width and not re.search(r"[()]",line[m.start():]):
                    hits.append([format(Decimal(vals[j].replace(",","").replace("−","-"))*scale,".2f") for j in mixed_pair])
            elif period_pair is not None:
                if len(vals)==4 and not re.search(r"[()]",line[m.start():]):
                    hits.append([format(Decimal(vals[j].replace(",","").replace("−","-"))*scale,".2f") for j in period_pair])
            elif four_periods:
                if len(vals)==4 and not re.search(r"[()]",line[m.start():]):
                    hits.append([format(Decimal(v.replace(",","").replace("−","-"))*scale,".2f") for v in vals[2:]])
            elif len(vals)==n:
                payload=line[m.start():]
                if key=="net_profit" and line[:m.start()].rstrip().endswith("("):
                    payload="("+payload
                if "(" in payload or ")" in payload:
                    if key!="net_profit":continue
                    tok=r"(?:\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)|[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)"
                    match=re.fullmatch(r"\s*("+tok+r")\s{2,}("+tok+r")\s*",payload)
                    if not match:continue
                    vals=[("-"+v[1:-1]) if v.startswith("(") else v for v in match.groups()]
                hits.append([format(Decimal(v.replace(",","").replace("−","-"))*scale,".2f") for v in vals])
        if key=="revenue" and not hits and len(total_revenue_hits)==1:
            # Require explicit current/prior cumulative year headers.
            h="".join(re.sub(r"\s+","",x) for x in src[:10])
            explicit_year_pair=re.search(r"2026年(?:前三季度|1[-—–]9月).*2025年(?:前三季度|1[-—–]9月)",h)
            # Observed Shenzhen format: a cumulative consolidated title
            # explicitly defines the scope of the two generic amount columns.
            # Require an exact header line before the revenue row.
            cumulative_title=bool(re.fullmatch(r"(?:[（(]?[一二三四五六七八九十\d]+[)）]?[、.．]?)?合并年初到报告期末利润表",section_titles.get("income","")))
            generic_pair=any(re.fullmatch(r"项目本期发生额上期发生额",re.sub(r"\s+","",line)) for line in src[:10])
            # The pinned Shaanxi trust Q3 original uses a generic pair.
            # Verify the unique summary row against the consolidated total
            # and its year-on-year change, not the quarterly amount.
            summary_verified=False
            if code=="sz.000563" and generic_pair and scale==Decimal(1):
                summary_lines=[re.sub(r"\s+","",x) for x in text.splitlines()[:150] if x.strip()]
                summary_header=["本报告期比上年同年初至报告期末比",
                                "本报告期年初至报告期末",
                                "期增减上年同期增减"]
                summary_rows=[]
                for j in range(3,len(summary_lines)):
                    if summary_lines[j-3:j]!=summary_header:continue
                    m=re.fullmatch(r"营业收入\(元\)([-\d,]+\.\d{2})([-\d]+\.\d{2})%([-\d,]+\.\d{2})([-\d]+\.\d{2})%",summary_lines[j])
                    if m:summary_rows.append(m.groups())
                if len(summary_rows)==1:
                    _,_,cumulative,rate=summary_rows[0]
                    current,prior=map(Decimal,total_revenue_hits[0])
                    if prior>0:
                        delta=(current/prior-1)*100
                        summary_verified=(current==Decimal(cumulative.replace(",",""))
                                          and delta.quantize(Decimal("0.01"))==Decimal(rate))
            bank_total_verified=False
            if code=="sh.601169" and group_pair and scale==Decimal(1000000):
                ph=[re.sub(r"\s+","",x).replace("—","-").replace("–","-") for x in src[:15] if x.strip()]
                expected=["本集团本行","2026年2025年2026年2025年","项目","前三季度前三季度前三季度前三季度","(1-9月)(1-9月)(1-9月)(1-9月)"]
                if any(ph[j:j+len(expected)]==expected for j in range(len(ph)-len(expected)+1)):
                    current,prior=map(Decimal,total_revenue_hits[0])
                    matches=[]
                    for line in text.splitlines()[:150]:
                        m=re.fullmatch(r"\s*营业收入\s{2,}([\d,]+)\s{2,}([\d,]+)\s{2,}[-\d.]+\s{2,}([\d,]+)\s{2,}([\d,]+)\s{2,}[-\d.]+\s*",line)
                        if m:matches.append(tuple(Decimal(v.replace(",",""))*scale for v in m.groups()[2:]))
                    bank_total_verified=matches==[(current,prior)]
            # Independently scoped original-specific cumulative total rows.
            hs=[re.sub(r"\s+","",x) for x in src[:15] if x.strip()]
            title=section_titles.get("income","")
            original_total_verified=False
            if code=="sh.601319" and title=="(二)2026年1-9月和2025年1-9月的合并利润表" and scale==Decimal(1000000):
                original_total_verified=hs[:3]==["(除另有注明外,金额单位均为人民币百万元)",
                    "截至2026年9月截至2025年9月","30日止九个月期间30日止九个月期间"]
            if code=="sz.002807" and title=="合并利润表2026年1-9月" and scale==Decimal(1000):
                original_total_verified=hs[:2]==["(除特别注明外,金额单位均为人民币千元)","项目本期金额上期金额"]
            if code=="sz.002936" and group_pair and scale==Decimal(1000) and mixed_pair==(0,1):
                expected=["本集团本行","自2026年1月自2025年1月自2026年1月自2025年1月",
                          "1日至2026年1日至2025年1日至2026年1日至2025年",
                          "9月30日止"*4,"9个月期间"*4]
                original_total_verified=any(hs[j:j+len(expected)]==expected for j in range(len(hs)-len(expected)+1))
            if code=="sz.002839" and title=="2、合并利润表(未经审计)" and generic_pair and scale==Decimal(1):
                issuer="编制单位:江苏张家港农村商业银行股份有限公司"
                summary_header=["本报告期本报告期比上年同年初至报告期末年初至报告期末比",
                                "项目","(7-9月)期增减(1-9月)上年同期增减"]
                compact_summary=[re.sub(r"\s+","",x) for x in text.splitlines()[:100] if x.strip()]
                matches=[]
                for j in range(3,len(compact_summary)):
                    if compact_summary[j-3:j]!=summary_header:continue
                    m=re.fullmatch(r"营业收入([\d,]+\.\d{2})(-?[\d]+\.\d{2})%([\d,]+\.\d{2})(-?[\d]+\.\d{2})%",compact_summary[j])
                    if m:matches.append((Decimal(m[3].replace(",","")),Decimal(m[4])))
                current,prior=map(Decimal,total_revenue_hits[0])
                original_total_verified=(hs[:3]==[issuer,"单位:人民币元","项目本期发生额上期发生额"]
                    and prior>0 and matches==[(current,((current/prior-1)*100).quantize(Decimal("0.01")))])
            if explicit_year_pair or period_pair is not None or four_periods or (cumulative_title and generic_pair) or summary_verified or bank_total_verified or original_total_verified:
                hits=total_revenue_hits
        # CMB repeats the total in a comprehensive income statement.
        # Require two exact equal four-column rows, a tax reconciliation
        # on the first, and the explicit cumulative header on the second.
        if code=="sh.600036" and section=="income" and key=="net_profit" and period_pair==(0,1) and scale==Decimal(1000000) and len(hits)==2 and hits[0]==hits[1]:
            pos=[i for i,x in enumerate(src) if re.match(r"^\s*净利润\s+",x)]
            if len(pos)==2:
                a,b=pos
                first=exact_amount_row(src[a],"净利润",4)
                second=exact_amount_row(src[b],"净利润",4)
                total=exact_amount_row(src[a-2],"利润总额",4) if a>=2 else None
                tax=exact_amount_row(src[a-1],"减:所得税费用",4) if a>=1 else None
                ph=[re.sub(r"\s+","",x) for x in src[max(0,b-4):b] if x.strip()]
                expected=["截至9月30日止截至9月30日止","项目1-9月期间7-9月期间","2026年2025年2026年2025年"]
                if (first is not None and first==second and total is not None and tax is not None
                    and first==tuple(x+y for x,y in zip(total,tax)) and ph[-3:]==expected
                    and b+1<len(src) and re.sub(r"\s+","",src[b+1])=="其他综合收益税后净额"
                    and a+1<len(src) and re.sub(r"\s+","",src[a+1])=="归属于:"):
                    hits=hits[:1]
        # ICBC repeats consolidated profit in the comprehensive income
        # continuation and cash flow in the reconciliation appendix.
        # Only identical complete pairs in this verified layout may coalesce.
        if icbc and key in ("net_profit","operating_cash_flow") and len(hits)==2 and hits[0]==hits[1]:
            hits=hits[:1]
        if len(hits)!=1:raise ValueError("ambiguous/missing row "+key)
        return hits[0]
    rev=row("income","revenue",2);profit=row("income","net_profit",2);cash=row("cash","operating_cash_flow",2);assets=row("balance","assets",2);debt=row("balance","liabilities",2)
    return dict(revenue=rev[0],prior_revenue=rev[1],net_profit=profit[0],prior_net_profit=profit[1],operating_cash_flow=cash[0],assets=assets[0],liabilities=debt[0])

