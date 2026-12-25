"""Assignments derived from a current club decision. Team decisions and history stay distinct."""
from datetime import date,timedelta
from collections import Counter
import re

if __package__:
    from . import public_history
    from .privacy import guard, normalized, screen
else:
    import public_history
    from privacy import guard, normalized, screen

MEMBERS=("阿岚","新成员")
TEMPLATES=("入口引导","布置签到区","检查雨天通道","核对志愿者排班","准备纸质地图")
COMMANDS=frozenset(("assign","take","deliver","delegate","return_work","verify_task"))
KINDS=frozenset(("分派","签收","改派","交付单","退回","验收"))
STATES={"分派":"待接手","改派":"待接手","签收":"进行中","交付单":"待验收","退回":"待修订","验收":"已验收"}
NEXT={"待接手":("take",),"进行中":("deliver",),"待修订":("deliver",),"待验收":("verify_task","return_work"),"已验收":()}


def courteous(value,limit=96):
    text=guard(value,limit)
    if screen(text)["level"]=="仅本人":
        raise ValueError("个人情绪和边界不进入团队记忆。")
    if re.search("私生活|八卦|绯闻|家事|暗恋|恋情|私下|小道消息|打听|听说|人品|不靠谱|没用的人|能力太差|蠢货|工资|家庭情况|情感关系|挂科|成绩单|偷拍|病情",normalized(text)):
        raise ValueError("团队档案只收工作事实和依据。请删除个人评价、传闻或私事。")
    return text


def unpack(rows,decision,day):
    if not decision:
        return [],[]
    # A history is a linear series, scoped by both the current verdict and its own job.
    tasks,used=[],[]
    by={}
    for r in rows:
        if r["kind"] not in KINDS or decision not in r["parents"]:
            continue
        meta=r["extra"]
        if r["kind"]=="分派":
            task=dict(ref=r["ref"],title=r["content"],person=meta["person"],due=meta["due"],
                      history=[],decision=decision)
            tasks.append(task)
            by[r["ref"]]=task
        else:
            task=by.get(meta.get("job"))
            if not task or task["head"] not in r["parents"]:
                continue
            if r["kind"]=="改派":
                task["person"]=meta["person"]
        task["history"].append(r["ref"])
        task.update(state=STATES[r["kind"]],head=r["ref"])
        task["overdue"]=task["due"]<str(day) and task["state"]!="已验收"
        used.append(r)
    return tasks,used


def enrich(view,day,role,d):
    if role=="访客" or not d.get("evidence"):
        return
    rows=view.read(role,"迎新日",day,domains=["club"])
    archived=[e for e in rows if e["kind"]=="往届决议"]
    if archived:
        for e in archived:public_history.mark_archive(e)
        counts=Counter(e["day"] for e in archived)
        d["precedents"]=[dict(date=r["day"],person=r["extra"]["person"],source=r["source"],
                         scope=r["extra"].get("scope",""),citation=r.get("citation"),parallel=counts[r["day"]]>1,
                         decision=r["content"],reason=r["extra"]["reason"],ref=r["ref"]) for r in archived]
        d["evidence"].extend(archived)
        for item,stored in zip(d["precedents"],archived):
            label="往届 · "+item["date"]+(" · 同日多份记录，待核对" if item["parallel"] else "")
            value=item["person"]+" 决定"+item["decision"]+"。原因是"+item["reason"]+"。见《"+item["source"]+"》"
            if item.get('scope'):value=item['scope']+" · "+value
            if item.get('citation'):value=public_history.line(stored)
            d["details"].append((label,value))
    if d.get("state")!="resolved":
        return
    decision=next(e for e in d["evidence"] if e["kind"]=="裁决")
    tasks,events=unpack(rows,decision["ref"],day)
    d["assignments"]=tasks
    d["evidence"].extend(events)
    for task in tasks:
        if task["state"]!="已验收":
            task["actions"]=(["delegate"] if role=="林舟" else [])
            for move in NEXT[task["state"]]:
                if role==("林舟" if move in ("return_work","verify_task") else task["person"]):
                    task["actions"].append(move)
        else:
            task["actions"]=[]
        d["details"].append((task["title"]," · ".join([task["person"],task["due"],task["state"]])))
    if tasks:
        count=sum(t["state"]=="已验收" for t in tasks)
        d["answer"]+=f" 另有 {len(tasks)} 项分工，已验收 {count} 项。"
    d["task_choices"]=list(TEMPLATES)


def calendar(value):
    try:
        day=date.fromisoformat(value)
        if str(day)!=value:raise ValueError()
        return day
    except (ValueError,TypeError):
        raise ValueError("请输入完整的年、月、日。") from None


