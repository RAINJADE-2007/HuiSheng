"""Second jury pass. Real browser, temporary local app. No remote API calls."""
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json

from browser_check import Walk,serve,chromium,expect,sync_playwright
from moment_proof import run as check_moment


def frame(w,folder,name):
    w.wait()
    w.page.evaluate("() => document.fonts.ready")
    size=w.page.viewport_size
    spill=w.page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    if folder:
        w.page.screenshot(path=str(folder/(name+"-"+str(size["width"])+".png")),full_page=True)
    assert spill<2,(name,size,spill)


def checklist(w,folder):
    w.send(w.el("#compare"))
    w.send("查看验收清单")
    w.click("逐条核验七项")
    w.click("开始逐条核验")
    expect(w.button("导出核验统计")).to_be_visible(timeout=30000)
    w.steps+=8
    w.see("7 项同时通过整体与逐条检查","#panel")
    data=json.loads(w.export("导出核验统计"))
    assert data["tested"]==20 and data["inspected"]==7
    assert data["checks"][5]["unchanged"]==1
    assert all(k not in str(data) for k in ("换元","S-promise","query","小满"))
    assert w.el("#panelBody").evaluate("n=>n.scrollWidth<=n.clientWidth+1")
    frame(w,folder,"audit")
    w.click("关闭")
    w.ask("我叫什么")
    w.see("你希望我叫你小满")
    w.send(w.el("#compare"))
    w.see("检查到的任务没有改变")


def voyage(w,folder):
    w.visit(1)
    w.send("答应送信")
    w.send("空手返航")
    w.send("一起修船")
    w.send("用补好的船桨赶潮")
    w.see("搁浅")
    w.send("说「送到了」")
    w.send("等到黎明，拆开回信")
    w.see("我该信谁")
    frame(w,folder,"contradiction")
    w.send("说明实情，向洄声致歉")
    w.see("守灯人臂章")
    w.send("再问起潮汐信")
    w.see("更正")
    w.visit(1)
    w.el("#trace .evidence").first.locator("summary").click()
    a=w.send("试着拿掉这一条")
    assert a["lens"]["action_changed"]
    w.see("暂时拿掉")
    frame(w,folder,"single-cause")


def file_search(w,folder):
    w.visit(3)
    w.click("按文件预览")
    w.click("使用当前格式示例")
    w.send("只预览，不保存")
    w.see("提取到 3 条","#panelBody")
    w.send("确认导入本机")
    w.ask("海盐工程里乔安说过什么")
    w.sources(2)
    w.el(".noteLine").last.click()
    w.see("第 3 行","#trace .evidence[open]")
    follow=w.send("之后")
    assert follow["anchor"]["kind"]=="决定"
    w.see("易溪负责调查")
    frame(w,folder,"file-trace")
    w.send("回到项目")
    w.sources(3)
    w.click("跨项目查人")
    w.field("成员称呼").fill("乔安")
    w.field("查找内容").select_option("署名原文")
    d=w.send("按称呼查找")
    assert d["cross"] and d["matched_topics"]==1 and d["candidates"]==2
    frame(w,folder,"person")
    w.el(".noteLine").last.click()
    d=w.send("之后")
    assert d["topic"]=="海盐工程" and "易溪负责调查" in d["answer"]


def firstday(w,folder):
    w.visit(2)
    w.click("约好考前提醒")
    w.send("同意并查看安排")
    w.see("忘记换上下限")
    frame(w,folder,"exam")
    w.send("今天暂停提醒")
    w.absent("忘记换上下限")
    w.ask("我回来了，有点累")
    w.sources(0)
    w.click("从空白档案体验")
    w.send("进入独立档案")
    w.sources(0)
    expect(w.el(".dayCard")).to_have_count(1)
    w.click("介绍自己")
    w.field("自我介绍").fill("以后叫我小禾吧，我在准备平面向量，做题时请先让我画图")
    w.send("预览要记住的事")
    for c in w.page.get_by_role("checkbox").all():c.check()
    w.send("保存所选")
    w.see("小禾")
    w.see("平面向量")
    frame(w,folder,"firstday")
    w.send("按目标练一道")
    w.see("平面向量")
    w.visit(2)
    w.click("回到演示档案")
    w.send(w.el("#panelFoot .primary"))
    expect(w.el(".dayCard")).to_have_count(3)
    w.see("换元积分")
    w.absent("小禾")


