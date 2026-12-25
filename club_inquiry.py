"""Answer a narrow set of handover questions using only an already authorized projection.
Nothing in a question, a pending quote or an informal report is saved by this module.
"""
import re
from datetime import date
if __package__:
    from . import public_history
else:
    import public_history

def constraint(text,day):
    """Year labels refer to calendar years. A precise date always narrows scope."""
    exact=re.findall(r"(\d{4})[-年./](\d{1,2})[-月./](\d{1,2})[日号]?",text)
    if re.search(r"上届|下届|今天|昨天|明天|上周|上月|明年|未来|前几个月",text):return "无效"
    if len(exact)>1:return "无效"
    if exact:
        try:value=date(*map(int,exact[0]))
        except ValueError:return "无效"
        rest=re.sub(r"\d{4}[-年./]\d{1,2}[-月./]\d{1,2}[日号]?","",text)
        if re.search(r"\d{4}|年前|今年|本年|去年|前年|本届|这届|[0-9]月",rest):return "无效"
        return str(value)
    years={int(y) for y in re.findall(r"(\d{4})(?:年|届)",text)}
    for k,n in [('今年',0),('本届',0),('本年',0),('这届',0),('去年',1),('前年',2)]:
        if k in text:years.add(day.year-n)
    for s in re.findall(r'(十|[一二两三四五六七八九]|\d{1,2})年前',text):
        n=int(s) if s.isdigit() else '〇一二三四五六七八九十'.index(s.replace("两","二"))
        years.add(day.year-n)
    if len(years)>1:return "无效"
    if years:
        year=next(iter(years))
        return "" if year==day.year and '往届' not in text else str(year)
    if re.search("往届|往年|过去|此前|旧档|历史|之前",text):return "往届"
    if re.search(r'上届|上次|以前|去年|前几|下届|明年|未来|[0-9]{4}|年前|月份',text):
        return "无效"
    return ""

def ask(report,text,role,day):
    evidence=report.get("evidence",[])
    def result(state,body,refs=()):
        refs=list(dict.fromkeys(refs))
        visible={r['ref'] for r in evidence}
        if not set(refs)<=visible:raise ValueError("引用已变化，请重新读取交接记录。")
        return dict(state=state,text=body,refs=refs)
    if not evidence:return result("没有依据","没有可见依据，暂不能核实这次交接。")
    if role=="访客":
        if not re.search("公开|公告|通知|报名",text) or constraint(text,day):
            return result("公开范围","访客只能核对当前公开通知。该问题没有可引用的公开依据。")
        public=[r for r in evidence if r['domain']=="public"]
        return result("公开范围","仅可查看公开通知。"+''.join(r['content'] for r in public),[r['ref'] for r in public])
    if re.search(r"挂科|工资|私事|成绩|身体|八卦|家里|电话|住址|身份证|传言|病情",text):
        return result("范围之外","交接只回答公开给本席位的工作事项。")
    when=constraint(text,day)
    if when=='无效':
        return result("需澄清","请写一个具体年份或完整日期，勿把不同届的记录放在同一问里。")
    previous=[r for r in evidence if r["kind"]=="往届决议"]
    scopes=public_history.requested(text,previous)
    if scopes is False:
        return result("暂无资料","没有足够依据对应这个单位。请核对全名和年份。")
    if scopes and not when:
        if re.search("今年|本年|本届|这届",text):
            return result("暂无资料","不能用外部或往届记录推断本届。")
        when="往届"
    if when:
        if re.search(r"待办|接手|教训|踩坑|分工|设备|签到",text):
            return result("暂无资料","往届只收录过有日期和出处的决议，请按年份追问决策。")
        records=[r for r in previous if (when=='往届' or r['day'].startswith(when))
                 and (not scopes or r['extra'].get('scope') in scopes)]
        if scopes and scopes-{r['extra'].get('scope') for r in records}:
            return result("暂无资料","所问时间和单位未完全匹配。请分别核对，不能用其他单位或其他届代答。")
        if not records:return result("暂无资料",when+" 未找到已授权的往届决议。没有用本届结论补齐。")
        records.sort(key=lambda r:r['day'],reverse=True)
        lines=[public_history.line(r) for r in records]
        if len({r['extra'].get('scope','') for r in records})>1:
            lines.insert(0,'不同单位的记录分列，适用范围不同，不能合并成一条指令。')
        elif len(records)>1:lines.insert(0,'找到多份记录，逐份展示，不能据此判断哪份最后生效。')
        return result("多份记录" if len(records)>1 else "往届决议","\n".join(lines),[r['ref'] for r in records])
    if re.search("接手|我负责|待办|分工|任务|谁负责|签收|交付",text):
        mine=bool(re.search(r'我|本人',text))
        tasks=[t for t in report.get("assignments",[]) if t['state']!='已验收' and (not mine or t["person"]==role)]
        if not tasks:
            return result("没有匹配","没有可核对的"+("本人" if mine else "当前")+"未完成分工。")
        lines=[f"{t['title']}　{t['person']} · {t['state']} · {t['due']} 前" for t in tasks]
        return result("待接手" if mine else "当前分工","\n".join(lines),
                      [key for t in tasks for key in [t['decision'],*t['history']]])
    if re.search("教训|踩坑|踩过.*坑|注意什么|吃过.*亏|遇到什么",text):
        records=[r for r in evidence if r["kind"]=="踩坑" or r["kind"]=="已核摘录" and r['extra'].get('reason')=="踩坑"]
        return result("复盘",'\n'.join(r['content'] for r in records) or "还没有已核实的踩坑记录。",[r['ref'] for r in records])
    if not re.search("办在|在哪|哪里|哪儿|场地|定在|地点|谁定|谁决定|谁拍板|为什么选|决议|决定|报告厅|广场|裁决|为什么改|选址",text):
        return result("需澄清","可问本届场地、谁做的决定、往届决议、分工和踩坑记录。")
    claims=[r for r in evidence if r['kind']=='提案']
    verdict=next((r for r in evidence if r["kind"]=="裁决"),None)
    if not verdict:
        return result("分歧" if len(claims)>1 else "未裁决",
            "场地未裁决。"+'。'.join(r["author"]+' 提议「'+r["content"]+'」' for r in claims)+"。须由负责人明确确认。",
            [r["ref"] for r in claims])
    quote=verdict["content"]
    source=[r['ref'] for r in claims if r['content']==quote and r['ref'] in verdict["parents"]]
    return result("本届裁决",f"本届采用「{quote}」。{verdict['author']} 于 {verdict['day']} 作出决定。{verdict['extra']['reason']}",
                  [verdict["ref"],*source])

def attach(report,text,role,day):
    if text:
        info=ask(report,text,role,day)
        report['inquiry']=info
        report['answer']=info['text']
