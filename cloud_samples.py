"""Small, consented cloud fixtures. No user entry, account data, prompts or answers are uploaded."""

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

if __package__:
    from .fixtures import QUERIES, bundle, HISTORY, SAMPLES
    from .t2_memory import MemoraX, raw_message
else:
    from fixtures import QUERIES, bundle, HISTORY, SAMPLES
    from t2_memory import MemoraX, raw_message


def default_receipts():
    return (
        Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share")
        / "HuiSheng"
        / "receipts-v2.sqlite"
    )


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Selection:
    """Only the validated source facts can travel beyond the transport boundary."""

    group: str
    facts: dict
    matched: int
    rejected: int
    duration_ms: int

    def summary(self):
        return dict(
            group=self.group,
            sources=len(self.facts),
            matched=self.matched,
            rejected=self.rejected,
            ms=self.duration_ms,
        )


def canonical(text):
    return "\n".join(s.strip() for s in raw_message(text).replace("\r", "").split("\n") if s.strip())


def parse_facts(group, raw):
    """Parse the actual remote text only if it exactly matches this approved synthetic turn."""
    content = canonical(raw)
    if content != canonical(bundle(group)):
        return {}
    lines = content.splitlines()[1:]
    if group == "student":
        return {
            "seed-" + str(day): text.partition("｜")[2]
            for (day, _), text in zip(HISTORY, lines, strict=True)
        }
    rows = [s for s in SAMPLES if s.group == group]
    result = {}
    for s, line in zip(rows, lines, strict=True):
        text = line.partition("｜")[2]
        tail = " ".join(s.extra.values())
        result[s.ref] = text.removesuffix(" " + tail) if tail else text
    return result


