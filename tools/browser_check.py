"""Exercise the real local HTTP server in Chromium. Does not publish or read a key."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import argparse
import json
import sys

from playwright.sync_api import expect, sync_playwright

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))
from demo_server import Server
from test_review import Wire
from cloud_samples import SampleService
from fixtures import QUERIES


@contextmanager
def serve(root, **kwargs):
    with Server(root, **kwargs) as server:
        t = Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            yield server
        finally:
            server.shutdown()
            t.join(timeout=10)


def chromium(playwright, channel=None):
    if channel:
        return playwright.chromium.launch(channel=channel, headless=True)
    for name in ["msedge", "chrome", None]:
        try:
            return playwright.chromium.launch(channel=name, headless=True)
        except Exception:
            if name is None:
                raise


class Walk:
    def __init__(self, browser, server, errors, *, width=1440, height=960, shared=None):
        self.page = (
            shared.new_page()
            if shared
            else browser.new_page(
                viewport=dict(width=width, height=height),
                device_scale_factor=1,
                reduced_motion="reduce",
                locale="zh-CN",
            )
        )
        self.page.on("pageerror", lambda e: errors.append(str(e)))
        self.failed=[]
        self.page.on("requestfailed",lambda r:self.failed.append((r.method,r.failure)))
        self.page.on(
            "console",
            lambda event: (
                errors.append(event.text[:200]) if "Content Security Policy" in event.text else None
            ),
        )
        self.page.set_default_timeout(8000)
        self.timeout = 65000 if server.cloud and not isinstance(server.cloud.api, Wire) else 9000
        self.page.goto(server.origin)
        self.wait()
        expect(self.el("#result")).not_to_be_empty()
        self.steps = 0

    def el(self, query):
        return self.page.locator(query)

    def button(self, label):
        return self.page.get_by_role("button", name=label, exact=True)

    def field(self, label):
        return self.page.get_by_label(label, exact=True)

    def click(self, label):
        self.button(label).click()

    def wait(self):
        expect(self.el("#workspace")).to_have_attribute("aria-busy", "false", timeout=self.timeout)

    def send(self, target, *, status=200, route="/demo"):
        if isinstance(target, str):
            target = self.button(target)
        sent=[]
        def observe(request):
            if request.url.endswith(route):sent.append(request.method)
        self.page.on("request",observe)
        try:
            with self.page.expect_response("**" + route, timeout=self.timeout) as response:
                if callable(target):
                    target()
                else:
                    target.click()
            r = response.value
        except Exception:
            # Diagnose missed clicks separately from transport failures. No request bodies,
            # credentials, URLs, notes or original response text in the report.
            if not self.page.is_closed():
                print("等待操作失败",self.steps,route,"requests",sent,"failed",getattr(self,"failed",[])[-3:],
                    self.page.evaluate("""()=>({width:innerWidth,active:document.querySelector('#nav [aria-current=true]')?.dataset.t,
                     busy:document.getElementById('workspace')?.getAttribute('aria-busy'),
                     open:document.querySelector('dialog')?.open,error:document.getElementById('message')?.className,
                     state:document.readyState})"""),flush=True)
            raise
        finally:
            self.page.remove_listener("request",observe)
        if r.status != status:
            raise AssertionError((self.steps, r.status, r.json().get("error", "缺少预期错误")))
        self.wait()
        self.steps += 1
        return r.json()

    def visit(self, t):
        data = self.send(self.el('#nav [data-t="' + str(t) + '"]'))
        expect(self.el("#code")).to_contain_text("T" + str(t))
        return data

    def toggle(self):
        return self.send(self.el("#toggle"))

    def ask(self, text):
        q = self.field("提问")
        q.fill(text)
        return self.send(lambda: q.press("Enter"))

    def see(self, text, selector="#result"):
        expect(self.el(selector)).to_contain_text(text)

    def absent(self, text, selector="#result"):
        expect(self.el(selector)).not_to_contain_text(text)

    def sources(self, n):
        expect(self.el("#trace .evidence")).to_have_count(n)

    def export(self, label):
        with self.page.expect_download() as d:
            self.click(label)
        return d.value.path().read_text("utf-8")

    def reset(self):
        self.el("#reset").click()
        self.send("确认重置")
        expect(self.el(".dayCard")).to_have_count(3)


def walk_offline(w, other):
    w.see("换元积分", ".dayCard.current")
    w.sources(3)
    w.button("查看 3 条引用").first.click()
    w.see("第 7 天", "#trace")
    w.el("#trace summary").nth(1).click()
    w.see("定积分", "#trace .evidence[open]")
    w.toggle()
    w.sources(0)
    w.absent("小满")
    w.toggle()
    w.send("我回来了")
    w.see("答辩通过了")
    w.send("我回来了，有点累")
    w.see("先歇一会儿")
    w.absent("答辩")
    w.send(w.el("#reload"))
    w.see("先歇一会儿")
    w.click("记一笔")
    w.click("我担心演讲")
    w.send("保存并提问")
    w.see("演讲", ".current")
    w.click("记一笔")
    w.click("请别再提演讲")
    w.send("保存并提问")
    w.absent("演讲", ".current")
    w.absent("演讲", "#trace")
    other.send("重新读取")
    other.see("先独立试一次")
    w.visit(5)
    w.click("更正偏好")
    w.field("新的偏好").fill("先画图再计算")
    w.send("保存更正")
    w.see("先画图再计算", "#result .box")
    w.see("旧来源剩余 0 条", ".receipt")
    w.see("引用 3 → 3 条", ".receipt")
    other.see("其他页面已更改", "#message")
    expect(other.el("#result")).to_be_empty()
    expect(other.el("#trace")).to_be_empty()
    other.send("重新读取")
    other.see("先画图再计算")
    w.visit(2)
    w.send("按习惯练习")
    expect(w.el(".mapping")).to_have_count(2)
    w.see("先画图再计算", ".studyPlan")
    w.visit(5)
    w.click("撤回偏好")
    w.send("确认撤回")
    w.absent("先画图再计算")
    w.see("引用 3 → 2 条", ".receipt")
    w.sources(2)
    w.send(w.el("#reload"))
    w.absent("先画图再计算")
    w.visit(2)
    w.absent("先画图再计算", ".current")
    w.visit(5)
    w.click("清空当前画像，从头体验")
    w.send("清空画像")
    w.sources(0)
    w.see("没有画像条目")
    w.click("记一笔")
    w.click("叫我阿禾")
    w.send("保存并提问")
    w.see("阿禾")
    w.reset()
    w.visit(1)
    w.see("灯塔亮了")
    w.send("一起夜航")
    w.see("外海")
    w.send("问洄声还记得吗")
    w.see("外海航线", ".current")
    w.visit(1)
    w.send("空手返航")
    w.see("留港修船")
    w.send("一起修船")
    w.send("问洄声还记得吗")
    w.see("船桨", ".current")
    w.absent("外海航线", ".current")
    w.visit(1)
    w.click("忘掉约定")
    w.send("确认撤回")
    w.sources(0)
    w.send("约好带回灯油")
    w.see("灯还没有亮")
    w.send("带回灯油")
    w.see("灯塔亮了")
    w.visit(3)
    w.sources(3)
    w.send("上周为什么推迟")
    w.sources(2)
    w.el(".noteLine").first.click()
    expect(w.el("#trace .evidence[open]")).to_have_count(1)
    w.send("后来有什么进展")
    w.see("复测结果")
    w.sources(1)
    w.click("导入资料")
    sample = json.loads(w.export("下载示例 JSON"))
    w.field("项目名称").fill("风筝计划")
    w.field("原文").fill("风筝改用蓝色，方便海边观察。")
    w.send("导入并检索")
    w.ask("风筝计划是什么颜色")
    w.see("蓝色")
    w.ask("未知计划有什么记录")
    w.sources(0)
    w.click("导入资料")
    w.field("本机资料文件").set_input_files(
        dict(
            name="sample.json",
            mimeType="application/json",
            buffer=json.dumps(sample, ensure_ascii=False).encode(),
        )
    )
    w.send("导入并检索")
    w.see("阿禾")
    w.el(".noteLine").first.click()
    w.el("#trace .evidence[open]").get_by_role("button",name="撤回这条资料",exact=True).click()
    w.send("确认撤回")
    w.see("已移除", "#message")
    w.visit(4)
    w.see("有分歧")
    w.send("访客")
    w.sources(1)
    w.absent("阿岚")
    assert "阿岚" not in w.export("导出交接单")
    w.send("林舟")
    w.send("确认图书馆报告厅")
    w.send("新成员")
    w.see("已裁决")
    book = w.export("导出交接单")
    assert "图书馆报告厅" in book and "转接线" in book and "私人安排" not in book
    w.send("阿岚")
    w.click("补充提案")
    w.field("提案").fill("音乐教室")
    w.field("理由").fill("有遮雨连廊。")
    w.send("加入讨论")
    w.see("有分歧")
    w.visit(6)
    w.see("忘记换上下限 · 2 次")
    w.el(".tip summary").click()
    w.see("两个端点", ".tip")
    w.field("练习答案").fill("还没做")
    w.send("检查答案", status=400)
    w.see("2 次")
    w.field("练习答案").fill("0,2")
    w.send("检查答案")
    w.see("忘记换上下限 · 3 次")
    w.field("练习答案").fill("１，５")
    w.send("检查答案")
    w.see("遗漏常数因子")
    w.send("问洄声「我卡在哪一步」")
    w.see("遗漏常数因子", ".current")
    w.send("去做针对练习")
    w.field("练习答案").fill("2/6")
    w.send("检查答案")
    w.see("这一轮练完了")
    w.click("记录一道错题")
    w.field("当时的思路").fill("忘了重新代入端点")
    w.send("保存错题")
    w.see("u=3x+2")
    w.visit(7)
    w.send("调研")
    w.send("发送交接单")
    w.send("产品")
    w.send("验收上一份交接单")
    w.see("已验收")
    w.send("确认大字优先")
    w.see("旧交接单已失效")
    w.send("发送交接单")
    w.send("写作")
    expect(w.button("导出说明草稿")).to_have_count(0)
    w.send("验收上一份交接单")
    w.see("导览方式")
    draft = w.export("导出说明草稿")
    assert "大字优先" in draft and "内部草稿" not in draft
    w.send("产品")
    w.send("确认语音优先")
    w.send("写作")
    w.see("旧交接单已失效")
    expect(w.button("导出说明草稿")).to_have_count(0)
    w.reset()
    for t in range(1, 8):
        w.visit(t)
        d = w.toggle()
        assert d["empty"] and not d["evidence"]
        w.sources(0)
        assert w.toggle()["evidence"]
    return w.steps + other.steps


def ten_rounds(w,folder=None):
    start=w.steps
    def snapshot(name):
        width=w.page.viewport_size["width"]
        assert w.page.evaluate("document.documentElement.scrollWidth")<=width,name
        if w.el("#panel").is_visible():
            assert w.el("#panelBody").evaluate("e=>e.scrollWidth<=e.clientWidth+1"),"dialog "+name
        if folder:w.page.screenshot(path=folder/f"{name}-{width}.png",full_page=not w.el("#panel").is_visible())

    for t in range(1,8):
        w.visit(t)
        pair=w.send(w.el("#compare"))
        assert pair["comparison"]["changed"] and pair["progress"]==t
        w.see("同一问题，回答发生变化")
    w.send("查看验收清单")
    w.see("7 / 7 项已见差异","#panel")
    audit=json.loads(w.export("导出核验统计"))
    assert audit["completed"]==7 and all("question" not in r for r in audit["checks"])
    snapshot("overview")
    w.click("关闭")
    w.visit(2)
    w.click("介绍自己")
    w.click("填入虚构示例")
    w.send("预览要记住的事")
    expect(w.button("保存所选")).to_be_disabled()
    w.page.get_by_role("checkbox").nth(0).check()
    w.page.get_by_role("checkbox").nth(1).check()
    snapshot("choose")
    w.send("保存所选")
    w.see("阿禾",".current")
    w.see("先独立试一次",".current")
    d=w.send("按目标练一道")
    w.field("目标练习答案").fill("733")
    w.send("核对这道题")
    w.see("再试一次")
    snapshot("short")
    w.reset()
    w.visit(1)
    w.send("留岸观星")
    w.see("塔门上的北极星")
    w.send("带回灯油")
    w.send("一起观星")
    snapshot("story")
    w.send("问洄声还记得吗")
    w.see("观星台",".current")
    w.visit(1)
    w.send("忘掉约定")
    w.see("将影响 5 条来源","#panel")
    w.send("确认撤回")
    w.visit(5)
    w.el("#result details.tip summary").first.click()
    receipt=json.loads(w.export("导出影响报告"))
    assert receipt["deleted"]==5 and receipt["remaining"]==0 and "观星台" not in str(receipt)
    snapshot("impact")
    w.visit(3)
    w.click("载入两个月样本")
    w.send("载入并追问")
    w.sources(2)
    w.send("星港计划有没有断网")
    w.sources(1)
    w.el(".noteLine").first.click()
    w.see("没有信号","#trace details[open]")
    snapshot("notebook")
    w.send("星港有什么进展")
    w.sources(0)
    w.visit(4)
    w.send("林舟")
    w.send("确认图书馆报告厅")
    w.send("阿岚")
    w.send("认领检查")
    w.click("完成检查")
    w.field("检查结果").fill("已备好备用设备")
    w.send("提交复核")
    w.send("林舟")
    w.send("复核通过")
    w.send("新成员")
    assert "已备好备用设备" in w.export("导出交接单")
    snapshot("club")
    w.send("访客")
    assert "已备好备用设备" not in w.export("导出交接单")
    w.visit(6)
    for value in ("1,5","1/3"):
        w.field("练习答案").fill(value)
        w.send("检查答案")
    w.click("模拟 7 天后再测")
    snapshot("review")
    w.field("复测答案").fill("2,11")
    w.send("提交模拟答案")
    w.see("复测答对 1 / 1 次")
    w.visit(7)
    w.send("确认大字优先")
    w.send("发送交接单")
    w.send("写作")
    w.absent("导览方式")
    w.send("验收上一份交接单")
    w.el("#result details.tip summary").first.click()
    w.see("UTF-8")
    snapshot("relay")
    w.reset()
    return w.steps-start


def mobile(w, folder):
    checks = 0
    for width, height in ((320, 750), (390, 844), (768, 1024), (1050, 768), (1440, 960)):
        w.page.set_viewport_size(dict(width=width, height=height))
        for t in [2, 1, 3, 4, 5, 6, 7]:
            try:w.visit(t)
            except Exception:
                print("布局失败",width,t,flush=True)
                raise
            w.page.evaluate("window.scrollTo(0,0)")
            check = w.page.evaluate("document.documentElement.scrollWidth")
            assert check <= width, (t, width, check)
            checks += 1
            if folder:
                w.page.screenshot(path=folder / f"web{width}-{t}.png", full_page=True)
        if width == 320:
            w.click("全部场景")
            expect(w.el("#panel .guideRow")).to_have_count(7)
            w.click("知道了")
            w.visit(5)
            w.click("更正偏好")
            w.field("新的偏好").fill("先列公式")
            w.send("保存更正")
            w.see("先列公式")
            w.reset()
    return checks


def contract(browser, root, errors):
    api = Wire()
    cloud = SampleService(api, root / "receipts.sqlite")
    for group in QUERIES:
        cloud.prepare(group, consent=True)
    with serve(root, cloud=cloud, allow_trial=True) as s:
        w = Walk(browser, s, errors, width=390, height=844)
        try:
            for t in [1, 2, 3, 4, 5, 6, 7]:
                d = w.visit(t)
                assert d["evidence"] and d["trace"]["provider"] == "MemoraX"
            w.visit(2)
            w.send(w.el("#trial"), route="/trial")
            publish = w.button("写入一条虚构目标")
            expect(publish).to_be_disabled()
            w.field("虚构目标").select_option("平面向量")
            w.page.get_by_role("checkbox").check()
            w.send(publish, route="/trial")
            w.send("重开并核验", route="/trial")
            w.see("平面向量", "#panel")
            w.see("空实现 · 0 条", "#panel")
            w.field("目标练习答案").fill("781")
            w.send("核对这道题",route="/trial")
            w.see("再试一次","#panel")
            w.send("撤回本机引用", route="/trial")
            w.see("当前回答 · 0 条", "#panel")
            w.click("关闭窗口")
            api.corrupt = "none"
            w.send("今天学什么")
            w.see("没有返回可核验的原文", "#message")
            w.sources(0)
            w.absent("换元积分")
            api.corrupt = "timeout"
            w.send("我回来了", status=503)
            expect(w.el("#result")).to_be_empty()
            expect(w.el("#trace")).to_be_empty()
            w.el("#network").click()
            w.send("本机演示")
            w.see("换元积分")
            w.el("#network").click()
            w.click("结束本次演示")
            with w.page.expect_response("**/close") as stopped:
                w.click("确认结束")
            assert stopped.value.ok
            w.see("洄声已结束", "body")
        finally:
            w.page.close()
    with serve(root, lock_role="访客") as s:
        x = Walk(browser, s, errors)
        expect(x.el("#nav button")).to_have_count(1)
        x.see("仅见公开通知")
        x.absent("阿岚")
        x.page.close()
    return w.steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--screens", type=Path)
    ap.add_argument("--channel")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    errors = []
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root = Path(tmp)
        browser = chromium(pw, args.channel)
        try:
            with serve(root) as server:
                context = browser.new_context(
                    viewport=dict(width=1440, height=960),
                    device_scale_factor=1,
                    reduced_motion="reduce",
                    locale="zh-CN",
                )
                w = Walk(browser, server, errors, shared=context)
                other = Walk(browser, server, errors, shared=w.page.context)
                w.page.bring_to_front()
                try:
                    steps = walk_offline(w, other)
                    print(f"离线交互与跨页同步通过，{steps} 次请求。", flush=True)
                    other.page.close()
                    plus=ten_rounds(w,args.screens)
                    w.page.set_viewport_size(dict(width=360,height=800))
                    plus+=ten_rounds(w,args.screens)
                    print(f"新增场景通过桌面与手机宽度验证，共 {plus} 次操作请求。",flush=True)
                    checks = mobile(w, args.screens)
                    print(f"{checks} 个视口与场景组合通过。", flush=True)
                finally:
                    w.page.close()
                    if not other.page.is_closed():
                        other.page.close()
                    context.close()
            fmt = contract(browser, root, errors)
            assert not errors, errors
            print(f"模拟联网交互 {fmt} 次请求与访客锁定通过。未使用真实密钥。")
            if args.report:
                if args.report.suffix.lower() != ".json":
                    ap.error("报告需为 .json")
                args.report.parent.mkdir(exist_ok=True, parents=True)
                args.report.write_text(
                    json.dumps(
                        dict(
                            browser=browser.version,
                            offline_requests=steps+plus,
                            added_requests=plus,
                            journey_widths=[1440,360],
                            layout_cases=checks,
                            simulated_requests=fmt,
                            real_api_requests=0,
                            widths=[320, 390, 768, 1050, 1440],
                            page_errors=errors,
                            guest_lock=True,
                            shutdown=True,
                        ),
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
        finally:
            browser.close()


if __name__ == "__main__":
    main()
