"""Exercise all seven scenarios through the same application with and without retrieval."""

from argparse import ArgumentParser
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))
from showcase import Showcase
from cloud_samples import SampleService, default_receipts, MemoraX

EXPECTED = {
    1: ("灯油", 2),
    2: ("换元积分", 3),
    3: ("推迟发布", 3),
    4: ("露天广场", 4),
    5: ("先独立试一次", 3),
    6: ("换元", 2),
    7: ("有分歧", 3),
}


def verify(demo, track, mode):
    params = {"track": track}
    active = demo.compare(params | {"mode": mode, "action":"compare"},mode,inspect=True)
    checked = demo.checklist(mode)["checks"][track-1]
    control = demo.run(params | {"mode": "empty"})
    pair=active["comparison"]
    if not (pair["same_version"] and pair["changed"] and pair["without_hits"]==0
            and pair["without"]==control["answer"]
            and pair["backend"]==("search" if mode=="cloud" else "local")):
        raise AssertionError("同一检索链路的空返回对照不一致")
    word, count = EXPECTED[track]
    if active["version"] != control["version"] or active["question"] != control["question"]:
        raise AssertionError("样本或问题不一致")
    if not active["evidence"] or active["answer"] == control["answer"] or control["evidence"]:
        raise AssertionError("对照未产生预期差异")
    if word not in active["answer"] or len(active["evidence"]) != count:
        raise AssertionError("关键结果或引用数不符")
    if not checked["complete"] or checked["task"]+checked["wording"]+checked["unchanged"]!=count:
        raise AssertionError("未能验证单条来源对具体任务的作用")
    if word in control["answer"] or any(s["evidence"] for s in control.get("snapshots", [])):
        raise AssertionError("关闭后仍然引用历史")
    if mode == "cloud" and not (
        active["trace"]["remote"] and all(e.get("origin") == "MemoraX" for e in active["evidence"])
    ):
        raise AssertionError("缺少远程读取凭据")
    return {
        "result": "PASS",
        "title": active["title"],
        "question": active["question"],
        "with": active["answer"],
        "without": control["answer"],
        "hits": len(active["evidence"]),
        "empty_hits": len(control["evidence"]),
        "control":pair,
        "individual":checked,
        "duration_ms": active["trace"]["duration"],
        "remote": active["trace"]["remote"],
    }


def main():
    p = ArgumentParser()
    p.add_argument(
        "--live", action="store_true", help="真实读取已准备好的固定样本。可能消耗查询配额，不发布任何消息"
    )
    p.add_argument("--configured-key", action="store_true")
    p.add_argument("--receipts", type=Path, default=default_receipts())
    p.add_argument("--report", type=Path)
    p.add_argument("--tracks", type=int, nargs="+", default=list(EXPECTED), choices=list(EXPECTED))
    args = p.parse_args()
    if args.report and args.report.suffix.lower() != ".json":
        p.error("报告必须是 .json 文件")
    api = MemoraX(configured=args.configured_key, timeout=25)
    service = SampleService(api, args.receipts) if args.live else None
    mode = "cloud" if service else "local"
    record = {
        "at": datetime.now(timezone.utc).isoformat(),
        "mode": "MemoraX" if service else "SQLite",
        "data": "预置虚构样本",
        "checks": {},
        "requests": api.calls,
    }
    failures = 0
    with TemporaryDirectory(prefix="huisheng-check-") as folder:
        demo = Showcase(folder, cloud=service)
        for track in dict.fromkeys(args.tracks):
            try:
                result = verify(demo, track, mode)
            except (AssertionError, RuntimeError, ValueError, TimeoutError, PermissionError) as exc:
                failures += 1
                result = {"result": "FAIL", "error": str(exc)}
            record["checks"]["T" + str(track)] = result
            print(
                f"T{track}",
                result["result"],
                result.get("hits"),
                result.get("empty_hits"),
                result.get("duration_ms"),
                result.get("error", ""),
                flush=True,
            )
        record["summary"]=demo.checklist(mode)
    if args.report:
        args.report.parent.mkdir(exist_ok=True, parents=True)
        args.report.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
