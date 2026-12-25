"""A single first-submit variant for each eligible saved worksheet.
The exercise is derived from the recorded skill. Only its result and source survive.
"""
from fractions import Fraction
if __package__:
    from . import step_tutor
    from .track_memory import parse_answer,result
    from .privacy import blocked
else:
    import step_tutor
    from track_memory import parse_answer,result
    from privacy import blocked

PROMPT="换个问法自测"


def variant(skill,n):
    # Ask the reverse problem instead of repeating a previously shown substitution.
    if skill=="端点代换":
        a=(2,-3,4,-2)[n%4]
        b=1+n%5
        x=3+n%4
        y=1-n%3
        return (f"令 u = {a}x + {b}。现在 u 从 {a*x+b} 走到 {a*y+b}。反推 x 的起点和终点，保持顺序。",
                f"{x},{y}",f"分别用 (u − {b}) / ({a}) 求 x。不要按大小重新排序。")
    if skill=="微分系数":
        a=(3,-2,5,-4)[n%4]
        return (f"若 dx = {Fraction(1,a)} du，反过来，du 是 dx 的多少倍？",
                str(a),f"等式两侧同乘 {a}，得到 du = {a} dx。")
    if skill=="积分计算":
        a=2+n%5
        b=-1-n%3
        return (f"原函数 F(u) = u² / 2。把区间倒过来，从 {a} 积到 {b}，结果是多少？",
                str(Fraction(b*b-a*a,2)),f"倒序仍然是终点减起点。F({b}) − F({a})。")
    raise ValueError("当前没有适合这一步的变式。")


def eligible(view,day):
    if view.mode=="empty" or blocked("换元法 学习 数学 错题 练习 积分 变式 自测",view.boundaries):return None
    rows=view.read("小满","换元法",day,domains=["private"])
    sheets=[e for e in rows if e["kind"]=="拆步练习"]
    if not sheets:return None
    row=sheets[-1]
    skill=row["extra"]["cause"]
    if skill not in step_tutor.CHOICES[:3]:return None
    attempts=[r for r in rows if r["kind"]=="变式自测" and r["parents"]==[row["ref"]]]
    n=len(sheets)-1
    return row,(attempts[-1] if attempts else None),variant(skill,n)


def show(view,day):
    active=eligible(view,day)
    if not active:
        return result("先确定一个具体步骤","请先确认一份端点、微分或积分的复盘。抄写失误和未确定的卡点不做推断。")|dict(quiz_mode=True)
    r,previous,(text,expected,method)=active
    skill=r["extra"]["cause"]
    task=dict(id=r["ref"],skill=skill,exercise=text,done=bool(previous))
    if previous:task.update(passed=previous["extra"]["outcome"]=="吻合",solution=method+" 答案为 "+expected+"。")
    return result("从「"+skill+"」换个问法",text+(" "+task["solution"] if previous else ""),
                  [r]+([previous] if previous else []))|dict(quiz_mode=True,quiz=task)


def submit(view,day,p):
    if p.get("consent") is not True:raise PermissionError("请先确认只保存本次结果。")
    active=eligible(view,day)
    if not active or active[1] or active[0]["ref"]!=p.get("question_id"):
        raise ValueError("这次变式已提交或题目已更换，请重新读取。")
    row,_,(_,expected,_)=active
    ok=parse_answer(p.get("value",""),expected)
    label="吻合" if ok else "待复习"
    view.save("private","小满","换元法","变式自测",day,"首答记录","换一种问法 · "+label,
              parents=[row["ref"]],step=str(step_tutor.today()),cause=row["extra"]["cause"],outcome=label)
    return "本题已提交一次，仅记录步骤和结果，不保存作答原文。"
