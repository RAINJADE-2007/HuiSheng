"""Film the second set of UI workflows. No Add. Each chapter uses an independent rehearsal.
--live-audit only queries prepared sample receipts, after local rehearsals have been checked.
The optional earlier live trial must be recorded separately using moment_proof.py.
"""
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,os,shutil

from browser_check import Walk,serve,chromium,sync_playwright,expect
from record_demo import HOME,Film,FILES,render,MemoraX,SampleService,default_receipts
from browser_twenty import open_seat

class Take(Film):
    def __init__(self,w,folder,online=False):
        self.fast=not folder
        self.page,self.w,self.online=w.page,w,online
        if folder:
            folder.mkdir(parents=True,exist_ok=False)
            super().__init__(folder,w,online)
    def pause(self,sec=2.5):
        if not self.fast:super().pause(sec)
    def say(self,chapter,text):
        if not self.fast:super().say(chapter,text)
    def focus(self,item):
        if self.fast:return
        if isinstance(item,str):item=self.w.el(item).first
        item.evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
        self.pause(.63)
    def close(self):
        if not self.fast:super().close()
    def onseat(self,label):
        self.w.send(self.move(label),route="/seat")
        self.pause(.4)

def study(f):
    w=f.w
    f.say("T2 · 回访","以下是独立的本机演示，历史为虚构样本。先看看第 7 天留下的牵挂。")
    f.press("我回来了")
    w.see("答辩通过了")
    f.focus(".days")
    f.pause(3.5)
    f.say("T2 · 约定","同意记下考试日期，才会结合目标、习惯和最近错题安排复习。")
    f.press("今天学什么")
    f.press("约好考前提醒",False)
    f.pause(2)
    f.press("同意并查看安排")
    w.see("忘记换上下限")
    f.focus(w.button("今天暂停提醒"))
    f.pause(3)
    f.say("T2 · 暂停","如果说“有点累”，不提考试和答辩，也不去翻错题。")
    f.press("我回来了，有点累")
    w.sources(0)
    f.focus(".days")
    f.pause(2.9)
    f.say("T6 · 复盘","切回错题本。小满反复忘记换上下限，先练这一小步。")
    f.visit(6)
    w.see("忘记换上下限")
    f.pause(2.1)
    f.press("按步骤复盘")
    f.focus(".integral")
    f.say("拆开三步","故意把原来的端点照抄下来，再填写正确的系数和积分值。")
    for label,value in (("新端点","0,2"),("微分系数","1/2"),("积分总值","6")):
        f.fill(label,value)
    f.pause(1.3)
    f.press("核对三步")
    w.see("最后一步数值吻合","#panelBody")
    f.say("允许改判","总值对了，端点仍有问题。学习者可以改判为抄写失误，确认后才会保存。")
    f.pause(2.4)
    f.move(w.field("确认卡点")).select_option("抄写失误")
    f.pause(1.1)
    f.press("确认复盘结果")
    w.see("抄写失误")
    f.focus(".stepStats")
    f.pause(2.3)
    f.say("T6 · 上题推导","回看上一题。x 的起点是 0，代入后 u 从 1 开始。这里只保存题型编号和复盘记录。")
    f.press("对照上题推导",False)
    w.see("1/2 × (25 − 1) / 2 = 6","#panelBody")
    f.pause(5.3)
    f.press("回到复盘",False)
    f.say("区分提示","用过提示会单独计数。复测按实际日期推进，演练不能证明学习效果。")
    f.press("取一条提示",False)
    f.press("记录并查看")
    w.see("本题已查看提示")
    f.focus(".studyPlan")
    f.pause(3.3)
    f.say("T5 · 更正","在本机把偏好改成“先画图再计算”，旧值不再用于推荐。")
    f.visit(5)
    f.press("更正偏好",False)
    f.fill("新的偏好","先画图再计算")
    f.press("保存更正")
    w.see("先画图再计算")
    f.focus(".receipt")
    f.pause(2.4)
    f.say("T5 · 撤回","再撤回偏好。重开数据库，同一问题的引用应从三条降到两条。")
    f.press("撤回偏好")
    f.pause(1.5)
    f.press("确认撤回")
    w.see("引用 3 → 2 条",".receipt")
    w.absent("先画图再计算")
    f.focus(".receipt")
    f.pause(1.9)
    f.say("影响报告","展开报告，逐项核对回答、学习安排和引用的变化。这里验证的是本机记录。")
    detail=w.el("#result details.tip").first
    f.press(detail.locator("summary"),False)
    f.focus(detail)
    assert "T6 学习方式" in detail.inner_text()
    f.pause(4.4)

