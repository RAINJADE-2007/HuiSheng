"""Reproducible UI chapters. Default rehearsal is local only. --live-audit is read-only.
Use the opt-in earlier recordings, including the failed experiments, for the full film.
No new external write takes place in this tool.
"""
import argparse,os,json,shutil,re
from pathlib import Path
from datetime import datetime,timezone,date
from tempfile import TemporaryDirectory
from hashlib import sha256
from browser_check import Walk,serve,chromium,expect,sync_playwright
from record_twenty import scene,audit
from record_demo import HOME,render,FILES,SampleService,MemoraX,default_receipts
from delayed40 import calendar

def click(f,target):
    v=f.w.send(f.move(target))
    f.pause(.36)
    return v

def lesson(f):
    w=f.w
    f.say("T6 · 月历","换成独立本机档案。以下用脚本作答并模拟日期，未邀请真人试用。")
    with calendar(date(2024,2,26)):
        f.visit(6)
        f.press("分数阶梯")
        f.pause(1.7)
        f.say("思路不同","差值写对了，但左分子写了 8，应为 9。先核对等值改写。")
        for label,t in zip(("公分母","左分子","右分子","最终差值"),("12","8","2","7/12")):
            f.fill(label,t)
        f.press("核对分数")
        f.pause(3.2)
        f.say("本人确认","可以改判原因。只保留题号和步骤标签，作答数值留在这次核对中。")
        f.press("确认分数复盘")
        f.focus(w.button("对照选题依据"))
        f.pause(1.5)
        f.press("对照选题依据",False)
        f.say("选题依据","比较模拟群体的难度和个人作答。只作建议，学习者仍可保留原题。")
        q=click(f,"使用模拟汇总")
        assert q["used"]==1 and q["personalized"]
        f.focus(w.page.get_by_text("1 道个人记录",exact=False).first)
        f.pause(4.4)
        f.press("保留原题",False)
        f.say("约定回看","模拟 2 月 26 日。选择「只变了分母」，约好隔三天再看。")
        f.press("预约隔日回看",False)
        f.move(w.field("那时是怎么想的")).select_option("只变了分母")
        f.move(w.field("隔几天再看")).select_option("3 天")
        f.pause(1.7)
        d=click(f,"记下预约")['fraction']['delay']
        assert d['due']=="2024-02-29" and d["status"]=="等待"
        f.focus(w.button("撤回这次预约"))
        f.pause(2.8)
    with calendar(date(2024,3,2)):
        f.say("日期模拟","快进到 3 月 2 日。已过五天。把换分母的卡点变为反向填空。")
        r=click(f,w.el("#reload"))
        assert r["fraction"]["delay"]["status"]=="到期"
        f.focus(w.field("隔日回看答案"))
        f.pause(2.2)
        f.fill("隔日回看答案","8")
        f.press("核对这一步",False)
        f.pause(1.5)
        f.say("保留首答","先确认，再看解释。一次吻合只描述这一题。")
        assert click(f,"提交隔日首答")["fraction"]["delay"]["passed"]
        f.focus(w.button("再约一次"))
        f.pause(3.5)
        f.say("接着练习","月历把约定和实际间隔分开。私密回看不会计入对外分享的复盘次数。")
        m=click(f,"我的学习月历")['learning']
        assert m['returns'][0]['days']==5
        f.press(w.el(".returnHistory summary"),False)
        f.focus(".returnHistory")
        w.see("实际隔 5 天")
        f.pause(4.2)

