"""Local, preview-first adapters for a table, a chat export and a structured diary."""
import csv
from contextlib import closing
from io import StringIO
from uuid import uuid4
import json
import re
import sqlite3

if __package__:
    from .track_memory import note_input
    from .privacy import guard
else:
    from track_memory import note_input
    from privacy import guard

COLUMNS=("日期","项目","作者","地点","类型","原文")
FORMATS={"csv":"纪要","md":"日记","chat":"群聊","log":"群聊"}
CHAT=re.compile(r"(\S+)\s+(?:[01]\d|2[0-3]):[0-5]\d\s+(.{1,16}?)[:：]\s*[\[【]([^\]】]+)[\]】]\s*(.+)")


ALIASES={"时间":"日期","记录时间":"日期","项目名称":"项目","发言人":"作者","署名":"作者",
         "位置":"地点","分类":"类型","正文":"原文","内容":"原文","作者代号":"代号","作者标记":"代号"}

def table(text):
    try:
        header=text.split("\n",1)[0]
        sep="\t" if "\t" in header else ","
        reader=csv.reader(StringIO(text,newline=""),delimiter=sep,strict=True)
        names=[ALIASES.get(v.strip(),v.strip()) for v in next(reader,[])]
        if (len(set(names))!=len(names) or not {"日期","作者","项目","原文"}<=set(names)
                or set(names)-set(COLUMNS)-{"代号"}):
            raise ValueError("需有日期、项目、作者、原文四列。另可附地点、类型、代号。请移除其他列，不可重名。")
        start=reader.line_num+1
        for fields in reader:
            if fields:
                if len(fields)!=len(names):raise ValueError(f"第 {start} 行列数与表头不一致。")
                row={k:v.strip() for k,v in zip(names,fields)}
                stamp=row["日期"]
                clock=""
                if m:=re.fullmatch(r"(.+?)[ T]((?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?)",stamp):
                    row["日期"],clock=m.groups()
                tag=row.get("代号","")
                if tag and not re.fullmatch(r"[\w-]{1,12}",guard(tag,12)):
                    raise ValueError(f"第 {start} 行请用简短化名代号，不能含联系方式。")
                yield (start,reader.line_num,clock,tag),tuple(row.get(c,"") for c in COLUMNS)
            start=reader.line_num+1
    except csv.Error:
        raise ValueError("表格格式错误，请检查分隔符或引号。") from None

def records(fmt,text):
    if fmt=="csv":
        yield from table(text)
        return
    head,body=None,[]
    for line_no,raw in enumerate(text.splitlines(),1):
        line=raw.strip()
        if not line:
            continue
        if fmt=="chat":
            m=CHAT.fullmatch(line)
            if not m:
                raise ValueError(f"第 {line_no} 行应为 日期 时:分 姓名: [项目] 消息")
            day,person,topic,quote=m.groups()
            yield line_no,(day,topic,person,"","自动",quote)
        elif line.startswith("## "):
            if head:
                yield start,(*head," ".join(body))
            start=line_no
            head=[v.strip() for v in line[3:].split("|")]
            body=[]
        elif not head:
            raise ValueError("日记每段以 ## 日期 | 项目 | 作者 | 地点 | 类型 开头。")
        else:
            body.append(line)
    if head:
        yield start,(*head," ".join(body))


def classify(text):
    if re.search("暂未|不再|作废|已撤销|不能确定|不负责|还没|没有完成|还没决定|不一定|可能|尚未|假如|决定了吗|[?？]$",text):
        return "摘录"
    for pattern,kind in (("负责|下次记得|待办|认领","待办"),("决定|达成一致|确定改|选定","决定"),
                         ("因为|由于|原因|因此|导致|受制于","原因"),("完成|已交|做完|更新|解决","进展")):
        if re.search(pattern,text):
            return kind
    return "摘录"


def parse(fmt,text,today):
    if fmt not in FORMATS or not isinstance(text,str) or not (1<=len(text.encode("utf-8"))<=48000):
        raise ValueError("请选择 48 KB 内的 UTF-8 表格、日记或聊天导出。")
    batch=[]
    raw=text.lstrip("\ufeff")
    for loc,fields in (log_records(raw) if fmt=="log" else records(fmt,raw)):
        i,stop,clock,tag=loc if fmt=="csv" else ((*loc,"") if fmt=="log" else (loc,loc,"",""))
        if len(fields)!=len(COLUMNS) or len(batch)>=120:
            raise ValueError(f"第 {i} 行字段不全或记录超过 120 条。")
        stamp,topic,person,place,kind,content=[s.strip() for s in fields]
        fields=(person,place)
        try:
            if (not person or any(not re.fullmatch(r"[\w· -]{1,20}",guard(v,20)) for v in fields if v)):
                raise ValueError("请用简短的化名和地点，不含路径或联系方式。")
            code=classify(content) if kind in ("","自动") else kind
            data=note_input(dict(topic=topic,day=stamp,kind=code,source=FORMATS[fmt],content=content),today)
        except ValueError as exc:
            raise ValueError(f"第 {i} 行未导入。{exc}") from None
        batch.append(dict(zip(("topic","kind","day","source","content"),data),
                          extra=dict(format=fmt,line=i,speaker=person,place=place,inferred=kind in ("","自动"))))
        if fmt in ("log","csv"):
            if tag:batch[-1]["extra"]["tag"]=tag
            # Guard checks a normalized copy. Retain source punctuation in the quoted line.
            batch[-1]["content"]=" ".join(content.split())
            batch[-1]["extra"].update(end=stop,clock=clock)
    if not batch:
        raise ValueError("没有可导入的资料。")
    return batch


