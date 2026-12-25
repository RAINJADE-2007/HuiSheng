"""Actual event dates, not replay dates, drive the personal activity calendar."""
from collections import Counter
from datetime import date,timedelta
if __package__:
    from . import step_tutor,fraction_lab
    from .track_memory import result
    from .privacy import blocked
else:
    import step_tutor,fraction_lab
    from track_memory import result
    from privacy import blocked

PROMPT="我的学习月历"



def monthly_returns(view,rows,agenda,cited):
    """Use actual local response dates. Do not count a timed return as a new worksheet."""
    if (view.mode!="local" or not fraction_lab.available(view) or
        blocked("隔日预约 隔日回看 复测",view.boundaries)):return []
    by_ref={r['ref']:r for r in rows}
    output=[]
    seen=set()
    for r in rows:
        if r['kind']!='隔日首答' or len(r['parents'])!=1:continue
        x=r["extra"]
        stamp=x['step']
        if stamp not in agenda:continue
        book=by_ref.get(r["parents"][0])
        if not book or book["kind"]!="隔日预约" or book["ref"] in seen:continue
        b=book["extra"]
        if b["cause"]!=x["cause"] or b["due"]>stamp:continue
        since=date.fromisoformat(b["step"])
        actual=(date.fromisoformat(stamp)-since).days
        planned=(date.fromisoformat(b['due'])-since).days
        if planned not in (1,3,7,14) or actual<planned:continue
        output.append(dict(ref=r["ref"],booking=book["ref"],cause=x["cause"],date=stamp,
                           passed=x["outcome"]=="吻合",planned=planned,days=actual))
        agenda[stamp]["returns"]+=1
        for record in (book,r):
            if record not in cited:cited.append(record)
        seen.add(book["ref"])
    return sorted(output,key=lambda r:r["date"],reverse=True)

def show(view,day):
    now=step_tutor.today()
    first=now-timedelta(days=29)
    pause=view.mode=="empty" or blocked("换元法 数学 学习 积分 错题 练习",view.boundaries)
    rows=[] if pause else view.read("小满","换元法",day,domains=["private"])
    groups=Counter()
    agenda={str(first+timedelta(days=i)):Counter() for i in range(30)}
    seed=simulated=quiz_ok=quiz_total=0
    own=[]
    cited=[]
    strategies=Counter()
    labels=Counter()
    for r in rows:
        if r["kind"].startswith("分数") and not fraction_lab.available(view):continue
        x=r["extra"]
        stamp=x.get("step",r["day"])
        if stamp not in agenda:continue
        if r["ref"].startswith(("S-","M-")) and r["kind"]=="错题":
            seed+=1
            agenda[stamp]["seed"]+=1
        elif r["source"]=="七日复测模拟":
            simulated+=1
            agenda[stamp]["simulated"]+=1
        elif r["kind"]=="变式自测":
            if blocked("变式 自测",view.boundaries):continue
            quiz_total+=1
            quiz_ok+=int(x["outcome"]=="吻合")
            agenda[stamp]["quiz"]+=1
        elif r["kind"] in ("分数复盘","拆步练习"):
            groups[x["outcome"]]+=1
            agenda[stamp]["own"]+=1
            if x["outcome"]=="再练一步":labels[x["cause"]]+=1
            if r["kind"]=="拆步练习" and x.get("reason") in step_tutor.THOUGHTS:
                strategies[x["reason"]]+=1
            own.append(r)
        else:continue
        cited.append(r)
    status=step_tutor.load(view,day) if not pause else None
    due_now=False
    start=due=""
    if status:
        scheme,anchors=status
        due=scheme.get("due","")
        due_now=bool(scheme.get("retest"))
        if "task" in scheme:start=step_tutor.PROMPT
        for rec in anchors:
            if rec not in cited:cited.append(rec)
    last=own[-1] if own else None
    # A due retest has priority over repeating an immediately corrected exercise.
    worksheet=fraction_lab.sheet(view,day) if not pause else None
    delayed=worksheet[0].get("delay") if worksheet else None
    if not pause and not due_now:
        if worksheet and (worksheet[0]["picked"] or not start or last and last["kind"]=="分数复盘"):
            start=fraction_lab.PROMPT
            for rec in worksheet[1]:
                if rec not in cited:cited.append(rec)
    status="到期复测" if due_now else "继续练习" if start else "等待复测" if due else "可先选择一个起点"
    if pause:status="当前不读取学习记录"
    returns=monthly_returns(view,rows,agenda,cited)
    plan=dict(returns=returns,quiz=[quiz_ok,quiz_total],seed=seed,simulated=simulated,own=len(own),next=start,due_now=due_now,due=due,
          assisted=groups["提示后完成"],revised=groups["核对后完成"],
          independent=groups["独立完成"],retry=groups["再练一步"],
          strategies=[dict(label=k,count=v) for k,v in strategies.most_common()],
          hot=[dict(label=k,count=v) for k,v in labels.most_common(3)],
          calendar=[dict(date=k,quiz=v["quiz"],own=v["own"],seed=v["seed"],simulated=v["simulated"],returns=v["returns"]) for k,v in agenda.items()])
    if delayed and delayed["status"] in ("等待","到期"):
        plan.update(fraction_due=delayed["due"],fraction_ready=delayed["status"]=="到期")
        for rec in worksheet[1]:
            if rec not in cited:cited.append(rec)
        if plan["fraction_ready"] and not due_now:
            start=plan["next"]=fraction_lab.PROMPT
            status="分数回看到期"
    body=f"近 30 天确认 {len(own)} 次分步或分数复盘，独立完成 {groups['独立完成']} 次。"
    if not own:body="还没有本人确认的分步或分数练习。"
    if due:body+=" 下次换元复测在 "+due+"。"
    if "fraction_due" in plan:body+=" 分数回看在 "+plan["fraction_due"]+"。"
    if start:body+=f" 下一项是「{start}」。"
    return result(status,body if not pause else "本页没有读取练习历史。",cited)|dict(month_mode=True,learning=plan)


def share(report,params):
    d=report["learning"]
    if not d["own"] or params.get("consent") is not True:
        raise PermissionError("需要本档已确认的练习，并明确同意导出统计。")
    return dict(confirmed=d["own"],independent=d["independent"],assisted=d["assisted"],
                revised=d["revised"],retry=d["retry"])
