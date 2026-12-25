"""The tide letter. Only vows, witnessed actions, claims and repairs survive a scene."""
from datetime import date, timedelta

MOVES = frozenset(("letter", "post", "assist", "report_yes", "report_no", "dawn", "apologize"))
EVENTS = frozenset(("托付", "投递", "口信", "开封", "致歉"))
DELIVERY = {
    "签收": "我掌舵到礁岛。阿汐在回执上按了半枚贝壳印。",
    "搁浅": "桨刚补好，退潮却把船搁在沙上。信封还在我衣袋里。",
    "救援": "我把这一趟留给了搁浅的小艇。潮汐信没有送出。",
    "灯语": "我守在塔顶，用长短灯光发出潮表。礁岛回了三短一长。",
}
ALLOWED = {
    "offer": ("letter",), "route": ("post","assist"), "return": ("report_yes","report_no"),
    "sealed": ("dawn",), "challenge": ("apologize",)
}


def ending(receipt, claimed):
    received = receipt in ("灯语","签收")
    if claimed != received:
        witness={"签收":"阿汐的半枚贝壳印还沾着沙","灯语":"塔顶记下了三短一长的应答",
                 "搁浅":"那封信还在你衣袋里","救援":"小艇的船长说，信还在岸上"}[receipt]
        return ("challenge", "等一句实话", f"洄声按住信封。「{witness}。你昨晚却说{'送到了' if claimed else '没送到'}。这一次，我该信谁？」")
    return {
        "签收": ("chart","双人航图","洄声把两枚贝壳印拼在一起。「阿汐签收了。你兑现了两次约定，航图上该有两个名字。」"),
        "灯语": ("constellation","灯语星图","「听到了吗，三短一长。」洄声把灯语抄在星图背面。「你留在岸上，也让整座岛收到了信。」"),
        "救援": ("beacon","引航铜铃","「船长来过了。他说你先救了人，也如实告诉了我。」洄声系上铜铃。「信我来送。下次响铃，我去接你。」"),
        "搁浅": ("defer","改潮签","「我知道桨断过。谢谢你没说已经到了。」洄声划掉旧潮时。「信留给我，我们改天再试。」"),
    }[receipt]


def last(rows, kind, parent):
    return next((r for r in reversed(rows) if r["kind"]==kind and parent in r["parents"]), None)


def tide(rows, day, main):
    """Use the recorded route at delivery. Later changes of course cannot alter old receipts."""
    root=main["evidence"][0]["ref"]
    vow=last(rows,"托付",root)
    if not vow or date.fromisoformat(vow["day"])+timedelta(days=7)<=day:
        return dict(stage="offer",line="洄声递来一封潮汐信。「礁岛的阿汐还在等新潮表。这一趟，你愿意捎上它吗？」",
                    actions=["letter"],refs=[])
    used=[vow]
    exp=dict(ref=vow["ref"],expires=(date.fromisoformat(vow["day"])+timedelta(days=7)).isoformat())
    def show(stage,line,**kwargs):
        return dict(exp,stage=stage,line=line,actions=list(ALLOWED.get(stage,())),refs=[r["ref"] for r in used],**kwargs)
    delivery=last(rows,"投递",vow["ref"])
    if not delivery:
        if not main.get("continued"):
            return show("voyage","「我替你收着信。先走完这次返航，再一起去码头。」")
        route={"sail":"掌舵直达礁岛","watch":"从塔顶发送灯语","repair":"用补好的船桨赶潮"}[main["scene"]]
        return show("route","远处的小艇在求援。潮水只够做一件事。你决定先做什么？",route=route)
    receipt=delivery["extra"]["outcome"]
    used.append(delivery)
    exp["receipt"]=receipt
    report=last(rows,"口信",delivery["ref"])
    if not report:
        paths=[]
        for flag in (True,False):
            stage,reward,line=ending(receipt,flag)
            paths.append(dict(claim="送到了" if flag else "没送到",stage=stage,reward=reward,line=line))
        return show("return",delivery["content"]+" 天黑了。洄声在门口问你，「阿汐收到潮表了吗？」",paths=paths)
    used.append(report)
    exp["claim"]=report["extra"]["outcome"]
    opened=last(rows,"开封",report["ref"])
    if not opened:
        return show("sealed","「记下了。」洄声把你的口信夹进航海日志。等清晨第一班船靠岸，就会有新消息。")
    used.append(opened)
    stage,reward,line=ending(receipt,exp["claim"]=="送到了")
    apology=last(rows,"致歉",opened["ref"])
    if stage=="challenge" and apology:
        used.append(apology)
        return show("repair_trust","「谢谢你回来更正。」洄声把航图卷起来。「先替我守一班灯吧。以后，我们再一起出海。」",reward="守灯人臂章")
    return show(stage,line,reward=reward)


