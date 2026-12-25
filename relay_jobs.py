"""Durable reference handoff with conflict stops, guarded commit and process-level byte accounting."""
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json, os, sqlite3, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import time,re

if __package__:
    from .track_memory import decisions,result,wall_day as today
    from .relay_worker import encode,process,project,AREAS,ROLES,MAX_BYTES
else:
    from track_memory import decisions,result,wall_day as today
    from relay_worker import encode,process,project,AREAS,ROLES,MAX_BYTES

PREFIX="接力 · "
ACTIONS=("run_agent","restart_agents","auto_relay","lean_relay")


def register(path):
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS relay_generation(id INTEGER PRIMARY KEY CHECK(id=1),epoch INTEGER);
            INSERT OR IGNORE INTO relay_generation VALUES(1,0);
            CREATE TABLE IF NOT EXISTS relay_jobs(
                mode TEXT,area TEXT,base TEXT NOT NULL,generation INTEGER,stamp TEXT,
                turns INTEGER,packet TEXT,runs TEXT,ticket TEXT,previous TEXT,chosen TEXT,
                PRIMARY KEY(mode,area));
        """)
        for cmd,clause in (("INSERT","NEW.domain='relay'"),("DELETE","OLD.domain='relay'"),
                           ("UPDATE","NEW.domain='relay' OR OLD.domain='relay'")):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS invalidate_jobs_{cmd} AFTER {cmd} ON events
                    WHEN {clause} BEGIN DELETE FROM relay_jobs;
                    UPDATE relay_generation SET epoch=epoch+1; END""")
        expire_db(db)


def expire_db(db):
    # The TTL is seven actual dates since the first step, not the age of the demo fixture.
    db.execute("DELETE FROM relay_jobs WHERE stamp<=? OR stamp>?",
               (str(today()-timedelta(days=7)),str(today())))


def compact(rows,refs):
    data={r["ref"]:r for r in rows}
    return [dict(ref=k,kind=data[k]["kind"],text=data[k]["content"],why=data[k]["extra"].get("reason",""))
            for k in refs]


def inputs(role,area,rows,packet,choice=""):
    refs=packet["refs"] if packet else [r["ref"] for r in rows]
    return dict(area=area,facts=compact(rows,refs),previous=packet,choice=choice if role=="产品" else "")


def refetch_bytes(role,request):
    if request.get("v")==2:
        return len(encode(request["f"])) if role=="写作" else 0
    return len(encode(request["facts"])) if request["previous"] else 0


def dispatch(role,request):
    if role not in ROLES:raise PermissionError("未知的角色。")
    base=[sys.executable] if getattr(sys,"frozen",False) else [
        sys.executable,"-I","-B","-X","utf8",str(Path(__file__).with_name("relay_worker.py"))]
    # Never pass the service key, receipt location, live input, private notes or a DB handle.
    allowed={"SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","PATH","SYSTEMDRIVE","LANG","LC_ALL"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed or k.startswith("_PYI_")}
    payload=encode(request)
    if len(payload)>16384:raise ValueError("工作资料过大，请先精简提案。")
    try:
        with TemporaryDirectory(prefix="hs-worker-") as isolated:
            call=subprocess.run(base+["--relay-worker",role],input=payload,env=env,cwd=isolated,
                 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,
                 creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=False)
        if call.returncode!=0 or len(call.stdout)>4096:raise ValueError
        reply=json.loads(call.stdout)
        packet=reply["packet"]
        sent=len(encode(packet))
        if (type(reply["pid"]) is not int or reply["pid"]==os.getpid() or sent>MAX_BYTES or
            packet!=process(role,request) or call.stdout!=encode(reply)):raise ValueError
        meter=dict(role=role,pid=reply["pid"],input=len(payload),output=len(call.stdout),packet=sent,
                   refetch=refetch_bytes(role,request))
        return packet,meter
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):
        raise RuntimeError("专职进程未提交可验证的结果。状态未推进，可重试。") from None


