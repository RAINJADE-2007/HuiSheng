"""One opt-in, local study reminder. It is tied to an active goal, never to a chat transcript."""
from contextlib import closing
from datetime import datetime, date, timedelta
from uuid import uuid4
import re
import sqlite3

if __package__:
    from .t2_memory import ZONE, pause_requested, resolved_now
    from .privacy import blocked
else:
    from t2_memory import ZONE, pause_requested, resolved_now
    from privacy import blocked

COMMANDS = frozenset(("schedule","snooze","cancel_exam"))


def today():
    return datetime.now(ZONE).date()


def setup(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS exam_dates (
            id INTEGER PRIMARY KEY CHECK(id=1),ref TEXT UNIQUE,goal TEXT UNIQUE,
            created TEXT NOT NULL, exam TEXT NOT NULL, muted TEXT NOT NULL DEFAULT '');
        CREATE TRIGGER IF NOT EXISTS clear_exam AFTER UPDATE OF observations ON companion_observations
            WHEN NEW.observations='[]'
            BEGIN DELETE FROM exam_dates WHERE goal=NEW.ref; END;
        CREATE TRIGGER IF NOT EXISTS drop_exam AFTER DELETE ON companion_observations
            BEGIN DELETE FROM exam_dates WHERE goal=OLD.ref; END;
        """)
        db.execute("PRAGMA secure_delete=ON")
        db.execute("DELETE FROM exam_dates WHERE exam<?",(str(today()),))


def pending(path):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory=sqlite3.Row
        row=db.execute("SELECT * FROM exam_dates WHERE exam>=?",(str(today()),)).fetchone()
        if row:
            return dict(ref=row["ref"],goal=row["goal"],date=row["exam"],created=row["created"],
                        days=(date.fromisoformat(row["exam"])-today()).days,muted=row["muted"]==str(today()))


def edit(path, action, params, allowed):
    ref=params.get("ref")
    now=today()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        if action=="schedule":
            if params.get("consent") is not True:
                raise PermissionError("请先确认只在打开陪伴页时提醒。")
            if not ref or ref not in allowed:
                raise PermissionError("请先选择当前仍然有效的学习目标。")
            try:
                deadline=date.fromisoformat(params.get("value",""))
            except (TypeError,ValueError):
                raise ValueError("请填写有效的考试日期。") from None
            if not now<=deadline<=now+timedelta(days=180) or params["value"]!=str(deadline):
                raise ValueError("请使用从今天起 180 天以内的明确日期。")
            db.execute("INSERT OR REPLACE INTO exam_dates VALUES(1,?,?,?,?, '')",
                       ("A-"+uuid4().hex[:16],ref,str(now),str(deadline)))
            return "考试日期已存到本机。只在回来或主动问起时提示，不发送通知。"
        if action=="snooze":
            changed=db.execute("UPDATE exam_dates SET muted=? WHERE ref=?", (str(now),ref)).rowcount
        elif action=="cancel_exam":
            changed=db.execute("DELETE FROM exam_dates WHERE ref=?", (ref,)).rowcount
        else:
            raise ValueError("未知的提醒操作。")
        if not changed:
            raise ValueError("该提醒已失效。")
        return "今天不再提醒。" if action=="snooze" else "已从本机取消考试提醒。"


def due(path, question, topics):
    if (not re.search("我回来了|回来看|考前|考试|复习安排|备考",question)
        or pause_requested(question) or resolved_now(question)
        or blocked(question+" 考前 考试 学习 复习 提醒",topics)):
        return False
    p=pending(path)
    return bool(p and not p["muted"] and (p["days"]<=7 or re.search("考前|考试|备考|复习安排",question)))


def apply(memory, question, view, base, profile, practice):
    if view.mode=="empty" or not due(memory.path,question,view.boundaries):
        return base
    event=pending(memory.path)
    if not event or event["ref"] in view.omit:
        return base
    fields={e["kind"]:e for e in profile["evidence"]}
    if fields.get("目标",{}).get("ref")!=event["goal"]:
        return base
    topic=fields["目标"]["content"].removeprefix("我的目标是")
    style=fields.get("偏好",{}).get("content","").removeprefix("我喜欢")
    countdown=f"距离考试还有 {event['days']} 天" if event["days"] else "今天考试"
    action="先回顾一道熟题" if event["days"]<=1 else "只练最容易出错的一步" if event["days"]<=3 else "先做一次短练习"
    evidence=[fields["目标"],dict(ref=event["ref"],kind="考试",day=event["created"],origin="本机操作",
             source="学习安排",author="本人",domain="private",parents=[event["goal"]],content=event["date"]+" 考试")]
    if style:
        evidence.append(fields["偏好"])
    cause,count="",0
    if re.search("积分|换元|高数",topic) and practice.get("cause"):
        cause,count=practice["cause"],practice["count"]
        evidence.extend(practice["evidence"][-3:])
    elif event["days"] in (2,3):
        action="先用五分钟回顾"
    lines=[f"{countdown}。考前复习「{topic}」，{action}。"]
    if cause:
        lines.append(f"最近有 {count} 次「{cause}」。")
    if style:
        lines.append("照你的习惯，"+style+"。")
    if blocked("".join(lines),view.boundaries):
        return base
    return dict(base,headline="考前的小约定",answer="".join(lines),evidence=evidence,
                policy="仅限本人同意的考前七天或主动询问",
                details=[("提醒依据","已确认的日期和仍有效的目标")],
                appointment=dict(event,cause=cause,count=count,style=style,plan=action))


def natural(clause, by):
    """Convert only anchored, confirmed corrections. Uncertain or stale statements fail closed."""
    if re.search(r"吗[?？]?$|要不要|还是|不一定|可能|大概|也许|如果|假如|打算过|听说|他说|她说|好像|暂时不|我不喜欢|猜的|似乎|想不想",clause):
        raise ValueError("请把疑问、转述或不确定的事留在对话里。")
    m=re.fullmatch(r"(?:我想|请|帮我)?把(目标|称呼|偏好)从(.{1,40}?)改(?:为|成)(.{1,40})",clause)
    if m:
        slot,old,new=m.groups()
        if by.get(slot,{}).get("value")!=old:
            raise ValueError("原来的内容与现有记录不符，请先核对。")
        return {"目标":"我的目标是","称呼":"叫我","偏好":"我喜欢"}[slot]+new
    for pattern,prefix in ((r"(?:以后|今后|从现在起)(?:请)?叫我(.+?)吧?","叫我"),
                           (r"(?:这学期|最近)?我(?:正在复习|想复习|在学|主攻)(.+)","我的目标是"),
                           (r"(?:解题|做题|练习)时(?:请|我偏好|我喜欢)(.+)","我喜欢"),
                           (r"(?:以后)?(?:请)?(?:别|不要)再(?:主动)?提(?:起)?(.+)","请别再提")):
        if m:=re.fullmatch(pattern,clause):
            return prefix+m.group(1)
    return clause

def clauses(text,by):
    """Pair an explicit negation with its immediate correction; never save the negative clause."""
    parts=[s.strip() for s in re.split(r'[,。\n;]+',text) if s.strip()]
    pairs=((r"我不学(.+?)了",r"(?:现在)?改学(.+)","目标"),
           (r"(?:不要|别)(?:再)?叫我(.+?)了?",r"(?:现在)?改叫(?:我)?(.+)","称呼"),
           (r"(?:我的)?(目标|称呼|偏好)不是(.+)",r"而是(.+)",""))
    if len(parts)>12:raise ValueError("请把更正拆成更短的句子。")
    while parts:
        current=parts.pop(0)
        for before,after,slot in pairs:
            m=re.fullmatch(before,current)
            if not m:continue
            if slot:old=m[1]
            else:slot,old=m[1],m[2]
            new=re.fullmatch(after,parts.pop(0)) if parts else None
            if not new or by.get(slot,{}).get("value")!=old:
                raise ValueError("原值与当前画像不符，或没有紧跟明确的新值。请先核对当前记录。")
            current={"目标":"我的目标是","称呼":"叫我","偏好":"我喜欢"}[slot]+new[1]
            break
        yield natural(current,by)


def assert_positive(slot,value):
    if slot in ("目标","偏好","称呼") and re.search(
        r"^(?:不学|不想|不再|不知道|不是|没有|别叫|不要|没想好|他喜欢的|她喜欢的)|或[者是]?|还不确定|不确定|改成|不一定|可能|也许|要不要|还是|暂时不|(?:吗|吧)[?？]?$",value):
        raise ValueError("这句话里有否定、多个候选或不确定的意思。请只保留确认后的新值。")
