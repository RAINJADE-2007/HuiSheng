"""Source-specific experiments with user-chosen questions.

Answers are ephemeral. After deletion only counts and comparisons survive.
User-selected boundaries and scope checks are never removed in a projection.
"""
import re
if __package__:
    from .privacy import clean,guard,blocked
    from . import effects
else:
    from privacy import clean,guard,blocked
    import effects

SLOT={"名字":"称呼","称呼":"称呼","昵称":"称呼","目标":"目标","学习目标":"目标",
      "进展":"进展","近况":"进展","偏好":"偏好","习惯":"偏好","牵挂":"牵挂","担心的事":"牵挂"}
def temporary(text):
    """Only suppress, never relax a boundary. Quoted examples are not commands."""
    original=text
    picked=[]
    if m:=re.match(r"^本次不引用【([^】]+)】[。,.，](.+)$",text,re.S):
        words=m[1].split("、")
        if not words or not all(v in set(SLOT.values()) for v in words):return original,[]
        picked=list(dict.fromkeys(words))
        text=m[2].strip()
    if re.search(r"[「」“”\"'《》]|他说|她说|转述|假如|如果|例如|举例|翻译",text):return text,picked
    left=[]
    follow=False
    for segment in re.split(r"[,，。;；\n]|(?<=[?？!！])",text):
        segment=segment.strip().rstrip("!！")
        if not segment:continue
        prefix=r"(?:这次回答|这回答复|这一次|这句话|本次|这次|这回)"
        marker=r"(?:也|还|并且|同时)" if follow else r"(?!)"
        m=re.fullmatch(r"(?:"+prefix+"|"+marker+r")(?:请)?(?:先|暂时)?(?:别|不用再|不要|不)"
                       r"(?:叫我|提起|提|带上|用|看|参考|引用|说)(?:我的|我)?(.{1,38}?)(?:了|吧)?",segment)
        if m:
            names=re.split(r"以及|还有|和|与|及|或|、",m[1])
            names=[re.sub("^我的","",x.strip()) for x in names]
            if all(k in SLOT for k in names):
                for k in names:
                    if SLOT[k] not in picked:picked.append(SLOT[k])
                follow=True
                continue
        follow=False
        left.append(segment)
    return (("，".join(left) or "你好"),picked) if picked else (original,[])

def validate(demo,ref,items):
    if not isinstance(ref,str) or not ref:raise ValueError("请先选择本人的一条来源。")
    scope=demo.impact(5,ref)
    if "边界" in scope["kinds"]:raise PermissionError("不允许在试问中移除话题边界。")
    if not isinstance(items,list) or not 1<=len(items)<=4:raise ValueError("一次可核对一到四个问题。")
    batch=[]
    for item in items:
        if type(item)!=dict or set(item)!={"track","question"}:
            raise ValueError("这里只接受问题，不能夹带操作。")
        t=item["track"]
        if type(t)!=int or t not in (1,2,3,6) or t==1 and demo.novice:
            raise ValueError("请选择当前可用的本人场景。")
        q=guard(item["question"],140)
        if blocked(q,demo.boundaries()):raise PermissionError("请换成不涉及暂停话题的问法。")
        batch.append(dict(track=t,question=q,mode="local",action="show"))
    return batch

def state(report):
    return (report["answer"],effects.actions(report),tuple(r["ref"] for r in report["evidence"]))

def rehearse(demo,ref,items):
    questions=validate(demo,ref,items)
    tests=[]
    for req in questions:
        captured=[]
        left=demo.run(req,_capture=captured)
        right=demo.run(req,_snapshot=captured[0].excluding(ref))
        before,masked=state(left),state(right)
        if ref in masked[-1] or left["version"]!=right["version"]:raise ValueError("来源已变化，请重新核对。")
        tests.append((req,before,masked))
    return tests

def preview(tests):
    return [dict(track=req["track"],before=first[0],without=second[0],
            count=len(first[2]),remaining=len(second[2]),answer_changed=first[0]!=second[0],
            action_changed=first[1]!=second[1],references_changed=first[2]!=second[2])
            for req,first,second in tests]

def verify(demo,ref,tests):
    result=[]
    for i,(req,before,masked) in enumerate(tests,1):
        record=dict(track=req['track'],index=i,before=len(before[2]),verified=False,
                    matches_preview=False,source_absent=False)
        try:
            after=state(demo.run(req))
        except (ValueError,PermissionError,RuntimeError):
            # A previously selected anchor can become invalid after erasure.
            # Never report success for an unavailable replay.
            result.append(record)
            continue
        record.update(verified=True,after=len(after[2]),answer_changed=before[0]!=after[0],
                     action_changed=before[1]!=after[1],references_changed=before[2]!=after[2],
                     source_absent=ref not in after[2],matches_preview=masked==after)
        result.append(record)
    return result