def roots(f):
    w=f.w
    f.say("T3 · 寻找","本机资料。忘记项目名了，只记得「信」和「图」。系统会找到什么？")
    f.visit(3)
    f.press("循线找",False)
    f.fill("记得的线索","信 图")
    f.press("查找原文")
    f.focus("#result .box")
    w.see("散字相近")
    f.pause(2.2)
    f.say("先核原话","散字匹配只列候选。看时间、来源和完整原文，再判断是否找对了。")
    f.press(w.el("#trace summary").first,False)
    f.focus("#trace details[open]")
    f.pause(3.2)
    f.press("返回项目提问")
    f.say("区分同名","两人都署名乔安。导入前，用文件里的作者代号区分身份。")
    f.press("按文件预览",False)
    f.press("试试同名作者",False)
    f.pause(2.2)
    f.press("只预览，不保存")
    f.pause(2.6)
    f.press("确认导入本机")
    f.say("两种说法","勾选两组署名并看原行。只有本次查询用这组选择，档案没有合并。")
    f.press("核对署名")
    f.fill("筛选署名","舟")
    for tag in ("舟一","舟二"):
        f.press(w.el(".identityChoice").filter(has_text=tag),False)
    r=click(f,"并看原文")
    assert len(r['evidence'])==3
    f.focus("#trace")
    f.pause(3)
    f.say("逐行追溯","打开署名和时刻。两份近似记录不能直接当作同一个人的决定。")
    f.press(w.el("#trace .evidence summary").first,False)
    f.focus("#trace details[open]")
    f.pause(3.8)
    f.say("核对出处","再导入三所学校公开资料的人工转述。逐条匹配成功后才显示原文链接。")
    f.press("按文件预览",False)
    f.press("三校迎新转述")
    f.pause(1.4)
    f.press("只预览，不保存")
    f.pause(1.6)
    got=click(f,"确认导入本机")
    assert len(got["evidence"])==3 and all(t.get('citation') for t in got["evidence"])
    f.press(w.el("#trace summary").first,False)
    f.focus("#trace details[open]")
    f.pause(3.6)

def club(f):
    w=f.w
    f.say("T4 · 交接","另开独立本机场次。先解决广场与报告厅的分歧，再处理群里传来的变化。")
    f.visit(4)
    f.press("林舟")
    f.focus(".offers")
    f.pause(2.1)
    f.press("确认图书馆报告厅")
    f.pause(1.7)
    f.say("换到阿岚","群里有一条换场地的消息，写在「待办」里。只把这条虚构消息送审。")
    f.press("阿岚")
    f.press("整理工作消息",False)
    f.fill("工作消息","今天 09:30 易溪: 待办：本届迎新改为露天广场。")
    f.press("预检工作消息")
    f.pause(1.6)
    f.press("已获授权，仅送审第 1 行")
    f.say("冲突拦截","负责人也不能把这条当作附注收录。必须回到提案里重新裁决。")
    r=click(f,"林舟")
    assert r["conflicting_clips"] and "本届迎新改为" not in r["handbook"]
    f.focus(w.button('不收录并删除'))
    f.pause(4)
    f.press("不收录并删除")
    f.say("同日异地","负责人按份确认公开材料。两校同日发通知，不能混成一条报到安排。")
    for org in ("华南理工大学","东莞理工学院"):
        f.press("看校方公开案例")
        f.move(w.field("公开案例单位")).select_option(org)
        f.move(w.el('#panelBody input[type="checkbox"]')).check()
        f.pause(2)
        f.press("收录这一条")
    f.say("交给新人","以新成员身份问 2023 年 8 月 31 日的安排。两校通知并列，分开引用。")
    f.press("新成员")
    f.press("问交接记录",False)
    f.fill("交接问题","2023年8月31日的安排是谁定的？")
    same=click(f,"带出处回答")
    assert len(same["inquiry"]["refs"])==2
    f.focus("#result .box")
    f.pause(4.5)
    f.say("缩小范围","限定东莞理工学院，只保留对应的一份。转述可回到校方原网页。")
    f.press("问交接记录",False)
    one=click(f,"2023-08-31 · 东莞理工学院")
    assert "学硕" in one["answer"] and "华南理工" not in one["answer"]
    f.focus("#result .box")
    f.pause(2.7)
    idx=next(i for i,u in enumerate(one['evidence']) if u['ref']==one['inquiry']['refs'][0])
    f.press(w.el("#trace summary").nth(idx),False)
    f.focus("#trace details[open]")
    f.pause(2.6)
    f.say("访客范围","访客只看当前公开通知。刚才的往届交接资料和成员讨论不会随单导出。")
    f.press("访客")
    assert "学硕" not in w.export("导出交接单")
    w.absent("图书馆报告厅")
    f.focus("#result")
    f.pause(4.1)

