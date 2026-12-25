"""Replay independent fictional archives advancing a local clock. No human participants or Add.
Check the printed inverse problems with an independent reader and run the real UI optionally.
"""
from argparse import ArgumentParser
from datetime import date,timedelta,datetime,timezone
from contextlib import contextmanager
from fractions import Fraction
from math import lcm
from pathlib import Path
import sys,re,json
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from showcase import Showcase
from fraction_lab import PROMPT as F
from study_month import PROMPT as M
CAUSES=('选公分母','等值改写','分子相减','约成最简')
BASE=(date(2023,12,29),date(2024,2,26),date(2026,1,30),date(2026,11,29))
GAPS=(1,3,7,14,1,3)
LATE=(0,2,0,1,0,0)

@contextmanager
def calendar(d):
    with patch("step_tutor.today",return_value=d),patch("fraction_lab.wall_day",return_value=d):
        yield

def from_prompt(text):
    # No access to internal answers, extracted parameters, grading helpers or variant IDs.
    if m:=re.fullmatch(r"1/(\d+) 和 1/(\d+) 的最小正公分母是 □。",text):
        a,b=map(int,m.groups())
        return str(next(n for n in range(1,a*b+1) if n%a==0 and n%b==0))
    if m:=re.fullmatch(r"保持大小不变，(\d+)/(\d+) = □/(\d+)。",text):
        a,b,c=map(int,m.groups())
        return str(Fraction(a,b)*c)
    if m:=re.fullmatch(r"□/(\d+) − (\d+)/(\d+) = (\d+)/(\d+)。补出原来的分子。",text):
        a,b,c,d,e=map(int,m.groups())
        return str(a*(Fraction(d,e)+Fraction(b,c)))
    if m:=re.fullmatch(r"把 (\d+)/(\d+) 约成最简分数 □。",text):
        return str(Fraction(*map(int,m.groups())))
    raise ValueError("未能从题面独立还原任务。")

