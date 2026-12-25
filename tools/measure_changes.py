"""Paired editing regression corpus. Visible synthetic templates, not an external benchmark."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import sys,json,argparse
p=argparse.ArgumentParser()
p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
p.add_argument('--report',type=Path)
a=p.parse_args()
sys.path.insert(0,str(a.root))
from showcase import Showcase

def examples():
    for subject in ['线性代数','平面向量','数列极限','英语阅读','微分方程','古代汉语']:
        for x in ['我不学换元积分了，改学','目标不是换元积分，而是','我的目标是','我主攻','把目标从换元积分改成']:
            yield x+subject,[('目标',subject)]
        for x in ['我可能想学','如果有时间想学','我想学','我的目标是我不确定','他说我想学','我的目标是不学','我不学微积分了，改学','目标不是物理，而是']:
            yield x+subject+('或者化学' if x=='我想学' else ''),[]
    for person in ['小星','阿云','小西','小潮']:
        for x in ['不要叫我小满了，改叫','称呼不是小满，而是','今后请叫我','把称呼从小满改成']:
            yield x+person,[('称呼',person)]
        for x in ['听说以后叫我','别叫我阿峰了，改叫','称呼不是小正，而是','叫我他喜欢的名字']:
            yield x+person,[]

with TemporaryDirectory() as base:
    app=Showcase(base)
    pairs=list(examples())
    pos=neg=correct=rejected=wrong=0
    failures=[]
    for k,(text,truth) in enumerate(pairs):
        try:obs=[(x['slot'],x['value']) for x in app.intro_choices(text)]
        except ValueError:obs=[]
        if truth:
            pos+=1
            correct+=obs==truth
            wrong+=bool(obs and obs!=truth)
        else:
            neg+=1
            rejected+=not obs
        if obs!=truth:failures.append(k)
    summary=dict(synthetic=True,scope='preview only',corpus=sha256(json.dumps(pairs,ensure_ascii=False).encode()).hexdigest(),
        files={name:sha256((a.root/name).read_bytes()).hexdigest() for name in ('showcase.py','study_return.py')},
        expected_positive=pos,exact=correct,wrong_value=wrong,expected_negative=neg,rejected=rejected,misclassified=failures)
    print(json.dumps(summary))
    if a.report:a.report.write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
