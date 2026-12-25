"""Seven genuine same-search trials or a local rehearsal; no writes to the service.
Only the already authorised fictional seed receipts are searched in live mode.
A whole group can have more facts than the ones shown to a user.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import argparse,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from showcase import Showcase
from cloud_samples import MemoraX, SampleService,default_receipts
from combination import solution

def measure(app,api,live):
    rows=[]
    calls=lambda:api.calls['search'] if live else len(api.requests)
    for track in range(1,8):
        counter=calls()
        params=dict(track=track,mode="cloud")
        captures=[]
        real=app.run(params,_capture=captures)
        assert len(captures)==1
        retrieved=real["trace"]["remote"]
        refs=[r["ref"] for r in real["evidence"]]
        assert 1<=len(refs)<=5 and all(r["origin"]=="MemoraX" for r in real["evidence"])
        assert retrieved and all(r["sources"] for r in retrieved)
        after_first=calls()
        trial=app.run(dict(params,action="combine",items=refs),_snapshot=captures[0])
        blank=app.run(params,_backend=app.cloud.without_search())
        assert len(blank["evidence"])==0 and all(not r['evidence'] for r in blank.get("snapshots",[]))
        assert solution(real)[0]!=solution(blank)[0]
        assert real["version"]==trial["version"]==blank["version"]
        count=2**len(refs)-1
        assert len(trial['trials'])==count and all(t["absent"] for t in trial['trials'])
        assert trial['retrievals']==len(retrieved) and after_first==calls()
        entry=dict(trial["export"],base_calls=after_first-counter,extra_requests=0,without_hits=0,
                   without_task_changed=True,substitutions=sum(bool(t["gained"]) for t in trial['trials']),
                   different_when_all_displayed_hidden=trial['trials'][-1]['changed'],
                   hits_when_all_displayed_hidden=trial['trials'][-1]['hits'],
                   duration_ms=real["trace"]["duration"])
        rows.append(entry)
        print('T%d'%track,entry['selected'],entry['tested'],entry['changed'],entry['hits_when_all_displayed_hidden'],flush=True)
    if live:assert api.calls["add"]==api.calls["status"]==0
    else:assert all(k=='search' for k,p in api.requests)
    return dict(mode="MemoraX" if live else "local simulation",at=datetime.now(timezone.utc).isoformat(),
                input="synthetic",trials=sum(r["tested"] for r in rows),additional_requests=0,
                calls=dict(api.calls) if live else dict(search=calls(),add=0,status=0),cases=rows)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--configured-key",action="store_true")
    parser.add_argument("--report",type=Path)
    opt=parser.parse_args()
    with TemporaryDirectory() as tmp:
        api=MemoraX(configured=opt.configured_key,timeout=25) if opt.live else None
        app=Showcase(Path(tmp)/'data',cloud=SampleService(api,default_receipts()) if api else None)
        if not opt.live:
            from test_iterations import attach
            api=attach(app)
        result=measure(app,api,opt.live)
        print(result['mode'],result['calls'],result['trials'])
        if opt.report:opt.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
