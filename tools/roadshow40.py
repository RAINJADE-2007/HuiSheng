"""Run the speaker's exact path using the shipped launcher and a clean browser."""
import os,sys,subprocess,queue,threading,re,time,argparse,json,hashlib
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from datetime import datetime,timezone
from browser_check import Walk,chromium,sync_playwright,expect


def run(folder, pw, width, height):
    command=folder/'00-双击开始路演.cmd'
    assert command.is_file()
    # Only suppress the system browser. Drive the same address in a new controlled window.
    env={k:os.environ[k] for k in ('SystemRoot','WINDIR','COMSPEC','TMP','TEMP','LOCALAPPDATA','USERPROFILE','APPDATA') if k in os.environ}
    env.update(HUISHENG_NO_BROWSER='1',PATH=str(Path(env['SystemRoot'])/'System32'))
    start=time.monotonic()
    proc=subprocess.Popen([env['COMSPEC'],'/d','/c',str(command)],env=env,cwd=folder.parent,
               creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    urls=queue.Queue()
    def listen():
        for line in proc.stdout:
            if m:=re.search(rb'http://127\.0\.0\.1:\d+',line):urls.put(m[0].decode())
        urls.put(None)
    output=threading.Thread(target=listen,daemon=True)
    output.start()
    errors=[]
    origin=None
    browser=None
    try:
        origin=urls.get(timeout=60)
        assert origin,"本机程序启动失败"
        ready=round(time.monotonic()-start,2)
        browser=chromium(pw)
        w=Walk(browser, SimpleNamespace(origin=origin,cloud=None),errors,width=width,height=height)
        requests=[]
        w.page.on("request",lambda r:requests.append(r.url.startswith(origin+"/")))
        def fit():
            assert w.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        opt=w.page.request.get(origin+"/settings").json()
        assert not opt["cloud"] and not opt["trial"]
        w.see("先独立试一次",".dayCard.current")
        w.send("今天学什么")
        pair=w.send(w.el("#compare"))
        assert pair["comparison"]["changed"]
        w.see("同一问题，回答发生变化")
        fit()
        print(width,'T2 PASS',flush=True)
        w.visit(6)
        w.send("分数阶梯")
        for label,text in zip(["公分母","左分子","右分子","最终差值"],["12","8","2","7/12"]):
            w.field(label).fill(text)
        w.send("核对分数")
        w.send("确认分数复盘")
        w.click("对照选题依据")
        r=w.send("使用模拟汇总")
        assert r["used"]==1 and r["personalized"]
        w.see("1 道个人记录","#panelBody")
        w.click("保留原题")
        fit()
        print(width,'T6 PASS',flush=True)
        w.visit(3)
        w.click("循线找")
        w.field("记得的线索").fill("信 图")
        hit=w.send("查找原文")
        assert hit["guide"][0]["basis"]=="散字相近"
        w.see('散字相近')
        s=w.el("#trace summary").first
        s.click()
        fit()
        print(width,'T3 PASS',flush=True)
        w.visit(4)
        w.send("林舟")
        w.send("确认图书馆报告厅")
        member=w.send("新成员")
        guest=w.send("访客")
        assert '图书馆报告厅' in member["handbook"] and member["handbook"]!=guest["handbook"]
        fit()
        print(width,'T4 PASS',flush=True)
        w.visit(5)
        w.send("撤回目标")
        w.click("用自己的问题核对")
        w.field("第 1 问").fill("今天的目标是什么，先练哪一题")
        w.click("再加一问")
        w.field("第 2 问").fill("我叫什么名字")
        preview=w.send("只预演，不撤回")
        assert [q["answer_changed"] for q in preview["trials"]]==[True,False]
        w.page.keyboard.press('Escape')
        fit()
        print(width,'T5 PASS',flush=True)
        w.reset()
        w.see("先独立试一次",".dayCard.current")
        assert not errors and not w.failed and requests and all(requests)
        print(width,'RESET PASS', w.steps,flush=True)
        return dict(width=width,height=height,steps=w.steps,ready_seconds=ready,
                   ui_route=["T2","T6","T3","T4","T5","T2"],reset=True,observed_remote_requests=0,scripted=True,errors=errors)
    finally:
        if browser:browser.close()
        if origin and proc.poll() is None:
            from urllib.request import Request,build_opener,ProxyHandler
            local=build_opener(ProxyHandler({})).open
            with local(origin+"/revision",timeout=12) as resp:
                version=json.load(resp)["version"]
            req=Request(origin+"/close",json.dumps(dict(action="close",version=version)).encode(),
                     {'Content-Type':'application/json','Origin':origin})
            with local(req,timeout=12) as resp:assert resp.status==200
        try:proc.wait(timeout=30)
        except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
        output.join(timeout=5)
        proc.stdout.close()


def main():
    a=argparse.ArgumentParser()
    a.add_argument('package',type=Path)
    a.add_argument('--report',type=Path,required=True)
    opts=a.parse_args()
    with TemporaryDirectory(prefix="路演 全新路径 ") as temp:
        folder=opts.package.resolve()
        zipped=folder.is_file()
        if zipped:
            with ZipFile(folder) as z:
                base=Path(temp).resolve()
                for name in z.namelist():assert (base/name).resolve().is_relative_to(base)
                z.extractall(base)
            folder=next(base.iterdir())
        result=dict(utc=datetime.now(timezone.utc).isoformat(),from_zip=zipped,mode="offline",auto_browser_suppressed=True,
                    exe_sha256=hashlib.sha256((folder/'bin/HuiSheng.exe').read_bytes()).hexdigest())
        with sync_playwright() as pw:
            result["runs"]=[run(folder,pw,*dim) for dim in [(1366,768),(1024,768)]]
        opts.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n","utf8")

if __name__=="__main__":main()
