"""Opt-in integration check. Publishes only one synthetic goal to an isolated subject."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from t2_memory import MemoraX, T2Memory, EmptyMemory


def run(path, remote):
    who = "rehearsal-" + uuid4().hex
    user = (who, "demo:FriendMessage:" + who)
    auth = dict(viewer=who)
    m = T2Memory(path)
    if not m.observe(*user, "practice", "我的目标是学习换元积分", **auth):
        raise RuntimeError("样本初始化失败")
    ref = m.profile(*user, **auth)["目标"]["ref"]
    task = m.publish(*user, ref, remote=remote, consent=True, **auth)
    print(f"[{remote.label}] 已提交虚构目标，等待写入完成。", flush=True)
    remote.wait(task)
    m = T2Memory(path)

    def hits(service):
        return [r["ref"] for r in m.recall(*user, "今天学什么", remote=service, **auth)["hits"]]

    if hits(remote) != [ref]:
        raise RuntimeError("写入完成，但未核验到对应原文。请核对索引与原文格式。")
    if hits(EmptyMemory()):
        raise RuntimeError("空实现出现了历史内容")
    if m.forget(*user, ref, **auth) != 1 or hits(remote):
        raise RuntimeError("本地撤回校验失败")
    print(f"[{remote.label}] 已核验检索、空实现和本地撤回。未执行云端删除。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--configured-key", action="store_true", help="本次显式使用本机已有的 MemoraX 平台密钥"
    )
    parser.add_argument(
        "--publish-synthetic",
        action="store_true",
        help="同意发送一条虚构学习目标到比赛项目，云端可能长期保留",
    )
    args = parser.parse_args()
    if not args.publish_synthetic or not (args.configured_key or os.getenv("MEMORAX_API_KEY", "").strip()):
        parser.exit(2, "未联网。需配置比赛测试项目 MEMORAX_API_KEY 并明确指定 --publish-synthetic。\n")
    try:
        with TemporaryDirectory() as tmp:
            run(Path(tmp) / "probe.sqlite", MemoraX(configured=args.configured_key))
    except (RuntimeError, TimeoutError, ValueError) as exc:
        parser.exit(1, str(exc) + "\n")
