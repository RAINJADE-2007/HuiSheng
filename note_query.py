"""Small deterministic Chinese query filters, scoped to already authorized candidate rows.

The goal is conservative evidence selection. Do not infer an event solely from
a question introducing it. Distinct concepts are matched conjunctively.
"""
from datetime import date
import re

SYNONYMS=(
    ("断网","没有信号","无信号","没信号","无法联网","网络中断","网络断开"),
    ("缺料","缺少原料","原材料不足","原料不足","材料不够","物料短缺","缺材料"),
    ("停电","断电","供电中断","无电可用"),
    ("经费不足","超预算","预算不足","超支","资金不足","缺钱"),
    ("延期","推迟","延后","顺延","改期","推后"),
    ("发布","发版","上线"),
    ("暂停","暂缓","停止"),
    ("恢复","复工","重新启动","重启","再次启动"),
    ("复测","再次测试","复测结果","验证结果","重新测试","重测"),
    ("交付","交给","递交","移交"),
    ("搬迁","搬到","迁到","移至","迁移","挪到","改到","改在","送回","搬去","迁往","送去","搬出","改去","搬回"),
)
ALIASES={s:g[0] for g in SYNONYMS for s in g}
WORD=re.compile("|".join(map(re.escape,sorted(ALIASES,key=len,reverse=True))))
ORDER=re.compile(r"最早(?:一次|一条)?|最初|第一条|最后(?:一次|一条)?|最新(?:一次|一条)?|最近(?:一次|一条)")
ASK_REASON=re.compile(r"为什么|怎么会|为何|什么原因|原因|理由")
ASK_PERSON=re.compile(r"谁(?:来|在|会|将)?(?:负责|跟进|接手|认领|跟)|由谁(?:来)?|谁来")
MOVE_TO=re.compile(r"(?:哪儿|哪里|何处|哪|什么地方)")
ACTION_WORDS=re.compile(r"(收集|整理|核对|复核|带回|补齐|查阅|调查|交付|接手|搬迁|延期|发布|暂停|停电|断网|验收)")
MENTION=re.compile(r"^(?:请问|帮我|给我|找一下|查一下|找找|当时|目前|当初|后来|有无|有没有|是否有|有|人|中|里面|里|提到|提过|哪次|说过|说|的|记录|一下|[，,。？?\s])+")


def canonical(text):
    text=re.sub("没(?:有)?(?:按时|如期)?(?:发布|发版|上线)","延期发布",text)
    return WORD.sub(lambda m:ALIASES[m[0]],text.casefold())


def meaningful(text):
    return MENTION.sub("",text).rstrip("了的吗呀啊呢?？。，, ")


def strict_terms(text):
    text=re.sub(r"后来|当时|当初|决定|这一次|一下|做了什么|任务|待办|哪些事|哪些|什么|那个|这件事"," ",text)
    return [term for part in re.split(r"[的了在与和、给把向由去\s,，。?？]+",canonical(text))
            for term in ACTION_WORDS.split(part) if term]


def supports(content,terms):
    body=canonical(content)
    return all(word in body and not re.search(r"(?:不曾|没有|并未|取消了|并非|未曾|从未|无需|不再|未|不)"+re.escape(word),body)
               for word in terms)


def reasons(rows,fragment):
    """Do not combine an unrelated decision with the reason under discussion."""
    parts=ASK_REASON.split(fragment)
    wanted=meaningful("".join(parts)).strip("是的因")
    wanted=re.sub(r"该项目|这个项目|本项目|整个项目|怎么了|一开始|后来|上次|会不会|要不要|想要|才会|是因为|导致","",wanted)
    wanted=re.sub(r"^(?:会|要|决定|没能|当初|突然|被)+","",wanted)
    terms=strict_terms(wanted)
    selected=[r for r in rows if r["kind"] in ("原因","决定")]
    if not terms:return selected
    direct=[i for i,e in enumerate(selected) if supports(e["content"],terms)]
    if not direct:return []
    keep=set(direct)
    # A single nearby pair can be shown as context, never proof of causation.
    if len(selected)==2 and [r["kind"] for r in selected]==["原因","决定"]:
        a,b=selected
        start,end=(date.fromisoformat(r["day"]) for r in selected)
        places={r.get("extra",{}).get("place") for r in selected}-{None,""}
        if 0<=(end-start).days<=7 and len(places)<=1:
            keep.update((0,1))
    return [selected[i] for i in sorted(keep)]


ASSIGNMENT=re.compile(r"(?:^|[。，；;：:,\s])(?:改由|交给|由|请)?"
           r"([一-鿿A-Za-z·、]{2,64}?)"
           r"(?:共同|来|将|已)?(?:负责|接手|跟进|认领)([^。，；;：:,\n]*)")


def assignments(content):
    """Associate action and person in a single affirmative clause."""
    for match in ASSIGNMENT.finditer(content):
        people=re.split("和|与|、",match[1])
        if any(re.search(r"不|无需|取消|旁听|抄送|通知|并非|没有|从未|未曾|不再|拒绝|暂未",n) for n in people):
            continue
        yield people,match[2]


def specific(rows,fragment,order):
    """Return an explicit retrieval plan, or let the general date/role logic apply."""
    frag=meaningful(fragment)
    if ASK_REASON.search(frag):return "原因与决定",reasons(rows,frag)
    if MOVE_TO.search(frag) and re.search(r"改|迁|搬|挪|移|送|换",frag):
        obj=meaningful(MOVE_TO.sub("",frag))
        obj=re.sub(r"^把|^将|搬去|搬到|送回|转去|迁至|改到|改在|改去|挪到|迁到|移到|换到|后来"," ",obj)
        terms=strict_terms(obj)
        found=[r for r in rows if r["kind"] in ("决定","进展")
               and supports(r["content"],["搬迁",*terms])]
        return "地点调整",found
    if "谁" in frag and re.search("交给|交付|移交|递交",frag):
        terms=strict_terms(re.sub("是谁|谁|把|后来"," ",frag))
        return "交付记录",[r for r in rows if r["kind"]=="进展" and supports(r["content"],terms)]
    who=ASK_PERSON.search(frag)
    if who:
        obj=re.sub(r"^(?:来|在)?(?:负责|跟进|接手|认领)","",frag[who.end():]).lstrip("了的")
        terms=strict_terms(obj)
        return "按事项查负责人",[r for r in rows if r["kind"]=="待办"
                                  and any(supports(action,terms) for _,action in assignments(r["content"]))]
    if frag in ALIASES:
        return "同义检索 · "+frag,[r for r in rows if supports(r["content"],[ALIASES[frag]])]
    if order and re.fullmatch(r"(?:的|留下|了|记录|是|什么|内容|一条|笔记|资料|有|哪些|事情)*",frag):
        return "时间顺序",rows
    return None
