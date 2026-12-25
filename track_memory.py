"""Structured evidence for the seven-track offline showcase. No chat history or network."""

from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timedelta
from dataclasses import dataclass
from pathlib import Path
import json
import re
import sqlite3
from uuid import uuid4
from fractions import Fraction
from itertools import chain

if __package__:
    from . import club_tasks
    from . import calendar_cn, note_query
    from . import tide_post
    from .t2_memory import ZONE, T2Memory, EmptyMemory, SLOTS, _SENSITIVE
    from .privacy import guard, clean, blocked, normalized
    from .fixtures import BY_REF
else:
    import club_tasks
    import calendar_cn, note_query
    import tide_post
    from t2_memory import ZONE, T2Memory, EmptyMemory, SLOTS, _SENSITIVE
    from privacy import guard, clean, blocked, normalized
    from fixtures import BY_REF


# Principals are assigned by the host, never by a text in the memory.
ROLES = {
    "private": {"小满"},
    "club": {"林舟", "阿岚", "新成员"},
    "public": {"访客", "新成员", "林舟", "阿岚", "小满"},
    "relay": {"调研", "产品", "写作"},
    "research": {"调研"},
}
WRITERS = {
    "private": {"小满"},
    "club": {"林舟", "阿岚"},
    "public": {"林舟"},
    "relay": {"调研", "产品", "写作"},
    "research": {"调研"},
}
AGENT_FLOW = {"调研": "产品", "产品": "写作"}
WORKFLOW = (
    ("claim","阿岚","认领","待认领","我已接手场地与设备检查。"),
    ("complete","阿岚","完成","检查中","已核对场地和投影设备，提交复核。"),
    ("approve","林舟","复核","待复核","已复核场地和设备检查结果。"),
)
TITLES = [
    "NPC 记得你",
    "越用越懂你",
    "我的第二大脑",
    "我们记得",
    "遗忘的艺术",
    "记忆向善",
    "Agent 记忆网络",
]


