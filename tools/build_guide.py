"""Build the offline review page from captured reports. Rendering requires markdown-it-py."""

import argparse
from html import escape
import json
from pathlib import Path
import re
from markdown_it import MarkdownIt
from build_jury import build as build_jury

HOME = Path(__file__).resolve().parents[1]
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f2f6f4;color:#123642;font:16px/1.8 "Microsoft YaHei UI",sans-serif}
nav,main{width:min(960px,94%);margin:auto}nav{padding:20px 0;display:flex;justify-content:space-between}a{color:#066e65;text-underline-offset:4px}
main{border:1px solid #cddeda;background:#fff;border-radius:16px;padding:clamp(16px,4.3vw,55px);margin-bottom:42px;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.45}h1{font-size:clamp(24px,4vw,32px);margin:0 0 25px}h2{font-size:22px;margin-top:35px;padding-top:22px;border-top:1px solid #d9e7e4}
h3{font-size:18px}strong,h3,th{color:#065f5a}code,pre{background:#ecf4f1;color:#084b46;border-radius:6px;font-size:.91em;padding:2px 4px;white-space:pre-wrap}
pre{padding:16px 18px;font-size:16px;overflow:auto}
table{width:100%;border-collapse:collapse;font-size:15px}
th,td{padding:10px 13px;text-align:left;vertical-align:top;border-bottom:1px solid #dae8e4}
th{background:#edf6f2}tr:nth-child(even) td{background:#fafcfb}
.table{max-width:100%;overflow-x:auto}li+li{margin-top:6px}
@media(max-width:680px){table{min-width:590px}body{font-size:15px}}
@media print{nav{display:none}body{background:white}main{width:auto;border:0;padding:0;font-size:10pt}td,th{font-size:9pt}tr{break-inside:avoid}}
"""


def article(md, target, back):
    txt = md.read_text("utf-8")
    title = escape(txt.splitlines()[0].lstrip("# "))
    html = MarkdownIt("commonmark", {"html": False}).enable("table").render(txt)
    html = html.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")
    html = re.sub(r'href="([^":?#]+)\.md"', r'href="\1.html"', html)
    target.write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">'
        f'<title>{title}</title><style>{STYLE}</style><body><nav><b>洄声</b><a href="{back}">回到演示总览</a></nav>'
        f"<main>{html}</main></body></html>",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="含源码、独立程序、回放与说明卡的交付目录")
    root = parser.parse_args().root.resolve(strict=True)
    src = root / "源码"
    final=build_jury(root)
    release = json.loads((src / "docs/proof/release30.json").read_text("utf-8"))
    live = json.loads((src / "docs/proof/live30.json").read_text("utf-8"))
    movie = json.loads((src / "docs/proof/browser-live30.json").read_text("utf-8"))
    timing={x["title"]:x["at"] for x in movie["chapters"]}
    chapters = [(timing[name], title) for name,title in [
        ("洄声 · T2","上版写入与重开"),("同题对照","空检索与撤权"),("T3 · 原话","T3 忘记项目名"),
        ("补线索","加一条线索再对照"),("跨来源","决定的来龙去脉"),("分日聊天","核对聊天原行"),("T4 · 分歧","T4 四席交接会"),
        ("逐行授权","挑出授权原话"),("取消送审","取消和撤回的区别"),("新成员","新成员与访客"),("T6 · 错题","T6 找到第一处错误"),
        ("反向题","根据卡点反向出题"),("另一种练习","分数阶梯"),("自己选题","换成我想练的题"),("三十天","月历与分享"),
        ("T1 · 搁浅","T1 雾夜的约定"),("T2 · 更正","T2 只更正一项"),
        ("T5 · 跨日","T5 撤回多天目标"),("T7 · 预算","T7 有预算的接力"),("七项复核","本次联网复核")]]
    starts=[timing[name] for name in ["T1 · 搁浅","T2 · 更正","T3 · 原话","T4 · 分歧","T5 · 跨日","T6 · 错题","T7 · 预算"]]
    study=(src/"docs/proof/study30.json").read_text("utf-8").replace("<",r"\u003c")
    learning=(HOME/"tools/learning.html").read_text("utf-8").replace("__STUDY__",study)
    (root/"学习月历对照.html").write_text(learning,encoding="utf8")
    assert movie["checks"]["totals"]==dict(task=18,wording=1,unchanged=1)
    assert movie["trial"]["add"]==1 and movie["audit"]["add"]==0
    assert all(chapters[i][0]<chapters[i+1][0] for i in range(len(chapters)-1))
    if release.get("result") != "PASS" or not release.get("browser") or live.get("mode") != "MemoraX":
        raise RuntimeError("实测记录不完整。")
    if set(live["checks"]) != {f"T{i}" for i in range(1, 8)} or any(
        a["result"] != "PASS" or a["empty_hits"] or not a["hits"] for a in live["checks"].values()
    ):
        raise RuntimeError("七项对照没有全部通过。")
    summary = dict(
        scores=[dict(total=s["total"],delta=s["delta"]) for s in final["scores"]],
        starts=starts,chapters=chapters,duration=round(movie["duration"]),
        live=live["checks"],
        units=release["unit_tests"],
        frozen=sum(row["correct"] for row in release["frozen"].values()),
        ui=release["browser"],
        journeys=release["journeys"]["runs"][0]["journeys"]+list(release["extended"]["runs"][0]["passed"]),
    )
    block = json.dumps(summary, ensure_ascii=False).replace("<", r"\u003c")
    html = (HOME / "tools/guide.html").read_text("utf-8").replace("__PROOF__", block)
    m,s=divmod(round(timing["七项复核"]),60)
    html=html.replace("__AUDIT_TIME__",f"{m} 分 {s:02} 秒")
    html = re.sub(r'href="([^":?#]+)\.md"', r'href="\1.html"', html)
    (root / "先看这里.html").write_text(html, encoding="utf-8")
    article(src / "docs/答辩提纲.md", root / "答辩提纲.html", "先看这里.html")
    for f in [
        src / "README.md",
        src / "记忆说明卡.md",
        src / "docs/PROJECT_REPORT.md",
        src / "docs/ROADMAP.md",
        src / "docs/十轮复评.md",
        src / "docs/二十轮复评.md",
        src / "docs/试用记录.md",
        src / "docs/三十轮复评.md",
        src / "docs/独立验证.md",
        src / "docs/答辩提纲.md",
    ]:
        back = "../先看这里.html" if f.parent == src else "../../先看这里.html"
        article(f, f.with_suffix(".html"), back)


if __name__ == "__main__":
    main()