class SampleService:
    """Store opaque receipts only. Every view performs Search, with no saved-response fallback."""

    def __init__(self, api, receipts):
        self.api = api
        self.path = Path(receipts)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS receipts(
                bucket TEXT PRIMARY KEY, uid TEXT NOT NULL, session TEXT NOT NULL,
                checksum TEXT NOT NULL, task TEXT, state TEXT NOT NULL,
                stamp TEXT NOT NULL)"""
            )

    def without_search(self):
        """Keep provenance checks and the query route, substitute only the transport."""
        from copy import copy
        class NoResults:
            def search_records(self, uid, query, session):
                return []
        instance = copy(self)
        instance.api = NoResults()
        return instance

    def receipt(self, group):
        if group not in QUERIES:
            raise ValueError("未知样本组")
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM receipts WHERE bucket=?", (group,)).fetchone()
            return dict(row) if row else None

    def status(self):
        return {g: (self.receipt(g) or {}).get("state", "missing") for g in QUERIES}

    def prepare(self, group, *, consent=False):
        if consent is not True:
            raise PermissionError("发布合成样本需要明确授权")
        text = bundle(group)
        row = self.receipt(group)
        if row and row["checksum"] != digest(text):
            raise ValueError("样本版本已变化，请使用独立的回执文件。")
        if not row:
            # Persist the intention first. On an ambiguous failure, never retry an Add implicitly.
            uid = "hs-" + uuid4().hex
            session = "hs-" + group + "-" + uuid4().hex
            with closing(sqlite3.connect(self.path)) as db, db:
                inserted = db.execute(
                    "INSERT OR IGNORE INTO receipts VALUES(?,?,?,?,NULL,'sending',?)",
                    (group, uid, session, digest(text), datetime.now(timezone.utc).isoformat()),
                ).rowcount
            if not inserted:
                raise RuntimeError("已有同组任务，稍后再检查")
            task = self.api.write_fact(uid, session, text)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute(
                    "UPDATE receipts SET task=?,state='accepted' WHERE bucket=? AND session=?",
                    (task, group, session),
                )
            row = self.receipt(group)
        if row["state"] == "ready":
            return "reused"
        if not row["task"]:
            raise RuntimeError("写入受理状态不确定，请先核对平台，避免重复上传。")
        self.api.wait(row["task"], attempts=15, interval=2)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE receipts SET state='ready' WHERE bucket=? AND task=?", (group, row["task"]))
        return "ready"

    def select(self, group, query=None):
        row = self.receipt(group)
        if not row or row["state"] != "ready" or row["checksum"] != digest(bundle(group)):
            raise RuntimeError("这组样本尚未完成云端写入，请先运行样本准备程序。")
        started = time.monotonic()
        # Callers pass a fixed intent name. A question typed by the user never goes to the network.
        intent = {
            ("student", "return"): "小满最近担心的事情后来有什么进展？",
            ("student", "quiet"): "学习者希望如何称呼自己？",
            ("notes", "why"): "潮汐计划推迟发布的原因与决定是什么？",
            ("notes", "later"): "潮汐计划下一步的复测工作由谁负责？",
            ("notes", "reading"): "读书会选定的地点是什么？",
        }.get((group, query), QUERIES[group])
        remote = self.api.search_records(row["uid"], intent, row["session"])
        facts = {}
        matches = 0
        for r in remote:
            if (
                not isinstance(r, dict)
                or r.get("user_id") != row["uid"]
                or r.get("session_id") != row["session"]
                or not r.get("id")
                or r.get("raw_text_missing")
                or not isinstance(r.get("memory"), str)
            ):
                continue
            source = parse_facts(group, r["memory"])
            if source:
                matches += 1
                facts.update(source)
        return Selection(
            group, facts, matches, len(remote) - matches, round((time.monotonic() - started) * 1000)
        )


def main():
    p = argparse.ArgumentParser(description="洄声 · 只处理 fixtures.py 内的固定虚构资料。默认只预览。")
    p.add_argument("--configured-key", action="store_true", help="显式使用本机已有的 MemoraX 官方平台密钥")
    p.add_argument(
        "--receipts", type=Path, default=default_receipts(), help="本机回执库。不要上传或随项目分发"
    )
    p.add_argument("--groups", nargs="+", choices=list(QUERIES), default=list(QUERIES))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--publish-synthetic",
        action="store_true",
        help="逐组写入固定样本，可能消耗配额。不会自动删除云端副本",
    )
    mode.add_argument("--check", action="store_true", help="仅检索，不重复上传")
    mode.add_argument("--status", action="store_true", help="仅查本地任务状态")
    p.add_argument("--report", type=Path, help="脱敏 JSON 验证结果")
    args = p.parse_args()
    groups = list(dict.fromkeys(args.groups))
    if not (args.publish_synthetic or args.check or args.status):
        for group in groups:
            print(f"\n[{group}]\n{bundle(group)}")
        print(f"\n共 {len(groups)} 组，仅预览，未联网。")
        return
    api = MemoraX(configured=args.configured_key, timeout=30)
    client = SampleService(api, args.receipts)
    if args.status:
        print(json.dumps(client.status(), ensure_ascii=False))
        return
    report = {
        "at": datetime.now(timezone.utc).isoformat(),
        "mode": "MemoraX",
        "groups": {},
        "requests": api.calls,
    }
    if args.report and args.report.suffix.lower() != ".json":
        p.error("报告必须使用独立的 .json 文件")
    try:
        for group in groups:
            stage = "read"
            if args.publish_synthetic:
                stage = client.prepare(group, consent=True)
            result = client.select(group)
            report["groups"][group] = dict(stage=stage, **result.summary())
            print(group, stage, result.summary(), flush=True)
            if not result.facts:
                raise RuntimeError("未找到符合当前身份、会话和原文的资料。索引完成后可用 --check 重查。")
    except (TimeoutError, RuntimeError, ValueError, PermissionError) as exc:
        p.exit(1, str(exc) + "\n")
    finally:
        if args.report:
            args.report.parent.mkdir(exist_ok=True, parents=True)
            args.report.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )


if __name__ == "__main__":
    main()
