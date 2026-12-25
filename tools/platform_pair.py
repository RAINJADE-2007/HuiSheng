"""Use the same offline workflow on two loopback servers over independent OS processes.
On Windows, --wsl Ubuntu-24.04 runs the peer on an installed Linux guest. The private
pipe substitutes for manually carrying the invitation, request, released card and receipt.
No LAN port, cloud, profiles or device authentication. Only synthetic work records.
"""
import argparse,os,json,sys,platform,queue,subprocess,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from http.client import HTTPConnection
from threading import Thread
from datetime import datetime,timezone
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from demo_server import Server

@contextmanager
def serve():
    with TemporaryDirectory() as tmp,Server(tmp) as server:
        t=Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:yield server.origin
        finally:
            server.shutdown()
            t.join(timeout=10)
            assert not t.is_alive()

class Peer:
    def __init__(self,origin):
        self.origin=origin
        self.version=None
        self.calls=0
    def run(self,params):
        self.calls+=1
        url=urlparse(self.origin)
        assert url.hostname=='127.0.0.1'
        c=HTTPConnection(url.hostname,url.port,timeout=30)
        try:
            if self.version is None:
                assert params["action"]=="show"
            c.request('POST','/demo',body=json.dumps(dict(params,track=4,**({"version":self.version} if self.version else {}))).encode(),
                      headers={"Origin":self.origin,"Content-Type":"application/json"})
            res=c.getresponse()
            data=json.loads(res.read())
            if res.status==200:self.version=data["version"]
            return res.status,data
        finally:c.close()

def worker():
    with serve() as local:
        service=Peer(local)
        print(json.dumps(dict(system=platform.system(),python=platform.python_version())),flush=True)
        for line in sys.stdin:
            msg=json.loads(line)
            if msg is None:break
            print(json.dumps(service.run(msg)),flush=True)

@contextmanager
def peer(distribution):
    args=['python3','-I','-B','-X','utf8','tools/platform_pair.py','--worker']
    command=["wsl.exe","-d",distribution,"--exec",*args] if distribution else [sys.executable,*args[1:]]
    env=os.environ.copy()
    env.pop("MEMORAX_API_KEY",None)
    p=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env,cwd=root,
             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    lines=queue.Queue()
    def read():
        for line in p.stdout:lines.put(line)
        lines.put(None)
    th=Thread(target=read,daemon=True)
    th.start()
    def next_data():
        line=lines.get(timeout=90)
        if not line or not line.startswith((b'{',b'[')):raise RuntimeError("对端没有返回应用结果。")
        return json.loads(line)
    def request(params):
        p.stdin.write((json.dumps(params)+'\n').encode('ascii'))
        p.stdin.flush()
        return next_data()
    try:
        environment=next_data()
        if distribution:assert environment['system']=="Linux"
        yield request,environment
    finally:
        if p.poll() is None:
            try:
                p.stdin.write(b'null\n')
                p.stdin.flush()
                p.wait(timeout=15)
            except (BrokenPipeError,subprocess.TimeoutExpired):
                if p.poll() is None:p.terminate()
                p.wait(timeout=10)
        th.join(timeout=2)
        p.stdout.close()
        p.stdin.close()
        assert p.returncode==0

def perform(send,receive):
    n=0
    def call(f,role,action="show",status=200,**fields):
        nonlocal n
        code,data=f(dict(role=role,action=action,**fields))
        n+=1
        assert code==status,(n,action,code,status,data.get("error","")[:64])
        return data
    def host(action='show',**kw):return call(send,"林舟",action,**kw)
    def member(action='show',**kw):return call(receive,"新成员",action,**kw)
    def reserve():
        code=member("pair_start")["code"]
        prepared=host("pair_reserve",value=code,consent=True)
        assert set(prepared)=={"invite","version"}
        token=member("pair_request",value=prepared["invite"])
        assert set(token)=={"request","version"}
        return token["request"]
    d=host()
    member()
    host('resolve',choice='S-indoors')
    host('assign',value='前厅签到',person='新成员',due=d['date'])
    host('assign',value='后台值班安排',person='阿岚',due=d['date'])
    raw="今天 08:20 小青: 决定安排侧门分流。"
    ref=call(send,"阿岚","clip_submit",choice="1",value=raw,consent=True)["drafts"][0]["ref"]
    host("clip_approve",ref=ref)
    a=reserve()
    call(send,"阿岚","clip_revoke",ref=ref)
    host("pair_release",status=400,value=a,consent=True)
    b=reserve()
    host("pair_void")
    host("pair_release",status=400,value=b,consent=True)
    c=reserve()
    host("pair_release",status=400,value=a,consent=True)
    card=host("pair_release",value=c,consent=True)["sealed"]
    host("pair_release",status=400,value=c,consent=True)
    actual=member("pair_receive",value=card)["card"]
    assert actual["decision"]=="图书馆报告厅" and not actual["notes"]
    assert [t['name'] for t in actual["tasks"]]==['前厅签到']
    assert not any(x in str(actual) for x in ("侧门","后台值班","露天广场"))
    member("pair_receive",status=400,value=card)
    ack=member("pair_ack",consent=True)["ack"]
    assert host("pair_verify",value=ack)["verified"] and host()["signoff"]
    host("pair_verify",status=400,value=ack)
    assert "signoff" not in host("resolve",choice="S-outdoors")
    assert "前厅签到" not in str(call(receive,"访客"))
    return dict(requests=n,stale_after_withdrawal_blocked=True,void_blocked=True,mixed_request_blocked=True,
       duplicate_release_blocked=True,single_use=True,only_own_tasks=True,receipt_verified=True,old_signoff_gone=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker',action="store_true")
    p.add_argument('--wsl')
    p.add_argument('--exe',type=Path)
    p.add_argument('--report',type=Path)
    a=p.parse_args()
    if a.worker:return worker()
    @contextmanager
    def local():
        if a.exe:
            from pair_check import launch
            with launch(a.exe) as srv:yield srv.origin
        else:
            with serve() as srv:yield srv
    cases=[]
    for reverse in (False,True):
        with local() as origin,peer(a.wsl) as (remote,environment):
            here=Peer(origin)
            endpoints=[here.run,remote]
            systems=[platform.system(),environment['system']]
            if reverse:endpoints.reverse();systems.reverse()
            report=perform(*endpoints)
            cases.append(dict(sender=systems[0],receiver=systems[1],**report))
            print(*systems,report["requests"],"PASS",flush=True)
    report=dict(at=datetime.now(timezone.utc).isoformat(),hosts=1,wsl=bool(a.wsl),binary=bool(a.exe),
             local_python=None if a.exe else platform.python_version(),peer_python=environment['python'],
             scope='Independent archives. Local HTTP plus pipe as manual courier. No LAN, no user account verification.',
             runs=cases,files={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in
             ['club_bridge.py','club_clips.py','club_inquiry.py','demo_server.py','showcase.py']})
    if a.exe:report.update(sha256=hashlib.sha256(a.exe.read_bytes()).hexdigest())
    if a.report:a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')

if __name__=="__main__":main()