def voyage(f):
    w=f.w
    f.say("T1 · 灯塔","在同一存档，带回灯油就能夜航。看看空手返航会发生什么。")
    f.visit(1)
    f.focus("#result .box")
    f.pause(2)
    f.press("答应送信")
    f.pause(1.1)
    f.press("空手返航")
    w.see("留港修船")
    f.focus("#result .box")
    f.pause(2.3)
    f.say("第二个约定","先一起修船，再用补好的桨赶潮。第一个选择改变了送信的结果。")
    f.press("一起修船")
    f.focus(".tideCard")
    f.pause(1.7)
    f.press("用补好的船桨赶潮")
    w.see("搁浅")
    f.focus(".tideCard")
    f.pause(2.4)
    f.say("记忆冲突","船已搁浅，却告诉洄声“送到了”。等到黎明，看看回信怎么说。")
    f.press("说「送到了」")
    f.pause(1.7)
    f.press("等到黎明，拆开回信")
    w.see("我该信谁")
    f.focus(".tideCard")
    f.pause(3.1)
    f.say("更正与回响","道歉并不会抹去原来的口信。换到陪伴页，仍能问起这次更正。")
    f.press("说明实情，向洄声致歉")
    w.see("守灯人臂章")
    f.pause(1.9)
    f.press("再问起潮汐信")
    w.see("更正")
    f.focus(".current")
    f.pause(3.2)
    f.say("单条对照","只屏蔽最早的承诺。依赖它的后续经历一起消失，原存档没有被改动。")
    f.visit(1)
    f.press(w.el("#trace .evidence summary").first,False)
    f.press("试着拿掉这一条")
    w.see("暂时拿掉")
    f.focus(".comparison")
    f.pause(4.2)

def notes(f):
    w=f.w
    f.say("T3 · 追问","潮汐计划的原因、决定和待办来自三处。追问上周的延期，收窄到两条。")
    f.visit(3)
    f.focus(".noteLine")
    f.pause(1.9)
    f.press("上周为什么推迟")
    w.sources(2)
    f.focus(".noteLine")
    f.pause(2.4)
    f.say("核对原文","点开第一条引用，核对日记里的原话、日期和来源。")
    f.press(w.el(".noteLine").first,False)
    w.see("没有信号","#trace")
    f.focus("#trace .evidence[open]")
    f.pause(3.4)
    f.say("先核实前提","换一个带猜测的问题。资料里没有搬出教室的记录，洄声也不该编出理由。")
    f.fill("提问","潮汐计划为何搬出教室")
    f.press("检索")
    w.sources(0)
    w.see("没有依据能确认")
    f.focus("#result")
    f.pause(3.6)
    f.say("T3 · 跨项目","再加入两个月的虚构笔记。忘了项目名，也能按成员称呼找分工。")
    f.press("载入两个月样本",False)
    f.pause(1.3)
    f.press("载入并追问")
    f.press("跨项目查人",False)
    f.fill("成员称呼","闻溪")
    f.pause(1.4)
    f.press("按称呼查找")
    w.see("星港二期")
    w.see("星港计划")
    f.focus("#result")
    f.say("核对身份","同名的人未必是同一人。对照项目和原文，抄送、旁听都不能算作负责。")
    f.pause(4)
    f.say("T3 · 消歧","只说“星港”，会匹配两个项目。先追问全名，避免把两边的决定拼在一起。")
    f.press("星港有什么进展")
    w.sources(0)
    f.focus("#result")
    f.pause(3.5)
    f.say("T3 · 导入","试一下虚构的 CSV 纪要。先预览日期、作者和出处，再确认导入本机。")
    f.press("按文件预览",False)
    f.press("使用当前格式示例",False)
    f.pause(1.55)
    f.press("只预览，不保存")
    f.pause(2.2)
    f.press("确认导入本机")
    f.fill("提问","海盐工程里乔安说过什么")
    f.press("检索")
    w.sources(2)
    f.say("沿日期追问","从乔安的决定往后查，只保留同一项目、日期更晚的进展和任务。")
    f.press(w.el(".noteLine").last,False)
    w.see("第 3 行","#trace .evidence[open]")
    f.pause(1.5)
    f.press("之后")
    w.see("易溪负责调查")
    f.focus("#result")
    f.pause(3.8)