class Evidence:
    """Append-only events with reference edges and independent domain ACLs."""

    def __init__(self, path):
        self.path = Path(path)
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(
                """
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS events(
                ref TEXT PRIMARY KEY, domain TEXT NOT NULL, author TEXT NOT NULL,
                topic TEXT NOT NULL, kind TEXT NOT NULL, day TEXT NOT NULL,
                source TEXT NOT NULL, content TEXT NOT NULL, extra TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS timeline ON events(domain, topic, day);
            CREATE TABLE IF NOT EXISTS edges(
                child TEXT REFERENCES events(ref) ON DELETE CASCADE,
                parent TEXT REFERENCES events(ref) ON DELETE CASCADE,
                PRIMARY KEY(child,parent));
            CREATE INDEX IF NOT EXISTS descendants ON edges(parent);
            CREATE TABLE IF NOT EXISTS superseded(
                decision TEXT PRIMARY KEY REFERENCES events(ref) ON DELETE CASCADE,
                on_day TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS retire_unreviewed AFTER INSERT ON superseded
                BEGIN
                  DELETE FROM events WHERE domain='club' AND kind='待核摘录'
                    AND ref IN (SELECT child FROM edges WHERE parent=NEW.decision);
                END;
            CREATE TRIGGER IF NOT EXISTS invalidate_prior_decisions AFTER INSERT ON events
                WHEN NEW.kind IN ('提案','裁决')
                BEGIN
                  INSERT OR IGNORE INTO superseded(decision,on_day)
                    SELECT ref,NEW.day FROM events WHERE domain=NEW.domain AND topic=NEW.topic
                      AND kind='裁决' AND ref<>NEW.ref AND day<=NEW.day;
                END;
            """
            )

    def save(self, domain, author, topic, kind, day, source, content, *, parents=(), sample=None, **extra):
        if author not in WRITERS.get(domain, ()) and not (author=="新成员" and domain=="club" and kind in ("签收","交付单")):
            raise PermissionError("没有写入权限")
        if kind in club_tasks.KINDS and (domain!="club" or (author not in club_tasks.MEMBERS
                if kind in ("签收","交付单") else author!="林舟")):
            raise PermissionError("当前角色无法提交这项分工。")
        if kind=="已核摘录" or (kind=="待核摘录" and (domain!="club" or author!="阿岚")):
            raise PermissionError("摘录必须经整理和复核。")
        if kind == "裁决" and author not in ("林舟", "产品"):
            raise PermissionError("只有负责人能裁决")
        if any(kind==k and (domain!="club" or author!=owner) for _,owner,k,_,_ in WORKFLOW):
            raise PermissionError("此角色不可更新该任务。")
        if type(day) is not date:
            raise ValueError("请使用确定的发生日期")
        if kind in ("提案", "裁决") and not extra.get("reason"):
            raise ValueError("请补充理由。")
        if set(extra) - {"reason", "cause", "lesson", "step", "outcome","person","due","job","edition","worksheet","scope"}:
            raise ValueError("未知的记忆字段")
        if "scope" in extra and (domain!="club" or kind!="往届决议" or not re.fullmatch(r"[\w· -]{2,20}",extra["scope"])):
            raise ValueError("请提供 2 至 20 字的单位或组别标识。")
        if "worksheet" in extra and (kind!="拆步练习" or domain!="private" or
                not re.fullmatch(r"v1\|\d{1,6}\|[0-4]",extra["worksheet"])):
            raise ValueError("无效的题型编号。")
        if "job" in extra and not re.fullmatch("E-[0-9a-f]{16}",extra["job"]):
            raise ValueError("无效分工编号。")
        for value in (topic, kind, source, content, *(v for k,v in extra.items() if k!="job")):
            (club_tasks.courteous if domain=="club" else guard)(value)
        raw = json.dumps(extra, ensure_ascii=False)
        parents = tuple(dict.fromkeys(parents))
        if sample is not None:
            seed = BY_REF.get(sample)
            if not seed or (
                seed.domain,
                seed.author,
                seed.topic,
                seed.kind,
                seed.source,
                seed.content,
                seed.extra,
                seed.parents,
            ) != (domain, author, topic, kind, source, content, extra, parents):
                raise ValueError("来源标记不匹配")
        ref = sample or "E-" + uuid4().hex[:16]
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            if kind in ("雾夜约定","雾夜休息","雾夜值守"):
                prev=db.execute("SELECT kind FROM events WHERE domain='private' AND author='小满' "
                    "AND topic='灯塔' AND ref=?",parents).fetchone() if len(parents)==1 else None
                if (domain!="private" or author!="小满" or topic!="灯塔" or not prev
                        or prev[0] not in (("雾夜约定",) if kind=="雾夜值守" else ("致歉","开封"))
                        or db.execute("""SELECT 1 FROM events WHERE kind IN ('雾夜约定','雾夜休息','雾夜值守')
                            AND ref IN (SELECT child FROM edges WHERE parent=?)""",parents).fetchone()):
                    raise ValueError("雾夜分工已变化，请重新查看当前约定。")
            if kind in ("隔日首答","隔日预约"):
                predecessor=db.execute("SELECT kind FROM events WHERE domain='private' AND author='小满' "
                    "AND topic='换元法' AND ref=?",parents).fetchone() if len(parents)==1 else None
                allowed=("隔日预约",) if kind=="隔日首答" else ("分数复盘","隔日首答")
                if (domain!="private" or author!="小满" or topic!="换元法" or not predecessor
                        or predecessor[0] not in allowed or db.execute("""SELECT 1 FROM events
                            WHERE kind=? AND ref IN (SELECT child FROM edges WHERE parent=?)""",
                            (kind,parents[0])).fetchone()):
                    raise ValueError("请重新核对本次预约或首答的来源。")
            if kind=="变式自测" and (domain!="private" or author!="小满" or topic!="换元法" or len(parents)!=1
                    or not db.execute("SELECT 1 FROM events WHERE kind='拆步练习' AND ref=?",parents).fetchone()
                    or db.execute("""SELECT 1 FROM events WHERE kind='变式自测'
                        AND ref IN (SELECT child FROM edges WHERE parent=?)""",parents).fetchone()):
                raise ValueError("需要一份尚未自测的分步练习。")
            if kind=="待核摘录" and (len(parents)!=1 or not db.execute("""SELECT 1 FROM events WHERE domain='club'
                AND kind='裁决' AND ref=? AND ref NOT IN (SELECT decision FROM superseded)""",parents).fetchone()):
                raise ValueError("请重新核对当前裁决。")
            if kind in club_tasks.KINDS:
                if not parents or not db.execute("""SELECT 1 FROM events WHERE domain='club'
                    AND ref=? AND kind='裁决' AND ref NOT IN (SELECT decision FROM superseded)""",(parents[0],)).fetchone():
                    raise ValueError("裁决已过时，请重新读取。")
                if kind!="分派":
                    if len(parents)!=2 or db.execute("SELECT 1 FROM edges WHERE parent=?",(parents[1],)).fetchone():
                        raise ValueError("该任务已有新变化，请重新读取。")
                    previous=db.execute("""SELECT ref,kind,json_extract(extra,'$.job'),json_extract(extra,'$.person')
                         FROM events WHERE ref=? AND ref IN (SELECT child FROM edges WHERE parent=?)""",
                         (parents[1],parents[0])).fetchone()
                    if (not previous or (previous[2] or previous[0])!=extra.get("job") or
                        (kind in ("签收","交付单") and previous[3]!=author)):
                        raise PermissionError("工作记录与先前分派不匹配。")
            if kind in {step[2] for step in WORKFLOW}:
                links=dict(db.execute("""SELECT kind,ref FROM events WHERE domain='club'
                        AND topic=? AND day<=? AND ref IN (?,?,?)
                        AND ref NOT IN (SELECT decision FROM superseded WHERE on_day<=?)""",
                        (topic,day.isoformat(),*(list(parents[:3])+[""]*3)[:3],day.isoformat())))
                required={"待办","裁决"}|({"完成"} if kind=="复核" else {"认领"} if kind=="完成" else set())
                if set(links)!=required or len(parents)!=len(required):
                    raise ValueError("任务或裁决已过时。")
                if db.execute("""SELECT 1 FROM edges a JOIN edges b ON a.child=b.child
                       JOIN events e ON e.ref=a.child WHERE a.parent=? AND b.parent=? AND e.kind=?""",
                       (links["裁决"],links["待办"],kind)).fetchone():
                    raise ValueError("任务状态已更新，请刷新。")
                if kind!="认领":
                    prev=links["认领" if kind=="完成" else "完成"]
                    if not {links["待办"],links["裁决"]}.issubset(
                        {r[0] for r in db.execute("SELECT parent FROM edges WHERE child=?",(prev,))}):
                        raise ValueError("上一环节对应另一项裁决。")
            if kind == "裁决":
                proposals = db.execute(
                    """SELECT ref,content FROM events WHERE domain=? AND topic=?
                        AND kind='提案' AND day<=?""",
                    (domain, topic, day.isoformat()),
                ).fetchall()
                if (
                    len(set(r[1] for r in proposals)) < 2
                    or set(parents) != {r[0] for r in proposals}
                    or content not in {r[1] for r in proposals}
                ):
                    raise ValueError("提案已变化，请核对后重新裁决。")
            for parent in set(parents):
                if not db.execute(
                    "SELECT 1 FROM events WHERE ref=? AND domain=? AND topic=? AND day<=?",
                    (parent, domain, topic, day.isoformat()),
                ).fetchone():
                    raise ValueError("引用不可用，禁止跨域或引用未来信息")
            db.execute(
                "INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)",
                (ref, domain, author, topic, kind, day.isoformat(), source, content, raw),
            )
            db.executemany("INSERT INTO edges VALUES(?,?)", [(ref, p) for p in set(parents)])
        return ref

    def read(self, viewer, topic, until, *, empty=False, since=None, domains=None):
        visible = [
            key
            for key, members in ROLES.items()
            if viewer in members and (domains is None or key in domains)
        ]
        if empty or not visible:
            return []
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            marks = ",".join("?" for _ in visible)
            rows = db.execute(
                f"""SELECT *, (SELECT group_concat(parent) FROM edges
                WHERE child=events.ref) AS links FROM events WHERE domain IN ({marks})
                AND topic=? AND day BETWEEN ? AND ?
                AND NOT EXISTS (SELECT 1 FROM superseded WHERE decision=events.ref AND on_day<=?)
                ORDER BY day,rowid""",
                (*visible, topic, (since or date.min).isoformat(), until.isoformat(), until.isoformat()),
            )
            result = []
            for r in rows:
                if r["kind"]=="待核摘录" and viewer not in ("林舟","阿岚"):continue
                row = dict(r)
                row["extra"] = json.loads(row["extra"])
                links = row.pop("links")
                row["parents"] = links.split(",") if links else []
                result.append(row)
            return result

    def dependencies(self,viewer,ref):
        if viewer not in ROLES["private"]:return []
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("""WITH RECURSIVE impact(id) AS (
               SELECT ref FROM events WHERE author=? AND domain='private' AND ref=?
               UNION SELECT child FROM edges JOIN impact ON parent=impact.id)
               SELECT ref,kind FROM events JOIN impact ON events.ref=impact.id
               WHERE domain='private' AND author=? ORDER BY events.rowid""",(viewer,ref,viewer)).fetchall()

    def erase(self, viewer, ref):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM events WHERE author=? AND ref=?", (viewer, ref)).fetchone():
                return 0
            # Materialize before removing edges. Independent sources survive.
            ids = db.execute(
                """WITH RECURSIVE impact(id) AS (
                SELECT ? UNION SELECT child FROM edges JOIN impact ON parent=impact.id)
                SELECT id FROM impact""",
                (ref,),
            ).fetchall()
            db.executemany("DELETE FROM events WHERE ref=?", ids)
            return len(ids)

    def topics(self, viewer):
        if viewer not in ROLES["private"]:
            return []
        with closing(sqlite3.connect(self.path)) as db:
            return [
                r[0]
                for r in db.execute(
                    """SELECT DISTINCT topic FROM events
                WHERE domain='private' AND author=? AND source IN ('群聊','日记','纪要','笔记')
                ORDER BY length(topic) DESC,topic""",
                    (viewer,),
                )
            ]

    def private_rows(self, viewer):
        if viewer not in ROLES["private"]:
            return []
        with closing(sqlite3.connect(self.path)) as db:
            topics = [
                r[0]
                for r in db.execute(
                    "SELECT DISTINCT topic FROM events WHERE domain='private' AND author=?", (viewer,)
                )
            ]
        rows = [r for topic in topics for r in self.read(viewer, topic, date.max, domains=["private"])]
        return sorted((r for r in rows if not r["ref"].startswith("M-")),key=lambda r: r["day"],reverse=True)


CALENDAR_MONTH = re.compile(r"(?<!\d)(?:(去年|今年|前年|\d{4}年)\s*)?(\d{1,2})月(?:(\d{1,2})[日号])?")
CALENDAR_YEAR = re.compile(r"(?<!\d)(去年|今年|前年|\d{4}年)")
RELATIVE_DAYS = re.compile(r"(?:近|最近|过去)(\d{1,3}|七|三十|十四)天")


def year_number(token, today):
    if token and token[:-1].isdigit():
        if int(token[:-1]) < 1:
            raise ValueError("年份无效。")
        return int(token[:-1])
    return today.year - {None: 0, "今年": 0, "去年": 1, "前年": 2}[token]


