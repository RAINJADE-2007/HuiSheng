"""One request-scoped policy for local, empty and verified MemoraX recall."""

import re
import time
from copy import copy

if __package__:
    from . import cloud_moments
    from .club_tasks import KINDS as CLUB_TASKS
    from .tide_post import EVENTS as POST_EVENTS
    from .fixtures import BY_REF, HISTORY
    from .privacy import blocked
    from .t2_memory import _hash, pause_requested, SLOTS
else:
    import cloud_moments
    from club_tasks import KINDS as CLUB_TASKS
    from tide_post import EVENTS as POST_EVENTS
    from fixtures import BY_REF, HISTORY
    from privacy import blocked
    from t2_memory import _hash, pause_requested, SLOTS


def groups_for(track, query, role):
    if track==6 and query=="按当前目标练习":
        return ("student",)
    if track == 6 and query == "按我的习惯练习":
        return ("practice", "student")
    if track == 2:
        if pause_requested(query):return ()
        if re.search("错题|卡在|哪步|错在|易错|弱项", query) and not pause_requested(query):
            return ("student", "practice")
        if re.search("航海|灯塔|港口|灯油|夜航|约定|潮汐信|阿汐|礁岛|雾夜|鸣铃|守灯", query) and not pause_requested(query):
            return ("student", "harbour")
    return {
        1: ("harbour",),
        2: ("student",),
        3: ("notes",),
        4: ("public",) if role == "访客" else ("club",),
        5: ("student",),
        6: ("practice",),
        7: ("relay",),
    }[track]


def intent(query):
    if pause_requested(query):
        return "quiet"
    for pattern, name in (
        ("我回来了|近况|答辩|牵挂", "return"),
        ("读书会", "reading"),
        ("原因|为什么|为何", "why"),
        ("进展|待办|后来", "later"),
    ):
        if re.search(pattern, query):
            return name
    return None