def delivery_checks(rows,area,choice,packet):
    """Independent postconditions on the visible deliverable, not on the process exit code."""
    records={r["ref"]:r for r in rows}
    pick=records.get(choice)
    decisions=[r for r in rows if r["kind"]=="裁决"]
    if not pick or pick["kind"]!="提案" or area not in AREAS:
        raise ValueError("缺少本项所选提案。")
    ruling=decisions[-1] if decisions else pick
    pending=[e["ref"] for e in rows if e["kind"]=="待办"]
    allowed={choice,ruling["ref"],*pending}
    sources=[k for k in records if k in allowed]
    authority="共享裁决" if decisions else "本项目确认"
    if (packet.get("area")!=area or packet.get("actor")!="写作" or packet.get("to")!="完成"
        or ruling["content"]!=pick["content"] or packet.get("choice")!=choice
        or packet.get("authority")!=authority or packet.get("pending")!=pending
        or packet.get("refs")!=sources or not all(records[k]["domain"]=="relay" for k in sources)):
        raise ValueError("交接依据与当前可见记录不一致。")
    lines=packet.get("draft","").splitlines()
    why=ruling["extra"]["reason"]
    required="、".join(records[k]["content"] for k in pending) if pending else "请核对尚未记录的待办。"
    if (len(lines)!=2+int(bool(packet.get("review"))) or not why or
        lines[0]!=f"我接手了{area}的「{pick['content']}」方案。{why}"
        or lines[1]!="尚待落实　"+required
        or (packet.get("review") and lines[2]!="发布前请复核　"+AREAS[area][0]+"。现有依据还不能充分说明适用性。")):
        raise ValueError("说明稿未准确保留方案、理由、待办或适用范围。")
    return [dict(label=label,indices=[sources.index(k) for k in keys]) for label,keys in
            (("采用方案",[choice]),("确认依据",[ruling["ref"]]),("未决事项",pending))]


def _row(db,mode,area):
    return db.execute("SELECT * FROM relay_jobs WHERE mode=? AND area=?",(mode,area)).fetchone()


def base_state(view,day,area):
    if area not in AREAS:raise ValueError("请指定已有的子项目。")
    if view.mode=="empty":return None
    with closing(sqlite3.connect(view.store.path)) as db,db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        expire_db(db)
        generation=db.execute("SELECT epoch FROM relay_generation").fetchone()[0]
        job=_row(db,view.mode,area)
        report=decisions(view,day,"调研","relay")
        rows=report["evidence"]
        if not any(r["kind"]=="提案" for r in rows):return None
        base=sha256(encode([view.mode,area,generation,rows])).hexdigest()
        data=dict(base=base,generation=generation,rows=rows,turns=0,packet=None,runs=[],
                  ticket="start-"+base[:24],prior="",stamp=str(today()),chosen="",invalid=False)
        if not job:return data
        try:
            if job["base"]!=base or job["generation"]!=generation or not 1<=job["turns"]<=3:
                raise ValueError
            # Confirm the entire recorded path, including permissions and current evidence.
            expected=None
            receipts=[]
            for role in ROLES[:job["turns"]]:
                request=inputs(role,area,rows,expected,job["chosen"])
                expected=process(role,request)
                receipts.append((request,expected))
            runs=json.loads(job["runs"])
            if (len(runs)!=job["turns"] or encode(expected).decode()!=job["packet"] or
                [r["role"] for r in runs]!=list(ROLES[:job["turns"]])):raise ValueError
            for r,(request,packet) in zip(runs,receipts):
                if set(r)-{"elapsed_ms","plain"}!={"pid","role","input","output","packet","refetch","full"}:raise ValueError
                if "plain" in r:
                    if r["plain"]!=len(encode(request)):raise ValueError
                    request=project(r["role"],request)
                    if process(r["role"],request)!=packet:raise ValueError
                if any(type(r[k]) is not int or r[k]<0 for k in r if k!="role"):raise ValueError
                if (r["input"]!=len(encode(request)) or r["packet"]!=len(encode(packet))
                      or r["full"]!=len(encode(rows)) or r["output"]!=len(encode(dict(pid=r["pid"],packet=packet)))
                      or r["refetch"]!=refetch_bytes(r["role"],request)):raise ValueError
            data.update(turns=job["turns"],packet=expected,runs=runs,ticket=job["ticket"],
                        prior=job["previous"],stamp=job["stamp"],chosen=job["chosen"])
        except (KeyError,TypeError,ValueError,IndexError):
            data.update(invalid=True,ticket="invalid")
    return data


