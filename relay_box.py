"""One small reference packet per retrieval mode. Keep only twelve metadata-only receipts."""
from contextlib import closing
from dataclasses import asdict
import sqlite3
import json

if __package__:
    from .track_memory import Packet, receive, transfer, wall_day, AGENT_FLOW
else:
    from track_memory import Packet, receive, transfer, wall_day, AGENT_FLOW


MAX_BYTES=1024
HISTORY_SIZE=12


def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))


def register(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS relay_delivery(
                mode TEXT PRIMARY KEY CHECK(mode IN ('local','cloud')),
                sender TEXT,recipient TEXT,stamp TEXT,payload TEXT,source_count INTEGER,
                full_bytes INTEGER,sent_bytes INTEGER,accepted INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS relay_log(
                id INTEGER PRIMARY KEY AUTOINCREMENT,mode TEXT,stamp TEXT,sender TEXT,
                recipient TEXT,event TEXT,source_count INTEGER
            );
        """)
        # Even an add-then-withdraw must not make an old confirmation valid again.
        for action,when in (("INSERT","NEW.domain='relay'"),("DELETE","OLD.domain='relay'"),
                            ("UPDATE","OLD.domain='relay' OR NEW.domain='relay'")):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS retire_after_{action} AFTER {action} ON events
                 WHEN {when} BEGIN
                 UPDATE relay_delivery SET payload='',accepted=0; END""")
        db.execute("UPDATE relay_delivery SET payload='',accepted=0 WHERE stamp<>? AND payload<>''",
                   (wall_day().isoformat(),))


def log(db,mode,packet,event,stamp):
    db.execute("INSERT INTO relay_log(mode,stamp,sender,recipient,event,source_count) VALUES(?,?,?,?,?,?)",
               (mode,stamp,packet.sender,packet.recipient,event,len(packet.refs)))
    db.execute("""DELETE FROM relay_log WHERE mode=? AND id NOT IN
                (SELECT id FROM relay_log WHERE mode=? ORDER BY id DESC LIMIT ?)""",(mode,mode,HISTORY_SIZE))


def send(view,today,sender):
    target=AGENT_FLOW.get(sender)
    if not target:raise PermissionError("写作是最后一站。")
    with closing(sqlite3.connect(view.store.path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        packet=transfer(view,today,sender,target)
        if not packet.refs:raise ValueError("当前没有可交接的依据。")
        report=receive(view,today,target,packet)
        payload=encode(asdict(packet))
        sent=len(payload.encode("utf-8"))
        full=len(encode(report["evidence"]).encode("utf-8"))
        if sent>MAX_BYTES:raise ValueError("交接单超过 1 KiB，请先精简来源。")
        stamp=wall_day().isoformat()
        db.execute("INSERT OR REPLACE INTO relay_delivery VALUES(?,?,?,?,?,?,?,?,0)",
                   (view.mode,sender,target,stamp,payload,len(packet.refs),full,sent))
        log(db,view.mode,packet,"发送",stamp)
    return f"已封存 {len(packet.refs)} 个来源编号。切换到{target}可验收。"


def validate(view,today,row,role):
    if role!=row["recipient"]:raise PermissionError("只允许指定的接收人验收。")
    if not row["payload"] or row["stamp"]!=wall_day().isoformat():
        raise ValueError("交接已失效，请重发。")
    try:
        blob=row["payload"]
        raw=json.loads(blob)
        raw["refs"]=tuple(raw["refs"])
        raw["todo_refs"]=tuple(raw["todo_refs"])
        packet=Packet(**raw)
        if (packet.sender!=row["sender"] or len(packet.refs)!=row["source_count"]
                or encode(asdict(packet))!=blob or len(blob.encode("utf-8"))!=row["sent_bytes"]
                or row["sent_bytes"]>MAX_BYTES):
            raise ValueError
    except (ValueError,TypeError,KeyError):
        raise ValueError("交接单格式异常，请重新发送。") from None
    report=receive(view,today,role,packet)
    return packet,report


def accept(view,today,role):
    with closing(sqlite3.connect(view.store.path)) as db,db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM relay_delivery WHERE mode=?",(view.mode,)).fetchone()
        if not row:raise ValueError("尚未收到交接单。")
        packet,_=validate(view,today,row,role)
        if row["accepted"]:raise ValueError("本次交接已验收，不必重复操作。")
        db.execute("UPDATE relay_delivery SET accepted=1 WHERE mode=?",(view.mode,))
        log(db,view.mode,packet,"验收",row["stamp"])
    return "交接单核验通过，接收人、日期、来源和当前状态一致。"


def status(view,today,role):
    if view.mode=="empty":return {},None
    with closing(sqlite3.connect(view.store.path)) as db:
        db.row_factory=sqlite3.Row
        row=db.execute("SELECT * FROM relay_delivery WHERE mode=?",(view.mode,)).fetchone()
        if not row:return {},None
        history=[dict(r) for r in db.execute("""SELECT stamp,sender,recipient,event,source_count
                        FROM relay_log WHERE mode=? ORDER BY id""",(view.mode,))]
    inherited=None
    try:
        packet,report=validate(view,today,row,row["recipient"])
        valid=True
        if row["accepted"] and role==packet.recipient:
            inherited=report
    except (PermissionError,ValueError):
        valid=False
    meter=dict(full=row["full_bytes"],packet=row["sent_bytes"],
               delta=row["full_bytes"]-row["sent_bytes"],limit=MAX_BYTES)
    pending=dict(sender=row["sender"],recipient=row["recipient"],count=row["source_count"],
                 valid=valid,verified=valid and bool(row["accepted"]),meter=meter,stamp=row["stamp"])
    return dict(pending=pending,history=history),inherited
