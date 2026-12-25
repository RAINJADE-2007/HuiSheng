"""Private, opt-in delayed retrieval. A booking remains anchored to its own mistake.
The clock is the calendar date in the application time zone, independent of demo time.
"""
from datetime import date,timedelta
from math import lcm
import re
if __package__:
    from .privacy import clean,blocked
else:
    from privacy import clean,blocked

COMMANDS={"frac_book","frac_return"}
REASONS={"选公分母":("把分母相加了","只检查了一个分母","没找到最小的公倍数"),
         "等值改写":("只变了分母","左右两项用了同一个倍数","把两个倍数写反了"),
         "分子相减":("把分母也减了","颠倒了前后两项","改写后忘记再相减"),
         "约成最简":("数值对了就停下了","只约掉一部分","没有同时除以相同的数")}
GAPS=("1","3","7","14")

def variant(cause,index):
    # New numbers are independent of the submitted text. One skill at a time.
    if cause=="选公分母":
        a,b=((6,8),(4,10),(9,12),(8,14),(6,15),(10,12))[index%6]
        m=lcm(a,b)
        return f"1/{a} 和 1/{b} 的最小正公分母是 □。",str(m),f"{a} × {m//a} 和 {b} × {m//b} 都是 {m}，这是最小的正公倍数。"
    if cause=="等值改写":
        a,b,n=((2,5,4),(4,7,3),(3,8,5),(5,9,2),(3,7,6),(5,6,3))[index%6]
        return f"保持大小不变，{a}/{b} = □/{b*n}。",str(a*n),f"分母扩大到原来的 {n} 倍，分子也要乘 {n}，得到 {a*n}。"
    if cause=="分子相减":
        a,b,m=((4,3,11),(5,4,13),(3,5,17),(6,1,9),(2,4,7),(2,5,10))[index%6]
        return f"□/{m} − {b}/{m} = {a}/{m}。补出原来的分子。",str(a+b),f"同分母相减。反推时把减去的 {b} 加回 {a}，得到 {a+b}。"
    if cause=="约成最简":
        a,b,n=((2,3,6),(3,7,4),(3,5,5),(4,9,3),(5,8,6),(3,11,2))[index%6]
        return f"把 {a*n}/{b*n} 约成最简分数 □。",f"{a}/{b}",f"分子和分母同除以最大公因数 {n}，得到 {a}/{b}。"
    raise ValueError("需要一个已确认的具体步骤。")

def judge(cause,text,expected):
    text=clean(text)
    if cause=="约成最简":
        m=re.fullmatch(r"(\d{1,6})\s*/\s*(\d{1,6})",text)
        if not m or not int(m[2]):raise ValueError("请用分数填写，分母不能为零。格式问题不记为首答。")
        return "/".join(str(int(x)) for x in m.groups())==expected
    if not re.fullmatch(r"\d{1,6}",text):raise ValueError("请填写一个非负整数，格式问题不记为首答。")
    return int(text)==int(expected)

def get(view,rows,practice,now):
    if not practice or getattr(view,'mode','')!='local' or blocked("隔日预约 隔日回看 复测",view.boundaries):return None
    roots={r["ref"]:r for r in practice}
    branch={}
    pending=None
    last=None
    order={r["ref"]:n for n,r in enumerate(rows)}
    for r in rows:
        if r['kind'] not in ("隔日预约","隔日首答") or len(r["parents"])!=1:continue
        par=r["parents"][0]
        if par in roots:links=[roots[par]]
        elif par in branch:links=branch[par]
        else:continue
        if links[0]["extra"]["cause"] not in REASONS:continue
        branch[r["ref"]]=links+[r]
        if r["kind"]=="隔日预约":pending=branch[r["ref"]]
        else:
            if pending and pending[-1]['ref']==par:pending=None
            last=branch[r["ref"]]
    if pending:
        r=pending[-1]
        x=r["extra"]
        d=dict(id=r["ref"],cause=x["cause"],status="等待",due=x["due"],reason=x["reason"],round=int(x["lesson"])+1)
        if now>=date.fromisoformat(x["due"]):
            d.update(status="到期",exercise=variant(x["cause"],int(x["lesson"]))[0])
        return d,pending
    latest=practice[-1]
    # A pending older exercise may have been answered after newer practice.
    # Its solution must stay visible until the next regular practice.
    if last and order[last[-1]["ref"]]>order[latest["ref"]]:
        x=last[-1]["extra"]
        ok=x["outcome"]=="吻合"
        i=int(x["lesson"])
        task,_,tip=variant(x["cause"],i)
        gap=last[-2]["extra"]["edition"]
        return dict(id=last[-1]["ref"],status="已回看",cause=x["cause"],reason=x["reason"],
             suggestion=GAPS[min(3,GAPS.index(gap)+1)] if ok else "1",
             passed=ok,exercise=task,solution=tip,round=i+1),last
    x=latest["extra"]
    if x["outcome"]!="再练一步" or x["cause"] not in REASONS:return None
    used=sum(r["kind"]=="隔日首答" and r["extra"]["cause"]==x["cause"] and r["ref"] in branch for r in rows)
    return dict(id=latest["ref"],status="可预约",cause=x["cause"],suggestion="1",round=used,
                options=[*REASONS[x["cause"]],"只记这一步"]),[latest]

def change(view,day,p,target,now):
    if p.get("consent") is not True:raise PermissionError("请先确认要保留的记录。")
    if not target or target["id"]!=p.get("question_id"):raise ValueError("这份练习已变化。")
    cause=target["cause"]
    def save(kind,note,**extra):
        view.save("private","小满","换元法",kind,day,"隔日回看",note,
                  parents=[target["id"]],cause=cause,step=str(now),**extra)
    if p["action"]=="frac_book":
        gap=p.get("value")
        tag=p.get("reason")
        choices=target.get("options",[target.get("reason")])
        if target["status"] not in ("可预约","已回看") or gap not in GAPS or tag not in choices:
            raise ValueError("请先选择真实卡点和一个有效间隔。")
        due=str(now+timedelta(days=int(gap)))
        save("隔日预约","在 "+due+" 重看「"+cause+"」。",due=due,edition=gap,
             reason=tag,lesson=str(target.get("round",0)))
        return "预约在 "+due+"。下次打开月历时可看，不会发送消息。"
    if target["status"]!="到期":raise ValueError("还没到约定日期，或已经提交了这道题。")
    i=target["round"]-1
    _,expected,_=variant(cause,i)
    ok=judge(cause,p.get("value",""),expected)
    label="吻合" if ok else "待复习"
    save("隔日首答","回看「"+cause+"」 · "+label,reason=target["reason"],lesson=str(i),outcome=label)
    return "本次首答已记录，只用于回看该步骤。"