def tower(f):
    w=f.w
    f.say("T1 · 雾夜","从同一存档出发。空手返航只好留港修船，送信时船又搁了浅。")
    f.visit(1)
    for label in ("答应送信","空手返航","一起修船","用补好的船桨赶潮"):f.press(label)
    f.focus(".tideCard")
    f.pause(2)
    f.say("说了谎","告诉她「送到了」。天亮后，回信与我的说法对不上。")
    f.press("说「送到了」")
    f.press("等到黎明，拆开回信")
    w.see("我该信谁")
    f.focus(".tideCard")
    f.pause(3.3)
    f.say("信任变化","道歉后，洄声邀请我守灯。把同一次鸣铃放进两种约定，结局会不同。")
    f.press("说明实情，向洄声致歉")
    f.focus(w.button("和洄声换班"))
    f.pause(2.6)
    f.press(w.page.get_by_text("一件事，两种约定 · 只预演",exact=True),False)
    f.press("都去鸣铃",False)
    w.see("重新约定")
    f.focus(w.button("都去鸣铃"))
    f.pause(3.6)
    f.say("先不承诺","「能换个岗吗」是一句询问。角色先复述，玩家可以纠正或先不答应。")
    f.fill("雾夜约定","能换个岗吗")
    assert not click(f,"请洄声先复述")["understood"]
    f.pause(3)
    f.press("先不答应",False)
    f.say("并肩值守","这次确认换班，再拉响铜铃。回到陪伴页，看看她怎么说。")
    f.press("和洄声换班")
    assert click(f,"拉响铜铃")["fog"]["route"]=="并肩值守"
    f.focus(w.button('回到陪伴页问起雾夜'))
    f.pause(2.6)
    f.press("回到陪伴页问起雾夜")
    w.see("换班",".dayCard.current")
    f.focus(".days")
    f.pause(3.6)

def profile(f):
    w=f.w
    f.say("T2 · 陪伴","同一句「我回来了」。看虚构的第 1、7、30 天，后来的进展是否改变回应。")
    f.press("我回来了")
    f.focus(".days")
    f.pause(4.5)
    f.say("只限这次","这次先别叫名字，也别用偏好。两个选择都只影响当前回答。")
    f.press("今天学什么")
    f.press("这次先不提",False)
    for name in ("称呼","偏好"):
        f.move(w.page.get_by_role("checkbox",name=name,exact=True)).check()
    f.pause(1.9)
    r=click(f,"按这次选择回答")
    assert all("小满" not in v["answer"] for v in r["snapshots"])
    f.focus(".days")
    f.pause(3.5)
    f.say("同题再问","下一次提问，称呼和习惯又出现了。现在试试真的撤回一项本机记忆。")
    f.press("今天学什么")
    w.see("先独立试一次",".dayCard.current")
    f.focus(".dayCard.current")
    f.pause(3.4)
    f.visit(5)
    f.say("T5 · 撤回","先拿掉学习目标，用两个自己的问题预演。一个问目标，一个问名字。")
    f.press("撤回目标")
    f.press("用自己的问题核对",False)
    f.fill("第 1 问","今天的目标是什么，先练哪一题")
    f.press("再加一问",False)
    f.fill("第 2 问","我叫什么名字")
    planned=click(f,"只预演，不撤回")
    assert [r["answer_changed"] for r in planned["trials"]]==[True,False]
    f.say("哪些会变","第一问失去了选题依据，第二问还能答出称呼。确认后再重开档案复查。")
    f.pause(4.4)
    out=click(f,"确认撤回并重问")
    assert all(c["matches_preview"] and c["source_absent"] for c in out["receipt"]["custom"])
    f.say("本机复查","两问都与预演一致。外发统计不含原问题和旧值。这里只验证本机。")
    w.see("2 / 2 与预演一致")
    f.focus(".receipt")
    f.pause(4.2)

