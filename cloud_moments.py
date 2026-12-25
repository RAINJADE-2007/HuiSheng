"""Validated, single-use fictional additions. Never persist their original text or UI input."""
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import re
import secrets
import sqlite3
import time
from uuid import uuid4

if __package__:
    from .fixtures import QUERIES
    from .t2_memory import raw_message,ZONE,RejectedInput
else:
    from fixtures import QUERIES
    from t2_memory import raw_message,ZONE,RejectedInput

GROUPS={1:"harbour",2:"student",3:"notes",4:"club",5:"student",6:"practice",7:"relay"}
# Only server templates may cross the network. A new place, call sign or station is generated per card.
TEMPLATES={
    "harbour":("private","小满","灯塔","心愿","航海留言",{
        "留岸观星":"下次点灯时，我想留岸观星，用{tag}望远镜。",
        "亲自掌舵":"下次点灯时，我想亲自掌舵，驾驶{tag}号。"}),
    "student":("private","本人","学习","目标","学习计划",{
        name:"我的目标是"+name for name in ("数列极限","线性代数","平面向量")}),
    "notes":("private","小满","潮汐计划","进展","笔记",{
        "复测通过":"林舟在{tag}码头完成了离线地图复测，结果通过。",
        "复测未通过":"林舟在{tag}码头重测，离线时仍无法打开地图。"}),
    "club":("club","阿岚","迎新日","踩坑","复盘纪要",{
        "雨棚复核":"{tag}门的雨棚在迎新日漏雨，请提前换到室内。",
        "加印路标":"{tag}门缺少报到指示牌，请加印路标。"}),
    "practice":("private","小满","换元法","错题","随堂练习",{
        "遗漏常数因子":"在{tag}卷第 2 步，我又漏写了 dx 前面的系数。",
        "忘记换上下限":"在{tag}卷第 3 步，我忘记更新积分端点。"}),
    "relay":("relay","调研","无障碍导览","待办","需求补充",{
        "字幕核对":"补充{tag}馆的字幕核对清单。",
        "离线地图":"为{tag}馆增加纸质离线地图。"}),
}
TAGS=("白鹭","星屿","云汐","青岚","雾凇","曲水","初晴","木棉","夏至","向晚","南风","素月")


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def register(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cloud_marks(
            bucket TEXT PRIMARY KEY,ref TEXT UNIQUE,uid TEXT,session TEXT,checksum TEXT,
            task TEXT,state TEXT NOT NULL,stamp TEXT);
        CREATE TRIGGER IF NOT EXISTS drop_cloud_marker AFTER DELETE ON events
          WHEN OLD.ref LIKE 'M-%' BEGIN
           UPDATE cloud_marks SET state='detached',uid=NULL,session=NULL,task=NULL,
               checksum=NULL,ref=NULL WHERE ref=OLD.ref;
          END;
        """)


def find(path,group):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory=sqlite3.Row
        try:
            row=db.execute("SELECT * FROM cloud_marks WHERE bucket=?",(group,)).fetchone()
        except sqlite3.OperationalError as ex:
            if "no such table: cloud_marks" in str(ex):return None
            raise
        return dict(row) if row else None


CONTEXT={
    "harbour":"我想记住自己的登塔心愿。",
    "student":"我想记下这个月的学习计划。",
    "notes":"我需要跟进潮汐计划的离线地图。",
    "club":"我想给社团下一届留下迎新日的教训。",
    "practice":"我在练习换元法，想记下这次的错因。",
    "relay":"我正在整理无障碍导览的后续工作。"
}


def parse(text,group):
    # Older cards retain their original digest and format.
    if text.startswith(CONTEXT[group]):
        prefix,head,choice=text.rsplit("｜",2)
        body=prefix[len(CONTEXT[group]):]
    else:
        head,choice,body=text.split("｜",2)
    if not re.fullmatch(r"洄声虚构练习 [a-f0-9]{8}",head):
        raise ValueError("本次原文不属于预览的虚构资料。")
    if not head.startswith("洄声虚构练习 ") or choice not in TEMPLATES[group][5]:
        raise ValueError("本次原文不是已核对的虚构资料。")
    if not any(TEMPLATES[group][5][choice].format(tag=t)==body for t in TAGS):
        raise ValueError("本次原文无法核对。")
    return choice,body


def retrieve(api,group,row):
    """Subject, session, existence of original and digest must all agree. No template fallback."""
    start=time.monotonic()
    records=api.search_records(row["uid"],QUERIES[group],row["session"])
    matches=0
    one=None
    for hit in records:
        if (not isinstance(hit,dict) or hit.get("user_id")!=row["uid"] or hit.get("session_id")!=row["session"]
                or not hit.get("id") or hit.get("raw_text_missing") or not isinstance(hit.get("memory"),str)):
            continue
        text=raw_message(hit["memory"])
        if digest(text)!=row["checksum"]:continue
        choice,body=parse(text,group)
        matches+=1
        one=dict(ref=row["ref"],content=body,date=row["stamp"],choice=choice)
    return one,dict(group=group+"-live",matched=matches,rejected=len(records)-matches,
                    sources=int(bool(one)),ms=round((time.monotonic()-start)*1000))


def activate(demo,group,row):
    domain,who,topic,kind,source,_=TEMPLATES[group]
    with closing(sqlite3.connect(demo.db)) as db,db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        changed=db.execute("UPDATE cloud_marks SET state='ready',task=NULL WHERE ref=? AND state='accepted'",
                           (row["ref"],)).rowcount
        if not changed:raise ValueError("现场记录已变更。")
        if group!="student":
            db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,'{}')",
                       (row["ref"],domain,who,topic,kind,str(demo.today),source,"仅远端原文"))
            if group=="harbour":
                if not db.execute("SELECT 1 FROM events WHERE ref='S-promise'").fetchone():
                    raise ValueError("相关的返航约定已被撤回。")
                db.execute("INSERT INTO edges VALUES(?,?)",(row["ref"],"S-promise"))


def operate(demo,params):
    if not demo.cloud or demo.lock_role or demo.novice:
        raise PermissionError("当前档案不提供现场写入。")
    track=params.get("track")
    if type(track) is not int or track not in GROUPS:raise ValueError("请选择有效场景。")
    group=GROUPS[track]
    row=find(demo.db,group)
    state=row["state"] if row else "new"
    action=params.get("action","status")
    if action!="status" and params.get("version")!=demo.version:
        raise ValueError("档案已更新，请重新核对。")
    def status(**extra):
        return dict(state=state,group=group,track=track,options=list(TEMPLATES[group][5]),
                    version=demo.version,cloud_deleted=False,**extra)
    def refresh():
        demo.version=uuid4().hex
        demo.inspections.clear()
        demo.previews.clear()
    if action=="status":return status()
    if action in ("draft","publish") and state!="new":
        raise ValueError("这组样本已有提交记录，不会重复写入。")
    if action=="draft":
        if group=="harbour" and not demo.store.dependencies("小满","S-promise"):
            raise ValueError("请先恢复原始航海场景。")
        choice=params.get("choice")
        if not isinstance(choice,str) or choice not in TEMPLATES[group][5]:
            raise ValueError("请选择固定的虚构内容。")
        token=uuid4().hex
        body=TEMPLATES[group][5][choice].format(tag=secrets.choice(TAGS))
        text=CONTEXT[group]+body+"｜洄声虚构练习 "+secrets.token_hex(4)+"｜"+choice
        demo.previews[group]=(token,text,demo.version)
        return status(ref=token,text=text)
    if action=="publish":
        draft=demo.previews.get(group)
        if params.get("consent") is not True or not draft or draft[0]!=params.get("ref") or draft[2]!=demo.version:
            raise PermissionError("须先预览本次发送的文字并明确同意。")
        text=draft[1]
        uid,session,ref="hs-fresh-"+uuid4().hex,"hs-event-"+uuid4().hex,"M-"+uuid4().hex[:20]
        with closing(sqlite3.connect(demo.db)) as db,db:
            if not db.execute("""INSERT OR IGNORE INTO cloud_marks VALUES(?,?,?,?,?,NULL,'uncertain',?)""",
                              (group,ref,uid,session,digest(text),str(datetime.now(ZONE).date()))).rowcount:
                raise ValueError("已记下这项任务，不再提交。")
        refresh()
        # A protected archive must persist this intention before attempting a non-idempotent Add.
        if demo.before_add:demo.before_add()
        try:
            task=demo.cloud.api.write_fact(uid,session,text)
        except RejectedInput:
            # Keep the single-attempt marker, not the unnecessary identifiers.
            with closing(sqlite3.connect(demo.db)) as db,db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("""UPDATE cloud_marks SET state='rejected',uid=NULL,session=NULL,
                           task=NULL,ref=NULL,checksum=NULL WHERE ref=? AND state='uncertain'""",(ref,))
            state="rejected"
            return status()
        with closing(sqlite3.connect(demo.db)) as db,db:
            db.execute("UPDATE cloud_marks SET state='accepted',task=? WHERE ref=?",(task,ref))
        state="accepted"
        return status()
    if action=="confirm" and state=="accepted":
        try:demo.cloud.api.wait(row["task"],attempts=2,interval=.7)
        except TimeoutError:return status(waiting=True)
        activate(demo,group,row)
        refresh()
        state="ready"
        return status()
    if action=="detach" and row and state!="detached":
        if params.get("consent") is not True:raise PermissionError("请确认只撤回本机使用权。")
        removed=0
        if group!="student":
            removed=demo.store.erase(TEMPLATES[group][1],row["ref"])
        else:
            with closing(sqlite3.connect(demo.latest.path)) as db,db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("DELETE FROM exam_dates WHERE goal=?",(row["ref"],))
        with closing(sqlite3.connect(demo.db)) as db,db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""UPDATE cloud_marks SET state='detached',uid=NULL,session=NULL,task=NULL,
                       checksum=NULL,ref=NULL WHERE bucket=?""",(group,))
        refresh()
        state="detached"
        return status(removed=removed or int(group=="student"))
    raise ValueError("请先检查现场写入状态。")
