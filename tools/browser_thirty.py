"""Replay the third jury pass with two browser widths and temporary isolated stores."""
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
from browser_check import Walk,serve,chromium,expect,sync_playwright
from browser_twenty import frame


def photo(w,d,name):
    frame(w,d,name)
    panel=w.el("#panel")
    if panel.is_visible():
        assert w.el("#panelBody").evaluate("n=>n.scrollWidth<=n.clientWidth+1"),name
    errors=w.page.evaluate("""()=>[...document.querySelectorAll('.box,.ledgerRow,.tideCard,.dayCard,.actions,.stepInput,.study-days,.fraction-grid,.sourceDetail,.noteLine')].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+3).map(n=>n.className)""")
    assert not errors,(name,errors)


def roots(w,d):
    w.visit(3)
    w.click("循线找")
    w.click("港区 信号 地图")
    a=w.send("查找原文")
    assert a['evidence'][0]['ref']=='S-journal'
    expect(w.el(".noteLine mark").first).to_be_visible()
    w.el(".noteLine").first.click()
    w.see("没有信号","#trace .evidence[open]")
    photo(w,d,"clue")
    w.click("再加一条线索")
    w.field("必须包含的原话").fill("没有信号")
    w.click("只看日记")
    w.click(a["evidence"][0]["day"])
    photo(w,d,"narrow")
    narrowed=w.send("查找原文")
    assert len(narrowed['evidence'])==1 and narrowed['evidence'][0]['ref']=="S-journal"
    assert narrowed["clue"]["source"]=="日记" and "“没有信号”" in narrowed["question"]
    assert narrowed["clue"]["window"]==[a["evidence"][0]["day"]]*2
    same=w.send(w.el("#compare"))
    assert same["question"]==narrowed["question"] and same["comparison"]["without_hits"]==0
    assert same["comparison"]["task_changed"] and same["clue"]==narrowed["clue"]
    w.send("返回项目提问")
    w.send("查看决策脉络")
    w.see("有后续")
    w.sources(3)
    photo(w,d,"thread")
    w.click("按文件预览")
    w.field("文件格式").select_option("分日聊天 TXT")
    w.click("使用当前格式示例")
    w.send("只预览，不保存")
    w.see("第 3–4 行","#panelBody")
    photo(w,d,"daylog")
    w.send("确认导入本机")
    w.send("查看决策脉络")
    w.see("补灯")
    w.sources(3)
    w.el(".noteLine").first.click()
    w.see("09:18","#trace .evidence[open]")
    photo(w,d,"source-time")


def committee(w,d):
    w.visit(4)
    w.send("林舟")
    w.send("确认图书馆报告厅")
    w.send("阿岚")
    w.click("整理工作消息")
    w.click("填入虚构工作消息")
    w.send("预检工作消息")
    w.see("跳过 1 行","#panelBody")
    w.absent("失眠","#panelBody")
    photo(w,d,"screening")
    w.send("已获授权，仅送审第 2 行")
    w.click("取消送审")
    w.see("请重新读取", "#panelBody")
    w.send("确认取消送审")
    w.absent("侧门分流")
    w.click("整理工作消息")
    w.click("填入虚构工作消息")
    w.send("预检工作消息")
    w.send("已获授权，仅送审第 2 行")
    w.send("新成员")
    w.absent("侧门分流")
    w.send("林舟")
    photo(w,d,"review")
    w.send("核对后收录")
    w.send("新成员")
    assert '侧门分流' in w.export("导出交接单")
    w.send("访客")
    assert '侧门分流' not in w.export("导出交接单")
    w.send("林舟")
    w.click("撤回工作摘录")
    w.send("确认撤回")
    w.absent("侧门分流")


def lesson(w,d):
    w.visit(6)
    w.send("按步骤复盘")
    for x,t in zip(["新端点","微分系数","积分总值"],["0,2","1/2","6"]):w.field(x).fill(t)
    w.send("核对三步")
    w.field("当时怎么想的").select_option("直接沿用原区间")
    photo(w,d,"reflect")
    w.send("确认复盘结果")
    w.send("换个问法自测")
    w.see("反推")
    w.field("自测答案").fill("3,1")
    w.click("确认自测答案")
    w.send("提交并看参考")
    w.see("这次吻合")
    photo(w,d,"reverse")
    w.send("我的学习月历")
    w.see("直接沿用原区间")
    w.see("变式首答吻合 1 / 1 次")
    expect(w.el(".activity")).to_have_count(30)
    expect(w.el(".weekday")).to_have_count(7)
    w.see("学习月历","#scene")
    w.el('.activity[aria-current]').click()
    w.see("本人确认 1 次")
    assert w.el('.activity').first.evaluate("e=>Array.from(e.parentNode.children).indexOf(e)%7===(new Date(e.title.slice(0,10)+'T12:00:00Z').getUTCDay()+6)%7")
    photo(w,d,"month")
    w.click("预览可分享的统计")
    out=w.export("只导出次数")
    assert '本人确认 1' in out and '原区间' not in out and '202' not in out
    w.steps+=1
    w.send("回到错题本")
    w.send("分数阶梯")
    w.see("暂无独立作答依据")
    w.click("自己选这一题")
    w.field("这次想练的步骤").select_option(index=2)
    photo(w,d,"choice")
    picked=w.send("确认换题并记录")
    assert picked["fraction"]["picked"]=="分子相减" and picked["fraction"]["attempts"]==0
    assert picked['fraction']['task']['index']!=0
    reopened=w.send(w.el("#reload"))
    assert picked["fraction"]["task"]==reopened["fraction"]["task"]
    w.send("撤回本题选择")
    w.see("分数自选", "#panelBody")
    original=w.send("确认撤回")
    assert not original['fraction']['picked'] and original['fraction']['task']['index']==0
    for x,t in zip(["公分母","左分子","右分子","最终差值"],["12","3","2","7/12"]):w.field(x).fill(t)
    w.see("分数阶梯","#scene")
    photo(w,d,"fractions")
    w.send("核对分数")
    w.see("等值改写","#panelBody")
    w.click("暂不记录")
    expect(w.button("自己选这一题")).to_have_count(0)
    w.see("可以修改后再核对")
    w.field("左分子").fill("9")
    w.send("核对分数")
    w.see("核对后完成","#panelBody")
    w.send("确认分数复盘")
    w.see("核对后完成 1 次")
    w.send("我的学习月历")
    w.see("确认 2 次")
    photo(w,d,"revised")
    w.toggle()
    w.sources(0)
    w.absent("直接沿用")
    w.toggle()