def run(view,day,area,role,params,*,lean=False):
    if params.get("action") in ("auto_relay","lean_relay"):
        return drive(view,day,area,role,params)
    if params.get("action")=="restart_agents":
        if role!="调研" or params.get("consent") is not True:
            raise PermissionError("请由调研角色确认重新发起。")
        if not base_state(view,day,area):raise ValueError("没有可核验的来源。")
        with closing(sqlite3.connect(view.store.path)) as db,db:
            db.execute("DELETE FROM relay_jobs WHERE mode=? AND area=?",(view.mode,area))
        return "已清除该子项目的交接记录。其他项目和共享提案未改动。"
    data=base_state(view,day,area)
    if not data or data["invalid"]:
        raise ValueError("本次来源或交接单无效，未运行。")
    i=data["turns"]
    ticket=params.get("ref")
    if ticket and ticket==data["prior"] and i and role==ROLES[i-1]:
        return "已接收这次结果，不重复运行。"
    if ticket!=data["ticket"] or i==3:raise ValueError("当前交接已经更新，请重新读取。")
    if ROLES[i]!=role:raise PermissionError("请先完成上一站交接。")
    chosen=data["chosen"]
    if role=="产品":
        shared=data["packet"]["shared"]
        chosen=params.get("choice") or shared
        if chosen not in data["packet"]["scores"] or shared and chosen!=shared:
            raise ValueError("存在分歧时须先选择提案。已有共享裁决时须遵循该裁决。")
    request=inputs(role,area,data["rows"],data["packet"],chosen)
    tick=time.perf_counter()
    wire=project(role,request) if lean else request
    packet,meter=dispatch(role,wire)
    if lean:
        if packet!=process(role,request):raise ValueError("精简结果不一致，未提交。")
        meter["plain"]=len(encode(request))
    meter["elapsed_ms"]=round((time.perf_counter()-tick)*1000)
    if role=="写作":delivery_checks(data["rows"],area,chosen,packet)
    meter["full"]=len(encode(data["rows"]))
    runs=data["runs"]+[meter]
    # A second writer or a changed decision during execution invalidates the computed result.
    with closing(sqlite3.connect(view.store.path)) as db,db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        current=_row(db,view.mode,area)
        if data["generation"]!=db.execute("SELECT epoch FROM relay_generation").fetchone()[0]:
            raise ValueError("运行期间共享资料发生变化，结果未提交。")
        if (current and current["previous"]==ticket and current["turns"]==i+1):
            return "已有其他窗口完成，不重复提交。"
        if ((not current and i) or (current and current["ticket"]!=ticket)
            or data["stamp"]<=str(today()-timedelta(days=7))):
            raise ValueError("运行期间交接记录已变化，结果未提交。")
        db.execute("INSERT OR REPLACE INTO relay_jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (view.mode,area,data["base"],data["generation"],data["stamp"],i+1,
                    encode(packet).decode(),encode(runs).decode(),uuid4().hex,ticket,chosen))
    return f"{role}进程已退出。"+("三站结果核对一致。" if i==2 else "下一站仅凭交接单和授权出处继续。")

def traffic(runs):
    """Only validated process traffic. Preserve actual reply sizes in the input-only comparison."""
    incoming=sum(m["input"] for m in runs)
    outgoing=sum(m["output"] for m in runs)
    original=sum(m.get("plain",m["input"]) for m in runs)
    return dict(completed_stages=len(runs),compressed_stages=sum("plain" in m for m in runs),
                input_bytes=incoming,output_bytes=outgoing,measured_bytes=incoming+outgoing,
                baseline_with_same_responses=original+outgoing,saved_bytes=original-incoming)


def dashboard(view,day,area,role):
    data=base_state(view,day,area)
    if not data:
        return result("等待共享依据","没有可核验的共享提案，任何一站都不能继续。")|{"net_mode":True,"area":area}
    packet=data["packet"]
    runs=[{k:v for k,v in r.items() if k!="pid"} for r in data["runs"]]
    i=data["turns"]
    nxt=ROLES[i] if i<3 else "完成"
    network=dict(next=nxt,turns=i,ticket=data["ticket"],invalid=data["invalid"],runs=runs,
                 processes=len({r["pid"] for r in data["runs"]}),brief=AREAS[area][0],
                 limit=MAX_BYTES,packet_size=len(encode(packet)) if packet else 0)
    if runs:network["traffic"]=traffic(runs)
    if role=="产品" and not data["invalid"] and i<3:
        halt,amount=plan(data,area)
        network.update(stop=halt,next_input=amount,estimate=estimate(data,area))
    meta=dict(net_mode=True,area=area,network=network)
    if data["invalid"]:
        return result("交接单已失效","当前来源、版本或内容核对失败。请由调研角色重新发起。")|meta
    if not packet:
        return result("等待调研",f"{area}尚无已交付的分析。请由调研角色读取共享提案。",
                      data["rows"] if role=="调研" else [])|meta
    if role=="写作" and i<2:
        return result("尚未交给写作","前一站尚未确认方案。写作不能直接读取候选提案。")|meta
    sources=[e for e in data["rows"] if e["ref"] in packet["refs"]]
    picked=next((e["content"] for e in sources if e["ref"]==data["chosen"]),"")
    if i==1:
        if packet.get("cautions"):network["cautions"]=packet["cautions"]
        network.update(suggest=packet["suggest"],shared=packet["shared"],scores=packet["scores"])
        selected=next((e["content"] for e in sources if e["ref"]==packet["suggest"]),"")
        todo="存在不同意见，请为本项目选择一项。" if not packet["shared"] else "已有共享裁决，请按共同结论交接。"
        return result("调研已交付",("根据场景建议「"+selected+"」。" if selected else "暂无明确偏向。")+todo,sources)|meta
    network.update(review=packet["review"],authority=packet["authority"])
    if i==2:
        return result("产品已确认",f"{area}采用「{picked}」。保留 {len(packet['pending'])} 项待办，交给写作核对。",sources)|meta
    network["checks"]=delivery_checks(data["rows"],area,data["chosen"],packet)
    return result(area+" · 说明草稿",packet["draft"],sources)|meta

