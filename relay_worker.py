"""One-turn, deterministic specialist processes. JSON stdin/out only. No database or HTTP client."""
import json
import re
import os
import sys

AREAS={
    "展厅":("安静展厅，优先无声使用",("安静","阅读","大字","字幕"),("语音","外放")),
    "步道":("步行导览，优先腾出双手",("双手","语音","听","耳机"),("阅读","手持")),
    "离线馆":("网络不稳定，优先离线可用",("离线","下载","本地","纸质"),("联网","实时"))
}
ROLES=("调研","产品","写作")
MAX_BYTES=1024


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")


def project(role,request):
    """Serialize only the fields read by the next role. Restore references by position."""
    refs=[x["ref"] for x in request["facts"]]
    if len(refs)!=len(set(refs)):raise ValueError("来源编号重复。")
    prev=request["previous"]
    def pos(ref):return refs.index(ref) if ref else None
    q=dict(v=2,a=request["area"],k=ROLES.index(role))
    if role=="调研":
        if prev:raise ValueError("调研不能继承下游结果。")
        # A pending item only needs to be noticed here. Writing will fetch its exact text.
        q["f"]=[[r["ref"],r["kind"],r["text"] if r["kind"] in ("提案","裁决") else "",
                 r["why"] if r["kind"]=="提案" or r["kind"]=="裁决" and
                 not any(p["kind"]=="提案" and p["text"]==r["text"] and p["why"]==r["why"]
                         for p in request["facts"]) else ""] for r in request["facts"]]
        return q
    if not prev or prev["to"]!=role or prev["area"]!=request["area"] or refs!=prev["refs"]:
        raise ValueError("来源顺序或接收者不符。")
    q["p"]=[pos(x) for x in prev["pending"]]
    q["d"]=pos(prev["decision"])
    if role=="产品":
        q["f"]=refs
        q["s"]=[[pos(ref),score] for ref,score in prev["scores"].items()]
        q.update(c=pos(request["choice"]),t=pos(prev["suggest"]),h=pos(prev["shared"]))
    elif role=="写作" and prev["actor"]=="产品":
        q["f"]=[[r["ref"],r["kind"],r["text"],r["why"] if r["ref"]==prev["decision"] else ""]
                for r in request["facts"]]
        q.update(c=pos(prev["choice"]),r=prev["review"],u=prev["authority"])
    else:raise ValueError("接收者不符。")
    return q


def expand(role,q):
    if q.get("v")!=2 or q.get("k")!=ROLES.index(role):
        raise ValueError("角色或摘要版本不符。")
    if role=="产品":facts=[dict(ref=ref) for ref in q["f"]]
    else:facts=[dict(ref=r,kind=k,text=t,why=w) for r,k,t,w in q["f"]]
    refs=[x["ref"] for x in facts]
    if not all(type(ref)==str and ref for ref in refs) or len(set(refs))!=len(refs):
        raise ValueError("摘要编号不唯一。")
    def ref(i):
        if i is None:return ""
        if type(i)!=int or not 0<=i<len(refs):raise ValueError("摘要来源编号有误。")
        return refs[i]
    if role=="调研":return dict(area=q["a"],facts=facts,previous=None,choice="")
    packet=dict(area=q["a"],to=role,refs=refs,pending=[ref(i) for i in q["p"]],decision=ref(q["d"]))
    if role=="产品":
        packet.update(actor="调研",suggest=ref(q["t"]),shared=ref(q["h"]),scores={ref(i):v for i,v in q["s"]})
    else:
        packet.update(actor="产品",review=q["r"],choice=ref(q["c"]),authority=q["u"])
    return dict(area=q["a"],facts=facts,previous=packet,choice=ref(q["c"]) if role=="产品" else "")


def caution(text):
    # Conservative handling of unsettled evidence; a review flag is not a semantic verdict.
    if re.search(r"如果|假如|前提是|除非|可能|或许|尚未|暂未|还未|待验证|待定|预期|待确认|未确定|未验证|有争议|计划支持|[?？]",text):
        return "条件或结果未定"
    if re.search(r"取消|撤销|撤回|禁用|禁止|无法|反对|并非|做不到|没有|未能|未通过|缺少|不(?:会|能|再|可|符合|具备|建议|提供|适合|保证|支持|允许|使用|采用|需要|推荐|启用|优先|赞同|行|同意|安排|足以)",text):
        return "存在否定或撤销表述"
    return ""