def workers(f):
    w=f.w
    f.say("T7 · 接力","展厅不方便外放。共享裁决选大字，交给调研、产品、写作三个规则进程。")
    f.visit(7)
    f.press("确认大字优先")
    f.press("独立进程接力")
    forecast=click(f,"进入产品站设置连续执行")["network"]["estimate"]
    assert len(forecast["steps"])==3
    f.pause(1.8)
    f.say("少一字节","精简版只传岗位需要的内容。预算比三站输入总量少一个字节会怎样？")
    f.press(w.page.get_by_text("按预算连续执行",exact=True),False)
    f.press("少一字节",False)
    f.focus(w.button("按精简预算接力"))
    f.pause(3)
    a=click(f,"按精简预算接力")["network"]
    assert a['turns']==2
    f.say("断点续交","调研和产品已完成。进度留在本机，现在只补给最后一站。")
    f.focus("#message")
    f.pause(2.7)
    f.press(w.page.get_by_text("按预算连续执行",exact=True),False)
    f.press("刚好够精简版",False)
    f.focus(w.button("按精简预算接力"))
    f.pause(2.4)
    r=click(f,"按精简预算接力")["network"]
    assert sum(x['input'] for x in r['runs'])==forecast['lean'] and r['turns']==3
    f.say("逐句核对","接手时说明继承的方案、理由和待办。可以按草稿里的每项结论复查来源。")
    f.focus(w.button("导出说明草稿"))
    f.pause(4.6)
    f.say("传了多少","实际收发统计包含已完成各站的输入和输出。未计外部网络或模型费用。")
    f.focus(w.button("导出收发统计"))
    f.pause(4)

def combined(f):
    w=f.w
    f.say("T6 · 组合","本机虚构样本。把当前引用逐条、成组拿掉，观察下一题为什么改变。")
    f.visit(6)
    f.press("组合核对",False)
    f.pause(2.6)
    lab=click(f,"检查全部组合")
    assert lab["export"]["tested"]==3
    f.say("可替代吗","有的记录被拿掉，仍有同类依据支持原判断。每次试验都用同一份读取结果。")
    f.press(w.el(".cutTrial summary").last,False)
    f.focus(w.el(".cutTrial summary").last)
    f.pause(4.3)
    f.say("不改原件","对照只改变本次看到的依据。导出仅有统计，不含原文和编号。")
    assert json.loads(w.export("导出组合统计"))==lab["export"]
    f.pause(1.6)
    f.press("完成",False)
    f.focus("#trace")
    f.pause(3.4)

ORDER=("lesson","roots","club","tower","profile","workers","combined","audit")
def capture(a):
    result=dict(time=datetime.now(timezone.utc).isoformat(),chapters=[],checks={},remote=None)
    FILES["/capture.css"]=("../tools/capture.css","text/css")
    if a.frames:a.frames.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        b=chromium(pw)
        result["browser"]=b.version
        errors=[]
        try:
            for name in a.chapters:
                cloud=SampleService(MemoraX(configured=a.configured_key,timeout=25),default_receipts()) if name=="audit" and a.live_audit else None
                with serve(Path(tmp),cloud=cloud) as s:
                    context=b.new_context(viewport=dict(width=1440,height=738),device_scale_factor=4/3,locale="zh-CN",
                                           reduced_motion="no-preference" if a.frames else "reduce")
                    try:
                        w=Walk(b,s,errors,shared=context)
                        with scene(w,name,a.frames,result["chapters"],bool(cloud)) as f:
                            value=globals()[name](f)
                            if value:result["observed"]=value
                        assert not errors and not w.failed
                        result["checks"][name]=dict(requests=w.steps,errors=len(errors))
                        if cloud:
                            result["remote"]=cloud.api.calls
                            assert cloud.api.calls['search']>=8 and cloud.api.calls['add']==0
                        if a.frames:
                            stamp=dict(at=result['time'],browser=b.version,name=name,live=bool(cloud),test=result["checks"][name])
                            if cloud:stamp.update(calls=result["remote"],observed=value)
                            (a.frames/name/"stage.json").write_text(json.dumps(stamp,ensure_ascii=False,indent=2)+"\n","utf8")
                    finally:context.close()
        finally:b.close()
    return result

