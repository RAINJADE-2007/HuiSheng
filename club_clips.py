"""One approved team quotation at a time. No raw transcript is stored."""
from contextlib import closing
from datetime import timedelta
import re
import sqlite3
if __package__:
    from .club_tasks import courteous
    from .track_memory import note_input
else:
    from club_tasks import courteous
    from track_memory import note_input

COMMANDS={"clip_submit","clip_approve","clip_reject","clip_revoke","clip_cancel"}
LINE=re.compile(r"(\S+)\s+((?:[01]\d|2[0-3]):[0-5]\d)\s+([\w·]{2,12})[:：]\s*(.+)")


def extract(text,day):
    if not isinstance(text,str) or not 1<=len(text)<=6000 or len(text.splitlines())>60:
        raise ValueError("每次最多 60 行、6000 字。")
    found=[]
    for i,line in enumerate(text.splitlines(),1):
        if not (m:=LINE.fullmatch(line.strip())):continue
        stamp,clock,person,quote=m.groups()
        try:
            person=courteous(person,12)
            quote=courteous(quote,96)
            if re.search(r"[?？]|传闻|情绪|身体|住院|失眠|如果|也许|未定|不再|暂未|没有决定|作废|待确认|建议|可能|取消|未决定|不要记|有争议|存疑|尚未|据说|勿外传|保密|别外传|生病|就医|住址|联系方|手机号|吗|么[。！!]*$|是否|能否|待定|暂定|不确定|再商量|有人反对|已撤回",quote):
                continue
            if re.match("踩坑|教训|上次遇到",quote):kind="踩坑"
            elif re.match("决定|决议|一致同意",quote):kind="决议"
            elif re.match(r"待办|[\w·]{2,10}负责",quote):kind="待办"
            else:continue
            when=note_input(dict(day=stamp,topic="社团记录",source="群聊",kind="摘录",content=quote),day)[2]
            if when<str(day-timedelta(days=365)):continue
            found.append(dict(line=i,date=when,clock=clock,person=person,type=kind,text=quote))
        except ValueError:
            continue
    return dict(choices=found,omitted=len(text.splitlines())-len(found))


def active(view,day,role,report):
    if view.mode!="local" or role=="访客" or view.omit:
        raise PermissionError("仅开放本机活动的协作席位。")
    if report.get("state")!="resolved":raise ValueError("请先确定本次场地。")
    key=next(e["ref"] for e in report["evidence"] if e["kind"]=="裁决")
    return key,entries(view,day,role,key)


def entries(view,day,role,key):
    return [r for r in view.read(role,"迎新日",day,domains=["club"])
            if r["parents"]==[key] and r["kind"] in ("待核摘录","已核摘录")]


# Use clauses, not a free-standing substring such as "定在" (also in "决定在").
# Keep this gate common to preview, approval and disclosure of older approvals.
_PLACE = r"(?:报告厅|礼堂|体育馆|场馆|室内|室外|广场|露天|操场|大厅|剧院|中心|公园|花园|[厅馆楼场院园]|校区)"
_MOVE = r"(?:改为|移至|改去|迁往|换到|改在|移到|改到|转到|转移到|搬到|改成|改用|移往|换成|选在|落在|安排在|(?<!决)定在)"
_GATHERING = r"(?:迎新(?:日|会|活动|仪式)?|本届活动|大会|会场|主场|开幕式|报到点|举办地)"
_VENUE = re.compile(
    r"(?:地点|场地|会场|举办地)(?:已|要|将|又|最终|现|确|确定)?(?:改|换|是|在|从|设|转|调整|变更|定|选|为|[:：])"
    r"|(?:更换|搬迁|另选|变更)(?:活动)?(?:会场|场地|地点)"
    r"|在.{1,24}(?:办迎新|举办|举行|开展迎新|开幕|办活动)"
    rf"|{_GATHERING}(?:最终|确认|统一|将|现|决定|已)?{_MOVE}"
    rf"|{_MOVE}.{{0,16}}{_PLACE}"
    rf"|{_GATHERING}(?:将|就|都|统一|最终)?(?:在|去|设在|设于|于|到).{{0,16}}{_PLACE}"
)


