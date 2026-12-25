"""Verify an operator-built Windows binary from a new folder, with no Python path or DLL search path."""

from argparse import ArgumentParser
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread


def smoke(exe, cloud=False, *, vault=None, reopen=False, focus=False):
    with TemporaryDirectory(prefix="HuiSheng-") as parent:
        root = Path(parent) / "洄声 独立试运行"
        root.mkdir()
        tmp = root / "临时文件"
        tmp.mkdir()
        app = root / "HuiSheng.exe"
        shutil.copyfile(exe, app)
        env = {
            k: os.environ[k]
            for k in ["SystemRoot", "WINDIR", "COMSPEC", "USERPROFILE", "LOCALAPPDATA", "APPDATA"]
            if k in os.environ
        }
        env.update(PATH=str(Path(env["SystemRoot"]) / "System32"), TEMP=str(tmp), TMP=str(tmp))
        args = [str(app), "--no-browser", "--port", "0"]
        if cloud:
            args.extend(["--cloud", "--configured-key", "--allow-trial"])
        if vault:args.extend(["--vault",str(vault)])
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            cwd=root,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        ready = queue.Queue()

        def startup():
            for data in proc.stdout:
                match = re.search(rb"http://127\.0\.0\.1:(\d+)", data)
                if match:
                    ready.put(int(match[1]))
                    return
            ready.put(None)

        Thread(target=startup, daemon=True).start()
        port = None

        def fetch(path, payload=None):
            client = HTTPConnection("127.0.0.1", port, timeout=55)
            try:
                headers = {"Origin": "http://127.0.0.1:" + str(port), "Content-Type": "application/json"}
                client.request(
                    "GET" if payload is None else "POST",
                    path,
                    body=None if payload is None else json.dumps(payload).encode(),
                    headers=headers,
                )
                response = client.getresponse()
                data = response.read()
                if response.status != 200:
                    msg = (
                        json.loads(data).get("error")
                        if "json" in response.getheader("Content-Type", "")
                        else "missing"
                    )
                    raise RuntimeError((path, response.status, msg))
                if "json" in response.getheader("Content-Type", ""):
                    return json.loads(data)
                return data
            finally:
                client.close()

        try:
            port = ready.get(timeout=55)
            if not port:
                raise RuntimeError("独立程序没有启动。")
            settings = fetch("/settings")
            assert settings["cloud"] == cloud and settings["trial"] == cloud
            assert bool(settings.get("protected"))==bool(vault)
            for item in ("/", "/app.js", "/scenes.js", "/views.js", "/study.js", "/style.css", "/whale.svg"):
                assert len(fetch(item)) >= 100
            hits = {}
            for t in [2] if cloud else range(1, 8):
                r = fetch("/demo", dict(track=t, mode="cloud" if cloud else "local"))
                b = fetch("/demo", dict(track=t, mode="empty"))
                assert r["evidence"] and not b["evidence"]
                assert r["version"] == b["version"] and r["answer"] != b["answer"]
                if not cloud:
                    pair=fetch("/demo",dict(track=t,mode="local",action="compare",version=r["version"]))
                    assert pair["comparison"]["changed"] and pair["comparison"]["without"]==b["answer"]
                if cloud:
                    assert all(e["origin"] == "MemoraX" for e in r["evidence"])
                hits["T" + str(t)] = [len(r["evidence"]), len(b["evidence"])]
            if cloud:
                assert fetch("/trial", {"action": "status"})["state"] == "new"
                assert fetch("/moment", {"action":"status","track":2})["state"]=="new"
            else:
                audit=fetch("/demo",dict(action="checklist",version=r["version"]))
                assert audit["completed"]==7
                for t in range(1,8):
                    measured=fetch("/demo",dict(track=t,mode="local",action="audit",version=r["version"]))
                assert measured["inspected"]==7 and measured["tested"]==20
                if reopen:data=fetch("/demo",dict(track=2))
                else:
                    data = fetch(
                        "/demo", dict(track=2, action="remember", version=r["version"], value="我喜欢先画图")
                    )
                assert "先画图" in data["answer"]
                changed = fetch("/demo", dict(track=6, question="按我的习惯练习"))
                assert changed["study"]["style"] == "figure"
                check=dict(track=7,question="接力 · 展厅")
                if not reopen:
                    for index,role in enumerate(("调研","产品","写作"),1):
                        f=fetch("/demo",dict(check,role=role))
                        final=fetch("/demo",dict(check,role=role,action="run_agent",version=f["version"],
                            choice="S-type" if role=="产品" else "",ref=f["network"]["ticket"]))
                        assert final["network"]["turns"]==index
                final=fetch("/demo",dict(check,role="写作"))
                assert "大字优先" in final["answer"] and "语音优先" not in final["answer"]
                assert final["network"]["processes"]==3 and final["network"]["next"]=="完成"
                # Acceptance probes are offline. Leave the seven default scenes unchanged.
                unsupported=fetch("/demo",dict(track=3,question="潮汐计划为何搬出教室"))
                assert not unsupported["evidence"] and "不推断" in unsupported["answer"]
                traced=fetch("/demo",dict(track=3,question="潮汐计划为什么推迟发布"))
                assert len(traced["evidence"])==2 and "不能确认因果" in traced["warning"]
                past=dict(track=4,role="林舟")
                room=fetch("/demo",past)
                when=str(date.fromisoformat(room["date"])-timedelta(days=1095))
                for location,source in [("北岸集合","筹备会纪要"),("选在礼堂","第二份说明")]:
                    room=fetch("/demo",dict(past,action="archive_case",due=when,value=location,person="陆予",
                        source=source,reason="为便于集合",consent=True,version=room["version"]))
                assert "同日多份记录" in room["handbook"]
                assert "陆予" not in str(fetch("/demo",dict(track=4,role="访客")))
                for item in room["precedents"]:
                    room=fetch("/demo",dict(past,action="remove_archive",ref=item["ref"],consent=True,
                                             version=room["version"]))
                assert "陆予" not in room["handbook"]
                sheet=dict(track=6,question="按步骤复盘")
                d=fetch("/demo",sheet)
                if not reopen:
                    d=fetch("/demo",dict(sheet,version=d["version"],action="save_steps",bounds="0,2",
                        question_id=d["diagnostic"]["task"]["id"],factor="1/2",total="6",consent=True))
                worked=d["diagnostic"]["worked"]
                assert worked["lines"][2].endswith("= 6") and "0,2" not in str(worked)
                if reopen:
                    erased=fetch("/demo",dict(track=5,action="erase",ref=worked["ref"],version=d["version"]))
                    assert erased["receipt"]["remaining"]==0
                    assert "worked" not in fetch("/demo",sheet)["diagnostic"]
            result = dict(
                provider=r["trace"]["provider"], assets=7, hits=hits, temporary_data_cleared=False,
                comparisons=0 if cloud else audit["completed"],secured=bool(vault),reopened=reopen,
                individual_tests=0 if cloud else measured["tested"],relay_processes=0 if cloud else final["network"]["processes"],
                added_checks=[] if cloud else ["T3 premise","T4 parallel minutes, guest and withdrawal","T6 prior solution"]
            )
            if focus:
                assert cloud
                # Extra reads are explicit. No native write or trial endpoint is exercised here.
                counts=[len(r["trace"]["remote"])]
                def use(t,q,**kw):
                    row=fetch("/demo",dict(track=t,mode="cloud",question=q,**kw))
                    assert all(item["sources"]>0 for item in row["trace"]["remote"])
                    counts.append(len(row["trace"]["remote"]))
                    return row
                match=use(3,"循线找|上周|日记|港区 信号 地图 “没有信号”",action="compare",version=r["version"])
                assert [e["ref"] for e in match["evidence"]]==["S-journal"]
                assert match["clue"]["source"]=="日记" and match["clue"]["when"]=="上周"
                assert match["comparison"]["task_changed"] and match["comparison"]["without_hits"]==0
                q="分数阶梯"
                before=use(6,q)
                current=before["fraction"]["task"]
                next_item=use(6,q,action="frac_pick",question_id=current["id"],version=before["version"],
                              value="分子相减",consent=True)
                assert next_item["fraction"]["task"]["index"]!=current["index"]
                compare=use(6,q,action="compare",version=next_item["version"])
                assert compare["fraction"]["picked"]=="分子相减" and compare["fraction"]["attempts"]==0
                assert [e["origin"] for e in compare["evidence"]]==["MemoraX","本机操作"]
                assert compare["comparison"]["task_changed"] and compare["comparison"]["without_hits"]==0
                assert counts==[1]*5,counts
                result["focus"]=dict(t3_filtered=[len(match["evidence"]),0],t6_selection=[len(compare["evidence"]),0],
                    t6_graded=0,selection_in_temporary_store=True,search_batches_including_t2=sum(counts),
                    source="existing synthetic fixtures",platform_writes=0)
        finally:
            if port and proc.poll() is None:
                try:
                    fetch("/close", {"action": "close", "version": fetch("/revision")["version"]})
                except Exception:
                    pass
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)
            proc.stdout.close()
        if proc.returncode:
            raise RuntimeError("程序未正常退出。")
        if list(tmp.rglob("*.sqlite*")):
            raise RuntimeError("本机记录未清理。")
        result["temporary_data_cleared"] = True
        return result


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("--live", action="store_true", help="额外使用当前已配置密钥读取一次已准备的陪伴样本。")
    p.add_argument("--live-focus", action="store_true", help="在 --live 基础上另读四次，核对 T3 补充线索和 T6 本机自选。")
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    if args.live_focus and not args.live:p.error("--live-focus 需要同时指定 --live。")
    if os.name != "nt":
        p.error("该检查适用于 Windows")
    results = dict(
        at=datetime.now(timezone.utc).isoformat(), sha256=sha256(args.exe.read_bytes()).hexdigest()
    )
    results["offline"] = smoke(args.exe)
    print(results["offline"], flush=True)
    with TemporaryDirectory() as vault_home:
        save=Path(vault_home)/"跨进程测试.hsv"
        results["protected"]=smoke(args.exe,vault=save)
        assert save.is_file() and "先画图".encode() not in save.read_bytes()
        results["reopen"]=smoke(args.exe,vault=save,reopen=True)
        print("保护存档跨进程复查通过。",flush=True)
    if args.live:
        results["live"] = smoke(args.exe, True,focus=args.live_focus)
        print(results["live"])
    if args.report:
        if args.report.suffix != ".json":
            p.error("请使用 JSON 报告文件")
        args.report.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
