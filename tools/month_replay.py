"""Replay two fictitious study plans through the actual app and its date scheduler.
This intentionally replaces the exercise clock and uses scripted answers. No human subjects.
"""
from datetime import date,timedelta
from fractions import Fraction
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import sys,json,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from showcase import Showcase
from step_tutor import PROMPT as STEP
from study_month import PROMPT as MONTH
from transfer_quiz import PROMPT as QUIZ


def solve(t):
    a,b,lo,hi,n=t["coeff"]
    start,stop=a*lo+b,a*hi+b
    # Integrate the original polynomial directly, without the tutor's substitution routine.
    def f(x):
        if n==1:return Fraction(a*x*x,2)+b*x
        return Fraction(a*a*x*x*x,3)+a*b*x*x+b*b*x
    return dict(bounds=f"{start},{stop}",factor=str(Fraction(1,a)),total=str(f(hi)-f(lo)))

def trajectory(base,delay):
    begin=date(2026,11,26)
    snapshots=[]
    dates=[1,2,3,4]+([8,15,29] if delay else [7,14,28])
    name="微分系数" if delay else "端点代换"
    for n in range(1,31):
        today=begin+timedelta(days=n-1)
        with patch("step_tutor.today",return_value=today):
            # Deliberately reopen from disk before each simulated day.
            app=Showcase(base,reopen=n>1,novice=True)
            def show(q=STEP,action="show",**kwargs):
                return app.run(dict(track=6,question=q,action=action,**kwargs))
            if n==1:
                assert not show()["evidence"] and show()["can_begin"]
                show(STEP,"choose_topic",consent=True)
            status=show()["diagnostic"]
            prior=show(MONTH)['learning']
            note="等待复测"
            problem=""
            quiz=""
            if n in dates:
                t=status["task"]
                data=dict(consent=True,question_id=t['id'],**solve(t))
                problem=t["exercise"]
                if n==1:
                    if delay:data.update(factor="2",thought="把系数放在分子")
                    else:data.update(bounds="0,2",thought="直接沿用原区间")
                    assert data["total"]=="6"
                if n==2:
                    show(STEP,"step_hint",question_id=t["id"],consent=True)
                if n>3:assert status["retest"] and prior["due_now"]
                record=show(STEP,"save_steps",**data)
                note=record["diagnostic"]["recent"][-1]["result"]
                assert note==("再练一步" if n==1 else "提示后完成" if n==2 else "独立完成")
                if n==1:
                    q=show(QUIZ)['quiz']
                    assert q["skill"]==name
                    quiz=q["exercise"]
                    assert "solution" not in q
                    result=show(QUIZ,'submit_quiz',question_id=q['id'],value="3" if delay else "3,1",consent=True)
                    assert result['quiz']['passed']
            elif n==7 and delay:
                assert prior["due_now"]
                note="到期未作答"
            else:assert not prior["due_now"] and "task" not in status
            check=show(MONTH)
            m=check['learning']
            assert m["seed"]==m["simulated"]==0
            assert m["own"]==sum(x<=n for x in dates)
            assert m["independent"]==sum(3<=x<=n for x in dates)
            assert m["retry"]==1 and m["assisted"]==int(n>=2) and m["quiz"]==[1,1]
            assert m['hot'][0]['label']==name
            if n in (3,4,dates[4],dates[5],dates[6]):
                interval=[1,3,7,14,14][m['independent']-1]
                assert m['due']==str(today+timedelta(days=interval))
            rec=dict(n=n,date=str(today),event=note,task=problem,quiz=quiz,focus=name,
                     confirmed=m["own"],independent=m["independent"],assisted=m["assisted"],
                     strategy=m["strategies"][0]["label"],next=m["next"],due=m["due"],due_now=m["due_now"])
            snapshots.append(rec)
    out=show(MONTH,'share_learning',consent=True)['summary']
    assert out==dict(confirmed=7,independent=5,assisted=1,revised=0,retry=1)
    assert show(MONTH,mode="empty")["learning"]["own"]==0
    return snapshots,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path)
    opt=p.parse_args()
    with TemporaryDirectory() as tmp:
        a,x=trajectory(Path(tmp)/'first',False)
        b,y=trajectory(Path(tmp)/'second',True)
    assert a[0]['task']==b[0]['task'] and a[0]['quiz']!=b[0]['quiz']
    assert a[1]['task']!=b[1]['task'] and a[-1]['due']!=b[-1]['due']
    assert a[-1]['strategy']!=b[-1]['strategy'] and x==y
    data=dict(synthetic=True,clock="simulated",real_users=0,days=30,archives=2,reopens=58,first=a,second=b,shared=x)
    print('30 days × 2 cases, 58 reopens, equal exported counts.',a[-1]['due'],b[-1]['due'])
    if opt.report:opt.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":main()
