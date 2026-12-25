"""Two isolated loopback processes, two independent temporary archives and browser contexts.
No files, codes or user input in the report. No cloud or LAN traffic.
"""
from contextlib import contextmanager
import argparse,queue,re,subprocess,os,json,sys,urllib.request
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from browser_check import chromium,sync_playwright,Walk,HOME,expect


@contextmanager
def launch(exe=None):
    env=os.environ.copy()
    env.pop("MEMORAX_API_KEY",None)
    with TemporaryDirectory(prefix="洄声 换届 ") as base:
        env.update(TEMP=base,TMP=base,PYTHONIOENCODING="utf-8")
        if exe:env["PATH"]=str(Path(os.environ["SystemRoot"])/"System32")
        cmd=[str(exe.resolve())] if exe else [sys.executable,"-B","-X","utf8",str(HOME/"demo_server.py")]
        proc=subprocess.Popen([*cmd,"--no-browser"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            cwd=base,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        ready=queue.Queue()
        def start():
            for data in proc.stdout:
                if m:=re.search(rb"http://127\.0\.0\.1:\d+",data):
                    ready.put(m[0].decode())
                    return
            ready.put(None)
        Thread(target=start,daemon=True).start()
        origin=None
        try:
            origin=ready.get(timeout=45)
            assert origin
            yield SimpleNamespace(origin=origin,cloud=None)
        finally:
            try:
                if origin and proc.poll() is None:
                    with urllib.request.urlopen(origin+"/revision",timeout=5) as r:key=json.load(r)["version"]
                    with urllib.request.urlopen(urllib.request.Request(origin+"/close",
                        data=json.dumps(dict(action="close",version=key)).encode(),
                        headers={"Content-Type":"application/json","Origin":origin}),timeout=5) as r:
                        assert json.load(r)["stopping"]
                    proc.wait(timeout=20)
            finally:
                if proc.poll() is None:proc.terminate();proc.wait(timeout=20)
                proc.stdout.close()


def transfer(a,b):
    a.visit(4)
    a.send("林舟")
    a.send("确认图书馆报告厅")
    a.send("阿岚")
    a.click("整理工作消息")
    a.click("填入虚构工作消息")
    assert a.send("预检工作消息")["omitted"]==1
    a.send("已获授权，仅送审第 2 行")
    a.send("林舟")
    a.send("核对后收录")
    a.send("访客")
    assert "侧门" not in a.export("导出交接单")
    a.send("林舟")
    b.visit(4)
    b.click("接收离线交接")
    code=b.send("生成一次接收码")["code"]
    a.send("离线交接与回执")
    a.field("新成员接收码").fill(code)
    packet=a.send("确认范围并封装")["sealed"]
    assert "侧门" not in packet and "报告厅" not in packet
    b.field("交接件").fill(packet)
    received=b.send("打开只读预览")["card"]
    assert "侧门" in str(received) and "露天广场" not in str(received)
    b.see("图书馆报告厅","#panelBody")
    b.see("侧门分流","#panelBody")
    ack=b.send("已核对，生成回执")["ack"]
    a.click("收回执")
    a.field("回执").fill(ack)
    assert a.send("核对当前版本")["verified"]
    a.click("返回交接单")
    a.see("本版回执已核对","#actions")
    a.send("确认露天广场")
    a.absent("本版回执已核对","#actions")
    a.absent("侧门分流")
    for w in a,b:
        assert w.page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    return dict(steps=a.steps+b.steps,processes=2,hosts=1,viewports=[a.page.viewport_size["width"],b.page.viewport_size["width"]],
        guest_no_clip=True,ack_verified=True,cleared_on_change=True,independent_stores=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    with launch(args.exe) as x,launch(args.exe) as y,sync_playwright() as pw:
        assert x.origin!=y.origin
        browser=chromium(pw)
        errors=[]
        try:
            a=Walk(browser,x,errors)
            b=Walk(browser,y,errors,width=360,height=780)
            result=transfer(a,b)|dict(binary=bool(args.exe),network="loopback only",errors=len(errors))
            assert not errors
        finally:browser.close()
    print(json.dumps(result))
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":main()
