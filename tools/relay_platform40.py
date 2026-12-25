"""Repeat each real Windows handoff as a second process and compare packets.
One host. Optional WSL mirror and/or locally built Windows executable. No API calls.
"""
from pathlib import Path
import sys,os,subprocess,json
from hashlib import sha256
from datetime import date,timedelta,datetime,timezone
from unittest.mock import patch
from tempfile import TemporaryDirectory
from argparse import ArgumentParser
from time import perf_counter
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import relay_jobs
from relay_worker import encode
from showcase import Showcase

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--wsl')
    p.add_argument('--exe',type=Path)
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    initial=relay_jobs.dispatch
    captures=[]
    peers={}
    if args.wsl:peers["guest"]=["wsl.exe","-d",args.wsl,"--exec","python3","-I","-B","-X","utf8","relay_worker.py"]
    if args.exe:peers["binary"]=[str(args.exe.resolve())]
    allow={"SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","PATH","SYSTEMDRIVE","LANG","LC_ALL","USERPROFILE","LOCALAPPDATA"}
    env={k:v for k,v in os.environ.items() if k.upper() in allow}
    def compare(role,request):
        start=perf_counter()
        packet,meter=initial(role,request)
        msg=encode(request)
        record=dict(role=role,lean=request.get("v")==2,input=len(msg),output=meter["output"],packet=meter["packet"],
                    local_ms=round(1000*(perf_counter()-start)),peers={})
        assert len(msg)==meter["input"]
        for system,cmd in peers.items():
            tick=perf_counter()
            r=subprocess.run(cmd+["--relay-worker",role],cwd=root,env=env,input=msg,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if r.returncode!=0:raise RuntimeError("无法运行镜像进程 "+system+" "+str(r.returncode))
            reply=json.loads(r.stdout)
            assert type(reply["pid"])==int and encode(reply)==r.stdout and reply["packet"]==packet
            record["peers"][system]=dict(identical=True,elapsed_ms=round(1000*(perf_counter()-tick)),output=len(r.stdout))
        captures.append(record)
        return packet,meter
    totals=[]
    period=[0]
    when=lambda:date(2026,2,1)+timedelta(days=period[0])
    with TemporaryDirectory() as f,patch('relay_jobs.dispatch',side_effect=compare),patch('relay_jobs.today',side_effect=when):
        demo=Showcase(f)
        def ask(area,act='show',role="产品",**extras):
            return demo.run(dict(track=7,mode="local",question="接力 · "+area,action=act,role=role,**extras))
        def book(area,lean,budget=None):
            net=ask(area)["network"]
            return ask(area,"lean_relay" if lean else "auto_relay",ref=net["ticket"],
                   consent=True,budget=str(budget if budget is not None else 12000))
        def decide(choice):
            demo.run(dict(track=7,action="resolve",choice=choice,role="产品"))
        def reset(area):ask(area,'restart_agents','调研',consent=True)
        # The order interleaves an undecided case, two different approved briefs,
        # incompatible settings and both directions of the one-byte boundary.
        assert "分歧" in book("离线馆",True)["notice"]
        decide("S-type")
        for area in ["步道","离线馆"]:
            assert "适用" in book(area,True)["notice"]
        for area,choice in [("展厅","S-type"),("步道","S-audio")]:
            if area=="步道":decide(choice)
            initial_plan=ask(area)["network"]["estimate"]
            rich=book(area,False,initial_plan["plain"])
            reset(area)
            brief=book(area,True,initial_plan["lean"]-1)
            assert brief["network"]["turns"]==2
            saved=len(captures)
            demo.resume()
            brief=book(area,True,initial_plan["steps"][2]["lean"])
            assert len(captures)==saved+1 and captures[-1]["role"]=="写作"
            assert rich['answer']==brief['answer'] and rich['evidence']==brief['evidence']
            assert rich["network"]["checks"]==brief["network"]["checks"]
            for key,report in [("plain",rich),("lean",brief)]:
                assert sum(x["input"] for x in report["network"]["runs"])==initial_plan[key]
            assert 0<initial_plan["lean"]<initial_plan["plain"]
            totals.append(dict(area=area,estimate=initial_plan,
                  saving=round(1-initial_plan["lean"]/initial_plan["plain"],5),
                  measured={label:d["network"]["traffic"] for label,d in [("plain",rich),("lean",brief)]},
                  two_way_saving=round(1-brief["network"]["traffic"]["measured_bytes"]/rich["network"]["traffic"]["measured_bytes"],5),
                  exact_text=True,exact_provenance=True,last_resumed_once=True))
        calendar=[]
        for k in (1,6,7,8,13,14,20,21):
            period[0]=k
            demo.resume()
            left=ask("步道")["network"]["turns"]
            assert left==(0 if k%7==0 else 3)
            if left==0:assert book("步道",True)["network"]["turns"]==3
            calendar.append(dict(day=k,retained=left,restarted=left==0))
    out=dict(at=datetime.now(timezone.utc).isoformat(),synthetic=True,simulated_dates=True,one_physical_host=True,
             mirror=list(peers),worker_calls=len(captures),matched_packets=len(captures)*len(peers),cases=totals,
             calendar=calendar,wire=captures,components={k:sha256((root/k).read_bytes()).hexdigest() for k in
             ["relay_worker.py","relay_jobs.py","tools/relay_platform40.py"]},
             exe_sha256=sha256(args.exe.read_bytes()).hexdigest() if args.exe else None)
    print(json.dumps(totals,ensure_ascii=False),out["matched_packets"])
    if args.report:args.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding='utf8')
if __name__=="__main__":main()