def plan(data,area):
    """Return stop reason and exact serialized next process input. No dispatch."""
    i=data["turns"]
    if i>=3:return "说明草稿已完成。",0
    packet=data["packet"]
    chosen=data["chosen"]
    if i==1:
        if not packet["shared"]:return "仍有分歧，自动接力在产品站停下。请先人工确认。",0
        if packet["suggest"]!=packet["shared"]:return "共享结论的适用性待核，请由产品站核对。",0
        chosen=packet["shared"]
    if i==2 and packet.get("review"):return "当前方案的适用性待核，请人工确认后运行写作。",0
    return "",len(encode(inputs(ROLES[i],area,data["rows"],packet,chosen)))


def estimate(data,area):
    """Dry-run the deterministic routines locally. Do not issue tickets or reveal draft text."""
    scan=dict(data)
    steps=[]
    stop=""
    while scan["turns"]<len(ROLES):
        stop,size=plan(scan,area)
        if stop:break
        role=ROLES[scan["turns"]]
        chosen=scan["packet"]["shared"] if role=="产品" else scan["chosen"]
        raw=inputs(role,area,scan["rows"],scan["packet"],chosen)
        brief=project(role,raw)
        packet=process(role,raw)
        if len(encode(packet))>MAX_BYTES or len(encode(raw))>16384 or len(encode(brief))>16384:
            stop="单站资料超过容量，请先精简资料。"
            break
        if process(role,brief)!=packet:raise ValueError("摘要与原始输入的结果不符。")
        if role=="写作":delivery_checks(scan["rows"],area,chosen,packet)
        steps.append(dict(role=role,plain=size,lean=len(encode(brief))))
        scan.update(turns=scan["turns"]+1,packet=packet,chosen=chosen)
    return dict(steps=steps,plain=sum(x["plain"] for x in steps),lean=sum(x["lean"] for x in steps),stop=stop)

def drive(view,day,area,role,p):
    if role!="产品" or p.get("consent") is not True:
        raise PermissionError("连续执行只由产品角色按本次预算发起。")
    raw=p.get("budget","")
    if not isinstance(raw,str) or not re.fullmatch(r"[1-9]\d{0,4}",raw) or int(raw)>49152:
        raise ValueError("请设置 1 至 49152 字节的总输入预算。")
    remaining=int(raw)
    lean=p["action"]=="lean_relay"
    start=base_state(view,day,area)
    if (not start or start["ticket"]!=p.get("ref") or start["invalid"] or start["turns"]==3):
        raise ValueError("本次来源或交接已变化，请重新读取。")
    state=start
    for i in range(start["turns"],3):
        if not state or state["base"]!=start["base"] or state["turns"]!=i or state["invalid"]:
            return "来源或进度变化，自动接力已停止。请重新核对。"
        halt,size=plan(state,area)
        if halt:return halt
        if lean:
            preview=estimate(state,area)
            if not preview["steps"]:return preview["stop"] or "本次没有可进行的交接。"
            size=preview["steps"][0]["lean"]
        if size>remaining:return f"本次剩余输入预算 {remaining} 字节，下一站需要 {size} 字节。进度保留。"
        try:
            run(view,day,area,ROLES[i],dict(action="run_agent",ref=state["ticket"]),lean=lean)
        except RuntimeError:
            return "有进程未完成。已核对的各站进度保留，可重试。"
        except ValueError:
            return "资料变化或交接核对失败，已停止。请先重新读取。"
        remaining-=size
        state=base_state(view,day,area)
    if not state or state["base"]!=start["base"] or state["turns"]!=3 or state["invalid"]:
        return "最后一次复核发现状态变化，旧草稿不作为本次结果。"
    return f"完成 {3-start['turns']} 站。本次进程输入共 {int(raw)-remaining} 字节，草稿仅供核对。"
