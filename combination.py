"""Bounded, read-only joint removal on the current viewer's evidence.

The test enumerates nonempty subsets of *selected, visible* references. It does
not claim that the list is complete outside this query or establish causality.
Only anonymous counts are put into export. No text or IDs in that object.
"""
from itertools import combinations
import re
import unicodedata
if __package__:
    from . import effects
else:
    import effects

LIMIT=5
AXIS=("剧情与分工","目标与安排","返回事实","裁决与分工","可用画像项","练习与复测","交接进度与交付")

def text_key(r):
    # Never fold punctuation in a number, a date or a negation.
    return (r.get("topic"),r.get("kind"),unicodedata.normalize("NFC",r.get("content","")).strip())

def solution(d):
    """A conservative, scene-specific outcome, separate from counts and wording."""
    t=d["track"]
    ev=d["evidence"]
    acts=effects.actions(d)
    short=d["headline"]
    if t==1:
        f=d.get("fog",{})
        outcome=(acts, (f.get("offer") or {}).get("signal"))
        short=f.get("route") or f.get("pledge") or short
    elif t==2:
        focus=tuple((r["kind"],r["content"]) for r in ev if r["kind"]!="称呼")
        outcome=(acts,focus)
        lesson=d.get("next_lesson") or {}
        short=lesson.get("topic") or lesson.get("entry") or short
    elif t==3:
        identify=bool(re.search(r"谁|作者|署名|哪天|什么时候|日期|脉络",d["question"]))
        facts=set()
        for r in ev:
            extra=r.get("extra") or {}
            extra_key=(r.get("author"),extra.get("speaker"),extra.get("tag"),r.get("day")) if identify else ()
            facts.add((text_key(r),extra_key))
        outcome=(d.get("topic"),facts,(d.get("thread") or {}).get('state'))
        short=f"{len(facts)} 组事实 · {len(ev)} 条出处"
    elif t==4:
        job=d.get("work") or {}
        answer=d.get("inquiry") or {}
        outcome=(d.get("state"),d.get("decision"),job.get("state"),job.get("owner"),d.get("assignments"),
                 answer.get("text"),answer.get("line"),tuple(answer.get("refs",())))
        short=d.get("decision") or short
        if job.get("state"):short+=" · "+job["state"]
    elif t==5:
        outcome=acts
        short=str(len(d.get("editable",())))+" 项可用画像"
    elif t==6:
        def question(key):
            part=d.get(key) or {}
            task=part.get("task") or part
            return (task.get("exercise"),part.get("focus"),part.get("due"),part.get("retest"),
                    part.get("done"),part.get("hint"),task.get("skills"))
        plan=d.get("learning") or {}
        delay=(d.get("fraction") or {}).get("delay") or {}
        outcome=(d.get("cause"),d.get("exercise"),question("fraction"),question("diagnostic"),
                question("quiz"),question("short_task"),question("review"),(d.get("study") or {}).get("style"),
                plan.get("next"),plan.get("due"),plan.get("fraction_due"),plan.get("returns"),delay.get("status"),delay.get("exercise"))
        short=d.get("cause") or question("fraction")[0] or question("diagnostic")[0] or short
    else:
        outcome=acts
        short=(d.get("network") or {}).get("next") or short
    return outcome,str(short)[:76]

def validate(view,refs):
    if view.mode=="empty":raise PermissionError("空实现没有可试验的引用。")
    if (not isinstance(refs,list) or not 1<=len(refs)<=LIMIT or
        any(not isinstance(r,str) or not r or len(r)>80 for r in refs) or len(set(refs))!=len(refs)):
        raise ValueError("请选择一至五条不同的当前引用。")

def run(app,params,view):
    chosen=params.get("items")
    validate(view,chosen)
    request={k:v for k,v in params.items() if k in {"track","question","role","mode","anchor","previous"}}
    request["action"]="show"
    left=app.run(request,_snapshot=view)
    visible={r["ref"]:r for r in left["evidence"]}
    if not set(chosen)<=set(visible):
        raise PermissionError("当前身份或当前问题没有引用所选依据，请重新读取。")
    axis=AXIS[left["track"]-1]
    signature,base=solution(left)
    old_refs=tuple(visible)
    groups={}
    for i,ref in enumerate(chosen,1):
        groups.setdefault(text_key(visible[ref]),[]).append(i)
    repeated=[g for g in groups.values() if len(g)>1]
    trials=[]
    minimal=[]
    for n in range(1,len(chosen)+1):
        for offsets in combinations(range(len(chosen)),n):
            indices=[i+1 for i in offsets]
            refs={chosen[i] for i in offsets}
            right=app.run(request,_snapshot=view.excluding_many(refs))
            current=tuple(r["ref"] for r in right["evidence"])
            if (refs.intersection(current) or
                any(left[k]!=right[k] for k in ("date","version","question","track","role"))
                or any(refs.intersection(e["ref"] for e in s["evidence"]) for s in right.get("snapshots",()))):
                raise RuntimeError("并排结果的来源或身份不一致，已中止。")
            outcome,short=solution(right)
            changed=outcome!=signature
            essential=changed and not any(set(g).issubset(indices) for g in minimal)
            if essential:minimal.append(indices)
            gained=len(set(current)-set(old_refs))
            details=bool(effects.differences(left,right) or left["details"]!=right["details"]
                         or left["headline"]!=right["headline"] or left.get("stats")!=right.get("stats"))
            trials.append(dict(indices=indices,changed=changed,minimal=essential,summary=short,
                        absent=True,answer_changed=left["answer"]!=right["answer"],details_changed=details,
                        sources_changed=old_refs!=current,lost=len(set(old_refs)-set(current)),gained=gained,
                        hits=len(current),answer=right["answer"][:320],truncated=len(right["answer"])>320))
    changed=sum(r["changed"] for r in trials)
    joint=sum(len(x)>1 for x in minimal)
    portable=dict(track=left["track"],tested=len(trials),selected=len(chosen),changed=changed,
                  minimal=len(minimal),joint=joint,repeated=len(repeated),same_snapshot=True,
                  answer_changes=sum(r["answer_changed"] for r in trials),
                  source_changes=sum(r["sources_changed"] for r in trials))
    return dict(version=left["version"],role=left["role"],same_snapshot=True,track=left["track"],
                axis=axis,baseline=base,selected=len(chosen),minimal=minimal,repeated=repeated,
                retrievals=len(left["trace"]["remote"]),trials=trials,export=portable)
