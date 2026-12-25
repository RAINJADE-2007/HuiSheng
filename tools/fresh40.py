"""T3, T4 and T6. Default is a local wire double.
With --write-three-synthetic, use the product preview, send at most one fixed
sample per selected group and persist intent before transmission. Never repeat
an uncertain Add. Only aggregate counts / fixed choices are written to --report.
Keep --save private and outside the project. Cloud deletion is not requested.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from argparse import ArgumentParser
from hashlib import sha256
import json
from browser_check import Walk,serve,chromium,sync_playwright,expect,Wire,QUERIES,HOME
from record_demo import FILES,SampleService,MemoraX,default_receipts
from record_twenty import Take
from cloud_moments import find,GROUPS,parse

CASES={3:("复测通过","潮汐计划要等港区复测。现在从此前三条记录开始，补一条新的复测结果。"),
       4:("雨棚复核","换到林舟席位。新增一条迎新日的教训，核对新成员和访客能看到什么。"),
       6:("遗漏常数因子","现在最常见的卡点是积分端点。再记一次系数错误，下一题会换吗？")}

def ensure(r,t,target):
    hit=[x for x in r["evidence"] if x["ref"].startswith("M-")]
    assert len(hit)==1 and hit[0]["origin"]=="MemoraX · 现场写入" and hit[0]["content"]==target
    assert GROUPS[t] in r['trace']['live']
    if t==3:assert target in r['answer']
    elif t==4:assert target in r['handbook']
    elif t==6:assert r["cause"]=="遗漏常数因子"

def trial(w,s,f,t):
    choice,intro=CASES[t]
    def hit(key,path="/demo"):
        return w.send(f.move(key),route=path)
    def moment(key):return hit(key,"/moment")
    f.say("T"+str(t)+" · 新增",intro)
    initial=hit(w.el('#nav [data-t="'+str(t)+'"]'))
    if t==4:initial=hit("林舟")
    if not initial["evidence"] or any(r['origin']!='MemoraX' for r in initial['evidence']):
        raise RuntimeError("预置检索结果缺失，未开始新写入。")
    if t==6:assert initial['cause']=="忘记换上下限"
    f.focus("#result")
    f.pause(2.8)
    assert moment("管理现场记忆")["state"]=="new"
    f.move(w.field("现场虚构样本")).select_option(choice)
    f.say("仅用虚构","只发预览中的一条合成记录。自由输入和其他本机资料不会随它上传。")
    draft=moment("预览发送原文")
    label,target=parse(draft['text'],GROUPS[t])
    assert label==choice and len(draft['text'])<105
    expect(w.button("确认写入 MemoraX")).to_be_disabled()
    f.pause(2.5)
    f.move(w.el('#panelBody input[type="checkbox"]')).check()
    status=moment("确认写入 MemoraX")
    assert status["state"]=="accepted"
    f.say("核对状态","受理后还要等处理完成，再重新取回原文。这里只发一次。")
    for n in range(30):
        status=moment("检查写入状态")
        if status["state"]=="ready":break
        assert status["waiting"]
        w.page.wait_for_timeout(1700)
    assert status["state"]=="ready"
    f.pause(1.5)
    first=hit("重读主场景")
    for _ in range(4):
        if GROUPS[t] in first["trace"]["live"]:break
        w.page.wait_for_timeout(1900)
        first=hit(w.el("#reload"))
    ensure(first,t,target)
    f.say("读回原文",{3:"复测结论出现在时间线上。展开来源，检查是谁、在何时说的。",
                    4:"新记录出现在交接手册里。只有核对通过的远端原文能够进入本次回答。",
                    6:"两种卡点次数相同，最近一次落在微分系数。练习从端点改到系数。"}[t])
    f.focus("#trace")
    j=next(i for i,v in enumerate(first["evidence"]) if v["ref"].startswith("M-"))
    f.press(w.el("#trace .evidence summary").nth(j),False)
    f.pause(2.8)
    f.say("跨会话","重新打开本机数据库。原文仍要向平台取回，未在本机数据库保存新原文。")
    reloaded=hit(w.el("#reload"))
    ensure(reloaded,t,target)
    assert target.encode() not in s.demo.db.read_bytes()
    if t==4:
        f.say("席位差异","新成员可接手雨棚复核提醒。切到访客，同一活动只显示公开通知。")
        newcomer=hit("新成员")
        ensure(newcomer,t,target)
        f.focus("#result")
        f.pause(2)
        guest=hit("访客")
        assert target not in str(guest) and "雨棚" not in w.export("导出交接单")
        f.focus("#result")
        f.pause(2)
        hit("林舟")
    f.say("同题空检索","用同一问题和同一身份，只让检索返回空。对照页不应带出刚才的内容。")
    compared=hit(w.el("#compare"))
    ensure(compared,t,target)
    pair=compared["comparison"]
    assert pair["same_version"] and pair["changed"] and pair["without_hits"]==0 and target not in pair["without"]
    f.focus("#result .comparison")
    f.pause(2.8)
    f.say("撤回使用权","现在撤销这条记录在本机的使用权。云端可能仍有副本。")
    assert moment("管理现场记忆")["state"]=="ready"
    f.press("撤回本机使用权",False)
    f.pause(1.4)
    out=moment("仅撤回本机")
    assert out["state"]=="detached" and out["cloud_deleted"] is False
    assert find(s.demo.db,GROUPS[t])["uid"] is None
    final=hit("复查主场景")
    assert target not in str(final) and GROUPS[t] not in final['trace']['live']
    if t==6:assert final['cause']==initial['cause'] and final['exercise']==initial['exercise']!=first['exercise']
    assert {x['ref'] for x in initial['evidence']}=={x['ref'] for x in final['evidence']}
    f.focus("#result")
    f.say("复查",{3:"复测通过这条新结论已撤回，原来的决定和待办仍在。",
                  4:"雨棚提醒不再进入手册，原有场地分歧保持不变。",
                  6:"回到原有的两次端点错误。只说明选题会改变，不能据此宣称学习效果。"}[t])
    f.pause(3.6)
    return dict(track=t,choice=choice,initial=len(initial["evidence"]),accepted=True,ready=True,
                exact_original=True,reopened=True,new_citation=len(first["evidence"]),
                empty_hits=pair["without_hits"],same_version=pair["same_version"],
                local_original_absent=True,local_detach=True,original_sources_back=True,
                changed_exercise=first["exercise"]!=initial["exercise"] if t==6 else None,
                guest_excluded=True if t==4 else None,cloud_delete_verified=False)

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--write-three-synthetic",action="store_true",help="确认使用当前项目，每个所选分组写入一条固定虚构样本。云端可能保留。")
    p.add_argument("--configured-key",action="store_true")
    p.add_argument("--save",type=Path)
    p.add_argument("--frames",type=Path)
    p.add_argument("--report",type=Path)
    p.add_argument("--tracks",nargs="+",type=int,choices=CASES,default=list(CASES))
    a=p.parse_args()
    live=a.write_three_synthetic
    if live and (not a.save or not a.save.is_absolute() or a.save.resolve().is_relative_to(HOME.parent)):
        p.error("联网请指定项目外的独立绝对存档路径。")
    if a.report and a.report.exists():p.error("请选择新的记录文件名。")
    FILES["/capture.css"]=("../tools/capture.css","text/css")
    errors=[]
    doc=dict(at=datetime.now(timezone.utc).isoformat(),mode="MemoraX" if live else "local simulation",
             synthetic=True,cloud_delete_verified=False,write_mode='default',checks=[],
             files={f:sha256((HOME/f).read_bytes()).hexdigest() for f in
                  ['cloud_moments.py','retrieval.py','t2_memory.py','showcase.py','tools/fresh40.py']})
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        base=Path(tmp)
        if live:
            api=MemoraX(configured=a.configured_key,timeout=25)
            service=SampleService(api,default_receipts())
            assert all(v=="ready" for v in service.status().values())
        else:
            api=Wire()
            service=SampleService(api,base/"wire.sqlite")
            for g in QUERIES:service.prepare(g,consent=True)
            api.requests.clear()
        browser=chromium(pw)
        try:
            with serve(base,save=a.save if live else None,cloud=service,allow_trial=True) as s:
                for t in dict.fromkeys(a.tracks):
                    if find(s.demo.db,GROUPS[t]):raise RuntimeError("该组已有保存标记，禁止重发。请核对存档。")
                    ctx=browser.new_context(viewport=dict(width=1440,height=738),device_scale_factor=4/3,
                         locale="zh-CN",reduced_motion="no-preference" if a.frames else "reduce")
                    try:
                        w=Walk(browser,s,errors,shared=ctx)
                        f=Take(w,a.frames/("live"+str(t)) if a.frames else None,live)
                        try:
                            check=trial(w,s,f,t)
                            assert not errors and not w.failed
                            doc['checks'].append(check|dict(steps=w.steps))
                            print("T",t,"PASS",check["initial"],check["new_citation"],flush=True)
                        finally:
                            if a.frames and len(f.frames)>=20:f.close()
                    finally:ctx.close()
                    doc['calls']=dict(api.calls) if live else {k:sum((r.startswith("add/status/") if k=="status" else r==k) for r,_ in api.requests)
                                             for k in ("search","add","status")}
                    assert doc['calls']['add']==len(doc['checks'])
                    if a.report:a.report.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        finally:browser.close()
    print(doc['mode'],doc['calls'])
if __name__=="__main__":main()