def venue_alert(r,report):
    """Route conflicting venue claims to the vote even when labelled 待办 or 踩坑."""
    active=report.get("decision","")
    proposals=[e["content"] for e in report["evidence"]
               if e["kind"]=="提案" and e["content"]!=active and e["content"]]
    for clause in re.split(r"[，,。！!；;]",re.sub(r"\s+", "",r["content"])):
        if not clause:continue
        decision=r["extra"].get("reason")=="决议"
        distinct=any(p in clause for p in proposals)
        if (_VENUE.search(clause)
            or (distinct and (decision or re.search(r"本届|今年|这次|最终|确认|改|移|换|转",clause)))
            or (decision and re.search(r"室[内外]|露天|广场|报告厅|礼堂|操场|会场|场地|场馆|举办地点|体育馆",clause))):
            return "涉及场地。当前裁决为「"+active+"」。请退回这一条，在场地提案中复核，不能通过补充摘录变更裁决。"
    return ""


def review(view,day,role,report,action,params):
    key,rows=active(view,day,role,report)
    if action in ("clip_preview","clip_submit"):
        if role!="阿岚":raise PermissionError("只有整理人阿岚可送审。")
        p=extract(params.get("value"),day)
        if action=="clip_preview":return p
        if params.get("consent") is not True:raise PermissionError("请先确认已取得摘录授权。")
        choice=next((c for c in p["choices"] if str(c["line"])==params.get("choice")),None)
        if not choice or len(rows)>=8 or any(r["content"]==choice["text"] for r in rows):
            raise ValueError("请选一条可核对、未送审的原文。每次裁决最多八条。")
        view.save("club",role,"迎新日","待核摘录",day,"群聊第"+str(choice["line"])+"行",choice["text"],
            parents=(key,),person=choice["person"],reason=choice["type"],due=choice["date"],step=choice["clock"])
        return "只保留选中的一行。等待林舟核对，暂不进入交接单。"
    if role!="林舟" and not (role=="阿岚" and action in ("clip_revoke","clip_cancel")):
        raise PermissionError("仅负责人可审核，整理人可以撤回自己的摘录。")
    ref=params.get("ref")
    kind="已核摘录" if action=="clip_revoke" else "待核摘录"
    if not any(e["ref"]==ref and e["kind"]==kind for e in rows):
        raise ValueError("该摘录不在当前裁决下，或已被处理。")
    if action=="clip_approve" and (alert:=venue_alert(next(e for e in rows if e["ref"]==ref),report)):
        raise ValueError(alert)
    with closing(sqlite3.connect(view.store.path)) as db,db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        operation="UPDATE events SET kind='已核摘录'" if action=="clip_approve" else "DELETE FROM events"
        if db.execute(operation+""" WHERE domain='club' AND kind=? AND author='阿岚' AND ref=?
            AND ref IN (SELECT child FROM edges WHERE parent=?
                AND parent NOT IN (SELECT decision FROM superseded))""",(kind,ref,key)).rowcount!=1:
            raise ValueError("请重新核对当前裁决。")
    return "已由林舟复核，作为补充原文列入交接单。" if action=="clip_approve" else "已清除该摘录。"


def enrich(view,day,role,report):
    if view.mode!="local" or role=="访客" or report.get("state")!="resolved":return
    key=next(e["ref"] for e in report["evidence"] if e["kind"]=="裁决")
    rows=entries(view,day,role,key)
    if role in ("阿岚","林舟"):
        report["drafts"]=[r for r in rows if r["kind"]=="待核摘录"]
        report["conflicting_clips"]={r["ref"]:alert for r in report["drafts"] if (alert:=venue_alert(r,report))}
    for r in rows:
        if r["kind"]!="已核摘录" or venue_alert(r,report):continue
        x=r["extra"]
        report["evidence"].append(r)
        report["details"].append(("补充"+x["reason"]+" · 不替代本届裁决",
            f"{x['due']} {x['step']} {x['person']}　{r['content']}　{r['source']} · 阿岚整理 · 林舟复核"))
