"""Recheck the five viewport widths independently. Record every attempt, including failures."""
import sys,time,json,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parent))
from browser_check import Walk,chromium,sync_playwright,serve,mobile
from datetime import datetime,timezone
report={"start":datetime.now(timezone.utc).isoformat(),"scope":"mobile() layout and editing in in-process server. 35 cases per round.","runs":[]}
from argparse import ArgumentParser
p=ArgumentParser(description="复跑 12 次浏览器布局与编辑检查，逐次保存结果。")
p.add_argument("--report", type=Path, required=True)
target=p.parse_args().report
target.parent.mkdir(exist_ok=True,parents=True)
with sync_playwright() as pw:
 b=chromium(pw)
 for j in range(12):
    with TemporaryDirectory() as t,serve(Path(t)) as server:
        errors=[]
        w=Walk(b,server,errors,width=360,height=800)
        failed=None
        timing=[]
        flights=[]
        w.page.on("request",lambda r:flights.append(time.perf_counter()) if r.url.endswith('/demo') else None)
        w.page.on("response",lambda r:timing.append(round((time.perf_counter()-flights[-1])*1000)) if r.url.endswith('/demo') else None)
        try:
            n=mobile(w,None)
            assert n==35 and not errors
        except Exception as e:
            failed=type(e).__name__
            print("Problem",failed,flush=True)
        finally:
            row=dict(attempt=j+1,requests=len(flights),replies=len(timing),max_ms=max(timing or [0]),median_ms=statistics.median(timing or [0]),network=w.failed,exception=failed)
            report["runs"].append(row)
            print(row,flush=True)
            target.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
            w.page.close()
 b.close()
assert len(report['runs'])==12 and all(v['requests']==v['replies']==38 and not v['network'] and not v['exception'] for v in report['runs'])
