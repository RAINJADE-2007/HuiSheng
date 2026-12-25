"""Measure preservation and payload sizes, with and without a binding shared decision."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from itertools import product
import argparse,sys,json

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import relay_jobs as jobs
from showcase import Showcase
from track_memory import decisions

def measure():
    records=[]
    invalid={}
    # Held-out perturbations of a legitimate draft. Never feed real content to an external model.
    expected={"展厅":"S-type","步道":"S-audio","离线馆":""}
    with TemporaryDirectory() as tmp:
        for shared,second in product((False,True),repeat=2):
            for choice in ("S-type","S-audio"):
                d=Showcase(Path(tmp)/str(len(records)))
                if second:
                    d.store.save("relay","调研","无障碍导览","待办",d.today,"复核清单","核对新馆入口说明。")
                if shared:
                    d.run(dict(track=7,role="产品",action="resolve",choice=choice,reason="现场已确认，保留对应的补充说明。"))
                rows=decisions(d.store,d.today,"调研","relay")["evidence"]
                for area in jobs.AREAS:
                    p=None
                    size=lookup=0
                    for role in jobs.ROLES:
                        request=jobs.inputs(role,area,rows,p,choice)
                        if p:lookup+=len(jobs.encode(request["facts"]))
                        p=jobs.process(role,request)
                        if role=="调研":assert p["suggest"]==expected[area]
                        if role!="写作":size+=len(jobs.encode(p))
                    checks=jobs.delivery_checks(rows,area,choice,p)
                    sources=[row for row in rows if row["ref"] in p["refs"]]
                    task=next(r for r in rows if r["ref"]==choice)["content"]
                    other="语音优先" if choice=="S-type" else "大字优先"
                    assert task in p["draft"] and other not in p["draft"] and "内部草稿" not in str(sources)
                    assert p["review"]==(choice!=expected[area])
                    assert ("现场已确认" in p["draft"])==shared
                    assert ("核对新馆入口说明" in p["draft"])==second
                    count=1+int(second)
                    assert len(p["pending"])==count and len(checks[-1]["indices"])==count
                    assert all(sources[j]["kind"]=="待办" for j in checks[-1]["indices"])
                    records.append(dict(area=area,shared=shared,pending=count,pick=task,review=p["review"],
                        packets=size,refetch=lookup,fulltwice=2*len(jobs.encode(rows))))
                    cases={
                        "错误方案":dict(draft=p["draft"].replace(task,other)),
                        "遗漏待办":dict(draft=p["draft"].splitlines()[0]),
                        "混入陌生来源":dict(refs=p["refs"]+["foreign"]),
                        "缺少出处":dict(refs=p["refs"][1:]),
                        "跨项目":dict(area="其他项目"),
                        "混入私稿":dict(draft=p["draft"]+"\n内部草稿"),
                        "误标确认方":dict(authority="本项目确认" if shared else "共享裁决"),
                        "遗漏待办编号":dict(pending=[]),
                    }
                    for challenge,delta in cases.items():
                        try:jobs.delivery_checks(rows,area,choice,p|delta)
                        except ValueError:invalid[challenge]=invalid.get(challenge,0)+1
                        else:raise AssertionError(challenge)
    return dict(at=datetime.now(timezone.utc).isoformat(),
        scope="合成案例。进程内直接调用三站规则，另有 9 次子进程测试。按最终交付核对方案、理由、任务与来源。字节只比较两处交接内容，并列出取证。排除进程和平台网络成本。",
        valid=len(records),invalid=invalid,invalid_rejected=sum(invalid.values()),pending=sum(r["pending"] for r in records),
        totals={key:sum(r[key] for r in records) for key in ("packets","refetch","fulltwice")},cases=records)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path)
    a=parser.parse_args()
    result=measure()
    print({k:v for k,v in result.items() if k not in ("cases","scope")})
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n","utf-8")
