"""Concurrently exercise three independent project timelines. Emit aggregate, local costs only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,sys,time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from showcase import Showcase
import relay_jobs as jobs


def measure():
    choices={"展厅":"S-type","步道":"S-audio","离线馆":"S-type"}
    report={"at":datetime.now(timezone.utc).isoformat(),"projects":{},"executions":0,
            "scope":"三条子项目在每一站并发，使用独立进程。仅测本机 JSON 输入和输出。取证、交接单字节是其中部分，不重复累加。未计平台 HTTP、进程启动和系统开销。"}
    with TemporaryDirectory() as folder:
        demo=Showcase(folder)
        def step(area):
            d=Showcase(folder,reopen=True)
            q=dict(role=role,track=7,question="接力 · "+area)
            prev=d.run(q)
            token=prev["network"]["ticket"]
            t=time.perf_counter()
            data=d.run(dict(q,ref=token,action="run_agent",choice=choices[area] if role=="产品" else ""))
            assert data["network"]["turns"]==index+1 and not data["network"]["invalid"]
            return area,dict(data["network"]["runs"][-1],wall_ms=round((time.perf_counter()-t)*1000,2))
        with ThreadPoolExecutor(max_workers=3) as ex:
            for index,role in enumerate(jobs.ROLES):
                for area,stats in ex.map(step,choices):
                    report["projects"].setdefault(area,dict(meter=[]))["meter"].append(stats)
                    report["executions"]+=1
        for area,expected in choices.items():
            product=demo.run(dict(track=7,role="写作",question="接力 · "+area))
            detail=report["projects"][area]
            assert product["network"]["next"]=="完成" and "内部草稿" not in str(product)
            assert expected in [x["ref"] for x in product["evidence"]]
            assert ("大字优先" if expected=="S-type" else "语音优先") in product["answer"]
            detail.update(processes=product["network"]["processes"],question=product["answer"].splitlines()[0],
                        total_io=sum(x["input"]+x["output"] for x in detail["meter"]),
                        refetch=sum(x["refetch"] for x in detail["meter"]),
                        handoffs=sum(x["packet"] for x in detail["meter"][:2]))
        base=dict(track=7,role="调研",question="接力 · 展厅")
        demo.run(dict(base,action="restart_agents",consent=True))
        req=dict(base,action="run_agent",ref=demo.run(base)["network"]["ticket"])
        dispatch=jobs.dispatch
        def conflict(role,request):
            packet=dispatch(role,request)
            second=Showcase(folder,reopen=True)
            second.run(dict(track=7,role="产品",action="resolve",choice="S-type"))
            return packet
        with patch.object(jobs,"dispatch",side_effect=conflict):
            try:demo.run(req)
            except ValueError as e:assert "共享资料发生变化" in str(e)
            else:raise AssertionError("in-flight change did not reject commit")
        report["in_flight_conflict_blocked"]=True
        assert all(not demo.run(dict(track=7,role="写作",question="接力 · "+area))["evidence"] for area in choices)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    d=measure()
    print(json.dumps(d,ensure_ascii=False))
    if args.report:args.report.write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n","utf-8")
