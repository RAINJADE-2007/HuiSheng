"""Reproducible, zero-upload release check. --browser adds local Chromium UI tests."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ["choice_context", "judgment_context", "shared_interests"]


def run(*args, show=True):
    env = os.environ.copy()
    env.pop("MEMORAX_API_KEY", None)
    env.pop("PYTHONOPTIMIZE", None)
    env["PYTHONIOENCODING"] = "utf-8"
    job = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", *map(str, args)],
        cwd=ROOT,
        env=env,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if show or job.returncode:
        print((job.stdout + job.stderr).rstrip(), flush=True)
    if job.returncode:
        raise RuntimeError("未通过 " + str(args[0]))
    return job.stdout, job.stderr


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser", action="store_true", help="需 Playwright 和本机可用的 Chromium 浏览器")
    p.add_argument("--report", type=Path, help="另存 JSON 记录")
    args = p.parse_args()
    if args.report and args.report.suffix.lower() != ".json":
        p.error("结果文件应为 JSON。")
    info = dict(
        start=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),
        network="offline",
        frozen={},
        unit_tests=0,
        browser=None,
        files={},
    )
    for f in sorted(ROOT.glob("*.py")):
        info["files"][f.name] = sha256(f.read_bytes()).hexdigest()
    for f in sorted((ROOT / "demo").glob("*")):
        if f.is_file() and f.suffix in (".js", ".html", ".css", ".svg"):
            info["files"]["demo/" + f.name] = sha256(f.read_bytes()).hexdigest()
    _, err = run("-m", "unittest", "discover", "-s", ".", "-p", "test_*.py")
    match = re.search(r"Ran (\d+) tests?", err)
    if not match or not err.rstrip().endswith("OK"):
        raise RuntimeError("未能核对测试结果。")
    info["unit_tests"] = int(match[1])
    run("demo_t2.py", show=False)
    for name in TARGETS:
        text, _ = run("tools/eval_" + name + ".py", "--strict", show=False)
        summary = json.loads(text)
        if not summary["correct"] == summary["cases"] or summary["wrong"] != 0:
            raise RuntimeError(name)
        info["frozen"][name] = {k: summary[k] for k in ["cases", "correct", "wrong", "fixture_sha256"]}
        print(name, summary["correct"], "/", summary["cases"], flush=True)
    with TemporaryDirectory() as temp:
        bounds = Path(temp) / "bounds.json"
        run("tools/verify_limits.py", "--report", bounds,show=False)
        info["limits"] = json.loads(bounds.read_text("utf-8"))
        print("独立边界检查通过，含模拟空检索、跨年、角色权限、依赖和容量。",flush=True)
        report = Path(temp) / "offline.json"
        run("tools/verify_tracks.py", "--report", report)
        info["tracks"] = json.loads(report.read_text("utf-8"))["checks"]
        info["diagnostics"]={}
        for name in ("measure_search","premises","measure_people","challenge_search","check_tutor","measure_relay","handoff_quality","check_erasure","measure_changes","focus_cloud","check_transfer","month_replay"):
            saved=Path(temp)/(name+".json")
            source=["tools/measure_search.py","--premises"] if name=="premises" else ["tools/"+name+".py"]
            run(*source,"--report",saved,show=False)
            r=json.loads(saved.read_text("utf-8"))
            if name in ("measure_search","measure_people","premises"):
                n={"measure_search":28,"measure_people":36,"premises":42}[name]
                if r["all"]!=[n,n]:raise RuntimeError(name+" 引用或顺序不符。")
                r.pop("cases" if name=="measure_people" else "results")
            if name=="check_erasure":
                if len(r["checks"])!=(2 if os.name=="nt" else 1) or any(
                    not c["unrelated_retained"] or any(c["matching_files_after"]+c["matching_files_after_reopen"])
                    for c in r["checks"]):raise RuntimeError("删除或重开检查未通过。")
            if name=="challenge_search":
                r.pop("results")
                if r["all"]!=[160,160]:raise RuntimeError("检索对照集回归。")
            if name=="check_tutor" and (r["cases"]!=600 or r["single_step_mutations"]!=1800 or r["worked_examples"]!=600):
                raise RuntimeError("分步练习校验数量异常。")
            if name=="measure_relay" and (r["executions"]!=9 or not r["in_flight_conflict_blocked"]):
                raise RuntimeError("独立任务校验未通过。")
            if name=="handoff_quality":
                if r["valid"]!=24 or r["invalid_rejected"]!=192:raise RuntimeError("交付内容或引用校验未通过。")
                r.pop("cases")
            if name=="measure_changes" and (r["exact"],r["rejected"],r["wrong_value"])!=(46,64,0):
                raise RuntimeError("目标与称呼更正的边界发生变化。")
            if name=="focus_cloud" and (r["mode"]!="mock" or len(r["checks"])!=7):
                raise RuntimeError("重点赛道空检索对照未完整复验。")
            if name=="check_transfer" and (r["pool_seen"],r["wrong_step_detected"],r["variants_distinct"])!=(24,720,79):
                raise RuntimeError("分数或反向题复验有缺失。")
            if name=="month_replay":
                if r["days"]!=30 or r["reopens"]!=58 or r["real_users"]!=0:
                    raise RuntimeError("跨日重开演练不完整。")
                r["due_dates"]=[r.pop(k)[-1]["due"] for k in ("first","second")]
                if r["due_dates"][0]==r["due_dates"][1]:raise RuntimeError("复测时间未按作答日区分。")
            info["diagnostics"][name]=r
            print(name,"PASS",flush=True)
        if args.browser:
            browser = Path(temp) / "browser.json"
            run("tools/browser_check.py", "--report", browser)
            info["browser"] = json.loads(browser.read_text("utf-8"))
            advanced=Path(temp)/"new_paths.json"
            run("tools/browser_twenty.py","--report",advanced)
            info["journeys"]=json.loads(advanced.read_text("utf-8"))
            for script,name in [("browser_thirty","extended"),("pair_check","exchange"),("meeting_check","meeting")]:
                saved=Path(temp)/(name+".json")
                run("tools/"+script+".py","--report",saved)
                info[name]=json.loads(saved.read_text("utf-8"))
    info["end"] = datetime.now(timezone.utc).isoformat()
    info["result"] = "PASS"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASS · 未调用外部记忆服务。")


if __name__ == "__main__":
    main()