def privacy(w,folder):
    w.visit(5)
    w.click("写入前检查")
    w.click("住址示例")
    w.send("分级预检")
    w.see("拦截 · 未保存","#panelBody")
    w.click("关闭")
    w.send("设置期限 偏好")
    w.click("1 天")
    data=w.send("确认设置期限")
    assert len(data["retention"])==1
    w.see("到期")
    frame(w,folder,"privacy")
    w.send("设置期限 偏好")
    data=w.send("取消期限")
    assert not data["retention"]


def tutor(w,folder):
    w.visit(6)
    d=w.send("按步骤复盘")
    assert d["diagnostic"]["task"]["coeff"]==[2,1,0,2,1]
    w.field("新端点").fill("0,2")
    w.field("微分系数").fill("1/2")
    w.field("积分总值").fill("6")
    frame(w,folder,"tutor")
    preview=w.send("核对三步")
    assert not preview["diagnostic"]["feedback"]["ok"]
    w.see("最后一步数值吻合","#panelBody")
    w.field("确认卡点").select_option("抄写失误")
    data=w.send("确认复盘结果")
    assert data["diagnostic"]["focus"]=="抄写失误"
    w.click("对照上题推导")
    w.see("复盘重点 · 抄写失误","#panelBody")
    w.see("1/2 × (25 − 1) / 2 = 6","#panelBody")
    expect(w.el(".workedLine")).to_have_count(3)
    frame(w,folder,"solution")
    w.click("回到复盘")
    w.click("取一条提示")
    w.send("记录并查看")
    w.see("本题已查看提示")
    w.click("试用记录")
    w.click("先不参加")


def relay(w,folder):
    w.visit(7)
    w.send("独立进程接力")
    w.send("运行调研进程")
    w.send("转到产品站")
    w.see("场景建议")
    frame(w,folder,"choice")
    w.send("本项目选大字优先")
    w.send("转到写作站")
    d=w.send("运行写作进程")
    assert d["network"]["processes"]==3 and d["network"]["next"]=="完成"
    w.see("大字优先")
    w.absent("语音优先")
    frame(w,folder,"relay")
    w.el("#result button").filter(has_text="未决事项 · 来源").first.click()
    w.see("离线","#trace .evidence[open]")
    assert "大字优先" in w.export("导出说明草稿")
    w.send("步道")
    w.send("运行调研进程")
    w.send("转到产品站")
    w.see("语音优先")
    w.send("本项目选语音优先")
    w.send("转到写作站")
    w.send("运行写作进程")
    w.see("语音优先")
    w.absent("大字优先")


def open_seat(w,role,errors):
    # The helper hands the local link to a new page via a normal user click. Never log it.
    with w.page.context.expect_page() as event:
        w.page.get_by_role("link",name="打开"+role+"席位").click()
    page=event.value
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.set_default_timeout(8000)
    x=Walk.__new__(Walk)
    x.page,x.timeout,x.steps=page,9000,0
    x.see("迎新日")
    assert "#" not in x.page.url
    expect(x.el(".rolesBar .selected")).to_have_text(role)
    return x