def period(question, today):
    """Closed intervals in the demo's UTC+8 calendar. Never guess an ambiguous range."""
    q = calendar_cn.dates(clean(question))
    if special:=calendar_cn.interval(q,today,year_number):
        return special
    monday = today - timedelta(days=today.weekday())
    explicit = re.findall(r"(?<!\d)(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})(?:日|号)?(?!\d)", q)
    if explicit:
        try:
            dates = [date(*(int(x) for x in parts)) for parts in explicit]
        except ValueError:
            raise ValueError("日期不存在，请检查年月日。") from None
        if len(dates) > 2 or dates[0] > dates[-1]:
            raise ValueError("请按先后顺序指定一个日期区间。")
        return dates[0], dates[-1]
    if re.search(r"\d{4}[-/]\d", q):
        raise ValueError("请补全日期，例如 2026-12-01。")
    months = list(CALENDAR_MONTH.finditer(q))
    if months:
        spans = []
        for m in months:
            year = year_number(m[1], today)
            try:
                month = int(m[2])
                start = date(year, month, int(m[3] or 1))
                end = start if m[3] else date(year, month, monthrange(year, month)[1])
            except ValueError:
                raise ValueError("月份或日期无效。") from None
            spans.append((start, end))
        if len(spans) > 2 or spans[0][0] > spans[-1][1]:
            raise ValueError("请按先后顺序写出月份范围，跨年时请标明两端年份。")
        return spans[0][0], spans[-1][1]
    if m := CALENDAR_YEAR.search(q):
        year = year_number(m[1], today)
        return date(year, 1, 1), date(year, 12, 31)
    if m := RELATIVE_DAYS.search(q):
        n = int(m[1]) if m[1].isdigit() else {"七": 7, "十四": 14, "三十": 30}[m[1]]
        if not 1 <= n <= 366:
            raise ValueError("相对日期需在 1 到 366 天之间。")
        return today - timedelta(days=n - 1), today
    match = re.search(r"(上上|上|这|本|下)(?:个)?(?:周|星期|礼拜)([一二三四五六日天1-7])?", q)
    if match:
        offset = {"上上": -2, "上": -1, "这": 0, "本": 0, "下": 1}[match[1]]
        start = monday + timedelta(weeks=offset)
        if match[2]:
            weekday = "一二三四五六日".find(match[2].replace("天", "日"))
            day = start + timedelta(days=weekday if weekday >= 0 else int(match[2]) - 1)
            return day, day
        return start, min(start + timedelta(days=6), today) if offset <= 0 else start + timedelta(days=6)
    for label, n in [("今天", 0), ("昨天", 1), ("前天", 2), ("明天", -1)]:
        if label in q:
            day = today - timedelta(days=n)
            return day, day
    if "上个月" in q or "上月" in q:
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    if "本月" in q or "这个月" in q:
        return today.replace(day=1), today
    if "最近" in q or "近七天" in q:
        return today - timedelta(days=6), today
    return date.min, today


def result(headline, answer, rows=(), details=()):
    return dict(headline=headline, answer=answer, evidence=list(rows), details=list(details))


def harbour(store, today, empty=False):
    rows = store.read(
        "小满", "灯塔", today, empty=empty, domains=["private"], since=today - timedelta(days=29)
    )
    actual = tell_story(rows)
    if not actual["evidence"]:
        return actual
    promise=actual["evidence"][0]
    pref=next((r for r in reversed(rows) if r["kind"]=="心愿" and promise["ref"] in r["parents"]),None)
    paths=[]
    # Fork only the returned, authorised events. Both paths use the live story function.
    for choice in ("兑现","失约"):
        parent_refs=[promise["ref"]]+([pref["ref"]] if choice=="兑现" and pref else [])
        step=dict(kind=choice,ref="preview:choice",parents=parent_refs)
        last=dict(kind="同行",ref="preview:next",parents=[step["ref"]],content="")
        draft=tell_story([*rows,step,last])
        paths.append(dict(choice=choice,scene=draft["scene"],headline=draft["headline"],ending=draft["answer"]))
    expires=date.fromisoformat(promise["day"])+timedelta(days=30)
    expired=tell_story([r for r in rows if date.fromisoformat(r["day"])>expires-timedelta(days=30)])
    actual["forecast"]=dict(paths=paths,ref=promise["ref"],preference=pref,
                            expires=expires.isoformat(),expired=dict(scene=expired["scene"],answer=expired["answer"]))
    actual["main_count"]=len(actual["evidence"])
    if not blocked("潮汐信 礁岛 阿汐",getattr(store,"boundaries",())):
        side=actual["expedition"]=tide_post.tide(rows, today, actual)
        actual["evidence"].extend(r for r in rows if r["ref"] in side["refs"])
        if side["refs"]:
            actual["main_line"]=actual["answer"]
            actual["answer"]+=" "+side["line"]
            if not blocked("雾夜 守灯 鸣铃 铜铃",getattr(store,"boundaries",())):
                if fog:=tide_post.fog(rows,side):
                    actual["fog"]=fog
                    actual["evidence"].extend(r for r in rows if r["ref"] in fog["refs"])
                    actual["answer"]+=" "+fog["line"]
    return actual


def tell_story(rows):
    promises = [r for r in rows if r["kind"] == "承诺"]
    if not promises:
        return result("初次靠岸", "洄声把船系在岸边。「第一次来吗？可以先看看灯塔。」") | {"scene": "new"}
    promise = promises[-1]
    outcomes = [r for r in rows if r["kind"] in ("兑现", "失约") and promise["ref"] in r["parents"]]
    if not outcomes:
        return result("灯还没有亮", "「那盏灯还在等你。我把油壶留在门边了。」", [promise]) | {
            "scene": "waiting"
        }
    last = outcomes[-1]
    follow = [r for r in rows if r["kind"] == "同行" and last["ref"] in r["parents"]]
    wish=next((r for r in rows if r["kind"]=="心愿" and r["ref"] in last["parents"]),None)
    if last["kind"] == "兑现" and wish and "留岸" in wish["content"]:
        title, line, route, scene = (
            "塔顶的邀请", "「你带回了灯油，也说过想留在岸上。我把望远镜搬上塔顶了。」",
            "解锁观星台", "watch")
        next_line = "「我们在观星台找到了北极星。你画下它的位置，我把图贴在了塔门上。」"
    elif last["kind"] == "兑现":
        title, line, route, scene = (
            "灯塔亮了",
            "「你真的带来了灯油。来，今晚你掌舵，我替你看星星。」",
            "解锁夜航",
            "sail",
        )
        next_line = "「你来掌舵，我来看星星。我们找到了一条通往外海的新航线。」"
    else:
        title, line, route, scene = (
            "留在港湾",
            "「没关系，我们先修好船桨。等下次灯亮，再一起去海上。」",
            "留港修船",
            "repair",
        )
        next_line = "「你修过的桨叶一点也不晃了。下次出发，我还把这支桨留给你。」"
    evidence = [promise, last]+([wish] if wish else [])
    if follow:
        evidence.append(follow[-1])
        title = {"sail":"星图里的新航线","repair":"补好的船桨","watch":"塔门上的北极星"}[scene]
        line = next_line
    return result(
        title,
        line,
        evidence,
        [
            ("当前航线", route),
            ("共同经历", follow[-1]["content"] if follow else "下一次选择将写入航海日志"),
        ],
    ) | dict(scene=scene, continued=bool(follow), prior=len(outcomes) - 1)


def voyage(store, today, action):
    current = harbour(store, today)
    if action in tide_post.MOVES:
        return tide_post.enact(store,today,current,action)
    rows = current["evidence"][:current.get("main_count",0)]
    if action == "promise":
        if rows:
            raise ValueError("当前已有约定。")
        return store.save(
            "private", "小满", "灯塔", "承诺", today, "港口 · 现场", "我答应下次返航时带回灯油。"
        )
    if not rows:
        raise ValueError("请先和洄声约好带灯油。")
    if action in ("shore","helm"):
        intent="下次点亮灯塔后，我想留岸观星。" if action=="shore" else "下次点亮灯塔后，我想亲自掌舵。"
        return store.save("private","小满","灯塔","心愿",today,"船坞 · 临别留言",intent,parents=[rows[0]["ref"]])
    if action == "continue":
        if len(rows)<2 or current.get("continued"):
            raise ValueError("请选择一次返航结果后再继续。")
        event = rows[1]
        return store.save(
            "private",
            "小满",
            "灯塔",
            "同行",
            today,
            "航海日志",
            (
                "我和洄声在观星台画下了北极星的位置。" if current["scene"]=="watch" else
                "我掌舵，洄声看星星，我们一起画出了外海航线。"
                if event["kind"] == "兑现"
                else "我和洄声留在港湾，补好了船桨。"
            ),
            parents=[event["ref"]],
        )
    if action in ("兑现", "失约"):
        pref=current["forecast"]["preference"] if action=="兑现" else None
        return store.save(
            "private",
            "小满",
            "灯塔",
            action,
            today,
            "现场选择",
            "带回了灯油。" if action == "兑现" else "这次没有带回灯油。",
            parents=[rows[0]["ref"]]+([pref["ref"]] if pref else []),
        )
    raise ValueError("未知的航海选择。")


