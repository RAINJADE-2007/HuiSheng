"""A worked substitution exercise with learner-correctable first divergence and dated retests."""
from datetime import date,datetime,timedelta
from fractions import Fraction
from collections import Counter

if __package__:
    from .track_memory import parse_answer,coach,result,ZONE
    from .privacy import blocked
else:
    from track_memory import parse_answer,coach,result,ZONE
    from privacy import blocked

PROMPT="按步骤复盘"
CHOICES=("端点代换","微分系数","积分计算","抄写失误","还不确定")
COMMANDS=frozenset(("choose_topic","step_hint","save_steps"))
KINDS=frozenset(("取提示","拆步练习"))
GAPS=(1,3,7,14)
THOUGHTS=("直接沿用原区间","按大小重排了端点","把系数放在分子","忘了先求原函数","只算了上端点","先画图再核对","想先独立试算")
HINTS={
    "端点代换":"先不碰积分。把 x 的起点和终点分别代入 u，保持原先的顺序，不要重新按大小排序。",
    "微分系数":"对代换式两边求微分，写成 du = a dx。现在让 dx 单独留在等号左边。",
    "积分计算":"把 u 的指数加一，再除以新的指数。用上端点的原函数值减去下端点的值，最后乘微分系数。",
    "抄写失误":"把两个新端点分别代回去，核对它们是否对应原来的两个 x，再看符号。",
    "还不确定":"逐行计算，先算新端点，再核对 dx 前的倍数，最后算定积分。"
}


def today():
    return datetime.now(ZONE).date()


def problem(index,focus,identifier):
    # Alternate negative slopes and signed intervals; keep every step exact in Q.
    a=(2,3,-2,4,-3,5,-4)[index%7]
    if focus=="微分系数" and index%2:a=-abs(a)
    b=1+(index*3)%5
    lo=-(index%3)
    hi=2+(index%4)
    n=1+int(index>=2 and index%3!=1)
    core=f"{a}x + {b}".replace("-","−")
    power="²" if n==2 else ""
    sign=" 下限对应起点，即使它的数值更大。" if a<0 else ""
    text=f"求 ∫ 从 x = {lo} 到 {hi} 的 ({core}){power} dx。令 u = {core}。"+sign
    return dict(id=identifier,coeff=[a,b,lo,hi,n],variable=core,power=power,exercise=text)


def worked_example(task):
    """Show arithmetic for a closed sheet. Never reconstruct the learner's inputs."""
    a,b,lo,hi,n=task["coeff"]
    left,right=a*lo+b,a*hi+b
    factor=Fraction(1,a)
    top,base=right**(n+1),left**(n+1)
    power="²" if n==1 else "³"
    def signed(x):return f"({x})" if x<0 else str(x)
    return [
        f"x = {lo} → u = {a} × {signed(lo)} + {b} = {left}。"
        f"x = {hi} → u = {a} × {signed(hi)} + {b} = {right}。",
        f"du = {a} dx，因此 dx = {factor} × du。",
        f"原函数取 u{power} / {n+1}。{factor} × ({signed(top)} − {signed(base)}) / {n+1} = "
        +str(factor*Fraction(top-base,n+1))]


def inspect(task,params):
    if params.get("question_id")!=task["id"]:
        raise ValueError("原练习已更新，请重新打开这一题。")
    a,b,lo,hi,n=task["coeff"]
    l,r=a*lo+b,a*hi+b
    expected=(f"{l},{r}",str(Fraction(1,a)),str(Fraction(r**(n+1)-l**(n+1),a*(n+1))))
    checks=[]
    for kind,field,key in zip(CHOICES,("bounds","factor","total"),expected):
        checks.append(dict(label=kind,ok=parse_answer(params.get(field,""),key)))
    first=next((i for i,m in enumerate(checks) if not m["ok"]),None)
    if first is None:
        line="三处数值都吻合。能不看提示再做一道，才记为独立完成。"
        return dict(ok=True,checks=checks,suggestion="",message=line)
    line="最先出现差异的是第 "+str(first+1)+" 步。"
    if first==0:
        if parse_answer(params["bounds"],f"{lo},{hi}"):line+="填写的是原来的 x 端点。"
        elif parse_answer(params["bounds"],f"{r},{l}"):line+="两个新端点的次序相反。"
    if first==1 and parse_answer(params["factor"],str(a)):
        line+="你填的倍数对应 du 与 dx 的比值，题目要反过来。"
    if first<2 and checks[2]["ok"]:line+="最后一步数值吻合，仍需核对前面的推导。"
    return dict(ok=False,checks=checks,suggestion=CHOICES[first],message=line)