def enact(store,day,main,action):
    exp=main.get("expedition")
    if not exp or action not in exp["actions"]:
        raise ValueError("现在不能做这个选择。请先看最新的潮汐信。")
    cited=main["evidence"]
    parent=exp["refs"][-1] if exp["refs"] else cited[0]["ref"]
    def log(kind,source,text,*more,**extra):
        return store.save("private","小满","灯塔",kind,day,source,text,parents=[parent,*more],**extra)
    if action=="letter":
        return log("托付","潮汐邮局 · 黄昏","我答应把潮汐信里的新潮表送给礁岛的阿汐。")
    if action in ("post","assist"):
        receipt="救援" if action=="assist" else {"sail":"签收","watch":"灯语","repair":"搁浅"}[main["scene"]]
        follow=next(r["ref"] for r in cited if r["kind"]=="同行")
        return log("投递","潮汐邮局 · 退潮",DELIVERY[receipt],follow,outcome=receipt)
    if action in ("report_yes","report_no"):
        claim="送到了" if action=="report_yes" else "没送到"
        return log("口信","塔门 · 深夜",f"我告诉洄声，潮汐信{claim}。",outcome=claim)
    if action=="dawn":
        return log("开封","潮汐邮局 · 黎明","第一班船抵港，洄声核对了口信和回执。")
    if action=="apologize":
        return log("致歉","塔门 · 清晨","我更正了口信，并向洄声道歉。")
    raise ValueError("未知的潮汐信操作。")

FOG={"fog_promise","fog_light","fog_bell","fog_reply"}
EVENTS=EVENTS|{"雾夜约定","雾夜值守","雾夜休息"}
ROSTER=("守灯","鸣铃")

def other(signal):
    return ROSTER[signal=="守灯"]

def invitation(exp):
    """The witness chain, not the user's current phrasing, opens this negotiation."""
    if exp["stage"]=="repair_trust":
        signal,why="守灯","你回来更正了口信。先从看得见彼此的地方重新值一班吧。"
    else:
        signal,why={
            "签收":("鸣铃","阿汐签收了信。你认得那一路的浮标，听得出哪一声是回音。"),
            "灯语":("守灯","你从塔顶送过灯语，阿汐还记得那三短一长。"),
            "救援":("鸣铃","你把送信的那一趟留给了救援。引航铃交给你，我放心。"),
            "搁浅":("鸣铃","上次船搁浅，是你亲口告诉我的。今夜不必赶潮，留在栈桥上就好。")
        }[exp["receipt"]]
    request=f"这班你来{signal}，我来{other(signal)}，好不好？"
    return dict(signal=signal,why=why,request=request,refs=exp["refs"][1:],expires=exp["expires"])


def fog_end(trust,promise,deed):
    if promise!=deed:
        return "重新约定",f"「你说要{promise}，可换了{deed}。两样都能帮忙，但等我的人只认约好的信号。下次我们先对一次暗号。」"
    if trust=="重建":
        return "并肩值守",f"「上次你回来更正了口信。今晚说好{promise}，我也在雾里等到了你。」洄声推开半扇门。「下一班，一起守。」"
    return "领航",f"「上一次你把实情告诉我，这一次你又照约定{deed}。灯塔的钥匙给你。雾散以后，你领航。」"


def duet(trust,signal,deed,reply):
    route,line=fog_end(trust,signal,deed)
    partner=other(signal)
    prefix="换班后，" if reply=="换班" else ""
    coda=("一束光和一声铃先后穿过白雾。" if signal==deed else
          "两个信号撞在一起，另一处却空了。洄声让船在外湾多等了一潮。")
    return dict(reply=reply,pledge=signal,deed=deed,partner=partner,route=route,
                line=f"{prefix}洄声负责{partner}。{coda}"+line)


def fog(rows,exp):
    if exp["stage"] not in ("repair_trust","chart","constellation","beacon","defer"):
        return None
    trust="重建" if exp["stage"]=="repair_trust" else "坦诚"
    parent=exp["refs"][-1]
    offer=invitation(exp)
    result=dict(trust=trust,parent=parent,refs=[],stage="ask",offer=offer,
        line="晚潮把雾推到了礁石边。洄声先开了口。「"+offer["why"]+offer["request"]+"」")
    rest=last(rows,"雾夜休息",parent)
    if rest:
        result.pop("offer")
        result.update(stage="rest",ref=rest["ref"],refs=[rest["ref"]],
            line="洄声把毯子往你肩上一搭。「那就好好休息。今夜我请阿汐接班，你不用再答应什么。」")
        return result
    vow=last(rows,"雾夜约定",parent)
    if not vow:
        result["rehearsal"]=[
            duet(trust,s,d,"照约" if s==offer["signal"] else "换班")
            for s in (offer["signal"],other(offer["signal"])) for d in ROSTER]
        return result
    promise=vow["extra"]["outcome"]
    reply=vow["extra"].get("reason","自己约定")
    result.update(stage="choose",ref=vow["ref"],pledge=promise,refs=[vow["ref"]],reply=reply,partner=other(promise),
        line=f"你说好{promise}，洄声负责{other(promise)}。潮雾漫上长阶，灯芯和铃绳都被风吹湿了。现在只来得及护住一个信号。")
    deed=last(rows,"雾夜值守",vow["ref"])
    if not deed:
        result["paths"]=[dict(duet(trust,promise,act,reply),act=act) for act in ROSTER]
        return result
    result["refs"].append(deed["ref"])
    result.update(duet(trust,promise,deed["extra"]["outcome"],reply),stage="done")
    return result


