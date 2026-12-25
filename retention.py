"""Local deadlines live on references. Expiry uses the normal erasure and provenance path."""
from contextlib import closing
from datetime import datetime,timedelta
from collections import Counter
from uuid import uuid4
import re
import sqlite3

if __package__:
    from .t2_memory import ZONE
else:
    from t2_memory import ZONE


def today():
    return datetime.now(ZONE).date()


def setup(dbpath):
    with closing(sqlite3.connect(dbpath)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS retain_until(ref TEXT PRIMARY KEY, deadline TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS expire_dates ON retain_until(deadline);
        CREATE TRIGGER IF NOT EXISTS clean_expired AFTER DELETE ON events BEGIN
            DELETE FROM retain_until WHERE ref=OLD.ref;
        END;""")


def deadlines(dbpath):
    with closing(sqlite3.connect(dbpath)) as db:
        return dict(db.execute("SELECT ref,deadline FROM retain_until"))


def schedule(demo,params):
    if params.get("consent") is not True:
        raise PermissionError("到期将同时撤回关联结果。请确认后设置。")
    ref=params.get("ref")
    number=params.get("value")
    if not isinstance(number,str) or not re.fullmatch(r"[1-9]\d{0,2}|0",number) or int(number)>365:
        raise ValueError("请填写 1 至 365 个整天。设为 0 会取消已有期限。")
    row=next((e for e in demo.entries() if e["ref"]==ref and e["slot"]!="边界"),None)
    if not row and not demo.store.dependencies("小满",ref):
        raise PermissionError("只允许设置本人的记忆期限。话题边界不会自动解除。")
    with closing(sqlite3.connect(demo.db)) as db,db:
        if number=="0":
            if not db.execute("DELETE FROM retain_until WHERE ref=?",(ref,)).rowcount:
                raise ValueError("当前没有到期安排。")
            return "已取消自动撤回。此来源仍可手动撤回。"
        when=str(today()+timedelta(days=int(number)))
        db.execute("INSERT OR REPLACE INTO retain_until VALUES(?,?)",(ref,when))
    return f"从 {when} 起，先在本机撤回该来源及相关记录，再回答问题。"


def prune(demo):
    with closing(sqlite3.connect(demo.db)) as db,db:
        refs={r[0] for r in db.execute("SELECT ref FROM retain_until WHERE ref LIKE 'C-%'")}
        if refs:
            alive={e["ref"] for e in demo.entries()}
            db.executemany("DELETE FROM retain_until WHERE ref=?",[(ref,) for ref in refs-alive])


def enforce(demo):
    stamp=str(today())
    with closing(sqlite3.connect(demo.db)) as db:
        due=[r[0] for r in db.execute("SELECT ref FROM retain_until WHERE deadline<=? ORDER BY rowid",(stamp,))]
    if not due:return False
    removed=Counter()
    for ref in due:
        if ref.startswith("C-"):
            profile=next((r for r in demo.entries() if r["ref"]==ref),None)
            if profile and profile["slot"]!="边界":
                demo.edit(profile["slot"],ref,None)
                removed[profile["slot"]]+=1
        else:
            links=demo.store.dependencies("小满",ref)
            if links:
                if demo.store.erase("小满",ref)!=len(links):
                    raise RuntimeError("到期撤回核对失败，已停止读取。")
                gone={key for key,_ in links}
                demo.checked={item for item in demo.checked if item[1] not in gone}
                removed.update(k for _,k in links)
        with closing(sqlite3.connect(demo.db)) as db,db:
            db.execute("DELETE FROM retain_until WHERE ref=?",(ref,))
    demo.resume()
    demo.inspections.clear()
    demo.version=uuid4().hex
    demo.receipt=None
    demo.expired=dict(removed=sum(removed.values()),kinds=dict(removed),day=stamp,cloud_deleted=False)
    return True
