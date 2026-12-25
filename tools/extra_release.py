"""Offline UI handoff checks for release questions. No personal input or uploads."""
from argparse import ArgumentParser
from datetime import datetime,timezone
from pathlib import Path
import json
from browser_check import Walk,chromium,sync_playwright,expect
from browser_twenty import open_seat
from pair_check import launch


def refine(w):
    w.visit(3)
    w.click("按文件预览")
    w.field("文件格式").select_option("分日聊天 TXT")
    lines=["# 泊岸小组","昨天"]
    lines.extend(f"11:{n:02} 乔安：装卸货物第{n}张清单已复核。" for n in range(1,9))
    lines.extend(["12:20 乔安：装卸货物新清单草稿。","13:20 易溪：装卸货物清单已归档。"])
    w.field("待核对的文字").fill("\n".join(lines))
    assert w.send("只预览，不保存")["count"]==10
    w.send("确认导入本机")
    w.click("循线找")
    w.field("记得的线索").fill("装卸货物 @乔安 -“草稿”")
    w.field("时间范围").select_option("昨天")
    w.field("资料来源").select_option("群聊")
    first=w.send("查找原文")
    assert first["candidates"]==8 and first["clue"]["pages"]==3
    rows=[]
    for page in range(1,4):
        orig=first if page==1 else w.send("下一页原文")
        pair=w.send(w.el("#compare"))
        assert orig["question"]==pair["question"] and orig["clue"]==pair["clue"]
        assert pair["clue"]["page"]==page and pair["clue"]["source"]=="群聊"
        assert pair["clue"]["when"]=="昨天" and pair["clue"]["author"]=="乔安"
        assert pair["comparison"]["task_changed"] and pair["comparison"]["without_hits"]==0
        assert orig["evidence"]==pair["evidence"]
        rows.extend(r["ref"] for r in orig["evidence"])
    assert len(rows)==len(set(rows))==8
    empty=w.toggle()
    assert not empty["evidence"]
    restored=w.toggle()
    assert restored["clue"]["page"]==3 and restored["question"]==orig["question"]
    return dict(imported=10,retained=8,pages=3,compared=3,restored_on_switch=True)


def pick(w):
    w.visit(6)
    w.send("分数阶梯")
    w.click("自己选这一题")
    w.field("这次想练的步骤").select_option(index=2)
    chosen=w.send("确认换题并记录")
    assert chosen["fraction"]["task"]["coeff"]==[7,9,2,9]
    w.click("分数提示")
    w.send("查看并记录")
    for label,val in zip(("公分母","左分子","右分子","最终差值"),("9","7","2","5/9")):
        w.field(label).fill(val)
    w.send("核对分数")
    answer=w.send("确认分数复盘")
    assert answer["fraction"]["assisted"]==1 and answer["fraction"]["usable"]==0
    assert w.send("我的学习月历")["learning"]["own"]==1
    w.visit(5)
    w.el("#result .tabs button").last.click()
    impact=w.send("撤回换元法的分数自选")
    assert impact["kinds"]=={"分数自选":1,"分数提示":1,"分数复盘":1}
    receipt=w.send("确认撤回")["receipt"]
    assert receipt["deleted"]==3 and not receipt["remaining"]
    w.visit(6)
    assert w.send("我的学习月历")["learning"]["own"]==0
    w.send("回到错题本")
    assert w.send("分数阶梯")["fraction"]["attempts"]==0
    return dict(graded=1,assisted=1,eligible=0,deleted=3,after=0)


def overlap(w,errors):
    w.visit(4)
    w.click("新开交接会")
    w.send("创建独立场次",route="/seat")
    host=open_seat(w,"林舟",errors)
    host.send("确认图书馆报告厅")
    host.send("管理席位",route="/seat")
    host.send("邀请阿岚",route="/seat")
    editor=open_seat(host,"阿岚",errors)
    editor.click("整理工作消息")
    editor.click("填入虚构工作消息")
    editor.send("预检工作消息")
    editor.send("已获授权，仅送审第 2 行")
    editor.click("取消送审")
    editor.see("请重新读取","#panelBody")
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    host.send("核对后收录")
    editor.page.bring_to_front()
    expect(editor.el("#message")).to_contain_text("撤回工作摘录",timeout=10000)
    editor.send(editor.el("#message button"))
    editor.click("撤回工作摘录")
    editor.send("确认撤回")
    editor.absent("侧门分流")
    host.page.bring_to_front()
    host.send(host.el("#nav button").first)
    assert "侧门分流" not in host.export("导出交接单")
    host.send("管理席位",route="/seat")
    host.click("结束交接会")
    with host.page.expect_response("**/close"):host.click("确认结束")
    return dict(stale_notice=True,editor_refreshed=True,withdrawn=True,host_export_filtered=True)


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path)
    p.add_argument("--widths",nargs="+",default=[1440,360],type=int)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    runs=[]
    with sync_playwright() as pw:
        b=chromium(pw)
        try:
            for width in a.widths:
                with launch(a.exe) as srv:
                    errors=[]
                    w=Walk(b,srv,errors,width=width,height=880)
                    try:
                        result=dict(width=width)
                        for key,fn in [("T3",refine),("T6",pick),("T4",overlap)]:
                            result[key]=fn(w,errors) if fn==overlap else fn(w)
                            print(width,key,"PASS",flush=True)
                        assert not errors
                        runs.append(result)
                    finally:w.page.context.close()
        finally:b.close()
    if a.report:
        a.report.write_text(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(),binary=bool(a.exe),
            runs=runs,network="loopback only"),indent=2)+"\n",encoding="utf8")


if __name__=="__main__":main()
