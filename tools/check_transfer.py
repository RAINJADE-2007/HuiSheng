"""Recompute arithmetic from displayed problems, not from saved reference answers."""
import argparse,json,sys,random,re
from pathlib import Path
from fractions import Fraction
from math import lcm
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import fraction_lab as lab
from transfer_quiz import variant
from track_memory import parse_answer

def verify():
    right,wrong,invalid=0,0,0
    assert len(lab.POOL)==len(set(lab.POOL))==24
    for i,(a,b,c,d) in enumerate(lab.POOL):
        answer=Fraction(a,b)-Fraction(c,d)
        assert 0<answer<1
        assert lab.worked(i)[-1].endswith(" = "+str(answer))
        task=dict(id=str(i),coeff=[a,b,c,d])
        for multiple in (1,2,3,5,7,11):
            m=lcm(b,d)*multiple
            x,y=Fraction(a,b)*m,Fraction(c,d)*m
            v=dict(question_id=str(i),base=str(m),left=str(x),right=str(y),total=str(answer))
            assert lab.inspect(task,v)['correct']
            right+=1
            changes=[('base',str(m+1),0),('left',str(x-1),1),('right',str(y+1),1),('total',str(answer+1),2),
                ('total',f'{answer.numerator*2}/{answer.denominator*2}',3)]
            for field,value,k in changes:
                check=lab.inspect(task,v|{field:value})
                assert not check['correct'] and check['first']==lab.LABELS[k] and not check['checks'][k]
                wrong+=1
            for field,value in [('base','0'),('left','3.5'),('right',''),('total','1/0'),('total','0/0')]:
                try:lab.inspect(task,v|{field:value})
                except ValueError:invalid+=1
                else:raise AssertionError('An input error was counted as a mistake.')
    unique=set()
    accepted=rejected=0
    for k in ('端点代换','微分系数','积分计算'):
        for n in range(60):
            text,solution,method=variant(k,n)
            unique.add(text)
            if k=='端点代换':
                a,b,x,y=map(int,re.findall(r'-?\d+',text))
                expected=f'{Fraction(x-b,a)},{Fraction(y-b,a)}'
                bad=','.join(expected.split(',')[::-1])
            elif k=='微分系数':
                q=Fraction(re.search(r'dx = (-?\d+/\d+) du',text)[1])
                expected=str(1/q)
                bad=str(q)
            else:
                a,b=map(int,re.search(r'从 (-?\d+) 积到 (-?\d+)',text).groups())
                exact=Fraction((b-a)*(b+a),2)
                expected=str(exact)
                bad=str(exact+1)
            assert parse_answer(expected,solution)
            accepted+=1
            assert not parse_answer(bad,solution)
            rejected+=1
    # Long synthetic histories of mixed outcomes. Independent checks of the selectors.
    rng=random.Random(180030)
    history=[]
    focused=0
    patterns=[("独立完成",None),("核对后完成",None),("提示后完成",None),("再练一步",None)]
    choices=set()
    for _ in range(400):
        idx=lab.choose(history)
        assert idx not in [int(x['extra']['lesson']) for x in history[-3:]]
        if history and history[-1]['extra']['outcome']=='再练一步':
            assert history[-1]['extra']['cause'] in lab.skills(idx)
            focused+=1
        outcome,_=rng.choice(patterns)
        history.append(dict(extra=dict(lesson=str(idx),cause=rng.choice(lab.skills(idx)),outcome=outcome)))
        choices.add(idx)
    return dict(offline=True,synthetic=True,problems=len(lab.POOL),valid_equivalences=right,
           wrong_step_detected=wrong,invalid_not_scored=invalid,variants_checked=accepted,
           variants_distinct=len(unique),incorrect_variants_rejected=rejected,selection_steps=len(history),
           pool_seen=len(choices),focus_retained=focused)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    result=verify()
    print(json.dumps(result))
    if args.report:args.report.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
