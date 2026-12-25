"""A second, explicitly elective arithmetic rehearsal. No inference that a calculus
error implies an arithmetic problem. Save skill labels only after confirmation.
"""
from fractions import Fraction
from math import gcd,lcm
import re
if __package__:
    from . import fraction_return
    from .skill_priority import priority
    from .privacy import blocked,clean
    from .track_memory import result,wall_day
else:
    import fraction_return
    from skill_priority import priority
    from privacy import blocked,clean
    from track_memory import result,wall_day

PROMPT="分数阶梯"
COMMANDS={"frac_begin","frac_hint","frac_save","frac_pick"} | fraction_return.COMMANDS
LABELS=("选公分母","等值改写","分子相减","约成最简")
CHOICES=(*LABELS,"抄写失误","还不确定")
POOL=((3,4,1,6),(7,9,2,9),(5,6,1,6),(1,2,1,6),(3,5,1,4),(4,5,2,5),
    (5,8,1,8),(5,6,1,3),(7,10,1,5),(7,12,1,12),(4,7,1,7),(3,4,1,12),
    (2,3,1,5),(7,8,3,8),(3,10,1,10),(3,5,1,10),(5,9,1,6),(9,10,1,10),
    (4,9,2,9),(5,12,1,4),(5,7,1,6),(11,12,3,4),(5,8,1,4),(3,8,1,8))
HINTS=("找一个能被两个原分母整除的正数。公分母可以比最小公倍数更大。",
       "每个分母乘了几，自己的分子也要乘几。分别写出两个新分子。",
       "把两项变成同一分母后，只在分子上做减法，分母保持不动。",
       "看最后的分子和分母能否同时除以某个大于一的整数。",
       "先把你写的两个分子代回各自分母，确认有没有调换顺序。",
       "先选公分母，再等值改写，最后求差。每次只检查一件事。")


