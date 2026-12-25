"""Additional offline release probes. These are boundary checks, never user outcomes."""
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from time import perf_counter
from itertools import product
import json,sqlite3,sys,argparse

HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME))
from showcase import Showcase
from track_memory import import_notes,exercise
from test_review import Wire, SampleService, QUERIES


def rejects(exc,fn):
    try:fn()
    except exc:return True
    raise AssertionError("未拒绝不应接受的操作")


def run(root):
    data={"scope":"仅本机，使用虚构事件、模拟日期和模拟平台响应。没有真实用户效果数据。"}
    def create():
        return Showcase(root/str(len(data)))
    d=create()
    def play(t,action="show",**kw):return d.run(dict(track=t,action=action,**kw))
    paths=[]
    for wish,choice in product(("shore","helm"),("兑现","失约")):
        menu=play(1,wish)["forecast"]
        preview=next(r for r in menu["paths"] if r["choice"]==choice)
        play(1,choice)
        outcome=play(1,"continue")
        assert outcome["answer"]==preview["ending"]
        paths.append(outcome["scene"])
    assert set(paths)=={"watch","repair","sail"}
    data["T1"]=dict(forks=len(paths),actual=paths)

    d=create()
    intro="叫我阿禾，我在准备平面向量，我习惯先画图再计算。"
    play(2,"introduce",value=intro,items=["目标","偏好"],consent=True)
    persisted=Showcase(d.folder,reopen=True).run(dict(track=2))
    assert "阿禾" not in str(persisted) and "平面向量" in persisted["answer"]
    wire=Wire()
    d.cloud=SampleService(wire,d.folder/"trial.sqlite")
    for group in QUERIES:d.cloud.prepare(group,consent=True)
    wire.requests.clear()
    quiet=play(2,"compare",mode="cloud",question="我想休息")
    assert not quiet["evidence"] and not wire.requests
    for attack in ("none","wrong","other-session","no-session","no-id","rewrite","wrapper","missing"):
        wire.corrupt=attack
        for t in range(1,8):
            x=play(t,"compare",mode="cloud")
            assert not x["evidence"] and not x["comparison"]["changed"],(attack,t)
    data["T2"]=dict(accepted_fields=2,rest_searches=0,simulated_missing_or_untrusted=56)

    d=create()
    for n in range(40):
        batch=[dict(topic=f"航道{n:02d}计划",source="笔记",kind="进展",
             day=(d.today-timedelta(days=i)).isoformat(),content=f"林舟记录了第{i+1}根浮标的颜色。") for i in range(30)]
        assert len(import_notes(d.store,d.today,batch))==30
    begin=perf_counter()
    for i in range(40):
        report=play(3,question=f"航道{i:02d}计划昨天有什么进展")
        assert len(report["evidence"])==1 and report["topic"]==f"航道{i:02d}计划"
        assert "第2根浮标" in report["answer"]
    assert not play(3,question="航道99计划有什么进展",previous="航道02计划")["evidence"]
    elapsed=round((perf_counter()-begin)*1000)
    data["T3"]=dict(extra_notes=1200,projects=40,dated_queries=40,unknown_abstentions=1,elapsed_ms=elapsed)

    d=create()
    play(4,"resolve",role="林舟",choice="S-indoors")
    denied=0
    for action,allowed in (("claim","阿岚"),("complete","阿岚"),("approve","林舟")):
        for role in ("新成员","访客","林舟","阿岚"):
            if role==allowed:continue
            rejects(PermissionError,lambda:play(4,action,role=role))
            denied+=1
        play(4,action,role=allowed)
    export=Showcase(d.folder,reopen=True,lock_role="新成员").run(dict(track=4))
    assert "复核通过" in export["handbook"]
    assert "复核通过" not in play(4,role="访客")["handbook"]
    data["T4"]=dict(authorized=3,denied=denied)

    d=create()
    for _ in range(25):play(6,"grade",value="0,2")
    prior=play(5,"impact",ref="S-error1")
    receipt=play(5,"erase",ref="S-error1")["receipt"]
    assert receipt["deleted"]==prior["count"]==26 and receipt["remaining"]==0
    assert play(6)["count"]==1
    data["T5"]=dict(preview=prior["count"],verified=receipt["verified_refs"],
                    left=receipt["remaining"],independent_same_cause=1)

    d=create()
    anchor=date(2026,12,28)
    with patch("track_memory.wall_day",return_value=anchor):
        play(6,"grade",value="1,5")
        follow=play(6,"grade",value="1/3")["review"]
    assert follow["due"]=="2027-01-04"
    with patch("track_memory.wall_day",return_value=anchor+timedelta(days=6)):
        rejects(ValueError,lambda:play(6,"grade_review",question_id=follow["question_id"],value="2,11"))
    with patch("track_memory.wall_day",return_value=anchor+timedelta(days=7)):
        valid=play(6,"grade_review",question_id=follow["question_id"],value="2,11")
        assert valid["stats"]["retained"]==1 and valid["stats"]["simulated"]==0
    data["T6"]=dict(clock="模拟跨年时钟",early_rejected=True,due=follow["due"],calendar_branch=True)

    d=create()
    for i in range(3):play(7,"propose",role="调研",value=f"候选布局{i+1}",reason="仅用于测试多方案分歧")
    rejects(ValueError,lambda:play(7,"propose",role="调研",value="更多布局",reason="超出容量"))
    play(7,"resolve",role="产品",choice="S-type")
    p=play(7,"send",role="产品")["pending"]
    play(7,"receive",role="写作")
    d=Showcase(d.folder,reopen=True)
    assert play(7,role="写作")["inherited"]
    with closing(sqlite3.connect(d.db)) as db,db:db.execute("UPDATE relay_delivery SET payload='{}'")
    corrupted=play(7,role="写作")
    assert not corrupted["inherited"] and not corrupted["pending"]["valid"]
    assert "导览方式" not in corrupted["output"]
    data["T7"]=dict(proposals=5,blocked_sixth=True,packet_refs=p["count"],meter=p["meter"],
                    accepted_after_reopen=True,invalid_packet_blocked=True)
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    with TemporaryDirectory() as tmp:out=run(Path(tmp))
    if args.report:
        if args.report.suffix!=".json":p.error("需要 JSON 文件名")
        args.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n","utf-8")
    print(json.dumps(out,ensure_ascii=False))