def make_first(app,cause,begin=True):
    def use(action="show",**p):
        return app.run(dict(track=6,question=F,action=action,consent=True,**p))
    t=use("frac_begin" if begin else "show")["fraction"]["task"]
    a,b,c,d=t['coeff']
    m=lcm(b,d)
    actual=Fraction(a,b)-Fraction(c,d)
    vals=dict(base=str(m),left=str(a*m//b),right=str(c*m//d),total=str(actual))
    if cause==CAUSES[0]:vals["base"]=str(m+1)
    elif cause==CAUSES[1]:vals["left"]=str(int(vals['left'])+1)
    elif cause==CAUSES[2]:vals["total"]=str(actual+1)
    else:vals["total"]=f"{2*actual.numerator}/{2*actual.denominator}"
    record=use("frac_save",question_id=t["id"],**vals)
    assert record["fraction"]["delay"]["cause"]==cause
    return record["fraction"]["delay"]

def replay(base,day,cause):
    stamps=[]
    trials=[]
    restarts=0
    def open_app():
        nonlocal restarts
        restarts+=1
        return Showcase(base,reopen=True,novice=True)
    def use(action="show",q=F,**p):
        return app.run(dict(track=6,question=q,action=action,consent=True,**p))
    with calendar(day):
        app=Showcase(base,novice=True)
        start=make_first(app,cause)
        chosen=start["options"][0]
        parent=start['id']
    for j,(gap,late) in enumerate(zip(GAPS,LATE)):
        with calendar(day):
            app=open_app()
            r=use("frac_book",question_id=start['id'],reason=chosen,value=str(gap))['fraction']['delay']
            assert 'exercise' not in r
        due=day+timedelta(days=gap)
        with calendar(due-timedelta(days=1)):
            app=open_app()
            early=use()["fraction"]["delay"]
            assert 'exercise' not in early and early['status']=='等待'
            try:use("frac_return",question_id=r['id'],value='123')
            except ValueError:pass
            else:raise AssertionError("可以提前作答")
        day=due+timedelta(days=late)
        with calendar(day):
            app=open_app()
            todo=use(q=M)['learning']
            assert todo["fraction_ready"] and todo["fraction_due"]==str(due)
            task=use()["fraction"]["delay"]
            assert task['status']=='到期' and "answer" not in task and "solution" not in task
            value=from_prompt(task["exercise"])
            assert task["exercise"] not in stamps
            stamps.append(task["exercise"])
            # One deliberate wrong, valid answer per progression to check the interval rule.
            miss=j==2
            submitted=("12751/12753" if cause==CAUSES[3] else "12751") if miss else value
            start=use("frac_return",question_id=r["id"],value=submitted)["fraction"]["delay"]
            assert start["passed"]!=miss
            expect="1" if miss else str({1:3,3:7,7:14,14:14}[gap])
            assert start["suggestion"]==expect
            app=open_app()
            try:use("frac_return",question_id=r['id'],value=value)
            except ValueError:pass
            else:raise AssertionError("复写首答")
            month=use(q=M)['learning']
            assert month["own"]==int((day-BASE[CAUSES.index(cause)]).days<30)
            last=month["returns"][0]
            assert last["date"]==str(day) and last["days"]==gap+late and last["planned"]==gap
            assert not month["independent"] and last['passed']!=miss
            if month["own"]:
                out=use("share_learning",q=M)["summary"]
                assert out=={'confirmed':1,'independent':0,'assisted':0,'revised':0,'retry':1}
            trials.append(dict(due=str(due),submitted=str(day),planned=gap,elapsed=gap+late,
                  prompt=task["exercise"],checked_value=value,deliberate_wrong=miss,prompt_verified=True,
                  rebook_option=int(expect),repeated_and_early_blocked=True))
    with calendar(day):
        assert "12751" not in str(app.store.private_rows("小满"))
        assert use(q=M,mode="empty")["learning"]["returns"]==[]
        app.run(dict(track=5,action='erase',ref=parent))
        app=open_app()
        assert not use(q=M)['learning']['returns']
        assert not [r for r in app.store.private_rows('小满') if r['kind'].startswith("隔日")]
    return dict(cause=cause,reopens=restarts,trials=trials,removed_all=True)

def browser_check(base,widths,screens):
    from browser_check import Walk,chromium,serve,sync_playwright
    from browser_forty import shot
    if screens:screens.mkdir(parents=True,exist_ok=True)
    runs=[]
    with sync_playwright() as pw:
        browser=chromium(pw)
        for width in widths:
            stage=base/str(width)
            stage.mkdir()
            errors=[]
            with calendar(BASE[1]),serve(stage) as s:
                w=Walk(browser,s,errors,width=width,height=834)
                w.visit(6)
                w.send("分数阶梯")
                for label,text in zip(["公分母","左分子","右分子","最终差值"],["12","8","2","7/12"]):
                    w.field(label).fill(text)
                w.send("核对分数")
                w.send("确认分数复盘")
                w.click("预约隔日回看")
                w.field('那时是怎么想的').select_option("只变了分母")
                w.field("隔几天再看").select_option("3 天")
                r=w.send("记下预约")
                assert r["fraction"]["delay"]["due"]=="2024-02-29"
                with calendar(date(2024,3,2)):
                    after=w.send(w.el('#reload'))
                    assert after["fraction"]["delay"]["status"]=="到期"
                    w.field("隔日回看答案").fill("8")
                    w.click("核对这一步")
                    assert w.send("提交隔日首答")["fraction"]["delay"]["passed"]
                    d=w.send("我的学习月历")
                    assert d["learning"]["returns"][0]["days"]==5
                    w.el(".returnHistory summary").click()
                    w.see("实际隔 5 天")
                    shot(w,screens,"delayed")
                    w.el(".returnHistory button").last.click()
                    w.see("隔日首答","#trace details[open]")
                    assert not errors and not w.failed
                    runs.append(dict(width=width,steps=w.steps,errors=len(errors)))
                w.page.close()
        browser.close()
    return runs

if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--screens",type=Path)
    p.add_argument("--widths",type=int,nargs="+")
    opt=p.parse_args()
    with TemporaryDirectory() as tmp:
        rows=[]
        for i,c in enumerate(CAUSES):
            rows.append(replay(Path(tmp)/str(i),BASE[i],c))
            print(c,"OK",len(rows[-1]['trials']),flush=True)
        result=dict(at=datetime.now(timezone.utc).isoformat(),mode="fictional scripted dates and responses",
              real_users=0,live_calls=0,exercises=sum(len(r["trials"]) for r in rows),
              reopens=sum(r["reopens"] for r in rows),cases=rows,
              ui=browser_check(Path(tmp),opt.widths,opt.screens) if opt.widths else [])
        print(result["reopens"],result["ui"])
        if opt.report:opt.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n","utf8")