def skills(i):
    a,b,c,d=POOL[i]
    m=lcm(b,d)
    return ((LABELS[0],LABELS[1]) if b!=d else ())+ (LABELS[2],)+(
        (LABELS[3],) if gcd(a*(m//b)-c*(m//d),m)>1 else ())


def worked(i):
    a,b,c,d=POOL[i]
    m=lcm(b,d)
    x,y=a*(m//b),c*(m//d)
    simplify=f"{x-y}/{m} = " if gcd(x-y,m)>1 else ""
    return [f"{a}/{b} − {c}/{d}　可以选 {m} 作公分母。",
            f"{a}/{b} = {x}/{m}，{c}/{d} = {y}/{m}。",
            f"({x} − {y}) / {m} = {simplify}{Fraction(x-y,m)}"]


def eligible(practice):
    # Even an unsuccessful attempt may have a second parent, the hint.
    return [x for x in practice[-24:] if x["extra"]["outcome"] not in ("提示后完成","核对后完成")
            and x["extra"]["cause"]!="抄写失误" and len(x.get("parents",()))<=1]


def observed(practice):
    return [(skills(int(x["extra"]["lesson"])),x["extra"]["outcome"]=="再练一步")
            for x in eligible(practice)]


def alternatives(practice,current):
    # Deliberately different exercises. The learner selects a step, never an error.
    recent={int(r["extra"]["lesson"]) for r in practice[-3:]}|{current}
    result=[]
    for n,label in enumerate(LABELS):
        def suitable(i):
            a,b,c,d=POOL[i]
            return (b%d!=0 and d%b!=0 if n==0 else
                    b!=d and (b%d==0 or d%b==0) if n==1 else
                    skills(i)==(LABELS[2],) if n==2 else
                    b==d and LABELS[3] in skills(i))
        pool=[i for i in range(len(POOL)) if i not in recent and suitable(i)]
        if not pool:continue
        i=min(pool,key=lambda p:(sum(int(r["extra"]["lesson"])==p for r in practice),p))
        a,b,c,d=POOL[i]
        result.append(dict(label=label,index=i,exercise=f"{a}/{b} − {c}/{d}"))
    return result


def choose(practice):
    if not practice:return 0
    recent=[int(x["extra"]["lesson"]) for x in practice[-3:]]
    seen=observed(practice)
    last=practice[-1]["extra"]
    focus=last["cause"] if last["outcome"]=="再练一步" else None
    candidates=[i for i in range(len(POOL)) if i not in recent]
    if focus in LABELS:candidates=[i for i in candidates if focus in skills(i)]
    def rank(i):
        risk=priority(skills(i),seen)
        count=sum(int(p["extra"]["lesson"])==i for p in practice)
        return risk-.08*count,-(i-len(practice))%len(POOL)
    return max(candidates,key=rank)


def inspect(task,params):
    if params.get("question_id")!=task["id"]:raise ValueError("练习已变更，请重新读取。")
    vals=[clean(params.get(k,"")) for k in ("base","left","right")]
    if not all(re.fullmatch(r"-?\d{1,6}",s) for s in vals):
        raise ValueError("前三格填写整数，每格不超过六位。输入格式不计错。")
    m,u,v=map(int,vals)
    s=clean(params.get("total","")).replace("−","-")
    if m<1 or not re.fullmatch(r"-?\d{1,7}(?:\s*/\s*\d{1,7})?",s):
        raise ValueError("公分母须为正整数，最后一格用分数或整数，例 1/2。")
    pieces=[int(x) for x in s.split("/")]
    if not pieces[-1] and len(pieces)==2:raise ValueError("分母不能为零。输入格式不计错。")
    value=Fraction(*pieces)
    a,b,c,d=task["coeff"]
    ok=m%b==m%d==0
    equivalent=u*b==m*a and v*d==m*c
    correct=value==Fraction(a,b)-Fraction(c,d)
    simple=correct and (len(pieces)==1 or gcd(*pieces)==1)
    checks=[ok,equivalent,correct,simple]
    first=next((name for name,x in zip(LABELS,checks) if not x),"")
    message="所有数值都吻合。" if not first else "先检查「"+first+"」。"
    if first=="约成最简":message+="差的数值吻合，继续把它约成最简分数。"
    elif first and correct:message+="最终数值吻合，中间还有一步待核对。"
    return dict(first=first,correct=not first,checks=checks,message=message)


def available(view):
    return view.mode!="empty" and not blocked("换元法 分数 通分 约分 练习 学习 数学 错题",view.boundaries)


def sheet(view,day,*,include_history=False):
    if not available(view):return None
    rows=view.read("小满","换元法",day,domains=["private"])
    roots=[r for r in rows if r["kind"]=="分数起点" or r["kind"]=="错题" and r["extra"].get("cause")=="遗漏常数因子"]
    if not roots:return None
    root=roots[-1]
    history=[]
    chain={root["ref"]}
    for r in rows:
        if r["kind"] in ("分数复盘","分数提示","分数自选") and chain.intersection(r["parents"]):
            chain.add(r["ref"])
            history.append(r)
    practice=[r for r in history if r["kind"]=="分数复盘"]
    hint=history[-1] if history and history[-1]["kind"]=="分数提示" else None
    prior=history[:-1] if hint else history
    picked=prior[-1] if prior and prior[-1]["kind"]=="分数自选" else None
    idx=int(picked["extra"]["lesson"]) if picked else choose(practice)
    a,b,c,d=POOL[idx]
    ref=picked or (practice[-1] if practice else root)
    if picked:focus=picked["extra"]["reason"]
    elif not practice:focus=LABELS[0]
    elif ref["extra"]["outcome"]=="再练一步":focus=ref["extra"]["cause"]
    else:focus=skills(idx)[0]
    task=dict(id=ref["ref"],index=idx,coeff=list(POOL[idx]),exercise=f"{a}/{b} − {c}/{d}",skills=list(skills(idx)))
    data=dict(initial=not practice,focus=focus,task=task,attempts=len(practice),choices=list(CHOICES),
        relabelled=any(e["extra"]["reason"]=="本人修正" for e in practice),
        revised=sum(r["extra"]["outcome"]=="核对后完成" for r in practice),
        assisted=sum(r["extra"]["outcome"]=="提示后完成" for r in practice),
        independent=sum(r["extra"]["outcome"]=="独立完成" for r in practice))
    data.update(usable=len(observed(practice)),picked=focus if picked else "",
                options=[] if picked or hint else alternatives(practice,idx))
    if practice:data["worked"]=worked(int(practice[-1]["extra"]["lesson"]))
    if hint:data["hint"]=HINTS[CHOICES.index(focus)]
    anchors=[root]+practice[-2:]+([picked] if picked else [])+([hint] if hint else [])
    booking=fraction_return.get(view,rows,practice,wall_day())
    if booking:
        data["delay"],links=booking
        anchors.extend(r for r in links if r not in anchors)
    if include_history:return data,anchors,practice
    return data,anchors


def ranking(view,day,p):
    if __package__:from .cohort_order import order
    else:from cohort_order import order
    record=sheet(view,day,include_history=True)
    if not record or record[0]["task"]["id"]!=p.get("question_id") or not record[0]["options"]:
        raise ValueError("练习已变化或不可换题，请回到分数阶梯。")
    data,_,practice=record
    seen={int(x["extra"]["lesson"]):int(x["extra"]["outcome"]=="再练一步") for x in eligible(practice)}
    return order(data["options"],seen,p)


def show(view,day,check=None):
    current=sheet(view,day)
    if not current:
        if check is not None:raise ValueError("没有可核对的题目。")
        return result("由你选择起点","目前没有可用练习依据。")|dict(fraction_mode=True,
            can_begin=available(view) and view.mode=="local")
    d,anchors=current
    if check is not None:d["feedback"]=inspect(d["task"],check)
    line=("你曾记录过微分系数的卡点。这里可以单独检查分数运算，两者不一定相关。"
          if d["initial"] and anchors[0]["kind"]=="错题" else "你选择了分数减法。"
          if d["initial"] else "先参考自己确认的卡点，再按最近独立作答涉及的步骤选择变式。")
    if d["picked"]:line="你选了「"+d["picked"]+"」。选题只影响这一题，不计为失误。"
    return result("分数阶梯",line+" 这次试试 "+d["task"]["exercise"]+"。",anchors)|dict(
        fraction_mode=True,fraction=d)


def change(view,day,action,p):
    if p.get("consent") is not True:raise PermissionError("请先确认记录范围。")
    record=sheet(view,day)
    if action in fraction_return.COMMANDS:
        return fraction_return.change(view,day,p,record[0].get("delay") if record else None,wall_day())
    def save(kind,content,parents=(),**meta):
        view.save("private","小满","换元法",kind,day,"分数阶梯",content,parents=parents,step=str(wall_day()),**meta)
    if action=="frac_begin":
        if view.mode!="local" or not available(view) or record:
            raise ValueError("当前无法另选起点。")
        save("分数起点","我选择分数减法。")
        return "已选择分数减法，没有增加错误次数。"
    if not record or record[0]["task"]["id"]!=p.get("question_id"):raise ValueError("本题已变化。")
    d,anchors=record
    refs=[d["task"]["id"]]
    if action=="frac_pick":
        item=next((choice for choice in d["options"] if choice["label"]==p.get("value")),None)
        if not item:raise ValueError("请在取提示前选择当前可用的练习，每题仅可自选一次。")
        save("分数自选","这次我想练习"+item["label"]+"。",refs,reason=item["label"],lesson=str(item["index"]))
        return "已选择本题，不增加答题或错误次数。"
    if action=="frac_hint":
        if "hint" in d:raise ValueError("已经提供过提示。")
        save("分数提示","本题使用了提示。",refs)
        return "这次按辅助练习记录。"
    f=inspect(d["task"],p)
    cause=p.get("cause") or f["first"]
    if cause and (cause not in CHOICES or f["correct"]):raise ValueError("请核对自己的卡点。")
    if "hint" in d:refs.append(anchors[-1]["ref"])
    outcome=("提示后完成" if "hint" in d else "核对后完成" if p.get("_revised") else "独立完成") if f["correct"] else "再练一步"
    why="本人修正" if cause!=f["first"] else "数值核对" if f["correct"] else "本人确认"
    save("分数复盘",outcome+" · "+(cause or d["focus"]),refs,cause=cause or d["focus"],
         reason=why,lesson=str(d["task"]["index"]),outcome=outcome)
    return outcome+"。仅保留步骤标签和题号，不保存作答数值。"