def process(role,request):
    if request.get("v")==2:request=expand(role,request)
    area=request["area"]
    brief,benefits,limits=AREAS[area]
    prev=request.get("previous")
    rows=request["facts"]
    refs={r["ref"]:r for r in rows}
    common=dict(v=1,area=area,actor=role)
    if role=="调研":
        if prev:raise ValueError("调研不接收后续角色的稿件。")
        proposals=[r for r in rows if r["kind"]=="提案"]
        if not proposals:raise ValueError("缺少候选资料。")
        votes=[r for r in rows if r["kind"]=="裁决"]
        vote=votes[-1] if votes else None
        scores={}
        warnings={}
        for e in proposals:
            text=e["text"]+" "+e["why"]
            scores[e["ref"]]=sum(i in text for i in benefits)-sum(i in text for i in limits)
            issue=caution(text)
            if vote and vote["text"]==e["text"]:
                issue=issue or caution(vote["why"])
            if issue:
                scores[e["ref"]]=min(0,scores[e["ref"]])
                warnings[e["ref"]]=issue
        if warnings:common["cautions"]=warnings
        best=max(scores.values())
        winners=[k for k,v in scores.items() if v==best]
        suggested=winners[0] if len(winners)==1 and best>0 else ""
        preferred=next((e["ref"] for e in proposals if vote and vote["text"]==e["text"]),"")
        return dict(common,to="产品",refs=list(refs),scores=scores,suggest=suggested,shared=preferred,
                    decision=vote["ref"] if vote else "",pending=[r["ref"] for r in rows if r["kind"]=="待办"],
                    conflict=len({r["text"] for r in proposals})>1 and not vote)
    if not prev or prev["area"]!=area or prev["to"]!=role or prev["refs"]!=list(refs):
        raise ValueError("交接来源与当前项目不符。")
    if role=="产品":
        choice=request.get("choice") or prev["shared"]
        if not choice or choice not in prev["scores"] or prev["shared"] and choice!=prev["shared"]:
            raise ValueError("请先处理冲突并确认可采用的提案。")
        # Downstream needs the approved source and its unfinished work, not all rejected proposals.
        objective=prev["decision"] or choice
        keep=[r for r in refs if r in [choice,objective,*prev["pending"]]]
        return dict(common,to="写作",refs=keep,choice=choice,decision=objective,
                    authority="共享裁决" if prev["shared"] else "本项目确认",pending=prev["pending"],
                    review=not prev["suggest"] or choice!=prev["suggest"],criteria=brief)
    if role!="写作" or prev.get("actor")!="产品":
        raise ValueError("未知的专职角色。")
    pick=refs[prev["choice"]]
    ruling=refs[prev["decision"]]
    if ruling["text"]!=pick["text"] or pick["kind"]!="提案":
        raise ValueError("被选提案与裁决内容不一致。")
    pending=[refs[k]["text"] for k in prev["pending"]]
    text=f"我接手了{area}的「{pick['text']}」方案。{ruling['why']}"
    text+="\n尚待落实　"+("、".join(pending) if pending else "请核对尚未记录的待办。")
    if prev["review"]:text+="\n发布前请复核　"+brief+"。现有依据还不能充分说明适用性。"
    return dict(common,to="完成",refs=list(refs),draft=text,choice=prev["choice"],pending=prev["pending"],
                authority=prev["authority"],review=prev["review"])


def main():
    if len(sys.argv)!=3 or sys.argv[1]!="--relay-worker" or sys.argv[2] not in ROLES:
        return 2
    request=sys.stdin.buffer.read(16385)
    if len(request)>16384:return 3
    try:
        value=process(sys.argv[2],json.loads(request))
        if len(encode(value))>MAX_BYTES:return 4
        sys.stdout.buffer.write(encode(dict(packet=value,pid=os.getpid())))
        return 0
    except (IndexError,TypeError,KeyError,ValueError):
        return 5


if __name__=="__main__":raise SystemExit(main())