def meeting(w,folder,errors):
    w.visit(4)
    w.click("新开交接会")
    w.send("创建独立场次",route="/seat")
    host=open_seat(w,"林舟",errors)
    host.send("确认图书馆报告厅")
    host.click("分派新任务")
    host.send("确认分派")
    host.see("入口引导")
    for place,origin,why in (("改到北岸广场","筹备会纪要","预报有雨"),("选在礼堂","会后记录","投影齐全")):
        host.click("收录往届决议")
        for label,value in [("当时决策人","陆予"),("原始出处",origin),("当时决定",place),("当时理由",why)]:
            host.field(label).fill(value)
        host.el('#panelBody input[type="checkbox"]').check()
        host.send("收录往届档案")
    host.see("同日多份记录",".archiveMatches")
    host.send("管理席位",route="/seat")
    host.send("邀请阿岚",route="/seat")
    member=open_seat(host,"阿岚",errors)
    member.field("决策年份").select_option(index=1)
    member.field("查往届").fill("陆予 投影")
    expect(member.el(".pastRecord")).to_have_count(1)
    member.see("选在礼堂",".archiveMatches")
    expect(member.button("撤回往届记录")).to_have_count(0)
    frame(member,folder,"history")
    member.el(".pastRecord button").first.click()
    member.see("会后记录","#trace .evidence[open]")
    member.see("陆予","#trace .evidence[open]")
    member.field("查往届").fill("未选择的场地")
    member.see("没有匹配",".archiveMatches")
    member.click("接手任务")
    member.send("确定接手任务")
    member.click("提交结果")
    member.field("交付说明").fill("室内通道已核对")
    member.send("确定提交结果")
    member.see("待验收")
    host.page.bring_to_front()
    host.send(host.el('#nav [data-t="4"]'))
    host.click("验收任务")
    host.see("室内通道已核对","#panelBody")
    host.send("确定验收任务")
    host.see("已验收")
    frame(host,folder,"meeting")
    host.send("管理席位",route="/seat")
    host.send("邀请访客",route="/seat")
    guest=open_seat(host,"访客",errors)
    guest.absent("入口引导")
    guest.absent("图书馆报告厅")
    guest.absent("北岸广场")
    guest.absent("陆予")
    guest_text=guest.export("导出交接单")
    assert all(x not in guest_text for x in ("室内通道","陆予","北岸广场","会后记录"))
    host.page.bring_to_front()
    host.send("管理席位",route="/seat")
    host.click("撤销访客")
    host.send("撤回席位",route="/seat")
    host.click("完成")
    guest.send(guest.el("#nav button").first,status=403)
    expect(guest.el("#result")).to_be_empty()
    guest.page.close()
    member.page.close()
    host.send(host.el("#nav button").first)
    host.field("查往届").fill("北岸")
    host.click("撤回往届记录")
    host.send("确认撤回往届记录")
    revised=host.export("导出交接单")
    assert "北岸广场" not in revised and "选在礼堂" in revised and "同日多份记录" not in revised and "已验收" in revised
    host.send("管理席位",route="/seat")
    host.click("结束交接会")
    with host.page.expect_response("**/close") as response:host.click("确认结束")
    assert response.value.status==200
    host.steps+=1
    host.page.close()
    return member.steps+guest.steps+host.steps


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--screens",type=Path)
    ap.add_argument("--report",type=Path)
    ap.add_argument("--widths",nargs="+",type=int,default=[1440,360])
    args=ap.parse_args()
    errors=[]
    data={"at":datetime.now(timezone.utc).isoformat(),"runs":[],"external_requests":0}
    if args.screens:args.screens.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=chromium(pw)
        data["browser"]=browser.version
        for width in args.widths:
            with serve(Path(tmp)) as s:
                ctx=browser.new_context(viewport=dict(width=width,height=960 if width>800 else 800),
                    locale="zh-CN",reduced_motion="reduce",device_scale_factor=1)
                ctx.on("requestfailed",lambda r:print("Browser request failed",r.method,r.failure,flush=True))
                w=Walk(browser,s,errors,shared=ctx)
                done=[]
                extra=0
                try:
                    for f in (checklist,voyage,file_search,firstday,privacy,tutor,relay,meeting):
                        if f==meeting:extra+=f(w,args.screens,errors)
                        else:f(w,args.screens)
                        done.append(f.__name__)
                        print(width,f.__name__,"PASS",flush=True)
                    with TemporaryDirectory() as moment_tmp:
                        mark=check_moment(Path(moment_tmp),browser,errors,width=width)
                    done.append("single_new_source_simulated")
                    print(width,done[-1],"PASS",flush=True)
                    data["runs"].append(dict(width=width,actions=w.steps+extra+mark["steps"],journeys=done,moment=mark))
                finally:
                    ctx.close()
        browser.close()
    assert not errors,errors
    if args.report:args.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n","utf-8")


if __name__=="__main__":main()
