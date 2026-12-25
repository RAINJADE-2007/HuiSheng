"""Compare visible actions and deliverables separately from narrative changes.

Only projections of *the current viewer's* results are compared in memory. Do not
put their values, original questions, personal names or source IDs in the export.
"""
import re


def style_for(preference):
    if not preference:return "unspecified"
    if re.search("不看|不需要|最后|不要|不给|独立|先自己",preference):return "independent"
    if re.search("图|画|可视化",preference):return "figure"
    if re.search("提示|引导|先讲|例子|示范",preference):return "hint"
    return "independent"


def actions(d):
    t=d["track"]
    if t==1:
        side=d.get("expedition") or {}
        return {"剧情":d.get("scene"),"雾夜职责":tuple((d.get("fog") or {}).get(k) for k in ("pledge","stage","route","partner","reply")),"同行":d.get("continued"),
              "航线":tuple((p["choice"],p["scene"]) for p in (d.get("forecast") or {}).get("paths",[])),
              "支线":tuple(side.get(k) for k in ("stage","receipt","ending","reward"))}
    if t==2:
        appointment=d.get("appointment") or {}
        return {"练习入口":d.get("next_lesson"),"安排":(appointment.get("plan"),appointment.get("date"))}
    if t==3:
        return {"项目":d.get("topic"),"检索结论":tuple((e.get("kind"),e.get("content"),e.get("day"))
                  for e in d.get("evidence",[]))}
    if t==4:
        return {"裁决":d.get("decision"),"状态":d.get("state"),"分工":d.get("assignments"),
                "交接手册":d.get("handbook"),"追问出处":tuple((d.get("inquiry") or {}).get("refs",()))}
    if t==5:
        return {"可管理的画像":tuple((e["slot"],e["value"],e["muted"]) for e in d.get("editable",[]))}
    if t==6:
        task=d.get("short_task") or {}
        review=d.get("review") or {}
        return {"当前错因":d.get("cause"),"练习题":d.get("exercise"),"目标练习":task.get("exercise"),
                "提示方式":(d.get("study") or {}).get("style"),"复测":(review.get("cause"),review.get("due")),
                "分步复盘":d.get("diagnostic"),"分数阶梯":d.get("fraction"),"变式自测":d.get("quiz"),"复测建议":(d.get("learning") or {}).get("next"),
                "隔日预约":(d.get("learning") or {}).get("fraction_due"),
                "隔日回看":(d.get("learning") or {}).get("returns",[])}
    return {"状态":d.get("state"),"裁决":d.get("decision"),"交接产物":d.get("output"),
            "验收":d.get("inherited"),"待办":tuple(value for label,value in d.get("details",[])
                                                  if label in ("未决事项","待办")),
            "任务进度":(d.get("network") or {}).get("next"),
            "项目交付":d.get("answer") if (d.get("network") or {}).get("turns") else None}


def differences(left,right):
    a,b=actions(left),actions(right)
    return [label for label,value in a.items() if b.get(label)!=value]


def summary(active,measurements):
    missing=any(r["sources"]==0 for r in active["trace"]["remote"])
    pair=active["comparison"]
    hits=len(active["evidence"])
    counts={k:0 for k in ("task","wording","unchanged")}
    for x in measurements:
        key="task" if x["action_changed"] else "wording" if x["answer_changed"] else "unchanged"
        counts[key]+=1
    state=("未取得依据" if not hits else "来源不全" if missing else
           "已见差异" if pair["changed"] or pair["task_changed"] else "回答一致")
    complete=bool(hits and not missing and len(measurements)==hits and counts["task"] and pair["task_changed"])
    return dict(state=state,hits=hits,without_hits=pair["without_hits"],duration=active["trace"]["duration"],
                role=active["role"],complete=complete,task_changed=pair["task_changed"],
                text_changed=pair["changed"],**counts)