def fog(w,d):
    w.visit(1)
    for label in ("答应送信","空手返航","一起修船","用补好的船桨赶潮","说「送到了」","等到黎明，拆开回信","说明实情，向洄声致歉"):
        w.send(label)
    w.field("雾夜约定").fill("这次我答应守好塔灯")
    w.send("按这句话约定")
    w.page.get_by_text("在同一份记忆上预演两个结局",exact=True).click()
    photo(w,d,"vow-paths")
    w.send("护住灯芯")
    w.see("并肩值守")
    w.send("回到陪伴页问起雾夜")
    w.see("并肩值守",".dayCard.current")


def profile(w,d):
    w.visit(2)
    w.click("一次更正几件事")
    w.el("#panelBody textarea").fill("我不学换元积分了，改学平面向量。不要叫我小满了，改叫阿禾。")
    w.send("预览要记住的事")
    w.el('#panelBody input[type=checkbox]').first.check()
    photo(w,d,"correct")
    w.send("保存所选")
    w.see("平面向量",".dayCard.current")
    w.visit(5)
    w.click("跨日撤回")
    w.send("查看撤回范围")
    w.see("第 7、30 天","#panelBody")
    photo(w,d,"withdraw")
    data=w.send("确认跨日撤回目标")
    assert data["receipt"]["remaining"]==0 and len(data["receipt"]["checks"])>=13
    w.visit(2)
    w.absent("平面向量",".dayCard.current")
    w.absent("定积分",".days")
    photo(w,d,"revoked")


def workers(w,d):
    w.visit(7)
    w.send("确认大字优先")
    w.send("独立进程接力")
    w.send("进入产品站设置连续执行")
    w.page.get_by_text("按预算连续执行",exact=True).click()
    w.field('输入预算').fill('20')
    w.send('同意按预算接力')
    w.see("预算","#message")
    w.page.get_by_text("按预算连续执行",exact=True).click()
    w.send("同意按预算接力")
    w.see("说明草稿")
    assert '大字优先' in w.export("导出说明草稿")
    photo(w,d,"completed")
    w.send("步道")
    w.send("进入产品站设置连续执行")
    w.page.get_by_text("按预算连续执行",exact=True).click()
    w.send("同意按预算接力")
    w.see('适用性','#message')
    photo(w,d,"paused")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--screens",type=Path)
    p.add_argument("--widths",type=int,nargs="+",default=[1440,360])
    p.add_argument("--only",nargs="+")
    p.add_argument("--exe",type=Path)
    args=p.parse_args()
    from pair_check import launch
    if args.screens:args.screens.mkdir(parents=True,exist_ok=True)
    runs=[]
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        browser=chromium(pw)
        version=browser.version
        for width in args.widths:
            with (launch(args.exe) if args.exe else serve(Path(tmp))) as s:
                errors=[]
                w=Walk(browser,s,errors,width=width,height=920 if width>=900 else 800)
                outcomes={}
                try:
                    for fn in (roots,committee,lesson,fog,profile,workers):
                        if args.only and fn.__name__ not in args.only:continue
                        before=w.steps
                        fn(w,args.screens)
                        outcomes[fn.__name__]=w.steps-before
                        print(width,fn.__name__,"PASS",w.steps-before,flush=True)
                    assert not errors,errors
                    runs.append(dict(width=width,actions=w.steps,passed=outcomes))
                except Exception:
                    print(errors,w.el("#panelError").text_content(),w.el("#message").text_content())
                    if args.screens:w.page.screenshot(path=str(args.screens/"failure.png"),full_page=True)
                    raise
                finally:w.page.close()
        browser.close()
    out=dict(at=datetime.now(timezone.utc).isoformat(),browser=version,binary=bool(args.exe),runs=runs)
    if args.report:args.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":main()
