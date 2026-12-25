"""Day 1/7/30 group withdrawal for the demonstrator's own local profile.
One SQLite rollback-journal transaction spans all local snapshots and deadlines.
"""
from contextlib import closing
import time
import sqlite3

ALLOWED=("目标","偏好","称呼","牵挂","进展")


def plan(demo,user,slot,days):
    if slot not in ALLOWED:raise PermissionError("仅可选择个人画像中的一项。边界需单独解除。")
    current={}
    for d in days:
        refs={r["ref"] for r in demo.profile(d).entries(*user,viewer=user[0]) if r["slot"]==slot}
        if refs:current[d]=refs
    return current


def preview(demo,user,slot,days):
    index=plan(demo,user,slot,days)
    return dict(slot=slot,days=list(index),copies=sum(map(len,index.values())),
                distinct=len(set().union(*index.values())),cloud_deleted=False)


def purge(demo,user,slot,days,consent):
    if consent is not True:raise PermissionError("请核对跨日撤回范围后再确认。")
    grouped=plan(demo,user,slot,days)
    if not grouped:raise ValueError("这类画像没有可清理的本机记录。")
    refs=set().union(*grouped.values())
    where,args=demo.latest._where(*user,())
    where+=" AND json_extract(observations,'$[0].kind')='t2' AND json_extract(observations,'$[0].slot')=?"
    args=(*args,slot)
    until=time.time()
    with closing(sqlite3.connect(demo.db)) as db,db:
        for d in days:db.execute(f"ATTACH DATABASE ? AS d{d}",(str(demo.profile(d).path),))
        for schema in ["main",*(f"d{d}" for d in days)]:
            if db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0].lower() not in ("delete","truncate","persist"):
                raise RuntimeError("当前存档不能进行跨文件一致撤回。")
            db.execute(f"PRAGMA {schema}.secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        for d in days:
            table=f"d{d}.companion_observations"
            rows=list(db.execute(f"SELECT ref,person,scope FROM {table} WHERE "+where,args))
            if {r for r,_,_ in rows}!=grouped.get(d,set()):
                raise ValueError("资料已变，请刷新后重新核对范围。")
            for ref,person,scope in rows:
                db.execute(f"""INSERT INTO d{d}.t2_watermarks VALUES(?,?,?,?)
                    ON CONFLICT(person,scope,slot) DO UPDATE SET until=max(until,excluded.until)""",
                    (person,scope,slot,until))
                db.execute(f"UPDATE {table} SET observations='[]',occurred=0,speaker='' WHERE ref=?",(ref,))
                if db.execute(f"SELECT 1 FROM d{d}.t2_published WHERE ref=?",(ref,)).fetchone():
                    raise RuntimeError("授权清理验证失败。")
                if d==days[-1] and db.execute(f"SELECT 1 FROM d{d}.exam_dates WHERE goal=?",(ref,)).fetchone():
                    raise RuntimeError("提醒清理验证失败。")
            if db.execute(f"SELECT 1 FROM {table} WHERE "+where,args).fetchone():
                raise RuntimeError("本机内容未清理，已中止。")
        db.executemany("DELETE FROM retain_until WHERE ref=?",[(x,) for x in refs])
    demo.resume()
    if plan(demo,user,slot,days):raise RuntimeError("重新读取未通过。")
    return dict(kind=slot,range_days=list(grouped),operation="跨日撤回",ref="",remaining=0,
                reloaded=True,deleted=len(refs),copies=sum(map(len,grouped.values())),cloud_deleted=False)