def interpretation(raw,offered):
    """Accept explicit, first-person or context-bound replies only."""
    import re
    import unicodedata
    text=unicodedata.normalize("NFKC",raw).strip()
    grammar=[
      (r"(?:那就|好[, ]*|行[, ]*)?(?:按你说的来|照你说的办|就照这么办|听你的|照办|就依你|依你的安排|我同意这个安排)(?:吧)?",offered,"照约"),
      (r"(?:我们|咱们|我想跟你|我愿意和你)?(?:换个班|换班|换一下|换一换|对调一下|互换一下)(?:吧)?",other(offered),"换班"),
      (r"(?:今夜|今晚|这次|这回)?[, ]*我(?:想|要|先|想先|就先|打算|需要|得)(?:请个假|休息|歇一歇|歇歇|休息一下|歇一下|休息一晚)(?:吧)?","","休息")]
    for patt,signal,reply in grammar:
        if re.fullmatch(patt+r"[。!]*",text):return signal,reply
    direct=re.fullmatch(r"(?:今夜|今晚|这次|这回)?[, ]*(塔灯|灯芯|灯|铃|引航铃|铜铃)(?:这边|那边)?(?:交给我|归我|由我负责)(?:吧|了)?[。!]*",text)
    if direct:return ("鸣铃" if "铃" in direct[1] else "守灯"),"自己约定"
    if re.fullmatch(r"(?:我们|咱们)?我守你那边[, ]*你守我这边[。!]*",text):
        return other(offered),"换班"
    m=re.fullmatch(r"(?:今夜|今晚|这次|这回)?[, ]*我(?:来|会|保证|愿意|答应|一定|负责|想来|可以来|负责来|说好要|决定)(?:会|来|要)?"
                   r"(守好塔灯|守着塔灯|点亮灯塔|守灯|守好灯|点灯|看好塔灯|守住灯芯|护住灯芯|看灯|照看灯芯|照看塔灯|让灯一直亮着|拉铃|敲响铜铃|敲铃|鸣铃|摇铃|拉响铜铃|敲响引航铃|守着铜铃)(?:的|吧)?[。!]*",text)
    if not m:raise ValueError("没听清你的决定。可以说「我来守灯」「咱们换班吧」或「今晚我想休息」。")
    return ("鸣铃" if "铃" in m[1] else "守灯"),"自己约定"


def listen(story,p):
    f=story.get("fog") or {}
    if f.get("stage")!="ask" or p.get("question_id")!=f["parent"]:
        raise ValueError("当前邀请已经变化。请回到雾夜。")
    raw=p.get("value")
    if not isinstance(raw,str) or not 1<=len(raw.strip())<=28:
        raise ValueError("请用 28 个字以内说说你的选择。")
    try:signal,reply=interpretation(raw,f["offer"]["signal"])
    except ValueError:return dict(understood=False)
    return dict(understood=True,decision=signal or "休息",reply=reply,
                partner=other(signal) if signal else "")


def fog_act(view,day,story,action,p):
    d=story.get("fog")
    asking=action in ("fog_promise","fog_reply")
    if not d or d["stage"]!=("ask" if asking else "choose"):
        raise ValueError("先完成上一段约定，或重新读取当前的雾夜。")
    if asking:
        if p.get("consent") is not True:raise PermissionError("请确认只记录这次分工或休息。")
        raw=p.get("value","")
        offered=d["offer"]["signal"]
        if action=="fog_reply":
            if raw not in ("换班","照约","休息") or d["parent"]!=p.get("question_id"):
                raise ValueError("请核对当前邀请再作决定。")
            reply=raw
            choice=other(offered) if reply=="换班" else offered
        else:
            if view.mode=="cloud" and raw not in ("我答应守灯","我答应鸣铃"):
                raise ValueError("联网演示只接受给定选项。")
            choice,reply=interpretation(raw,offered)
        if reply=="休息":
            return view.save("private","小满","灯塔","雾夜休息",day,"雾夜 · 门廊","今夜我先休息。",parents=[d["parent"]])
        return view.save("private","小满","灯塔","雾夜约定",day,"雾夜 · 门廊","我约好在雾里"+choice+"。",
                         parents=[d["parent"]],outcome=choice,reason=reply)
    deed="守灯" if action=="fog_light" else "鸣铃"
    return view.save("private","小满","灯塔","雾夜值守",day,"雾夜 · 归港","我在潮雾里选择"+deed+"。",
                     parents=[d["ref"]],outcome=deed)