def agents(f):
    w=f.w
    f.say("T7 · 接力","同一份共享记忆，交给调研、产品和写作三个独立进程，判断规则公开。")
    f.visit(7)
    f.press("独立进程接力")
    f.focus(".stations")
    f.pause(1.7)
    f.press("运行调研进程")
    f.pause(1.6)
    f.say("T7 · 分歧","展厅希望安静。调研建议大字优先，存在分歧时仍需产品角色确认。")
    f.press("转到产品站")
    f.focus(".offers")
    w.see("场景建议")
    f.pause(3.1)
    f.press("本项目选大字优先")
    f.pause(1.7)
    f.say("T7 · 写作","上一站已经退出。写作接手已选方案和未决事项，看不到被否决的提案。")
    f.press("转到写作站")
    f.press("运行写作进程")
    w.see("大字优先")
    w.absent("语音优先")
    f.focus(".stations")
    f.pause(3)
    f.say("逐句核对","待办从哪里来？点击对应编号，检查共享记录里的原话。")
    f.press(w.el("#result button").filter(has_text="未决事项 · 来源").first,False)
    w.see("离线","#trace .evidence[open]")
    f.focus("#trace .evidence[open]")
    f.pause(2.8)
    f.say("T7 · 开销","交接单只传所需字段和出处。下面分别列出交接、重新取证与输入输出的字节数。")
    f.focus(w.el(".ioLine").nth(1))
    f.pause(4.2)
    f.say("共享裁决","改为全局语音优先。旧交接单应立刻失效，不能沿用过时的说明。")
    f.press("回到共享裁决")
    f.press("确认语音优先")
    f.pause(1.35)
    f.press("独立进程接力")
    f.press("查看写作站")
    w.absent("大字优先")
    w.see("等待调研")
    f.focus(".stations")
    f.pause(3.5)

def audit(f):
    w=f.w
    f.say("七项复核","最后回到一份新存档。把七个默认问题的正常检索和空检索逐一对比。")
    f.press(w.el("#help"),False)
    f.pause(1.5)
    f.press("查看验收清单")
    f.press("逐条核验七项",False)
    f.pause(2.3)
    f.say("整体检查","每项重新检索一次。再用同一次读取到的来源，逐条测试每条记忆的作用。")
    f.press("开始逐条核验",False)
    if f.online:
        f.pause(7)
        f.say("单条检查","只改称呼不算改变任务。缺少来源、检索中断和没有变化都会如实显示。")
    expect(w.button("导出核验统计")).to_be_visible(timeout=180000)
    data=json.loads(w.export("导出核验统计"))
    assert data["inspected"]==7 and data["tested"]==20 and data["completed"]==7
    assert sum(t["task"] for t in data["checks"])==18
    f.say("核验结果","20 处引用中，移除 18 处会改变任务，1 处只改回答，1 处两者都没变。")
    f.pause(2)
    if not f.fast:w.el("#panelBody").evaluate("x=>x.scrollTo({top:x.scrollHeight,behavior:'smooth'})")
    f.pause(4.1)
    f.say("洄声","这是虚构场景的依赖测试。你可以自己换个问题，展开原文，再决定要留下什么。")
    f.press("关闭",False)
    f.pause(4.3)
    return dict(tested=data["tested"],inspected=data["inspected"],totals={k:sum(t[k] for t in data["checks"]) for k in ("task","wording","unchanged")})

@contextmanager
def scene(w,name,output,results,online=False):
    folder=output/name if output else None
    w.page.bring_to_front()
    f=Take(w,folder,online)
    try:
        yield f
        results.append(name)
        print(name,"PASS",flush=True)
    except Exception:
        if folder:w.page.screenshot(path=folder/"failure.png",full_page=True)
        raise
    finally:f.close()