NOTE_SOURCES = ("日记", "群聊", "纪要", "笔记")
NOTE_KINDS = ("原因", "决定", "待办", "进展", "摘录")
RESERVED = ("灯塔", "换元法", "迎新日", "无障碍导览")


def note_input(item, today):
    if not isinstance(item, dict) or set(item) != {"topic", "kind", "day", "source", "content"}:
        raise ValueError("每条资料需要项目、类型、日期、来源与原文五个字段。")
    topic = guard(item["topic"], 24)
    if normalized(topic) in {normalized(k) for k in RESERVED} or not re.fullmatch(r"[\w ·-]{2,24}", topic):
        raise ValueError("请使用 2 至 24 字的独立项目名。")
    source, kind = item["source"], item["kind"]
    if source not in NOTE_SOURCES or kind not in NOTE_KINDS:
        raise ValueError("不支持的资料来源或类型。")
    stamp = clean(item["day"])
    if not re.fullmatch(
        r"(?:\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?|今天|昨天|前天|(?:上上|上|这|本)(?:个)?(?:周|星期|礼拜)[一二三四五六日天1-7])",
        stamp,
    ):
        raise ValueError("日期应具体到一天，例如昨天、上周二或 2026-12-01。")
    start, end = period(stamp, today)
    if start != end or start > today:
        raise ValueError("资料日期不能晚于今天。")
    content = " ".join(guard(item["content"]).split())
    return (topic, kind, start.isoformat(), source, content)


