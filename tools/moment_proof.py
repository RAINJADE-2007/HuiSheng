"""End-to-end trial of a single synthetic goal. Offline by default. Do not distribute the save."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import argparse,json

from browser_check import Walk,serve,chromium,sync_playwright,expect,Wire,QUERIES
from record_demo import Film,FILES,SampleService,MemoraX,default_receipts
from cloud_moments import find

def scenario(w,server,f=None):
    def say(ch,msg):
        if f:f.say(ch,msg)
    def rest(sec=2.1):
        if f:f.pause(sec)
    def send(item,route="/demo"):
        if f:f.move(item)
        return w.send(item,route=route)
    def event(item):
        return send(item,"/moment")
    def focus(css):
        if f:
            w.el(css).first.evaluate("n=>n.scrollIntoView({block:'center',behavior:'smooth'})")
            f.pause(.6)

    check={"initial":False,"accepted":False,"ready":False,"reopened":False,"no_goal_in_local_db":False,
           "active_citations":0,"without_citations":0,"goal_changed":False,"practice":False,"editable":False,
           "local_withdrawal":False,"old_goal_returned":None,"exercise_after_withdrawal":None,"cloud_deletion_verified":False}
    w.see("换元积分",".current")
    w.sources(3)
    check["initial"]=True
    say("洄声 · T2","小满上次想学换元积分。今天换一个目标，学习建议会跟着变吗？")
    rest(4.1)
    assert event("管理现场记忆")["state"]=="new"
    w.field("现场虚构样本").select_option("平面向量")
    say("知情选择","选择虚构目标“平面向量”。本场只发送下一页预览的原文。")
    rest()
    draft=event("预览发送原文")
    assert "平面向量" in draft["text"]
    expect(w.button("确认写入 MemoraX")).to_be_disabled()
    rest(2.5)
    agreement=w.el("#panelBody input[type=checkbox]")
    if f:f.move(agreement)
    agreement.check()
    say("单次写入","同意后发送一次。先等平台受理，再查处理状态。")
    response=event("确认写入 MemoraX")
    assert response["state"]=="accepted"
    check["accepted"]=True
    rest(1.1)
    for _ in range(25):
        response=event("检查写入状态")
        if response["state"]=="ready":break
        assert response.get("waiting")
        w.page.wait_for_timeout(1700)
    assert response["state"]=="ready"
    check["ready"]=True
    say("重新检索","受理后仍要读回原文。现场卡片在本机只存核对所需的凭据。")
    rest(1.6)
    d=send("重读主场景")
    for _ in range(6):
        if "平面向量" in d["answer"]:break
        w.page.wait_for_timeout(1800)
        d=send(w.el("#reload"))
    assert "平面向量" in d["answer"] and "换元积分" not in d["answer"] and "student" in d["trace"]["live"]
    w.see("平面向量",".current")
    focus(".current")
    rest(2.2)
    say("重开会话","再打开本机数据库，重新检索。第 30 天的目标仍是平面向量。")
    d=send(w.el("#reload"))
    assert "平面向量" in d["answer"] and "student" in d["trace"]["live"]
    check["reopened"]=True
    check["no_goal_in_local_db"]="平面向量".encode() not in server.demo.db.read_bytes()
    assert check["no_goal_in_local_db"]
    focus(".current")
    rest(1.6)
    say("同题对照","同一个问题，替换检索结果为空。再看目标和解题习惯还在不在。")
    d=send(w.el("#compare"))
    c=d["comparison"]
    assert c["same_version"] and c["changed"] and c["without_hits"]==0 and "平面向量" not in c["without"]
    check.update(active_citations=len(d["evidence"]),without_citations=c["without_hits"],goal_changed=True)
    focus("#result .comparison")
    rest(3)
    say("T6 · 随目标出题","从当前目标直接进入练习，这次给小满出一道向量题。")
    d=send("按目标练一道")
    assert d["short_task"]["topic"]=="平面向量"
    check["practice"]=True
    focus("#result")
    rest(3)
    say("T5 · 谁能使用","画像里也能查到这条目标。撤回只影响本机使用权，云端副本可能保留。")
    d=send(w.el('#nav [data-t="5"]'))
    assert next(e for e in d["editable"] if e["slot"]=="目标")["value"]=="平面向量"
    check["editable"]=True
    focus(".ledger")
    rest(1.95)
    assert event("管理现场记忆")["state"]=="ready"
    rest(1.2)
    w.click("撤回本机使用权")
    rest(2)
    detached=event("仅撤回本机")
    assert detached["state"]=="detached" and not detached["cloud_deleted"]
    assert find(server.demo.db,"student")["uid"] is None
    say("撤回后复查","先看画像，再回到同一个问题。旧目标也不应自动恢复。")
    rest(1.3)
    d=send("复查主场景")
    assert not any(e["slot"]=="目标" for e in d["editable"])
    check["local_withdrawal"]=True
    rest(1.3)
    d=send(w.el('#nav [data-t="2"]'))
    check["old_goal_returned"]="换元积分" in d["answer"]
    assert not check["old_goal_returned"] and "平面向量" not in d["answer"] and not d["can_practice"]
    focus(".current")
    rest(3.2)
    # The link to this action must also fail closed if requested directly.
    d=server.execute("/demo",dict(track=6,mode="cloud",question="按当前目标练习",action="show"))
    check["exercise_after_withdrawal"]="short_task" in d
    assert not check["exercise_after_withdrawal"]
    return check

def run(root,browser,errors,*,save=None,frames=None,live=False,configured=False,width=1440):
    if live:
        if not save:raise ValueError("请指定新建的本机演练目录，以便中断后核查回执。")
        api=MemoraX(configured=configured,timeout=25)
        cloud=SampleService(api,default_receipts())
        if any(s!="ready" for s in cloud.status().values()):raise RuntimeError("请先核对预置样本。")
    else:
        api=Wire()
        cloud=SampleService(api,root/"wire.sqlite")
        for group in QUERIES:cloud.prepare(group,consent=True)
        api.requests.clear()
    with serve(root,save=save,cloud=cloud,allow_trial=True) as server:
        if find(server.demo.db,"student"):raise ValueError("这次演练已有现场记录，不会再次写入。")
        if frames:
            frames.mkdir(exist_ok=False,parents=True)
            FILES["/capture.css"]=("../tools/capture.css","text/css")
        context=browser.new_context(viewport=dict(width=width,height=738 if frames else 852),
                       device_scale_factor=4/3 if frames else 1,locale="zh-CN",reduced_motion="no-preference" if frames else "reduce")
        try:
            w=Walk(browser,server,errors,shared=context)
            film=Film(frames,w,live) if frames else None
            try:out=scenario(w,server,film)
            except Exception:
                if frames:w.page.screenshot(path=frames/"failure.png",full_page=True)
                raise
            finally:
                if film and len(film.frames)>=20:film.close()
            assert w.page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert not errors,errors
            counts=api.calls if live else {k:sum((r.startswith("add/status/") if k=="status" else r==k) for r,_ in api.requests)
                                             for k in ("search","add","status")}
            assert counts["add"]==1 and counts["status"]>0 and counts["search"]>=7
            return dict(utc=datetime.now(timezone.utc).isoformat(),mode="MemoraX" if live else "simulated transport",
                        synthetic=True,calls=counts,steps=w.steps,width=width,**out)
        finally:context.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--publish-one-synthetic",action="store_true",help="写入一条虚构目标，可能消耗配额，云端副本可能保留")
    p.add_argument("--save",type=Path)
    p.add_argument("--frames",type=Path)
    p.add_argument("--report",type=Path)
    p.add_argument("--configured-key",action="store_true")
    a=p.parse_args()
    if a.publish_one_synthetic and (not a.save or not a.save.is_absolute()):p.error("在线核验需要独立的本地绝对路径 --save")
    if a.report and a.report.exists():p.error("请选择未使用的统计报告文件名。")
    with TemporaryDirectory() as root,sync_playwright() as pw:
        b=chromium(pw)
        try:r=run(Path(root),b,[],frames=a.frames,live=a.publish_one_synthetic,save=a.save,configured=a.configured_key)
        finally:b.close()
    content=json.dumps(r,ensure_ascii=False,indent=2)
    if a.report:a.report.write_text(content+"\n","utf-8")
    print(content)

if __name__=="__main__":main()