def commit(store,batch):
    # The caller reparses the original data. Untrusted preview metadata is never accepted.
    count=0
    with closing(sqlite3.connect(store.path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        for r in batch:
            data=tuple(r[k] for k in ("topic","kind","day","source","content"))
            meta=r["extra"]
            if db.execute("""SELECT 1 FROM events WHERE domain='private' AND author='小满'
                    AND topic=? AND kind=? AND day=? AND source=? AND content=?
                    AND json_extract(extra,'$.speaker')=? AND json_extract(extra,'$.place')=?
                    AND coalesce(json_extract(extra,'$.clock'),'')=?
                    AND coalesce(json_extract(extra,'$.tag'),'')=?""",
                    (*data,meta["speaker"],meta["place"],meta.get("clock",""),meta.get("tag",""))).fetchone():
                continue
            db.execute("INSERT INTO events VALUES(?,'private','小满',?,?,?,?,?,?)",
                       ("E-"+uuid4().hex[:16],*data,json.dumps(meta,ensure_ascii=False)))
            count+=1
    return count

def log_records(text):
    """Day headers, time and speaker lines. Only indented lines can continue a message."""
    topic=stamp=""
    item=None
    for n,raw in enumerate(text.splitlines(),1):
        s=raw.strip()
        if not s:continue
        if raw[0].isspace() and item and not re.match(r"\d{1,2}[:：]\d{2}",s):
            item[-1]+=" "+s
            item[1]=n
            continue
        if item:
            yield item[:3],item[3:]
            item=None
        if s.startswith("# "):
            topic=s[2:].strip()
            stamp=""
            continue
        if re.fullmatch(r"(?:\d{4}[-年/]\d{1,2}[-月/]\d{1,2}[日号]?|今天|昨天|前天|(?:上上|上|这|本)周[一二三四五六日天])",s):
            stamp=s
            continue
        m=re.fullmatch(r"((?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?)\s+([^:：]{1,20})[:：]\s*(.+)",s)
        if not (topic and stamp and m):
            raise ValueError(f"第 {n} 行缺少项目、日期或发言人。续行请在行首加空格。")
        item=[n,n,m[1],stamp,topic,m[2],"","自动",m[3]]
    if item:yield item[:3],item[3:]


SIGNATURES="核对署名"

def signatures(view,day,question):
    """A temporary union of explicit speaker scopes. Nothing in the identity map is saved."""
    prefix,*args=question.split('|')
    if (prefix!=SIGNATURES or len(args)>2 or len(args)==2 and
            not re.fullmatch(r"[1-9]\d{0,4}",args[1])):
        raise ValueError("请从署名列表选择原文。")
    keys=args[0].split(',') if args and args[0] else []
    if len(keys)>4 or len(set(keys))!=len(keys) or any(not re.fullmatch(r'[\w-]{2,32}',k) for k in keys):
        raise ValueError("请选择一至四组署名。")
    scopes={}
    anchors={}
    for topic in view.topics("小满"):
        for r in view.read("小满",topic,day,domains=["private"]):
            extra=r["extra"]
            if r["source"] not in ("群聊","纪要","日记","笔记") or not extra.get("speaker"):continue
            group=(topic,extra["speaker"],extra.get("tag",""))
            scopes.setdefault(group,[]).append(r)
            anchors[r["ref"]]=group
    stale=any(k not in anchors for k in keys)
    if stale:keys=[]
    merged={anchors[k] for k in keys}
    if len(merged)!=len(keys):raise ValueError("同一组署名只需选择一次。")
    catalog=[]
    pool=[]
    for group,records in sorted(scopes.items()):
        topic,speaker,tag=group
        picked=next((k for k in keys if anchors[k]==group),None)
        catalog.append(dict(topic=topic,speaker=speaker,tag=tag,count=len(records),
                            key=picked or min(r["ref"] for r in records)))
        if picked:pool.extend(records)
    pool.sort(key=lambda r:(r["day"],r["extra"].get("clock",""),r["extra"].get("line",0),r["ref"]),reverse=True)
    pages=max(1,(len(pool)+2)//3)
    page=min(int(args[1]) if len(args)>1 else 1,pages)
    rows=pool[3*(page-1):3*page]
    description=("有一条依据不再可见，请重新选择。未使用剩余署名单独作答。" if stale else
                 "请在可见的文件署名中选择一至四组。" if catalog else
                 "没有带署名的可见原文。可先预览 CSV 表格或分日聊天。")
    return dict(headline="核对署名与出处" if not rows else "只对照本次选择的署名",
        answer="\n".join(f"{r['topic']} · {r['extra']['speaker']} · {r['content']}" for r in rows) or description,
        evidence=rows,details=[],guide=[dict(brief=r['content']) for r in rows],topic="",cross=True,
        signatures=catalog,picked=keys,signature_page=page,pages=pages,
        warning="按项目、署名和代号分组。身份未经确认，未确认的同名与别名只并排核对，不会合并画像。没有代号时请逐条查看原文。",
        candidates=len(pool),matched_topics=len({r['topic'] for r in pool}),
        source_count=len({r['source'] for r in rows}))