def cards(out):
    """Original typeset title and outcome panels, distinct from captured UI."""
    theme="""<!DOCTYPE html><html lang=zh-CN><meta charset=utf-8><style>
    *{box-sizing:border-box}body{margin:0;background:#0d3342;color:#f6fbf6;font-family:"Microsoft YaHei";overflow:hidden}
    main{height:738px;background:radial-gradient(ellipse at right 64%,#226664 0%,transparent 52%),
      linear-gradient(122deg,#0a2836,#0a3947 62%,#0f424f);padding:55px 85px;position:relative}
    header{display:flex;justify-content:space-between;align-items:center;letter-spacing:3px;color:#bcdfd6;font-size:19px;
      border-bottom:1px solid #629288;padding-bottom:20px}
    header b{display:flex;align-items:center;color:#ace7c2;letter-spacing:4px}
    header b:before{display:inline-block;content:'';width:11px;height:11px;margin-right:15px;border-radius:50%;background:#f3bc70}
    h1{font-size:111px;letter-spacing:8px;line-height:1.04;margin:93px 0 28px}
    h2{font-size:37px;font-weight:500;letter-spacing:1.5px;line-height:1.5;margin:0 0 24px}
    p{font-size:22px;line-height:1.7;color:#c3dede;margin:0}
    .stage{width:760px;position:absolute;right:-22px;top:185px}
    footer{position:absolute;bottom:56px;display:flex;gap:30px;font-size:19px;color:#a2cdc8;align-items:center}
    footer b{color:#0b3842;background:#b8eccd;padding:10px 22px;border-radius:32px;letter-spacing:1px}
    section{margin-top:51px}section h2{font-size:44px;font-weight:bold;margin-bottom:32px}
    article{display:grid;grid-template-columns:120px 315px auto;gap:20px;padding:25px 0;
      align-items:center;border-top:1px solid #416672;font-size:22px;color:#c3dede}
    article b{font:600 23px Consolas;color:#d8efe5}strong{font-size:26px;color:#ffcc87}
    strong.ok{color:#aaf0c5}.n{color:#b6d3d0;font-size:19px;margin-top:16px}
    </style><main><header><b>洄声　/　记忆实验室</b><span>MEMORAX　·　七赛道作品演示</span></header>"""
    text={
        "intro":(6.5,"洄声","以下为脚本操作。预置历史为虚构数据，联网、本机和日期模拟分别标注。","演示说明",
              '<div class="stage">'+(HOME/"demo/whale.svg").read_text("utf8")+'</div><h1>洄声</h1><h2>如果忘掉一件事，<br>下一次相遇会有什么不同？</h2>'+
              '<p>从一道错题出发，追到每个决定的出处。</p><footer><b>七个场景</b>记住　 /　 核对　 /　 撤回</footer>'),
        "boundary":(9.4,"实测汇总","每项各试一条虚构记录，没有重发。本机已撤权，云端删除未验证。","试验记录",
            '<section><h2>三条新增记录，哪一条读回了？</h2>'+
            '<article><b>T3</b><strong>没有读回原文</strong><span>处理完成，重开后三次复查都没有新引用。</span></article>'+
            '<article><b>T4</b><strong>参数被退回</strong><span>原文模式请求返回 HTTP 422。没有取得任务回执。</span></article>'+
            '<article><b>T6</b><strong class="ok">读回并改变练习</strong><span>常规对话模式下，重开后仍命中。撤回后恢复原题。</span></article>'+
            '<p class="n">以上是本轮测试摘要。T4 原始录屏止于等待响应，未拍到报错页面。</p></section>'+
            '<footer><b>当前版本</b>现版使用常规对话。T3、T4 新增记录的完整流程仍待验证。</footer>'),
        "endcap":(6.0,"谢谢观看","七项空检索验证的是对记忆的依赖。试用效果、通用理解和云端删除仍需另证。","演示说明",
            '<div class="stage">'+(HOME/"demo/whale.svg").read_text("utf8")+'</div><h1 style="font-size:84px;margin-top:136px">洄声</h1>'+
            '<h2>记得有出处，忘记也有回音。</h2><p>把同一个问题再问一次。<br>哪一条记忆，真正改变了答案？</p><footer><b>现场演示</b>打开任一场景　 /　 点「同题对照」</footer>')}
    with sync_playwright() as pw:
        b=chromium(pw)
        try:
            page=b.new_page(viewport=dict(width=1440,height=738),device_scale_factor=1)
            for name,(duration,title,line,status,content) in text.items():
                place=out/name
                place.mkdir(parents=True,exist_ok=True)
                page.set_content(theme+content+"</main></html>")
                page.evaluate("()=>document.fonts.ready")
                assert page.evaluate("()=>document.querySelector('main').scrollHeight===738")
                page.screenshot(path=str(place/'card.jpg'),type='jpeg',quality=98)
                doc=dict(duration=duration,frames=[[0,"card.jpg"]],captions=[[0,title,line,status]])
                (place/"timing.json").write_text(json.dumps(doc,ensure_ascii=False),"utf8")
        finally:b.close()