def meeting(w,output,errors,results):
    w.visit(4)
    with scene(w,"club",output,results) as f:
        f.say("T4 · 交接","迎新场地有两种说法。先看各自的理由，再开一场独立交接会。")
        f.focus(".offers")
        f.pause(3.2)
        f.press("新开交接会",False)
        f.onseat("创建独立场次")
        f.pause(1.65)
    host=open_seat(w,"林舟",errors)
    with scene(host,"host",output,results) as f:
        f.say("主持人","这个窗口锁定为林舟。确认报告厅后，分派入口引导任务给阿岚。")
        f.press("确认图书馆报告厅")
        f.pause(1.65)
        f.press("分派新任务",False)
        f.pause(2.35)
        f.press("确认分派")
        host.see("入口引导")
        f.focus(".workLog")
        f.pause(1.8)
        f.say("T4 · 往届纪要","把一份虚构的往届纪要单独归档。当时在北岸集合，今天的报告厅决议仍然有效。")
        f.press("收录往届决议",False)
        for label,value in (("当时决策人","陆予"),("原始出处","筹备会纪要"),("当时决定","北岸集合"),("当时理由","靠近公交站")):
            f.fill(label,value)
        f.press(host.el('#panelBody input[type="checkbox"]'),False)
        f.pause(1.2)
        f.press("收录往届档案")
        host.see("北岸集合",".pastRecord")
        f.focus(".pastRecord")
        f.pause(2.2)
        f.say("一次性席位","从主持人窗口发出席位。每个链接只能在这台机器上打开一次。")
        f.onseat("管理席位")
        f.pause(1.1)
        f.onseat("邀请阿岚")
        f.pause(1.2)
    member=open_seat(host,"阿岚",errors)
    with scene(member,"member",output,results) as f:
        f.say("核对往届出处","阿岚按当时的决策人查到纪要，可以区分原决策人和今天的收录人。")
        f.fill("查往届","陆予")
        f.press(member.el(".pastRecord button").first,False)
        member.see("陆予","#trace .evidence[open]")
        f.focus("#trace .evidence[open]")
        f.pause(3.3)
        f.say("承办人","在阿岚的窗口接手任务，提交可以核对的工作结果。三个身份均为虚构。")
        f.focus(member.button("接手任务"))
        f.pause(1.45)
        f.press("接手任务",False)
        f.press("确定接手任务")
        f.press("提交结果",False)
        f.fill("交付说明","室内通道已核对")
        f.pause(1.2)
        f.press("确定提交结果")
        member.see("待验收")
        f.focus(".workLog")
        f.pause(2.8)
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    with scene(host,"approval",output,results) as f:
        f.say("负责人验收","回到林舟的窗口，查看阿岚的交付说明。只有负责人可以验收。")
        f.press("验收任务",False)
        host.see("室内通道已核对","#panelBody")
        f.pause(2.45)
        f.press("确定验收任务")
        host.see("已验收")
        f.focus(".workLog")
        f.pause(2.35)
        f.say("可见范围","再开一个访客窗口，同一份记录会显示多少？")
        f.onseat("管理席位")
        f.onseat("邀请访客")
        f.pause(1.4)
    guest=open_seat(host,"访客",errors)
    with scene(guest,"guest",output,results) as f:
        f.say("访客视角","访客只有公开通知，导出的交接单中也没有内部场地和任务内容。")
        guest.absent("入口引导")
        guest.absent("图书馆报告厅")
        content=guest.export("导出交接单")
        assert not any(v in content for v in ("室内通道","报告厅","北岸集合","陆予"))
        f.focus("#trace")
        f.press(guest.el("#trace .evidence summary").first,False)
        f.pause(3.4)
    host.page.bring_to_front()
    host.send("管理席位",route="/seat")
    host.click("结束交接会")
    with host.page.expect_response("**/close"):host.click("确认结束")
    for tab in (member,host,guest):tab.page.close()


ORDER=("study","voyage","notes","meeting","agents","audit")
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
    ordered=["study","voyage","notes","club","host","member","approval","guest","agents","audit"]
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
    data=dict(at=datetime.now(timezone.utc).isoformat(),source="tools/record_twenty.py",browser=audited["browser"],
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
        data["segments"].append(dict(chapter=label,provider=expected,at=round(from_stamp,2),
                                     duration=round(obj["duration"],2),capture_run=recorded))
        for i,(at,name) in enumerate(obj["frames"]):
            actual=f"f{len(frames):06d}.jpg"
            if Path(name).name!=name or not name.endswith(".jpg"):raise ValueError("非法画面路径")
            try:os.link(chapter/name,folder/actual)
            except OSError:shutil.copyfile(chapter/name,folder/actual)
            frames.append((from_stamp+(at if i else 0),actual))
        for at,title,text,provider in obj["captions"]:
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
