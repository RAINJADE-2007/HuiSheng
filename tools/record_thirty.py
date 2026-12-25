"""Record actual scripted interactions. Separate synthetic archives, no Add.
--live-audit requests the eight previously prepared Search reads for the audit segment only.
The archived introduction must be an earlier live recording with a matching audit record.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import argparse,json,os,shutil
from browser_check import Walk,serve,chromium,sync_playwright,expect
from browser_twenty import open_seat
from record_demo import HOME,FILES,render,MemoraX,SampleService,default_receipts
from record_twenty import scene,audit


def roots(f):
    w=f.w
    f.say("T3 · 原话","现在切到本版。各段使用独立虚构存档。忘了项目名，只记得港区和地图。")
    f.visit(3)
    f.pause(2.5)
    f.press("循线找",False)
    f.press("港区 信号 地图",False)
    f.pause(2.7)
    f.say("找回项目","按字词和稀有度排出候选。结果可能只匹配部分线索，先去读原话。")
    f.press("查找原文")
    expect(w.el(".noteLine mark").first).to_be_visible()
    f.focus(".noteLine")
    f.pause(3.2)
    f.press(w.el(".noteLine").first,False)
    w.see("没有信号","#trace .evidence[open]")
    f.focus("#trace .evidence[open]")
    f.pause(3.5)
    f.say("补线索","关键的字忘了，检索会变差。补上确切原话和来源，筛查第一条日记。")
    f.press("再加一条线索",False)
    f.fill("必须包含的原话","没有信号")
    f.press("只看日记",False)
    f.pause(2.6)
    f.press("查找原文")
    w.sources(1)
    f.focus(".noteLine")
    f.pause(2.5)
    f.say("保留条件","同一段原话，同一种来源。把检索关掉，日记也就找不到了。")
    f.press(w.el("#compare"))
    w.sources(1)
    f.focus("#result")
    f.pause(4)
    f.say("跨来源","日记、讨论和纪要能串起来吗？按日期列出决定前后的记录，保留各自出处。")
    f.press("返回项目提问")
    f.press("查看决策脉络")
    w.sources(3)
    w.see("有后续")
    f.focus("#result")
    f.pause(5.0)
    f.say("分日聊天","再试一份分日聊天。带缩进的续行属于前一条，原始行号会跟着走。")
    f.press("按文件预览",False)
    f.move(w.field("文件格式")).select_option("分日聊天 TXT")
    f.press("使用当前格式示例",False)
    f.pause(3.2)
    f.press("只预览，不保存")
    w.see("第 3–4 行","#panelBody")
    f.pause(3.6)
    f.say("先预览","确认后才导入本机。点开原因，核对日期、作者、时刻和原文所在行。")
    f.press("确认导入本机")
    f.press("查看决策脉络")
    w.see("补灯")
    f.focus("#result")
    f.pause(2.6)
    f.press(w.el(".noteLine").first,False)
    w.see("09:18","#trace .evidence[open]")
    f.focus("#trace .evidence[open]")
    f.pause(4)
    f.say("排除误读","把作者限定为乔安，排除待办，结果只应留下本人署名的原文。")
    f.press("循线找",False)
    f.fill("记得的线索","照明 @乔安 -负责")
    f.pause(2)
    f.press("查找原文")
    w.sources(1)
    w.see("乔安")
    f.focus("#result")
    f.pause(3.7)


def meeting(w,output,errors,results):
    w.visit(4)
    with scene(w,"club",output,results) as f:
        f.say("T4 · 分歧","迎新活动选广场还是报告厅？用独立交接会核对，四个席位的权限各不相同。")
        f.focus(".offers")
        f.pause(4)
        f.press("新开交接会",False)
        f.pause(2)
        f.onseat("创建独立场次")
        f.pause(1.4)
    host=open_seat(w,"林舟",errors)
    with scene(host,"host",output,results) as f:
        f.say("负责人","林舟选择报告厅，再把入口引导交给阿岚。这里只有本机席位，使用虚构身份。")
        f.press("确认图书馆报告厅")
        f.pause(2.3)
        f.press("分派新任务",False)
        f.pause(2.2)
        f.press("确认分派")
        host.see("入口引导")
        f.focus(".workLog")
        f.pause(2.3)
        f.onseat("管理席位")
        f.pause(1.3)
        f.onseat("邀请阿岚")
        f.pause(1.5)
    member=open_seat(host,"阿岚",errors)
    with scene(member,"member",output,results) as f:
        f.say("整理人","在阿岚的窗口接手任务，再从一段虚构工作对话里摘取有授权的一行。")
        f.press("接手任务",False)
        f.press("确定接手任务")
        f.focus(".workLog")
        f.pause(2.3)
        f.press("整理工作消息",False)
        f.press("填入虚构工作消息",False)
        f.pause(3.2)
        f.say("逐行授权","规则跳过一条个人近况。决议、待办和踩坑分开预览，只把第二行送审。")
        f.press("预检工作消息")
        member.see("跳过 1 行","#panelBody")
        member.absent("失眠","#panelBody")
        f.pause(4)
        f.press("已获授权，仅送审第 2 行")
        f.focus(member.button("取消送审"))
        f.pause(2.2)
        f.say("取消送审","未审核时可以取消。若负责人已经收录，先重新读取，再撤回已核摘录。")
        f.press("取消送审",False)
        f.pause(4)
        f.press(member.el("#panelFoot button").first,False)
        f.pause(1.1)
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    with scene(host,"approval",output,results) as f:
        f.say("复核","主场地仍按负责人裁决。第二行是关于侧门的补充，复核前不会出现在交接单。")
        assert "侧门分流" not in host.export("导出交接单")
        f.focus(host.button("核对后收录"))
        f.pause(3.1)
        f.press("核对后收录")
        f.focus(host.button("撤回工作摘录"))
        f.pause(2.7)
        f.onseat("管理席位")
        f.onseat("邀请新成员")
        f.pause(1.3)
    new=open_seat(host,"新成员",errors)
    with scene(new,"newcomer",output,results) as f:
        f.say("新成员","新成员能看到已核的工作原文和裁决。交接单也保留整理人、复核人和时刻。")
        text=new.export("导出交接单")
        assert "侧门分流" in text and "失眠" not in text
        line=new.el("#result").get_by_text("侧门分流",exact=False).first
        f.focus(line)
        f.pause(4.5)
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    host.send("管理席位",route="/seat")
    host.send("邀请访客",route="/seat")
    guest=open_seat(host,"访客",errors)
    with scene(guest,"guest",output,results) as f:
        f.say("访客","同一场会议，访客只能看公开通知。内部场地、分工和群聊原文均不进入导出。")
        assert not any(v in guest.export("导出交接单") for v in ("入口引导","报告厅","侧门分流"))
        for v in ("侧门分流","图书馆报告厅","入口引导"):guest.absent(v)
        f.focus("#trace")
        f.press(guest.el("#trace .evidence summary").first,False)
        f.pause(4.2)
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    with scene(host,"withdraw",output,results) as f:
        f.say("撤回","林舟撤回工作摘录。重新导出的交接单会更新，先前已导出的文件无法收回。")
        f.press("撤回工作摘录",False)
        f.pause(2.4)
        f.press("确认撤回")
        assert "侧门分流" not in host.export("导出交接单")
        f.focus("#result")
        f.pause(3)
    host.send("管理席位",route="/seat")
    host.click("结束交接会")
    with host.page.expect_response("**/close"):host.click("确认结束")
    for tab in (member,host,guest,new):tab.page.close()


def lesson(f):
    w=f.w
    f.say("T6 · 错题","最后一步答对，就算真的掌握了吗？从一个月的虚构错题开始，看看前三步。")
    f.visit(6)
    f.focus("#result .box")
    f.pause(3.7)
    f.press("按步骤复盘")
    f.focus(".integral")
    f.pause(2.6)
    f.say("思路复盘","保留原来的两个端点，却写出正确总值。让学习者核对系统给的初步判断。")
    for k,t in zip(("新端点","微分系数","积分总值"),("0,2","1/2","6")):f.fill(k,t)
    f.pause(1.9)
    f.press("核对三步")
    w.see("填写的是原来的 x 端点","#panelBody")
    f.pause(3.8)
    f.say("本人确认","可以改判或跳过。这里选“直接沿用原区间”，原始答案不进入错题本。")
    f.move(w.field("当时怎么想的")).select_option("直接沿用原区间")
    f.pause(2.4)
    f.press("确认复盘结果")
    f.press("对照上题推导",False)
    f.pause(4)
    f.press("回到复盘",False)
    f.say("反向题","刚才从 x 求 u，这次倒过来。保留端点顺序，每份复盘只能留一次自测结果。")
    f.press("换个问法自测")
    w.see("反推")
    f.focus("#result .box")
    f.pause(3.9)
    f.fill("自测答案","3,1")
    f.press("确认自测答案",False)
    f.pause(2.6)
    f.press("提交并看参考")
    w.see("这次吻合")
    f.focus(".studyPlan")
    f.pause(3.6)
    f.say("另一种练习","主动选择分数减法。系统不会根据换元错题断言学生的分数运算有问题。")
    f.press("我的学习月历")
    f.press("回到错题本")
    f.press("分数阶梯")
    f.focus(".integral")
    f.pause(3.2)
    for k,t in zip(("公分母","左分子","右分子","最终差值"),("12","3","2","7/12")):f.fill(k,t)
    f.say("数值核对","最后的差是对的，但左边分子没有等值改写。把三改成九再核对。")
    f.press("核对分数")
    w.see("等值改写","#panelBody")
    f.pause(3.7)
    f.press("暂不记录",False)
    f.fill("左分子","9")
    f.press("核对分数")
    w.see("核对后完成","#panelBody")
    f.pause(3.4)
    f.say("校正统计","本题计入核对后完成。它不增加独立次数，也不参与个人错题排序。")
    f.press("确认分数复盘")
    w.see("核对后完成 1 次")
    f.focus("#result")
    f.pause(4)
    f.say("自己选题","样本少，推荐可能不合适。自己选一道分子相减，不会被记作新的错误。")
    f.press("自己选这一题",False)
    f.move(w.field("这次想练的步骤")).select_option(index=2)
    f.pause(4.5)
    f.press("确认换题并记录")
    w.see("你选了「分子相减」")
    f.focus(".integral")
    f.pause(3.6)
    f.say("三十天","月历分开显示确认练习、虚构记录和模拟复测。一次变式答对不能证明长期掌握。")
    f.press("我的学习月历")
    f.focus(".study-days")
    f.pause(2.4)
    f.press(w.el(".activity[aria-current]"),False)
    f.pause(2.7)
    f.focus(".stepStats")
    w.see("直接沿用原区间")
    f.pause(3.7)
    f.say("分享范围","思路留给本人。对外只可下载五项总数，不含姓名、日期和题目。")
    f.press("预览可分享的统计",False)
    f.pause(4)
    f.press("留给自己",False)
    f.press(w.el("#toggle"))
    w.sources(0)
    w.absent("直接沿用")
    f.focus("#result")
    f.pause(3.2)


def fog(f):
    w=f.w
    f.say("T1 · 搁浅","没带灯油，修船耽误了送信。先说送到了，看看回信会怎样揭开矛盾。")
    f.visit(1)
    for label in ("答应送信","空手返航","一起修船","用补好的船桨赶潮"):
        f.press(label)
        f.pause(1)
    w.see("搁浅")
    f.focus(".tideCard")
    f.pause(2.3)
    f.press("说「送到了」")
    f.press("等到黎明，拆开回信")
    w.see("我该信谁")
    f.focus(".tideCard")
    f.pause(3.2)
    f.say("第三次约定","说明实情后重新约定。洄声能辨认守灯和鸣铃两类职责，不确定就请你选择。")
    f.press("说明实情，向洄声致歉")
    f.fill("雾夜约定","这次我答应守好塔灯")
    f.press("按这句话约定")
    f.pause(2.6)
    f.press(w.page.get_by_text("在同一份记忆上预演两个结局",exact=True),False)
    f.pause(3.8)
    f.say("关系延续","护住灯芯。道歉修复的关系改变今夜的合作，明日的陪伴页也能回答。")
    f.press("护住灯芯")
    w.see("并肩值守")
    f.pause(2.8)
    f.press("回到陪伴页问起雾夜")
    w.see("并肩值守",".dayCard.current")
    f.focus(".dayCard.current")
    f.pause(3.9)


def profile(f):
    w=f.w
    f.say("T2 · 更正","一段话里同时改目标和称呼。系统先核对旧值，用户可以只确认其中一项。")
    f.press("一次更正几件事",False)
    f.move(w.el("#panelBody textarea")).fill("我不学换元积分了，改学平面向量。不要叫我小满了，改叫阿禾。")
    f.pause(2.9)
    f.press("预览要记住的事")
    w.el('#panelBody input[type=checkbox]').first.check()
    f.pause(3.5)
    f.press("保存所选")
    w.see("平面向量",".dayCard.current")
    f.focus(".dayCard.current")
    f.pause(3.4)
    f.say("T5 · 跨日","要撤回学习目标，得先知道哪些天用过它。先看范围，再确认是否清除整个类别。")
    f.visit(5)
    f.press("跨日撤回",False)
    f.pause(2)
    f.press("查看撤回范围")
    w.see("第 7、30 天","#panelBody")
    f.pause(4.1)
    f.say("撤回后","本机同步清理，保留其他类别。回到陪伴页核对，更早的目标也不能自动恢复。")
    f.press("确认跨日撤回目标")
    f.pause(3)
    f.visit(2)
    w.absent("平面向量",".dayCard.current")
    w.absent("定积分",".days")
    f.focus(".days")
    f.pause(4)


def workers(f):
    w=f.w
    f.say("T7 · 预算","共享裁决是大字优先。用三个本机进程接力，先给一个不足的输入字节预算。")
    f.visit(7)
    f.press("确认大字优先")
    f.press("独立进程接力")
    f.press("进入产品站设置连续执行")
    go=w.page.get_by_text("按预算连续执行",exact=True)
    f.press(go,False)
    f.fill("输入预算","20")
    f.pause(1.9)
    f.press("同意按预算接力")
    w.see("预算","#message")
    f.focus("#message")
    f.pause(2.8)
    f.say("完成交接","重新授权预算。规则判断当前项目适用，调研、产品、写作依次交付。")
    f.press(go,False)
    f.pause(1.6)
    f.press("同意按预算接力")
    w.see("说明草稿")
    assert "大字优先" in w.export("导出说明草稿")
    f.focus(".stations")
    f.pause(3)
    f.focus(w.el(".ioLine").nth(1))
    f.pause(3.3)
    f.say("遇到分歧","沿用同一份记忆，换成步道项目。场景建议和共享决定冲突，交还人来判断。")
    f.press("步道")
    f.press("进入产品站设置连续执行")
    f.press(go,False)
    f.press("同意按预算接力")
    w.see("适用性","#message")
    f.focus("#message")
    f.pause(4.4)


ORDER=("roots","meeting","lesson","fog","profile","workers","audit")

def capture(args):
    report=dict(time=datetime.now(timezone.utc).isoformat(),segments=[],checks=[],external=None)
    errors=[]
    out=args.frames
    if out:out.mkdir(parents=True,exist_ok=True)
    FILES["/capture.css"]=("../tools/capture.css","text/css")
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        b=chromium(pw)
        report["browser"]=b.version
        try:
            for name in args.chapters:
                cloud=None
                if name=="audit" and args.live_audit:
                    cloud=SampleService(MemoraX(configured=args.configured_key,timeout=25),default_receipts())
                with serve(Path(temp),cloud=cloud) as s:
                    context=b.new_context(viewport=dict(width=1440,height=738),device_scale_factor=4/3,
                            locale="zh-CN",reduced_motion="no-preference" if out else "reduce")
                    try:
                        w=Walk(b,s,errors,shared=context)
                        if name=="meeting":meeting(w,out,errors,report["segments"])
                        else:
                            with scene(w,name,out,report["segments"],bool(cloud)) as f:
                                observed=globals()[name](f)
                                if observed:report["checklist"]=observed
                        report["checks"].append(name)
                        if cloud:
                            report["external"]=cloud.api.calls
                            assert cloud.api.calls["search"]==8 and cloud.api.calls["add"]==0
                        assert not errors,errors
                    finally:context.close()
        finally:b.close()
    if out:
        doc=out/("check-"+"-".join(args.chapters)+".json")
        doc.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n","utf-8")
    return report

def assemble(out,clip,live_proof,folder,destination,earlier=None):
    proof=json.loads(live_proof.read_text("utf-8"))
    if not (proof["mode"]=="MemoraX" and proof["calls"]["add"]==1 and proof["practice"] and
        proof["local_withdrawal"] and not proof["old_goal_returned"] and not proof["exercise_after_withdrawal"]):
        raise ValueError("缺少单次现场写入与复查记录。")
    ordered=["roots","club","host","member","approval","newcomer","guest","withdraw","lesson","fog","profile","workers","audit"]
    selected={}
    for root in [out,earlier]:
        if not root:continue
        seen=set()
        for path in root.glob("check-*.json"):
            doc=json.loads(path.read_text("utf-8"))
            for name in doc["segments"]:
                if name not in ordered or name in seen:raise ValueError("未知或重复的章节。")
                seen.add(name)
                selected.setdefault(name,(root/name,doc))
    if sorted(selected)!=sorted(ordered):raise ValueError("章节缺失。")
    audited=selected["audit"][1]
    data=dict(at=datetime.now(timezone.utc).isoformat(),source="tools/record_thirty.py",historical_segment="moment",historical_round=19,browser=audited["browser"],
              mode="MemoraX 与本机分段标注",trial=proof["calls"],audit=audited["external"],checks=audited["checklist"],
              chapters=[],segments=[],synthetic=True,scripted=True)
    folder.mkdir(exist_ok=False,parents=True)
    seconds=0
    frames=[]
    captions=[]
    for label,chapter in [("moment",clip)]+[(name,selected[name][0]) for name in ordered]:
        obj=json.loads((chapter/"timing.json").read_text("utf-8"))
        online=label=="moment" or label=="audit" and bool(audited["external"])
        expected="MemoraX 实测" if online else "本机演示"
        assert all(row[3]==expected for row in obj["captions"])
        from_stamp=seconds
        recorded=proof["utc"] if label=="moment" else selected[label][1]["time"]
        data["segments"].append(dict(chapter=label,provider="第19轮实测" if label=="moment" else expected,at=round(from_stamp,2),
                                     duration=round(obj["duration"],2),capture_run=recorded))
        for i,(at,name) in enumerate(obj["frames"]):
            actual=f"f{len(frames):06d}.jpg"
            if Path(name).name!=name or not name.endswith(".jpg"):raise ValueError("非法画面路径")
            try:os.link(chapter/name,folder/actual)
            except OSError:shutil.copyfile(chapter/name,folder/actual)
            frames.append((from_stamp+(at if i else 0),actual))
        for at,title,text,provider in obj["captions"]:
            if label=="moment":
                provider="第19轮实测"
                if at==0:text="先回看第19轮。用一个虚构新目标，验证写入、重开和撤回。"
            captions.append((from_stamp+at,title,text,provider))
            data["chapters"].append(dict(at=round(from_stamp+at,2),title=title,provider=provider,text=text))
        seconds+=obj["duration"]
    data.update(duration=round(seconds,2),frames=len(frames))
    (folder/"browser.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n","utf-8")
    (folder/"timing.json").write_text(json.dumps(dict(frames=frames,captions=captions,duration=seconds),ensure_ascii=False),"utf-8")
    print("Ready",seconds,"s",len(frames),"frames",len(captions),"captions",flush=True)
    if destination:render(folder,destination)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--frames",type=Path,help="指定后才实际录屏，否则只快测各章节")
    ap.add_argument("--chapters",nargs="+",choices=ORDER,default=list(ORDER))
    ap.add_argument("--live-audit",action="store_true",help="最后一节用已准备的样本，8 次联网查询，不写入")
    ap.add_argument("--configured-key",action="store_true")
    ap.add_argument("--earlier-trial",type=Path)
    ap.add_argument("--earlier-frames",type=Path,help="可选。复用有采集记录的未改章节，保留实际采集时间和来源。")
    ap.add_argument("--trial-proof",type=Path,default=HOME/"docs/proof/moment-live.json")
    ap.add_argument("--assemble",type=Path)
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    if args.assemble:
        if not (args.frames and args.earlier_trial):ap.error("请指定现场试验和本机录屏的目录。")
        assemble(args.frames,args.earlier_trial,args.trial_proof,args.assemble,args.output,args.earlier_frames)
    else:capture(args)