PLAY=("intro","live6","lesson","roots","club","live3","return3","live4","boundary","tower","profile","workers","combined","audit","endcap")
def assemble(folder,stage,target):
    cards(folder)
    def read(path):return json.loads(path.read_text("utf8"))
    pre=HOME/'docs/proof'
    good=read(pre/"fresh6-40.json")
    bad=read(pre/"fresh4-failure40.json")
    pending=read(pre/"live-return3-40.json")
    assert good['calls']['add']==1 and good["checks"][0]['changed_exercise'] and good['checks'][0]['local_detach']
    assert bad["observed_http"]==422 and bad["received_task"] is False
    assert pending["add_task_state"]=="ready" and pending["detached"] and not pending["verified"]
    out=dict(at=datetime.now(timezone.utc).isoformat(),source='tools/record_forty.py',chapters=[],segments=[],
        platform_tests={"T3":"processed without original","T4":"HTTP 422","T6":"retrieved and used"},
        mode='MemoraX 与本机分段标注',scripted=True,synthetic_history=True,
        external_public_restatements=True,simulated_calendar=True,real_users=0)
    elapsed=0.0
    frames=[]
    captions=[]
    stage.mkdir(exist_ok=False,parents=True)
    for name in PLAY:
        src=folder/name
        bundle=read(src/"timing.json")
        cut=min(21.0,bundle['duration']) if name=="live3" else bundle['duration']
        provider=bundle["captions"][0][3]
        if name in ORDER:
            stamp=read(src/'stage.json')
            assert stamp["name"]==name and stamp["test"]["errors"]==0
            if name=="audit":
                assert stamp['live'] and stamp['calls']['add']==0
                out.update(browser=stamp["browser"],checks=stamp['observed'],audit=stamp['calls'])
            if name=='lesson':provider='日期模拟'
        elif name in ('live3','live4','live6','return3'):
            assert provider=="MemoraX 实测"
            if name in ('live3','live4'):provider='改版前实测'
            stamp=dict(kind="live recording",see={'live3':'live-return3-40','return3':'live-return3-40',
                     'live4':'fresh4-failure40','live6':'fresh6-40'}[name])
        else:stamp=dict(kind="explanatory panel")
        out["segments"].append(dict(chapter=name,provider=provider,at=round(elapsed,2),duration=round(cut,2),
                         source_duration=round(bundle["duration"],2),record=stamp))
        for i,(time,file) in enumerate(bundle['frames']):
            if time>=cut:break
            if not re.fullmatch(r"(?:card|f\d+)\.jpg",file):raise ValueError("非法录屏文件名。")
            suffix=f"slide{len(frames):06d}.jpg"
            try:os.link(src/file,stage/suffix)
            except OSError:shutil.copyfile(src/file,stage/suffix)
            frames.append((elapsed+(time if i else 0),suffix))
        for i,(t,title,line,_) in enumerate(bundle['captions']):
            if t>=cut:break
            if name=='live3':
                line=("切回改版前的联网实测。原有三条资料之外，试着新增一条复测结果。",
                      "只发送预览中的虚构记录。任务只发一次。",
                      "旧提示只说明任务完成。略去重复等待，直接看重开后的检索结果。")[i]
            if name=='live4':
                line=("T4 调试时试用了原文模式。这里只拍到提交，下一页列出实际报错。",
                      "本次提交未通过平台参数校验。只用这一次尝试，不重发。")[i]
            if name=='audit' and i==0:line="再开一份联网档案，逐题对照 MemoraX 预置样本与空检索。"
            if name=='endcap':line="空检索只验证依赖。长期学习效果、开放对话和云端删除仍需另证。"
            captions.append((elapsed+t,title,line,provider))
            out["chapters"].append(dict(at=round(elapsed+t,2),title=title,provider=provider,text=line))
        elapsed+=cut
    assert all(b[0]>a[0]+1 for a,b in zip(captions,captions[1:]))
    assert all(b[0]>=a[0] for a,b in zip(frames,frames[1:]))
    assert elapsed<600
    out.update(duration=round(elapsed,2),frames=len(frames))
    (stage/"timing.json").write_text(json.dumps(dict(duration=elapsed,captions=captions,frames=frames),ensure_ascii=False),"utf8")
    print("Total",out["duration"],out["frames"],len(captions),flush=True)
    render(stage,target)
    # A mixed source resolution can reset the concat filter and lose the title.
    import subprocess
    from imageio_ffmpeg import get_ffmpeg_exe
    diag=subprocess.run([get_ffmpeg_exe(),'-nostdin','-i',str(target),
        '-f','null','-'],capture_output=True,check=True).stderr.decode('utf8','replace')
    start=float(re.search(r"start: ([0-9.]+)",diag)[1])
    observed=int(re.findall(r"frame=\s*(\d+)",diag)[-1])
    assert start==0 and observed==round(elapsed*25),(start, observed,elapsed)
    out.update(output_start=start,output_frames=observed,frame_rate=25)
    srt=target.with_suffix(".srt")
    shutil.copyfile(srt,HOME/"演示材料"/srt.name)
    out.update(video_sha256=sha256(target.read_bytes()).hexdigest(),srt_sha256=sha256(srt.read_bytes()).hexdigest(),
               checked_full_decode=True)
    (pre/"browser-live40.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n","utf8")
    (stage/"browser.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n","utf8")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--frames",type=Path)
    a.add_argument("--chapters",nargs="+",choices=ORDER,default=ORDER)
    a.add_argument("--live-audit",action="store_true",help="只读已准备的虚构资料，不写入。")
    a.add_argument("--configured-key",action="store_true")
    a.add_argument("--assemble",type=Path,help="制作全片所用的全新暂存目录，需另有本轮实测录屏。")
    a.add_argument("--output",type=Path)
    opts=a.parse_args()
    if opts.assemble:
        if not opts.frames or not opts.output:a.error("传入原始录屏目录和视频目标。")
        assemble(opts.frames,opts.assemble,opts.output)
    else:
        print(capture(opts))