def archive(view,day,role,params):
    if role!="林舟" or params.get("consent") is not True or view.mode!="local":
        raise PermissionError("仅负责人可确认收录已授权的本机资料。")
    extra={}
    if 'public_case' in params:
        item=public_history.lookup(params['public_case'])
        # Fixed public records and manual entry are mutually exclusive.
        if set(params).intersection(('due','source','value','person','reason','scope')):
            raise ValueError("请勿合并公开案例和自行填入的资料。")
        params={**item,'due':item['day']}
        extra['edition']=item['code']
    if params.get("scope"):
        extra["scope"]=courteous(params["scope"],20)
    stamp=calendar(params.get("due"))
    if not day-timedelta(days=3653)<=stamp<day:
        raise ValueError("请填写十年内早于当前场次的日期。")
    person=courteous(params["person"],16)
    source=courteous(params["source"],32)
    text=courteous(params["value"],72)
    reason=courteous(params["reason"],96)
    past=[r for r in view.read(role,"迎新日",day,domains=["club"]) if r["kind"]=="往届决议"]
    if len(past)>=12 or any(r["day"]==str(stamp) and normalized(text)==normalized(r["content"]) and
        normalized(r["extra"].get("scope",""))==normalized(extra.get("scope","")) for r in past):
        raise ValueError("该决议已收录，或本次演示已达到十二条。")
    view.save("club",role,"迎新日","往届决议",stamp,source,text,person=person,reason=reason,**extra)
    return "已作为往届经验归档，没有替代本届决议。"


def remove_archive(view,day,role,params):
    """Withdraw only a visible, host-entered historical note, never a current decision."""
    if role!="林舟" or params.get("consent") is not True or view.mode!="local" or view.omit:
        raise PermissionError("仅负责人可确认撤回本机往届记录。")
    ref=params.get("ref")
    visible=view.read(role,"迎新日",day,domains=["club"])
    if not any(r["ref"]==ref and r["author"]==role and r["kind"]=="往届决议" for r in visible):
        raise PermissionError("请选取本人收录的往届记录。")
    if view.store.erase(role,ref)!=1 or any(r["ref"]==ref for r in view.read(role,"迎新日",day,domains=["club"])):
        raise RuntimeError("未能核实往届记录的撤回结果。")
    return "已撤回这一份往届记录。交接单已更新，本届场地和分工保持不变。"


def change(view,day,role,action,params,report):
    if role=="访客" or action in ("assign","delegate","return_work","verify_task") and role!="林舟":
        raise PermissionError("该席位不能执行此操作。")
    if report.get("state")!="resolved":
        raise ValueError("须先确定本届场地，才能分配相关任务。")
    verdict=next(r["ref"] for r in report["evidence"] if r["kind"]=="裁决")
    rows=view.read(role,"迎新日",day,domains=["club"])
    tasks,_=unpack(rows,verdict,day)
    cloud=view.mode=="cloud"
    if action=="assign":
        person=params.get("person")
        due=calendar(params.get("due"))
        if not day<=due<=day+timedelta(days=90) or person not in MEMBERS:
            raise ValueError("请选择承办成员及 90 天内的期限。")
        if cloud and params.get("choice") not in TEMPLATES:
            raise PermissionError("联网场景请从模板选择，不接受自填内容。")
        title=params["choice"] if cloud else courteous(params.get("value"),40)
        if len(tasks)>=8 or any(normalized(title)==normalized(t["title"]) for t in tasks):
            raise ValueError("这个任务已经存在，或本次分工已达八项。")
        view.save("club",role,"迎新日","分派",day,"分工单",title,parents=[verdict],person=person,due=str(due))
        return "已绑定裁决和承办人，等对方接手。"
    job=next((x for x in tasks if x["ref"]==params.get("ref")),None)
    if not job:
        raise ValueError("找不到本届当前任务，请重新读取。")
    if action in ("take","deliver") and job["person"]!=role:
        raise PermissionError("只有现任承办人可以签收或提交。")
    if job["state"]=="已验收" or action!="delegate" and action not in NEXT[job["state"]]:
        raise ValueError("当前阶段无法执行该操作。")
    if len(job["history"])>=28 and action not in ("deliver","verify_task","take"):
        raise ValueError("该任务交接次数已达上限，请完成验收。")
    who=job["person"]
    if action=="delegate":
        who=params.get("person")
        if who not in MEMBERS or who==job["person"]:
            raise ValueError("请指定另一位有效承办人。")
        kind,text="改派","轮值交班" if cloud else courteous(params.get("reason"))
        text=job["person"]+" 交给 "+who+" · "+text
    elif action=="take":
        kind,text="签收","我已核对当前场地及期限。"
    elif action=="deliver":
        kind,text="交付单","按分工核对完毕，请验收。" if cloud else courteous(params.get("value"))
    elif action=="return_work":
        kind,text="退回","请补充核验依据。" if cloud else courteous(params.get("reason"))
    elif action=="verify_task":
        kind,text="验收","已复核交付内容。"
    else:
        raise ValueError("未知任务操作。")
    view.save("club",role,"迎新日",kind,day,"执行单",text,parents=[verdict,job["head"]],
              person=who,job=job["ref"])
    return "已更新「"+job["title"]+"」，当前为"+STATES[kind]+"。"