class Retrieval:
    """A restricted view. A remote miss must never fall through to an ordinary local query."""

    def __init__(self, store, mode, *, track, query="", role="", cloud=None, boundaries=(), study=False):
        self.store = store
        self.mode = mode
        self.boundaries = tuple(boundaries) if track in (1, 2, 3, 5, 6) else ()
        self.suppressed = 0
        self.omit = frozenset()
        self.hidden_slots = frozenset()
        self.batches = []
        self.facts = {}
        self.live = {}
        self.replaced=False
        self.started = time.perf_counter()
        if mode == "cloud":
            if not cloud:
                raise ValueError("此入口只提供本地演示。请使用联网入口读取已准备好的合成样本。")
            route=groups_for(track, query, role)
            if study and route and "practice" not in route:
                route=(*route,"practice")
            for group in route:
                selected = cloud.select(group, intent(query))
                self.batches.append(selected.summary())
                self.facts.update(selected.facts)
                mark=cloud_moments.find(store.path,group)
                if mark and mark["state"] in ("ready","detached") and group=="student":
                    self.replaced=True
                if mark and mark["state"]=="ready":
                    fact,meta=cloud_moments.retrieve(cloud.api,group,mark)
                    self.batches.append(meta)
                    if fact:self.live[group]=fact
        elif mode not in ("local", "empty"):
            raise ValueError("未知检索方式")

    def excluding(self, ref):
        """Replay the same authorized facts for this request, without a second service call."""
        return self.excluding_many([ref])

    def excluding_many(self,refs):
        other = copy(self)
        other.omit = self.omit | frozenset(refs)
        other.suppressed = 0
        return other

    def trace(self):
        return dict(
            mode=self.mode,
            provider={"cloud": "MemoraX", "empty": "空实现", "local": "本机 SQLite"}[self.mode],
            blocked=self.suppressed,
            live=list(self.live),
            pending_live=any(b["group"].endswith("-live") and not b["sources"] for b in self.batches),
            remote=self.batches,
            duration=round((time.perf_counter() - self.started) * 1000),
        )

    def goal(self):
        if "目标" in self.hidden_slots:return None
        r=self.live.get("student")
        if r and r["ref"] not in self.omit and not blocked(r["content"],self.boundaries):
            return dict(ref=r["ref"],slot="目标",value=r["content"].removeprefix(SLOTS["目标"]),
                        date=r["date"],kind="t2",timestamp=0)
        return None

    def profile_refs(self, memory, owner, scope, viewer, *, current=True):
        if self.mode == "empty":
            return set()
        if self.mode == "local":
            return ({r["ref"] for r in memory.entries(owner, scope, viewer=viewer) if r["slot"] not in self.hidden_slots} - self.omit
                    if self.omit or self.hidden_slots else None)
        valid = set()
        sources = {
            "C-" + _hash(owner, scope, "user", "seed-" + str(d))[:24]: self.facts.get("seed-" + str(d))
            for d, _ in HISTORY
        }
        for r in memory.entries(owner, scope, viewer=viewer):
            if r["slot"] in self.hidden_slots:continue
            if current and self.replaced and r["slot"]=="目标":
                continue
            if sources.get(r["ref"]) == SLOTS[r["slot"]] + r["value"]:
                valid.add(r["ref"])
        if current and (extra:=self.goal()):
            valid.add(extra["ref"])
        return valid - self.omit

    def topics(self, viewer):
        if self.mode == "empty":
            return []
        available=None
        if self.mode=="local" and self.omit:
            # A last remaining source also supplies the existence of its project.
            available={r["topic"] for r in self.store.private_rows(viewer)
                       if r["source"] in ("群聊","日记","纪要","笔记") and r["ref"] not in self.omit}
        return [
            k
            for k in self.store.topics(viewer)
            if (available is None or k in available) and not blocked(k, self.boundaries)
            and (self.mode == "local" or any(BY_REF[ref].topic == k for ref in self.facts if ref in BY_REF)
                 or "notes" in self.live and k=="潮汐计划")
        ]

    def read(self, viewer, topic, until, *, empty=False, since=None, domains=None):
        if self.mode == "empty" or empty or blocked(topic, self.boundaries):
            return []
        rows = self.store.read(viewer, topic, until, since=since, domains=domains)
        chosen = []
        accepted = set()
        for r in rows:
            if r["ref"] in self.omit:
                continue
            if r["kind"] in CLUB_TASKS and r["extra"].get("edition")!=self.mode:
                continue
            if r["ref"].startswith("M-"):
                hit=next(((g,e) for g,e in self.live.items() if e["ref"]==r["ref"]),None)
                if not hit:continue
                group,card=hit
                if ((r["domain"],r["author"],r["topic"],r["kind"],r["source"])!=cloud_moments.TEMPLATES[group][:5]
                    or r["content"]!="仅远端原文" or r["extra"]
                    or set(r["parents"])!=({"S-promise"} if group=="harbour" else set())):
                    continue
                r["content"]=card["content"]
                r["origin"]="MemoraX · 现场写入"
                if group=="practice":r["extra"]["cause"]=card["choice"]
            if blocked(r["content"] + " " + str(r["extra"]), self.boundaries):
                self.suppressed += 1
                continue
            if self.mode == "cloud":
                if r["ref"].startswith("M-"):
                    pass
                elif r["ref"] in BY_REF:
                    sample = BY_REF[r["ref"]]
                    remote_text = self.facts.get(r["ref"])
                    if (
                        remote_text is None
                        or r["content"] != remote_text
                        or (r["topic"], r["kind"], r["author"], r["domain"], r["extra"], set(r["parents"]))
                        != (
                            sample.topic,
                            sample.kind,
                            sample.author,
                            sample.domain,
                            sample.extra,
                            set(sample.parents),
                        )
                    ):
                        continue
                    r["content"] = remote_text
                    r["origin"] = "MemoraX"
                elif r["parents"] and (r["kind"] in CLUB_TASKS or r["kind"] in POST_EVENTS or r["kind"] in (
                        "取提示","拆步练习","分数复盘","分数提示","分数自选","变式自测","通过","复测通过","错题","裁决","兑现","失约","同行","回信","心愿","认领","完成","复核")):
                    # Derived actions remain local and can only be used with their current cloud parents.
                    r["origin"] = "本机操作"
                else:
                    continue
            else:
                r["origin"] = "预置样本" if r["ref"] in BY_REF else "本机记录"
            if r["parents"] and not set(r["parents"]).issubset(accepted):
                continue
            accepted.add(r["ref"])
            chosen.append(r)
        return chosen

    def save(self, *args, **kwargs):
        if self.omit:
            raise PermissionError("单条对照只读。")
        if self.mode == "empty":
            raise PermissionError("空实现不允许写入")
        if self.mode == "cloud" and not kwargs.get("parents"):
            raise PermissionError("联网演示不发送临时输入，请切回本机体验。")
        if len(args)>3 and args[3] in CLUB_TASKS:
            kwargs["edition"]=self.mode
        return self.store.save(*args, **kwargs)
