"""A separately consented, one-goal MemoraX rehearsal with no free text or default publication."""

from contextlib import closing
from pathlib import Path
import sqlite3
from uuid import uuid4

if __package__:
    from .t2_memory import T2Memory, EmptyMemory
    from .goal_lab import GOALS,lesson
else:
    from t2_memory import T2Memory, EmptyMemory
    from goal_lab import GOALS,lesson

QUESTION = "今天学什么"


class LiveLesson:
    """This scratch subject cannot modify any primary, demo, or personal profile."""

    def __init__(self, folder, api):
        self.path = Path(folder) / ("trial-" + uuid4().hex + ".sqlite")
        self.api = api
        who = "trial-" + uuid4().hex
        self.person = (who, "rehearsal:FriendMessage:" + who)
        self.auth = dict(viewer=who)
        self.state = "new"
        self.ref = None
        self.task = None
        self.version = uuid4().hex

    def _memory(self):
        return T2Memory(self.path)

    def _view(self):
        return {"question": QUESTION, "state": self.state, "goals": list(GOALS), "version": self.version}

    def run(self, params):
        action = params.get("action", "status")
        if action == "status":
            return self._view()
        if params.get("version") != self.version:
            raise ValueError("演示状态已更新，请重新打开核验窗口。")
        if action == "write":
            goal = params.get("goal")
            if self.state != "new":
                raise ValueError("本次试验已提交过目标，不再重复写入。")
            if params.get("consent") is not True or goal not in GOALS:
                raise PermissionError("请确认仅写入一个列表中的虚构目标。")
            memory = self._memory()
            if not memory.observe(*self.person, "new-goal", "我的目标是" + goal, **self.auth):
                raise ValueError("样本格式无效。")
            self.ref = memory.profile(*self.person, **self.auth)["目标"]["ref"]
            # A disconnected Add is ambiguous. No automatic retry.
            self.state = "unconfirmed"
            self.version = uuid4().hex
            self.task = memory.publish(*self.person, self.ref, remote=self.api, consent=True, **self.auth)
            self.state = "accepted"
            return self._view()
        if self.state == "new":
            raise ValueError("还没有写入虚构目标。")
        if action == "erase":
            self._memory().forget(*self.person, self.ref, **self.auth)
            self.state = "erased"
            self.version = uuid4().hex
        if action not in ("read", "erase","grade"):
            raise ValueError("未知核验操作。")
        if action=="grade" and self.state!="ready":
            raise ValueError("请先重开并核验目标。")
        if self.state == "unconfirmed":
            raise RuntimeError("服务未确认是否受理。为避免重复上传，已停止写入，可撤回本机资料。")
        if self.state == "accepted":
            try:
                self.api.wait(self.task, attempts=2, interval=0.8)
            except TimeoutError:
                return self._view() | {"waiting": True}
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("UPDATE t2_published SET ready=1 WHERE task=? AND ref=?", (self.task, self.ref))
            self.state = "ready"
        # Reconstruct from disk and re-run the same question with a real and a null backend.
        m = self._memory()
        active = m.recall(*self.person, QUESTION, remote=self.api, **self.auth)["hits"]
        blank = m.recall(*self.person, QUESTION, remote=EmptyMemory(), **self.auth)["hits"]
        if blank or (active and (len(active) != 1 or active[0]["ref"] != self.ref)):
            raise RuntimeError("核验结果不一致，已停止展示。")
        if self.state == "erased" and (active or m.profile(*self.person, **self.auth)):
            raise RuntimeError("撤回核验失败。")
        result = self._view() | {
            "hits": len(active),
            "empty_hits": len(blank),
            "answer": "今天接着练" + active[0]["value"] + "。" if active else "你想先学什么？",
            "control": "你想先学什么？",
            "reopened": True,
        }
        if active:
            result["ref"] = active[0]["ref"]
        result.update(lesson(active,params if action=="grade" else None))
        if lesson(blank):
            raise RuntimeError("空实现仍能安排练习，核验已中止。")
        return result