def import_notes(store, today, items, *, viewer="小满"):
    if viewer not in WRITERS["private"]:
        raise PermissionError("仅限本人导入。")
    if not isinstance(items, list) or not 1 <= len(items) <= 30:
        raise ValueError("请一次导入 1 到 30 条资料。")
    batch = list(dict.fromkeys(note_input(item, today) for item in items))
    refs = []
    with closing(sqlite3.connect(store.path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for fields in batch:
            if db.execute(
                """SELECT 1 FROM events WHERE domain='private' AND author=? AND
                topic=? AND kind=? AND day=? AND source=? AND content=?""",
                (viewer, *fields),
            ).fetchone():
                continue
            ref = "E-" + uuid4().hex[:16]
            db.execute("INSERT INTO events VALUES(?,'private',?,?,?,?,?,?,'{}')", (ref, viewer, *fields))
            refs.append(ref)
    return refs


def requested_owner(question, topic):
    """Recognize an explicitly named task owner, never infer one from the uploader."""
    query = calendar_cn.trim_time(question.replace(topic, "").replace("潮汐", ""))
    query = re.sub(r"\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?","",query)
    query = CALENDAR_YEAR.sub("",CALENDAR_MONTH.sub("",query))
    query = CALENDAR_MONTH.sub("", RELATIVE_DAYS.sub("", query))
    query = re.sub(
        r"(?:上上|上|本|这|下)个?(?:周|星期|礼拜)[一二三四五六日天1-7]?|今天|昨天|前天|最近|请问|项目|里面|群聊|纪要|日记|笔记|请查|查看|查一下|这次|目前|当时|后来|接下来|主要|分别|在|中|里|关于|之后",
        "",
        query,
    )
    m = re.search(r"([一-鿿a-zA-Z·]{2,12}?)(?:负责|的(?:待办|进展|任务|分工))", query)
    if not m:
        return ""
    name = re.split(r"由|是|的|让|给|请|谁|和|跟|或|查", m[1])[-1]
    return (
        name
        if len(name) > 1
        and name
        not in (
            "大家",
            "我们",
            "成员",
            "小组",
            "团队",
            "这个",
            "最新",
            "下一步",
            "未完成",
            "所有",
            "还有什么",
            "有什么",
        )
        else ""
    )


PROJECT_SUFFIX=r"(?:项目|计划|工程|大会|活动|方案组|课题组|课题|专案|行动|研讨会|读书会|小组|小队|小分队|工作室|实验室|社团|社群|小站|[一二三四五]期)"
PROJECT_HEAD=re.compile(r"([\w·-]{2,}?)"+PROJECT_SUFFIX+"$")


def match_project(question,topics,previous):
    # Match whole labels first. A short form must be unique in the viewer's own index.
    if not topics:
        return None,"本次没有可用的项目资料，暂时无法查证。"
    remainder=question.casefold()
    names=[]
    for t in sorted(topics,key=len,reverse=True):
        if t.casefold() in remainder:
            names.append(t)
            remainder=remainder.replace("《"+t.casefold()+"》"," ").replace(t.casefold()," ")
    remainder=re.sub(r"(?:这个|那个|原来那个|该|本|上次的|这项|这一个)(?:项目|计划|工程|小队)"," ",remainder)
    if re.search(r"[\w·-]{2,}"+PROJECT_SUFFIX+r"|《[^》]+》",remainder):
        return None,("提到了其他项目，请指定单个完整名称。" if names else
                     "没有匹配到这个项目。请核对名称，或选择一个可见项目。")
    aliases={}
    for topic in topics:
        match=PROJECT_HEAD.fullmatch(topic)
        if match:aliases.setdefault(match[1].casefold(),[]).append(topic)
    for short,possible in sorted(aliases.items(),key=lambda a:len(a[0]),reverse=True):
        if short in remainder:
            if len(possible)>1:
                return None,"这个简称对应多个项目，请选一个完整名称。"
            names.extend(possible)
            remainder=remainder.replace(short," ")
    if len(set(names))>1:
        return None,"请一次选择一个项目，以免把不同决定混在一起。"
    if names:return names[0],""
    if previous in topics:
        return previous,""
    return None,"未匹配到可见项目。请说出项目名称，再追问原因、时间或进展。"


def owns_task(person,content):
    """Only an explicit affirmative assignment. An author or copied person is not an owner."""
    return any(person in names for names,_ in note_query.assignments(content))


def people_notes(store,today,question,viewer,topics):
    """Resolve an explicit cross-project query within the same authorized, fresh view."""
    question=calendar_cn.dates(question)
    start,end=period(question,today)
    end=min(today,end)
    source=[s for s in NOTE_SOURCES if s in question]
    fragment=calendar_cn.trim_time(question)
    fragment=re.sub(r"\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?", "", fragment)
    fragment=RELATIVE_DAYS.sub("",CALENDAR_YEAR.sub("",CALENDAR_MONTH.sub("",fragment)))
    fragment=re.sub(r"(上上|上|这|本|下)个?(周|星期|礼拜)[一二三四五六日天1-7]?|上个月|这个月|上月|本月|最近|今天|昨天|前天|明天","",fragment)
    fragment=re.sub(r"^(?:跨项目|所有项目)(?:中|里)?(?:查看|查找|查|看看|看)?","",fragment)
    fragment=re.sub(r"(日记|群聊|笔记|纪要)(?:里|中)?|[?？ ，,。]","",fragment)
    match=re.fullmatch(r"([一-鿿A-Za-z·]{2,16}?)(?:在|至|的)*"
                       r"(负责什么|负责哪些事|负责哪些任务|任务|分工|待办|发言|说过什么|写过什么)",fragment)
    if not match or re.search("和|与|、|谁|项目",match[1]):
        return result("需要一位具体的成员","请按「跨项目查小满的待办」或「跨项目查小满说过什么」提问。")|{"topic":""}
    person=match[1]
    authored=match[2] in ("发言","说过什么","写过什么")
    cells=[]
    for topic in topics:
        # Go through the normal policy layer. Never open an unrestricted cross-project index.
        for r in store.read(viewer,topic,end,since=start,domains=["private"]):
            if r["source"] not in NOTE_SOURCES or source and r["source"] not in source:continue
            if authored:
                if normalized(r["extra"].get("speaker",""))!=normalized(person):continue
            elif r["kind"]!="待办" or not owns_task(person,r["content"]):continue
            cells.append(r)
    cells.sort(key=lambda r:(r["day"],r["topic"]))
    # Keep the most recent assignment per project before filling remaining positions.
    newest={}
    for r in cells:newest[r["topic"]]=r
    rows=sorted(newest.values(),key=lambda r:(r["day"],r["topic"]))[-3:]
    rows.extend([r for r in reversed(cells) if r not in rows][:3-len(rows)])
    rows.sort(key=lambda r:(r["day"],r["topic"]))
    intent="有署名的原文" if authored else "明确分工"
    label="全部日期" if start==date.min else str(start) if start==end else f"{start} 至 {end}"
    guide=[dict(index=i,kind=r["kind"],brief=r["content"][:46]+("…" if len(r["content"])>46 else ""))
           for i,r in enumerate(rows)]
    answer="\n".join(f"〔{i}〕{r['topic']} · {r['content']}" for i,r in enumerate(rows,1))
    return result("跨项目 · "+person+" · "+label,answer or "没有找到可核对的"+intent+"。",rows)|dict(
        cross=True,topic="",filters=dict(intent=intent,owner="" if authored else person,sources=source,
            speaker=person if authored else "",place=""),range=label,guide=guide,candidates=len(cells),
        matched_topics=len(newest),source_count=len({r["source"] for r in rows}),person_scopes=sorted(newest))


def notebook(store, today, question, *, previous=None, empty=False, viewer="小满",anchor=""):
    question = clean(question)
    topics = store.topics(viewer) if not empty else []
    if not anchor and question.startswith("决策脉络|"):
        return decision_thread(store,today,question.partition("|")[2],viewer,topics)
    if not anchor and question.startswith("只看项目|"):
        _,scope,query=question.split("|",2) if question.count("|")==2 else ("","","")
        if scope not in topics or not query.startswith("跨项目"):
            return result("请重新选择项目","没有可见的项目资料。")|{"topic":""}
        return people_notes(store,today,query,viewer,[scope])|{"topic":scope}
    if not anchor and re.match(r"^(跨项目|所有项目)",question):
        return people_notes(store,today,question,viewer,topics)
    topic,clarify=match_project(question,topics,previous)
    if not topic:
        return result("还需要一个线索" if topics else "没有可用资料", clarify) | {
            "topic": ""
        }
    question=calendar_cn.dates(question.replace("《"+topic+"》",topic))
    order=note_query.ORDER.search(question.replace(topic,""))
    if order:question=question.replace(order[0],"",1)
    start, end = period(question, today)
    pivot=None
    if anchor or re.search("这之后|这之前|那天|同一天",question):
        point=next((r for r in store.read(viewer,topic,today,domains=["private"]) if r["ref"]==anchor
                    and r["source"] in NOTE_SOURCES),None)
        if (not point or topic!=previous or (start,end)!=(date.min,today) or
            not re.search("这之后|这之前|那天|同一天",question)):
            return result("请重新选择一条出处","原引用已不在当前范围中，无法按它的时间继续。")|{"topic":""}
        when=date.fromisoformat(point["day"])
        pivot=dict(ref=anchor,day=point["day"],kind=point["kind"])
        if "这之后" in question:
            start=when+timedelta(days=1)
        elif "这之前" in question:
            end=when-timedelta(days=1) if when>date.min else date.min
        else:
            start=end=when
        question=re.sub("这之后|这之前|那天|同一天|还有哪些","",question)
    if start>end:
        return result("没有符合日期的记录","该时间段尚未发生。")|{"topic":topic}
    rows = store.read(viewer, topic, end, since=start, empty=empty, domains=["private"])
    rows=[r for r in rows if r["source"] in NOTE_SOURCES]
    if pivot:rows=[r for r in rows if r["ref"]!=anchor]
    question=calendar_cn.trim_time(question)
    sources = [s for s in NOTE_SOURCES if s in question]
    if sources:
        rows = [r for r in rows if r["source"] in sources]
    reason = bool(re.search("为什么|原因|为何|怎么会|推迟|延期|延后|理由", question))
    progress = bool(re.search("下一步|后来|进展|待办|跟进|负责|分工|任务", question))
    who=re.search(r"([\u4e00-\u9fffA-Za-z·]{2,16}?)(?:说过什么|说了什么|说过哪些|的发言|写过什么)",question.replace(topic,""))
    speaker=re.split("项目里|群聊里|里面|里|中|的|问|查|请|由|让",who[1])[-1] if who else ""
    if speaker:rows=[r for r in rows if normalized(speaker)==normalized(r["extra"].get("speaker",""))]
    match=re.search(r"在([\w·-]{2,10}?)的(?:进展|记录|待办|决定|任务)",question.replace(topic,""))
    place=match[1] if match else ""
    owner=requested_owner(question.replace("在"+place+"的","") if place else question,topic)
    short=PROJECT_HEAD.fullmatch(topic)
    if short and owner==short[1]: owner=""
    if place:
        # A place attached to an activity is stronger than a mention in a document title.
        located=re.compile(r"(?:在|到|从|前往|位于|移至|去|返回)"+re.escape(place))
        rows=[r for r in rows if r["extra"].get("place")==place or located.search(r["content"]) or r["content"].startswith(place)]
    if owner:
        if re.search("负责|待办|分工",question):
            rows=[r for r in rows if owns_task(owner,r["content"])]
        else:
            rows = [r for r in rows if normalized(owner) in normalized(r["content"])]
    intent="资料概览"
    fragment=re.sub(re.escape(topic),"",question,flags=re.I)
    if short:fragment=re.sub(re.escape(short[1]),"",fragment,flags=re.I)
    fragment=re.sub(r"\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?", "", fragment)
    fragment=CALENDAR_YEAR.sub("",CALENDAR_MONTH.sub("",RELATIVE_DAYS.sub("",fragment)))
    fragment=re.sub(r"(?:上上|上|这|本|下)个?(?:周|星期|礼拜)[一二三四五六日天1-7]?|今天|昨天|前天|明天|上个月|上月|本月|这个月|最近|日记|群聊|纪要|笔记","",fragment)
    plan=note_query.specific(rows,fragment,order)
    if plan:
        intent,rows=plan
    elif reason:
        intent="原因与决定"
        rows = [r for r in rows if r["kind"] in ("原因", "决定")]
    elif progress:
        intent="进展与分工"
        rows = [r for r in rows if r["kind"] in ("待办", "进展")]
        if "负责" in question or "待办" in question:
            rows=[r for r in rows if r["kind"]=="待办" or "负责" in r["content"]]
            suffix=question.split("负责",1)[-1] if "负责" in question else ""
            keys=[v for v in re.split(r"什么|哪些|一下|工作|任务|待办|分工|的|[？?。]",suffix) if len(v)>=2]
            rows=[r for r in rows if all(v in r["content"] for v in keys)]
    elif re.search("决定|决议|结论", question):
        intent="已记录的决定"
        rows = [r for r in rows if r["kind"] == "决定"]
    elif speaker:
        intent="发言人"
    elif "摘录" in question or "划线" in question:
        intent="原文摘录"
        rows=[r for r in rows if r["kind"]=="摘录"]
    else:
        # Free-term queries constrain results. A project name alone is an overview.
        text = re.sub(re.escape(topic), "", question, flags=re.I)
        if place:text=text.replace("在"+place,"")
        text=re.sub(r"(?:日记|群聊|纪要|笔记)(?:和|及|、|与)(?=日记|群聊|纪要|笔记)","",text)
        if short:text=re.sub(re.escape(short[1]),"",text,flags=re.I)
        text = re.sub(r"\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?", "", text)
        text = CALENDAR_YEAR.sub("", CALENDAR_MONTH.sub("", RELATIVE_DAYS.sub("", text)))
        text = re.sub(r"(?<=^)(?:从|在|至|到)+|(?:至|到)(?=有什么|哪些|记录|$)", "", text)
        text = re.sub(
            "怎么说|说的是|说了些|提到了|写着|写了|里有|请列出|当时|的事|做了|是什么|哪里|在哪里|说的|看看|请问|给我|在做|当中|这个|里面|提到|我想知道|当初|关于",
            "",
            text,
        )
        text = re.sub(
            r"今天|昨天|前天|上月|上个月|本月|最近|近七天|(?:上上|上|本|这|下)(?:个)?(?:周|星期|礼拜)[一二三四五六日天1-7]?|\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?",
            "",
            text,
        )
        text = re.sub(
            r"日记|群聊|纪要|笔记|有什么|哪些|什么|查找|搜索|关于|帮我|项目|请问|何时|什么时候|记录|还有|时间|全部|回顾|情况|内容|说了|告诉我|资料|相关|发生了|这件事|[了的呢吗啊，？?。、 /]",
            "",
            text,
        )
        term = normalized(re.sub(r"有没有|有无|是否有|找一下","",text))
        if term in note_query.ALIASES:
            rows=[r for r in rows if note_query.supports(r["content"],[note_query.ALIASES[term]])]
            intent="同义检索 · "+term
        elif term in ("配色","颜色", "色彩", "用色", "选色", "用颜色", "选颜色"):
            rows = [
                r
                for r in rows
                if re.search(
                    r"(?:红|蓝|紫|白|黑|粉|黄|绿|橙|灰|青|棕|银|金|米|褐|玫瑰|暖|冷)色|配色|颜色",
                    r["content"],
                )
            ]
        elif term in ("谁", "谁做", "谁定", "谁参与", "由谁", "负责人是", "哪个人"):
            rows = [r for r in rows if r["kind"] in ("决定", "待办")]
        elif term and term not in ("我", "有", "里", "说", "怎么样", "是", "都", "最近", "你知道"):
            terms = [
                v
                for v in re.split("负责|怎么|哪一|关于|与|和|以及|还是|是否|使用|改成|采用|相关|用了", term)
                if len(v) >= 2
            ]
            rows = [
                r
                for r in rows
                if term in normalized(r["content"])
                or (terms and all(k in normalized(r["content"]) for k in terms))
            ]
    if order:
        first=order[0].startswith(("最早","最初","第一"))
        rows=rows[:1] if first else rows[-1:]
        intent=("最早一条" if first else "最后一条")+" · "+intent
    candidates = len(rows)
    # Keep the most recent of each source first; then fill with the newest remaining hits.
    chosen = []
    for row in reversed(rows):
        if row["source"] not in [r["source"] for r in chosen]:
            chosen.append(row)
    chosen = (chosen + [r for r in reversed(rows) if r not in chosen])[:3]
    rows = [r for r in rows if r in chosen]
    label = ("全部日期" if end==today else f"截至 {end}") if start == date.min else str(start) if start == end else f"{start} 至 {end}"
    answer = "\n".join(f"〔{i}〕{r['content']}" for i, r in enumerate(rows, 1))
    warning=""
    if reason and rows:
        kinds={r["kind"] for r in rows}
        if {"原因","决定"}<=kinds:
            warning="同项目的记录可供对照。仅凭先后顺序，不能确认因果。"
        elif kinds=={"决定"}:
            warning="找到了决定，尚无直接记录能说明原因。"
        elif kinds=={"原因"}:
            warning="只有原文中的原因记录，未找到对应决定。"
        if warning:answer+="\n"+warning
    guide=[dict(index=i,kind=r["kind"],brief=r["content"][:46]+("…" if len(r["content"])>46 else ""))
           for i,r in enumerate(rows)]
    return result(
        topic + " · " + label + (" · " + owner if owner and rows else ""),
        answer or ("没有依据能确认提问中的事件，暂不推断原因。" if reason else "未找到符合这些条件的资料。请换个日期或来源。"),
        rows,
        [("检索范围", "本人可见 · 至多三条"), ("引用来源", f"{len(set(r['source'] for r in rows))} 类")],
    ) | {
        "topic": topic,
        "guide":guide,"warning":warning,
        "filters":dict(intent=intent,owner=owner,place=place,sources=sources,speaker=speaker),
        "anchor":pivot,
        "candidates": candidates,
        "range": label,
        "source_count": len(set(r["source"] for r in rows)),
    }


DOMAINS = {"club": ("迎新日", "林舟"), "relay": ("无障碍导览", "产品")}


def decisions(store, today, viewer, domain, *, empty=False):
    if domain not in DOMAINS:
        raise ValueError("未知交接范围")
    topic, owner = DOMAINS[domain]
    scope = ["public", "club"] if domain == "club" else ["relay"]
    rows = store.read(viewer, topic, today, empty=empty, domains=scope)
    claims = [r for r in rows if r["kind"] == "提案" and r["domain"] == domain]
    refs = {r["ref"] for r in claims}
    options = {r["content"] for r in claims}
    resolved = [
        r
        for r in rows
        if r["kind"] == "裁决"
        and refs == set(r["parents"])
        and r["content"] in options
        and r["author"] == owner
    ]
    notes = [r for r in rows if r["kind"] in ("待办", "踩坑")]
    if not claims and not notes:
        notes = [r for r in rows if r["kind"] == "公开"]
    if not rows:
        return result("没有可继承的记录", "当前身份或检索结果没有提供证据，暂不下结论。") | {
            "state": "empty"
        }
    if resolved:
        picked = resolved[-1]
        title = "已裁决 · " + picked["content"]
        text = f"{picked['author']} 于 {picked['day']} 确认了「{picked['content']}」。{picked['extra']['reason']}"
        used, state = claims + [picked], "resolved"
    elif len(options) > 1:
        title = "有分歧，等待确认"
        text = " / ".join(f"{r['author']}主张{r['content']}" for r in claims) + "。确认前不写入最终结论。"
        used, state = claims, "conflict"
    elif claims:
        title, text, used, state = (
            "仅有一项提案",
            claims[-1]["content"] + "，尚未确认。",
            claims[-1:],
            "pending",
        )
    elif notes and notes[-1]["kind"] == "公开":
        title, text, used, state = "仅见公开通知", "该身份看不到内部讨论。", [], "public"
    else:
        title, text, used, state = "暂无有效提案", "目前只继承有出处的待办或经验。", [], "pending"
    notes = notes[-2:]
    report = result(title, text, used + notes, [(r["kind"], r["content"]) for r in notes]) | {
        "state": state,
        "decision": resolved[-1]["content"] if resolved else "",
        "proposals": len(claims),
        "topic": topic,
    }
    job=next((r for r in notes if r["kind"]=="待办" and r["domain"]=="club"),None)
    if domain=="club" and resolved and job:
        history=[]
        refs=[picked["ref"],job["ref"]]
        for cmd,person,kind,status,_ in WORKFLOW:
            event=next((r for r in rows if r["kind"]==kind and r["domain"]==domain
                        and set(r["parents"])==set(refs) and r["author"]==person),None)
            if not event:break
            history.append(event)
            refs=refs[:2]+[event["ref"]]
        else:
            cmd,person,status="","","复核通过"
        report["work"]=dict(state=status,next=cmd,owner=person,history=history,parents=refs,
                            decision=picked["ref"],task=job["ref"])
        report["evidence"].extend(history)
        report["details"].append(("执行状态",status+(" · 下一步由"+person+"处理" if person else "")))
        report["answer"]+=" 场地检查"+status+"。"
    return report


def advance_work(store,today,viewer,action,value=""):
    cmd,owner,kind,_,default=next(step for step in WORKFLOW if step[0]==action)
    if viewer!=owner:raise PermissionError("当前身份不能处理这一步。")
    report=decisions(store,today,viewer,"club")
    work=report.get("work")
    if not work or work["next"]!=cmd:
        raise ValueError("请先完成裁决或上一环节，再处理当前任务。")
    note=guard(value,96) if cmd=="complete" and value else default
    return store.save("club",viewer,report["topic"],kind,today,"执行记录",note,parents=work["parents"])


def resolve(store, today, domain, viewer, choice, reason=None):
    if domain not in DOMAINS or DOMAINS[domain][1] != viewer:
        raise PermissionError("仅责任人可裁决")
    topic, _ = DOMAINS[domain]
    claims = [r for r in store.read(viewer, topic, today, domains=[domain]) if r["kind"] == "提案"]
    selected = next((r for r in claims if r["ref"] == choice), None)
    if not selected or len({r["content"] for r in claims}) < 2:
        raise ValueError("没有对应的分歧")
    why = guard(reason, 100) if reason else selected["extra"]["reason"]
    return store.save(
        domain,
        viewer,
        topic,
        "裁决",
        today,
        "确认单",
        selected["content"],
        reason=why,
        parents=[r["ref"] for r in claims],
    )


def propose(store, today, domain, viewer, option, reason):
    if domain not in DOMAINS or viewer not in WRITERS[domain]:
        raise PermissionError("此角色不能新增提案。")
    topic, _ = DOMAINS[domain]
    option, reason = guard(option, 40), guard(reason, 100)
    active = [r for r in store.read(viewer, topic, today, domains=[domain]) if r["kind"] == "提案"]
    if len(active) >= 5:
        raise ValueError("本次最多并列五份提案，请先撤回旧提案。")
    if any(normalized(r["content"]) == normalized(option) for r in active):
        raise ValueError("已经有相同提案。")
    return store.save(domain, viewer, topic, "提案", today, "现场提案", option, reason=reason)


def handover_text(report):
    if not report["evidence"]:
        return ""
    lines = [report["topic"] + " · 交接清单", report["headline"], report["answer"]]
    lines += [name + "　" + value for name, value in report["details"]]
    lines += ["", "可核对的出处"]
    for i, r in enumerate(report["evidence"], 1):
        lines.append(
            f"〔{i}〕{r['day']} · {r['author']} · {r['source']} · {r['content']} {r['extra'].get('reason','')} [{r['ref']}]"
        )
        if source:=r.get("citation"):
            lines.append(f"公开资料转述 · {source['scope']} · {source['title']} · {source['url']}")
    return "\n".join(lines)


@dataclass(frozen=True)
class Packet:
    sender: str
    recipient: str
    date: str
    refs: tuple
    state: str = ""
    decision_ref: str = ""
    todo_refs: tuple = ()
    version: int = 1


def _packet(sender, recipient, today, report):
    rows = report["evidence"]
    if len(rows) > 8:
        raise ValueError("共享来源超过八条，请先整理当前提案")
    choice = next((r["ref"] for r in rows if r["kind"] == "裁决"), "")
    outstanding = tuple(r["ref"] for r in rows if r["kind"] == "待办")
    return Packet(
        sender,
        recipient,
        today.isoformat(),
        tuple(r["ref"] for r in rows),
        report["state"],
        choice,
        outstanding,
    )


def transfer(store, today, sender, recipient, *, empty=False):
    if AGENT_FLOW.get(sender) != recipient or sender not in AGENT_FLOW:
        raise PermissionError("只允许相邻角色交接")
    report = decisions(store, today, sender, "relay", empty=empty)
    return _packet(sender, recipient, today, report)


def receive(store, today, recipient, packet, *, empty=False):
    if (
        packet.recipient != recipient
        or packet.sender not in AGENT_FLOW
        or AGENT_FLOW.get(packet.sender) != recipient
    ):
        raise PermissionError("交接方向或接收人不符")
    if packet.date != today.isoformat():
        raise ValueError("交接已过期，请重建")
    report = decisions(store, today, recipient, "relay", empty=empty)
    if packet != _packet(packet.sender, recipient, today, report):
        raise ValueError("交接依据已变更，请重新交接")
    rows = report["evidence"]
    if not rows:
        return report
    state = report["headline"]
    todo = next((r["content"] for r in reversed(rows) if r["kind"] == "待办"), "请补充下一步")
    if report["state"] == "resolved":
        summary = f"我接手的是{report['decision']}。下一步，{todo}"
    else:
        summary = f"我收到的状态是「{state}」。请先确认方案，再继续交付。"
    return result(
        f"{packet.sender} → {recipient}",
        summary,
        rows,
        [("共识状态", state), ("未决事项", todo), ("传递内容", "结论、待办和可复查的来源编号")],
    ) | {
        "packet": dict(
            sender=packet.sender,
            recipient=packet.recipient,
            refs=list(packet.refs),
            state=packet.state,
            decision=packet.decision_ref,
            todos=list(packet.todo_refs),
            day=packet.date,
            version=packet.version,
        ),
        "state": report["state"],
        "decision": report["decision"],
    }


def handoff(store, today, sender, recipient, *, empty=False):
    packet = transfer(store, today, sender, recipient, empty=empty)
    return receive(store, today, recipient, packet, empty=empty)


def agent_work(store, today, recipient, *, inherited=None):
    """Each worker executes a distinct, deterministic transformation over authorized evidence."""
    if recipient == "调研":
        report = decisions(store, today, "调研", "relay")
        proposals = [r for r in report["evidence"] if r["kind"] == "提案"]
        report["output"] = "\n".join(
            f"候选 {i} · {r['content']}，依据是{r['extra']['reason']}" for i, r in enumerate(proposals, 1)
        )
        return report
    sender = {"产品": "调研", "写作": "产品"}.get(recipient)
    if not sender:
        raise PermissionError("未知接收方")
    report = inherited if inherited is not None else handoff(store, today, sender, recipient)
    rows = report["evidence"]
    if not rows:
        return report
    reason = next((r["extra"]["reason"] for r in rows if r["kind"] == "裁决"), "")
    if recipient=="写作" and inherited is None:
        output="尚未验收产品角色的交接单。这里只展示可见依据，验收通过后才生成说明草稿。"
    elif report["state"] != "resolved":
        output = (
            "暂缓发布。接收到分歧，等待产品角色裁决。"
            if recipient == "写作"
            else "请核对各方案的依据，选定一个方案后再传给写作。"
        )
    elif recipient == "产品":
        output = f"交付要求　以「{report['decision']}」为准。{reason}保留未决事项，请写作复核。"
    else:
        todo = next((r["content"] for r in rows if r["kind"] == "待办"), "待补充")
        output = f"无障碍导览 · 使用说明草稿\n我们采用「{report['decision']}」的导览方式。{reason}\n尚未完成　{todo}"
    report["output"] = output
    return report


PRACTICE = {
    "忘记换上下限": (
        "换元后，先把两个端点分别代入新变量。",
        "令 u=2x+1，x 从 0 到 2，u 的上下限是多少？",
        "1,5",
    ),
    "遗漏常数因子": ("请在换元后单独写一行微分关系。", "令 u=3x，dx 等于多少倍的 du？", "1/3"),
    "漏用链式法则": (
        "先求外层的导数，再乘以内层的导数。",
        "令 y=(2x+3)²，y 的导数是多少倍的 (2x+3)？",
        "4",
    ),
}


def exercise(cause, round_no=0):
    if not round_no:
        return PRACTICE[cause]
    # New parameters for a new round. A retry keeps the original question.
    a = 2 + (round_no % 5)
    b = 1 + (round_no % 3)
    end = 2 + (round_no % 4)
    hint = PRACTICE[cause][0]
    if cause == "忘记换上下限":
        return hint, f"令 u={a}x+{b}，x 从 0 到 {end}，u 的上下限是多少？", f"{b},{a*end+b}"
    if cause == "遗漏常数因子":
        return hint, f"令 u={a+1}x，dx 等于多少倍的 du？", f"1/{a+1}"
    return hint, f"令 y=({a}x+{b})²，y 的导数是多少倍的 ({a}x+{b})？", str(2 * a)


def parse_answer(value, expected):
    text = clean(value).replace("−", "-")
    if re.search(r"\d\s+\d", text):
        raise ValueError("请在两个端点间加逗号。格式问题不计错。")
    text = re.sub(r"\s+", "", text)
    if (text[:1], text[-1:]) in (("(", ")"), ("[", "]")):
        text = text[1:-1]
    parts = re.split(r"[,、~至到]", text)
    if len(parts) != len(expected.split(",")):
        raise ValueError("请按题目要求填写数值。两个端点可用逗号分开。")
    if any(not re.fullmatch(r"[+-]?(?:\d{1,8}(?:\.\d{1,8})?|\.\d{1,8}|\d{1,8}/\d{1,8})", x) for x in parts):
        raise ValueError("请填写数字或分数，例如 1/3。格式问题不计错。")
    try:
        return [Fraction(x) for x in parts] == [Fraction(x) for x in expected.split(",")]
    except (ZeroDivisionError, ValueError):
        raise ValueError("分母不能为零。格式问题不计错。") from None


def wall_day():
    return datetime.now(ZONE).date()


def coach(store, today, *, empty=False, viewer="小满"):
    if blocked("换元法 积分 学习 数学 错题 练习", getattr(store, "boundaries", ())):
        return result("这部分已暂停", "按你的设置，暂时不主动安排这类练习。") | {
            "stats": dict(open_causes=0, solved=0, counts=[]),
            "paused": True,
        }
    rows = store.read(
        viewer, "换元法", today, empty=empty, domains=["private"], since=today - timedelta(days=29)
    )
    active, passed, latest = {}, {}, {}
    reviews=[]
    for row in rows:
        cause = row["extra"].get("cause")
        if cause not in PRACTICE:
            continue
        if row["kind"] == "错题":
            active.setdefault(cause, []).append(row)
            latest.pop(cause,None)
        elif row["kind"] == "通过":
            active.pop(cause, None)
            passed[cause] = passed.get(cause, 0) + 1
            latest.pop(cause,None)
            latest[cause]=row
        if row["source"] in ("七日复测模拟","七日复测") and row["kind"] in ("复测通过","错题"):
            reviews.append(row)
            if cause in latest and latest[cause]["ref"] in row["parents"]:
                latest.pop(cause)
    stats = dict(
        open_causes=len(active),
        solved=sum(passed.values()),
        rechecked=len(reviews),retained=sum(r["kind"]=="复测通过" for r in reviews),
        simulated=sum(r["source"]=="七日复测模拟" for r in reviews),
        counts=[dict(cause=k, count=len(v), day=v[-1]["day"]) for k, v in active.items()],
    )
    if not active:
        if passed:
            report=result(
                "这一轮练完了",
                "已完成本轮针对练习。换一组数字，看看这个步骤还能不能独立完成。" if latest else
                "已完成本轮针对练习和复测。复测结果只说明这次作答情况。",
                list(latest.values())[:1] if latest else (reviews[-3:] or rows[-1:]),
            ) | {"stats": stats, "solved": True}
            if latest:
                cause,item=next(iter(latest.items()))
                when=date.fromisoformat(item["extra"].get("step",item["day"]))+timedelta(days=7)
                report["review"]=dict(cause=cause,due=when.isoformat(),ready=wall_day()>=when,
                                     question_id=item["ref"],round=passed[cause],
                                     exercise=exercise(cause,passed[cause])[1],remaining=len(latest))
            return report
        return result("先试一道题吧", "没有可用的错因记录。可以先挑一道题，再记下卡住的步骤。") | {
            "stats": stats
        }
    cause = max(active, key=lambda k: (len(active[k]), active[k][-1]["day"]))
    evidence = active[cause]
    round_no = passed.get(cause, 0)
    hint, task, _ = exercise(cause, round_no)
    return result(
        f"{cause} · {len(evidence)} 次",
        hint,
        evidence[-3:],
        [("针对练习", task), ("复习依据", "近 30 天内，上次通过后仍出现的同类错因")],
    ) | {
        "cause": cause,
        "round": round_no,
        "stats": stats,
        "count": len(evidence),
        "exercise": task,
        "question_id": evidence[-1]["ref"],
    }


def grade(store, today, answer, *, question_id=None):
    current = coach(store, today)
    if "cause" not in current:
        raise ValueError("当前没有待复习的错因")
    if question_id is not None and question_id != current["question_id"]:
        raise ValueError("题目已更新，未计入本次作答。")
    cause = current["cause"]
    target = exercise(cause, current["round"])[2]
    correct = parse_answer(answer, target)
    store.save(
        "private",
        "小满",
        "换元法",
        "通过" if correct else "错题",
        today,
        "现场练习",
        "已完成针对练习" if correct else "需要再次练习" + cause,
        cause=cause,
        step=wall_day().isoformat(),
        parents=[r["ref"] for r in current["evidence"]],
    )
    return correct


def grade_review(store,today,answer,question_id,simulate):
    pending=coach(store,today).get("review")
    if not pending or pending["question_id"]!=question_id:
        raise ValueError("复测依据已更新，请重新打开题目。")
    simulated=not pending["ready"]
    if simulated and simulate is not True:
        raise ValueError("还未到复测日期。提前体验请明确选择模拟。")
    cause=pending["cause"]
    correct=parse_answer(answer,exercise(cause,pending["round"])[2])
    store.save("private","小满","换元法","复测通过" if correct else "错题",today,
               "七日复测模拟" if simulated else "七日复测",
               cause+(" · 本次复测答对" if correct else " · 复测还需巩固"),cause=cause,
               step=wall_day().isoformat(),parents=[question_id])
    return ("模拟第 7 天" if simulated else "已到期复测")+(" · 本次答对。" if correct else " · 已将这个步骤重新加入练习。")


def add_mistake(store, today, cause, description):
    if cause not in PRACTICE:
        raise ValueError("请选择具体的错因。")
    return store.save(
        "private", "小满", "换元法", "错题", today, "现场复盘", guard(description, 120), cause=cause
    )

def decision_thread(view,today,topic,viewer,topics):
    """Chronology, never auto-merging different decisions or inferring causation."""
    if topic not in topics:
        return result("缺少项目资料","没有可核对的原文。")|{"topic":""}
    rows=[r for r in view.read(viewer,topic,today,domains=["private"]) if r["source"] in NOTE_SOURCES]
    rows.sort(key=lambda x:(x["day"],x["extra"].get("clock","")))
    choices=[r for r in rows if r["kind"]=="决定"]
    if not choices:
        return result("未找到决定","现有原文不足以拼出决定的经过。")|{"topic":topic}
    pivot=choices[-1]
    prior=[r for r in choices if normalized(r["content"])!=normalized(pivot["content"])]
    def relation(r):
        if r["day"]!=pivot["day"]:
            return -1 if r["day"]<pivot["day"] else 1
        a,b=r["extra"].get("clock"),pivot["extra"].get("clock")
        if not a or not b or a==b:return 0
        return -1 if a<b else 1
    why=[r for r in rows if r["kind"]=="原因" and relation(r)<=0]
    follow=[r for r in rows if r["kind"] in ("待办","进展") and relation(r)>=0]
    warning="相邻记录按日期并列，不能据此推断因果。"
    if prior:
        chosen=prior[-2:]+[pivot]
        state="决定有多个版本"
        warning="原文表述不同，可能是不同事项或修订，仍待核对。不会自动选最新一条作为结论。"
    else:
        chosen=why[-1:]+[pivot]+follow[:1]
        state="有后续" if follow else "未见后续"
        if any(r!=pivot and not relation(r) for r in chosen):
            warning+="同日原文缺少可区分的时刻，先后待核。"
            state="同日待核"
    guide=[dict(index=i,kind=r["kind"],brief=r["content"]) for i,r in enumerate(chosen)]
    body="\n".join(f"〔{i}〕{r['day']} · {r['kind']} · {r['content']}" for i,r in enumerate(chosen,1))
    return result(topic+" · "+state,body,chosen)|dict(
        topic=topic,thread=dict(why=bool(why and not prior),state=state,versions=len(choices)),
        guide=guide,warning=warning,candidates=len(chosen),source_count=len({r["source"] for r in chosen}))
