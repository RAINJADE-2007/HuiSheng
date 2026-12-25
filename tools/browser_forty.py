"""Chromium journeys through the new controls. Synthetic examples and local UI only.
With --exe the browsers connect to two separately started Windows executables.
No screenshots are taken of receiver secrets, invitation codes, receipts or keys.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from hashlib import sha256
import argparse,sys,json
from browser_check import Walk,serve,chromium,expect,sync_playwright,HOME
from browser_thirty import photo
from pair_check import launch
sys.path.insert(0,str(HOME))
from cohort_order import example

def shot(w,folder,name):
    photo(w,folder,name)
    if w.el("#panel").is_visible():
        errors=w.page.evaluate("""()=>[...document.querySelectorAll('dialog[open] .cutTrial,dialog[open] .cutCheck,dialog[open] .cutStats,dialog[open] .box,dialog[open] .row,.dialogFoot')].filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+3).map(n=>n.className)""")
        assert not errors,(name,errors)

def notes(w,d):
    w.visit(3)
    w.click("循线找")
    w.field('记得的线索').fill("信 图")
    hit=w.send("查找原文")
    assert hit["guide"][0]["basis"]=="散字相近"
    w.see('散字相近')
    shot(w,d,'loose')
    w.send("返回项目提问")
    w.click("按文件预览")
    w.click("试试同名作者")
    data=w.send("只预览，不保存")
    assert data["count"]==4
    shot(w,d,"import")
    w.send("确认导入本机")
    w.send("核对署名")
    w.field("筛选署名").fill("舟")
    w.el(".identityChoice").filter(has_text="舟一").click()
    w.el(".identityChoice").filter(has_text="舟二").click()
    r=w.send("并看原文")
    assert len(r["evidence"])==3
    w.see("舟一")
    w.see("舟二")
    shot(w,d,"author")
    w.send("清空选择")
    w.el(".identityChoice").filter(has_text="舟一").click()
    r=w.send("并看原文")
    assert len(r['evidence'])==2 and "蓝色" not in r['answer']

def school(w,d):
    w.visit(6)
    w.send("分数阶梯")
    w.click("对照选题依据")
    assert not w.send("使用模拟汇总")["used"]
    w.click("保留原题")
    for label,text in zip(["公分母","左分子","右分子","最终差值"],["12","8","2","7/12"]):
        w.field(label).fill(text)
    w.send("核对分数")
    w.send("确认分数复盘")
    w.click("对照选题依据")
    r=w.send("使用模拟汇总")
    assert r["used"]==1 and r["personalized"]
    w.see("1 道个人记录","#panelBody")
    shot(w,d,"order")
    w.page.get_by_text("使用已授权的同题组汇总",exact=True).click()
    w.field("已授权的本机汇总").set_input_files(dict(name="example.json",mimeType="application/json",
       buffer=json.dumps(example()).encode()))
    assert w.send("读取并比较")["options"]==r["options"]
    w.click("保留原题")
    w.click('预约隔日回看')
    w.field('那时是怎么想的').select_option("只变了分母")
    w.field("隔几天再看").select_option("3 天")
    shot(w,d,"book")
    r=w.send("记下预约")
    planned=r["fraction"]["delay"]
    assert planned['status']=="等待" and 'exercise' not in planned
    w.see("只变了分母")
    shot(w,d,"waiting")
    month=w.send("我的学习月历")
    assert month["learning"]["fraction_due"]==planned["due"]
    w.send("查看分数预约")
    w.send("撤回这次预约")
    after=w.send("确认撤回")
    assert after["fraction"]["delay"]["status"]=="可预约"
    assert after["fraction"]["attempts"]==1

def tower(w,d):
    w.visit(1)
    for label in ("答应送信","空手返航","一起修船","用补好的船桨赶潮","说「送到了」","等到黎明，拆开回信","说明实情，向洄声致歉"):
        r=w.send(label)
    assert r["fog"]["offer"]["signal"]=="守灯"
    w.page.get_by_text("一件事，两种约定 · 只预演",exact=True).click()
    w.click("都去鸣铃")
    w.see("重新约定")
    shot(w,d,"duet")
    w.field("雾夜约定").fill("能换个岗吗")
    assert not w.send("请洄声先复述")["understood"]
    expect(w.button("对，就这样约定")).to_have_count(0)
    w.click("先不答应")
    w.field("雾夜约定").fill("铃归我了")
    assert w.send("请洄声先复述")["decision"]=="鸣铃"
    w.see("我负责守灯","#panelBody")
    shot(w,d,"heard")
    w.click("先不答应")
    change=w.send("和洄声换班")
    assert change["fog"]["pledge"]=="鸣铃"
    r=w.send("拉响铜铃")
    assert r["fog"]["route"]=="并肩值守"
    w.send("回到陪伴页问起雾夜")
    w.see("换班",".dayCard.current")

def private(w,d):
    w.visit(2)
    w.click("这次先不提")
    w.field("本次问题").fill("今天学什么")
    for item in ("称呼","偏好"):
        w.page.get_by_role("checkbox",name=item,exact=True).check()
    shot(w,d,"private-choice")
    d1=w.send("按这次选择回答")
    assert d1["this_time"]==["称呼","偏好"]
    assert all("小满" not in v["answer"] for v in d1["snapshots"])
    assert w.send(w.el("#compare"))["this_time"]==["称呼","偏好"]
    response=w.ask("今天学什么，这次别用偏好，这次别叫我名字")
    assert set(response["this_time"])=={"偏好","称呼"}
    w.absent("小满",".dayCard.current")
    w.absent("先独立试一次","#trace")
    shot(w,d,"once")
    w.send("今天学什么")
    w.see("先独立试一次",".dayCard.current")
    w.visit(5)
    w.send("撤回目标")
    w.click("用自己的问题核对")
    w.field("第 1 问").fill("今天的目标是什么，先练哪一题")
    w.click("再加一问")
    w.field("第 2 问").fill("我叫什么名字")
    probe=w.send("只预演，不撤回")
    assert [q["answer_changed"] for q in probe["trials"]]==[True,False]
    w.see("暂不使用","#panelBody")
    shot(w,d,"preflight")
    data=w.send("确认撤回并重问")
    assert all(row["matches_preview"] and row["source_absent"] for row in data["receipt"]["custom"])
    w.see("2 / 2 与预演一致")
    expect(w.el("#panelBody")).to_be_empty()
    w.page.get_by_text("影响报告",exact=False).filter(has_text="组同题复查").first.click()
    blob=w.export("导出影响报告")
    assert "先练哪一题" not in blob and "换元积分" not in blob
    shot(w,d,"verified")

def relay(w,d):
    w.visit(7)
    w.send("确认大字优先")
    w.send("独立进程接力")
    r=w.send("进入产品站设置连续执行")
    forecast=r["network"]["estimate"]
    assert len(forecast["steps"])==3
    w.page.get_by_text("按预算连续执行",exact=True).click()
    w.click("少一字节")
    shot(w,d,"onebyte")
    assert w.send("按精简预算接力")["network"]["turns"]==2
    w.page.get_by_text("按预算连续执行",exact=True).click()
    w.click("刚好够精简版")
    n=w.send("按精简预算接力")["network"]
    assert sum(r["input"] for r in n["runs"])==forecast["lean"] and n["turns"]==3
    assert "大字优先" in w.export("导出说明草稿")
    z=json.loads(w.export("导出收发统计"))
    assert z==n['traffic'] and z['measured_bytes']==sum(r["input"]+r["output"] for r in n['runs'])
    shot(w,d,"delivered")

def committee(a,b,d):
    a.visit(4)
    a.send("林舟")
    a.send("确认图书馆报告厅")
    a.click("问交接记录")
    r=a.send("今年场地谁定的？")
    assert r["inquiry"]["refs"]
    a.see("图书馆报告厅")
    shot(a,d,"ask")
    a.send('访客')
    expect(a.button("问交接记录")).to_have_count(0)
    a.absent("图书馆报告厅")
    a.send("林舟")
    b.visit(4)
    b.click("接收离线交接")
    code=b.send("为邀请生成接收码")["code"]
    a.send("离线交接与回执")
    shot(a,d,"invitation")
    a.field("新成员接收码").fill(code)
    invitation=a.send("只发邀请")["invite"]
    assert '报告厅' not in invitation
    b.field("邀请件").fill(invitation)
    request=b.send("生成取件申请")["request"]
    b.absent("图书馆报告厅","#panelBody")
    a.field("取件申请").fill(request)
    release=a.send("确认本版并放行")["sealed"]
    b.field("放行件").fill(release)
    card=b.send("核对放行件")["card"]
    assert card["decision"]=="图书馆报告厅"
    b.see("图书馆报告厅","#panelBody")
    shot(b,d,"opened")
    ack=b.send("确认收到，生成回执")["ack"]
    a.click("收回执")
    a.field("回执").fill(ack)
    assert a.send("核对当前版本")["verified"]
    a.send("返回交接单")
    a.see("本版回执已核对","#actions")
    a.send("确认露天广场")
    a.absent("本版回执已核对","#actions")
    b.click("关闭")


def public_cases(w,d):
    w.reset()
    w.visit(3)
    w.click("按文件预览")
    table=w.send("三校迎新转述")
    assert "科艺中心" in table["csv"]
    assert w.send("只预览，不保存")["count"]==3
    r=w.send("确认导入本机")
    assert len(r["evidence"])==3 and all(e['citation'] for e in r['evidence'])
    w.see("公开资料转述","#trace")
    w.el("#trace summary").first.click()
    expect(w.el("#trace details[open] .publicLink")).to_have_count(1)
    shot(w,d,"public-notes")
    w.visit(4)
    w.send("林舟")
    for org in ("华南理工大学","东莞理工学院","厦门大学"):
        assert len(w.send("看校方公开案例")["cases"])==3
        w.field("公开案例单位").select_option(org)
        expect(w.button("收录这一条")).to_be_disabled()
        w.el('#panelBody input[type="checkbox"]').check()
        if org=='厦门大学':shot(w,d,"public-source")
        r=w.send("收录这一条")
        assert org in r["answer"] and len(r["inquiry"]["refs"])==1
    w.send("新成员")
    w.click("问交接记录")
    w.field("交接问题").fill("2023年8月31日谁定的？")
    r=w.send("带出处回答")
    assert len(r["inquiry"]["refs"])==2
    w.see("不同单位")
    shot(w,d,"public-same-day")
    w.click("问交接记录")
    r=w.send("2023-08-31 · 东莞理工学院")
    assert len(r["inquiry"]["refs"])==1 and "华南理工" not in r["answer"] and "学硕" in r["answer"]
    assert "公开资料转述" in w.export("导出交接单")
    w.send("访客")
    w.absent("室内接待区")
    assert "学硕" not in w.export("导出交接单")
    w.reset()

def groups(w,d):
    w.reset()
    for t in [3,4,6,1,2,5,7]:
        data=w.visit(t)
        w.click("组合核对")
        count=min(len(data["evidence"]),5)
        if t==3:shot(w,d,"select")
        obj=w.send("检查全部组合")
        assert obj["export"]["tested"]==2**count-1 and obj["same_snapshot"]
        expect(w.el(".cutTrial")).to_have_count(2**count-1)
        w.el(".cutTrial summary").first.click()
        if t in (3,4,6):shot(w,d,"combo"+str(t))
        exp=json.loads(w.export("导出组合统计"))
        assert exp==obj["export"] and all(type(v) in (bool,int) for v in exp.values())
        w.click("完成")
        expect(w.el("#panelBody")).to_be_empty()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--screens",type=Path)
    p.add_argument("--widths",type=int,nargs="+",default=[1440,360])
    p.add_argument("--only",nargs="+")
    p.add_argument("--exe",type=Path)
    a=p.parse_args()
    if a.screens:a.screens.mkdir(parents=True,exist_ok=True)
    runs=[]
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        browser=chromium(pw)
        version=browser.version
        for width in a.widths:
            dir=Path(tmp)/str(width);dir.mkdir()
            for label in ('a','b'):(dir/label).mkdir()
            with (launch(a.exe) if a.exe else serve(dir/'a')) as first,(launch(a.exe) if a.exe else serve(dir/'b')) as second:
                errors=[]
                w=Walk(browser,first,errors,width=width,height=920 if width>=900 else 805)
                peer=Walk(browser,second,errors,width=width,height=920 if width>=900 else 805)
                outcomes={}
                try:
                    for fn in (notes,committee,school,tower,private,relay,public_cases,groups):
                        if a.only and fn.__name__ not in a.only:continue
                        before=w.steps+peer.steps
                        if fn==committee:fn(w,peer,a.screens)
                        else:fn(w,a.screens)
                        completed=w.steps+peer.steps-before
                        outcomes[fn.__name__]=completed
                        print(width,fn.__name__,"PASS",completed,flush=True)
                    assert not errors and not w.failed and not peer.failed,(errors,w.failed,peer.failed)
                    runs.append(dict(width=width,actions=w.steps+peer.steps,passed=outcomes,errors=len(errors)))
                except Exception:
                    print("Failed at",fn.__name__,w.steps,peer.steps,errors[:3])
                    if fn!=committee and a.screens:w.page.screenshot(path=str(a.screens/"failure.png"),full_page=True)
                    raise
                finally:w.page.close();peer.page.close()
        browser.close()
    out=dict(at=datetime.now(timezone.utc).isoformat(),browser=version,binary=bool(a.exe),runs=runs,
        exe_sha256=sha256(a.exe.read_bytes()).hexdigest() if a.exe else None)
    if a.report:a.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if __name__=='__main__':main()