def load(view,day):
    if view.mode=="empty" or blocked("换元法 积分 学习 数学 错题 练习",view.boundaries):
        return None
    rows=view.read("小满","换元法",day,domains=["private"])
    attempts=[e for e in rows if e["kind"]=="拆步练习"]
    drill=coach(view,day)
    bases=[r for r in drill["evidence"] if r["kind"] in ("错题","通过","复测通过")]
    if not bases:bases=[r for r in rows if r["kind"]=="自选起点"][-1:]
    if not bases and not attempts:return None
    source=attempts[-1] if attempts else bases[-1]
    anchors=[source] if attempts else bases
    hint=next((e for e in reversed(rows) if e["kind"]=="取提示" and source["ref"] in e["parents"]),None)
    focus=source["extra"].get("cause","")
    if focus not in CHOICES:
        focus={"忘记换上下限":"端点代换","遗漏常数因子":"微分系数"}.get(focus,"积分计算")
    streak=0
    for r in reversed(attempts):
        if r["extra"]["outcome"]!="独立完成":break
        streak+=1
    statuses=Counter(r["extra"]["outcome"] for r in attempts)
    issues=Counter(r["extra"]["cause"] for r in attempts if r["extra"]["outcome"]=="再练一步")
    corrections=sum(r["extra"].get("lesson")=="本人修正" for r in attempts)
    status=dict(focus=focus,attempts=len(attempts),streak=streak,assisted=statuses["提示后完成"],
                independent=statuses["独立完成"],revised=statuses["核对后完成"],corrections=corrections,issues=dict(issues),
                recent=[dict(day=r["extra"]["step"],result=r["extra"]["outcome"],focus=r["extra"]["cause"])
                        for r in attempts[-5:]])
    # The recipe records the parameters of the assigned problem, even if the
    # learner chose a different focus afterwards. Earlier saves lack it.
    recipe=source["extra"].get("worksheet","")
    if attempts and recipe.startswith("v1|"):
        _,index,mode=recipe.split("|")
        prior=problem(int(index),CHOICES[int(mode)],"")
        status["worked"]=dict(ref=source["ref"],focus=focus,exercise=prior["exercise"],
                              lines=worked_example(prior),advice=HINTS[focus],date=source["extra"]["step"])
    due=None
    if streak:
        due=date.fromisoformat(source["extra"]["step"])+timedelta(days=GAPS[min(streak-1,len(GAPS)-1)])
    if due and today()<due:
        status.update(due=due.isoformat(),remaining=(due-today()).days)
    else:
        status.update(task=problem(len(attempts),focus,source["ref"]),choices=list(CHOICES),thoughts=list(THOUGHTS))
        if due:status["retest"]=True
        if hint:
            status["hint"]=HINTS[focus]
            anchors=anchors+[hint]
    return status,anchors


def show(view,day,params=None):
    record=load(view,day)
    if not record:
        if params is not None:raise ValueError("没有可核验的练习依据，未记录。")
        return result("从一步开始","当前没有可用的换元练习依据。你可以从本机自选一个起点。")|dict(step_mode=True,
                       can_begin=view.mode=="local" and not blocked("积分 换元法 数学 学习 错题 练习",view.boundaries))
    status,anchors=record
    if params is not None:
        if "task" not in status:raise ValueError("下一次复测还没有到期。")
        feedback=inspect(status["task"],params)
        if feedback["ok"]:
            feedback["message"]=("三处数值吻合。用过提示，这次记为辅助练习，下次换一道题独立尝试。"
                if status.get("hint") else "三处数值吻合。保存后按实际日期安排下一次独立复测。")
        status["feedback"]=feedback
    if "task" in status:
        text="这次重点核对「"+status["focus"]+"」。"+status["task"]["exercise"]
    else:
        text="你已独立完成这一步。下次复测在 "+status["due"]+"，届时会更换参数。"
    return result("三步复盘",text,anchors)|dict(step_mode=True,diagnostic=status)


def change(view,day,action,params):
    if params.get("consent") is not True:
        raise PermissionError("请先确认允许在本机记下这一步。")
    record=load(view,day)
    def save(kind,text,parents=(),**meta):
        view.save("private","小满","换元法",kind,day,"分步复盘",text,parents=parents,step=today().isoformat(),**meta)
    if action=="choose_topic":
        if view.mode!="local" or record or blocked("积分 换元法 数学 学习 错题 练习",view.boundaries):
            raise ValueError("当前不可创建自选起点。")
        save("自选起点","我想从换元法的端点代换开始练习。",cause="端点代换")
        return "已保存自选起点。没有增加错题次数。"
    if not record or not record[0].get("task") or record[0]["task"]["id"]!=params.get("question_id"):
        raise ValueError("原题已更新或尚未到期。请重新读取。")
    status,anchors=record
    parents=[r["ref"] for r in anchors]
    if action=="step_hint":
        if "hint" in status:raise ValueError("提示已经展开。")
        save("取提示","本题查看过提示。",parents)
        return "本题标记为辅助练习。"
    check=inspect(status["task"],params)
    cause=params.get("cause") or check["suggestion"]
    if cause and cause not in CHOICES or check["ok"] and cause:
        raise ValueError("请选择本次可以确认的卡点。")
    if check["ok"]:
        label="提示后完成" if "hint" in status else "核对后完成" if params.get("_revised") else "独立完成"
        cause=status["focus"]
        source="数值核对"
    else:
        label="再练一步"
        source="本人修正" if cause!=check["suggestion"] else "本人确认"
    recipe=f"v1|{status['attempts']}|{CHOICES.index(status['focus'])}"
    thought=params.get("thought","")
    if thought and thought not in THOUGHTS:raise ValueError("请选取一条已有的思路，或跳过。")
    save("拆步练习",f"{label} · {cause} · {source}",parents,
         cause=cause,lesson=source,outcome=label,worksheet=recipe,**({"reason":thought} if thought else {}))
    return label+"。仅保存复盘结果和引用关系，未保留原始作答。"
