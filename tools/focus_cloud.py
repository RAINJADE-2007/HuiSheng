"""Exercise three tracks with and without the same retrieval backend. No platform writes.
--live reads existing synthetic receipts. No open form, arbitrary file, code or response is logged.
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from showcase import Showcase
from cloud_samples import MemoraX,SampleService,default_receipts


def exercise(app):
    output=[]
    def use(t,q="",action="show",**kwargs):
        return app.run(dict(track=t,mode="cloud",question=q,action=action,**kwargs))
    def probe(t,q,name,**kwargs):
        p=dict(track=t,mode="cloud",question=q,**kwargs)
        obj=app.compare(p,"cloud",inspect=True)
        c=obj['comparison']
        assert c['same_version'] and c['task_changed'] and c['backend']=="search"
        assert c["without_hits"]==0 and obj['evidence']
        assert obj["trace"]["remote"] and all(r["sources"]>0 for r in obj["trace"]["remote"])
        output.append(dict(track=t,case=name,hits=len(obj['evidence']),groups=c["groups"],
             origins=sorted(set(r['origin'] for r in obj['evidence'])),same_version=True,
             without_hits=0,actions_changed=c["changes"],duration_ms=obj["trace"]["duration"]))
        return obj
    r=probe(3,'循线找|不限|不限|港区 信号 地图','按原文找回项目')
    assert r['evidence'][0]['ref']=='S-journal'
    r=probe(3,'决策脉络|潮汐计划','跨来源时序')
    assert {e['ref'] for e in r['evidence']}=={'S-journal','S-chat','S-minutes'}
    assert r['thread']['state']=='有后续'
    use(4,action='resolve',role='林舟',choice='S-indoors')
    r=probe(4,"",'新成员读取职责范围内的裁决',role='新成员')
    assert r["state"]=="resolved" and "图书馆报告厅" in r["handbook"]
    assert '图书馆报告厅' not in str(use(4,role='访客'))
    r=probe(6,'分数阶梯','自选分数练习所需的学习记录')
    assert r["fraction"]["task"]["index"]==0
    q='按步骤复盘'
    t=probe(6,q,'分步练习的起点')['diagnostic']['task']
    use(6,q,'save_steps',consent=True,question_id=t['id'],bounds='0,2',factor='1/2',total='6')
    r=probe(6,'换个问法自测','由确认过的卡点反推端点')
    assert '反推' in r['quiz']['exercise'] and 'solution' not in r['quiz']
    assert not any(x['origin']=='MemoraX' for x in r['evidence'])
    r=probe(6,'我的学习月历','本机派生复盘仍依赖远端起点')
    assert r['learning']['own']==1
    return output


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    p.add_argument("--configured-key",action="store_true")
    p.add_argument("--report",type=Path)
    opt=p.parse_args()
    with TemporaryDirectory() as base:
        api=MemoraX(configured=opt.configured_key,timeout=25) if opt.live else None
        app=Showcase(Path(base)/'demo',cloud=SampleService(api,default_receipts()) if api else None)
        if not opt.live:
            from test_iterations import attach
            api=attach(app)
        rows=exercise(app)
        if opt.live:assert api.calls==dict(search=10,add=0,status=0),api.calls
        data=dict(at=datetime.now(timezone.utc).isoformat(),mode='MemoraX' if opt.live else 'mock',
             source='synthetic',calls=api.calls if opt.live else None,checks=rows,guest_filtered=True)
        for r in rows:print("T"+str(r["track"]),r["case"],r["hits"],r["without_hits"],r['actions_changed'])
        print(data["mode"],data["calls"])
        if opt.report:opt.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
