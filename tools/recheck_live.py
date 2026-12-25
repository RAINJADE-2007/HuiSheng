"""Re-read a previously submitted synthetic event only. NO Add.
Use the same private test archive, never a copy inside a submitted package.
An explicitly requested detach revokes local test access only.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from argparse import ArgumentParser
import json
from browser_check import Walk,serve,chromium,sync_playwright
from record_demo import FILES,SampleService,MemoraX,default_receipts
from record_twenty import Take
from cloud_moments import find,GROUPS

def run(a):
    api=MemoraX(configured=a.configured_key,timeout=25)
    group=GROUPS[a.track]
    if not a.save.is_dir():raise ValueError("请选择原有的私有演练目录。")
    report=dict(mode="MemoraX",at=datetime.now(timezone.utc).isoformat(),track=a.track,
                synthetic=True,measurements=[],submitted_by_this_run=False,cloud_delete_verified=False,detached=False)
    FILES["/capture.css"]=("../tools/capture.css","text/css")
    errors=[]
    with TemporaryDirectory() as tmp,sync_playwright() as pw,serve(Path(tmp),save=a.save,
                   cloud=SampleService(api,default_receipts()),allow_trial=True) as server:
        info=find(server.demo.db,group)
        if not info or info["state"]!="ready":
            raise ValueError("本工具只复查已处理的现场记录，不会发起新的写入。")
        report["add_task_state"]=info["state"]
        b=chromium(pw)
        context=b.new_context(viewport=dict(width=1440,height=738),device_scale_factor=4/3,locale='zh-CN')
        try:
            w=Walk(b,server,errors,shared=context)
            f=Take(w,a.frames,True)
            def read(where):
                r=w.send(f.move(where))
                trace=r["trace"]
                record=next(v for v in trace["remote"] if v["group"]==group+"-live")
                match=group in trace["live"]
                cited=any(x["ref"]==info["ref"] for x in r["evidence"])
                assert not cited or match
                assert match==bool(record["sources"]) and match!=trace["pending_live"]
                report["measurements"].append(dict(original_verified=match,cited=cited,
                    original_citations=len(r["evidence"])-int(cited),duration_ms=trace["duration"],
                    active_record={k:record[k] for k in ("sources","matched","rejected","ms")}))
                return r
            try:
                f.say("T"+str(a.track)+" · 复核","重开刚才的试验档案。这里只读回执和资料，不再次写入。")
                r=read(w.el('#nav [data-t="'+str(a.track)+'"]'))
                if a.track==4:r=read("林舟")
                report["reopened"]=True
                if r["trace"]["pending_live"]:
                    w.see("当前结果不引用它","#message")
                    f.say("保留缺口","平台写入任务已经处理完成。这次检索仍没有返回能通过核对的新增原文。")
                    f.focus("#message")
                    f.pause(3.7)
                    r=read("只重读，不重发")
                else:
                    f.say("重新取回","平台返回了可以核对的原文。现在验证同题空检索。")
                    r=read(w.el("#reload"))
                h=report["measurements"][-1]
                report["verified"]=h["original_verified"] and h["cited"]
                f.focus("#trace")
                f.say("核对出处","已找回并引用本次新增。检查引用归属和出处。" if report["verified"] else
                      "这里只展示已通过核对的原有出处。没有从本机补造刚才那条新增记录。")
                f.pause(3.5)
                checked=read(w.el("#compare"))
                assert checked['comparison']['without_hits']==0
                report["verified"]=report["verified"] and report["measurements"][-1]['cited']
                report["without_hits"]=0
                f.say("分开判定","空检索时引用归零。原有资料有用和新增记录成功读回，是两项不同的检验。")
                f.focus("#result .comparison")
                f.pause(3.2)
                if a.detach_test:
                    assert w.send(f.move("管理现场记忆"),route="/moment")["state"]=="ready"
                    f.say("本机撤权","撤回本次虚构样本的本机使用权。无法据此确认云端已删除。")
                    f.press("撤回本机使用权",False)
                    f.pause(1.9)
                    outcome=w.send(f.move("仅撤回本机"),route="/moment")
                    assert outcome["state"]=="detached" and not outcome['cloud_deleted']
                    back=w.send(f.move("复查主场景"))
                    assert not back["trace"]["pending_live"] and group not in back["trace"]["live"]
                    assert find(server.demo.db,group)["uid"] is None
                    report["detached"]=True
                    f.pause(2)
            finally:
                if a.frames and len(f.frames)>=20:f.close()
            assert api.calls["add"]==0 and not errors
            report.update(calls=api.calls,steps=w.steps)
        finally:context.close();b.close()
    return report

if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--track",type=int,choices=[3,4,6],required=True)
    p.add_argument("--configured-key",action='store_true')
    p.add_argument("--save",type=Path,required=True)
    p.add_argument("--frames",type=Path)
    p.add_argument("--report",type=Path)
    p.add_argument("--detach-test",action='store_true',help="同时撤回本机使用权，仅限本人此次虚构测试。")
    a=p.parse_args()
    if a.report and a.report.exists():p.error("请选择新报告文件。")
    data=run(a)
    if a.report:a.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps(data))
