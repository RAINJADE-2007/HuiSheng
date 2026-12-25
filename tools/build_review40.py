"""Create and validate the six-page, print-ready A4 review from checked score data."""
from pathlib import Path
from html import escape as esc
import argparse
import base64
import tempfile
import shutil
import pymupdf
from playwright.sync_api import sync_playwright
from build_jury import ROOT,read
from build_forty import checked_payload

STYLE="""
@page{size:A4;margin:0}
*{box-sizing:border-box}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
:root{--ink:#123945;--d:#4c6870;--g:#007769;--line:#d9e7e4;--blue:#f2f7f7;--warm:#9c5020}
body{margin:0;color:var(--ink);font:10.2pt/1.6 "Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
p,h1,h2,h3{margin:0}b{font-weight:700}small{font-size:9.1pt;color:var(--d)}em{font-style:normal;color:var(--g)}
.sheet{position:relative;width:210mm;height:296.5mm;padding:11mm 14mm 10mm;break-after:page;display:flex;flex-direction:column}
.sheet:last-child{break-after:auto}
header,footer,.row,h2{display:flex;align-items:center;justify-content:space-between;gap:3mm}
header{padding-bottom:2.6mm;border-bottom:2px solid #08766c;color:var(--d);font-size:9.5pt;letter-spacing:.04em}
header b{font-size:11pt;color:var(--ink)}
footer{border-top:1px solid #b1ccca;padding-top:2.6mm;font-size:8.9pt;color:var(--d);margin-top:auto}
footer b{font:700 10pt Consolas,sans-serif;letter-spacing:.06em;color:var(--g)}
main{margin:5mm 0 4mm}h1{font-size:20pt;letter-spacing:.01em;line-height:1.4}h2{font-size:13.3pt;line-height:1.5}
h3{font-size:11pt}strong{color:var(--g)}.warn{color:var(--warm)}
.hero{padding:6mm 7mm;position:relative;border-radius:4mm;background:linear-gradient(118deg,#113745,#116563);color:white;isolation:isolate;overflow:hidden}
.hero img{width:35%;position:absolute;right:0;bottom:0;z-index:-1}.hero h1{font-size:24pt;margin:1.4mm 0}.hero p{max-width:67%;font-size:10.4pt}
.hero b{font-size:9pt;color:#aff0d6;letter-spacing:.1em}
.block{margin-top:4mm}.intro{margin:2.4mm 0 3.4mm;color:var(--d)}
table{width:100%;text-align:center;border-collapse:collapse;font-size:10.2pt;line-height:1.5}
thead{background:#e5f2ee;color:#2e595f}th{font-weight:600}th,td{padding:2mm 1.4mm;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left;padding-left:2mm}
td:first-child b{display:inline-block;min-width:7mm;color:var(--g)}
.list th{font-size:9pt}.list td{padding-top:1.8mm;padding-bottom:1.8mm}
.list td:first-child{font-size:9.5pt}.current{font-weight:700;font-size:12pt;color:var(--g);background:#eef8f3}
.low{color:var(--warm);background:#fff5e6}.muted{color:var(--d);font-size:9pt}
.summary{margin:3.6mm 0;display:grid;gap:3mm;grid-template-columns:1fr 1fr 1fr}
.summary div{padding:3.2mm 4mm;background:var(--blue);border-radius:2.5mm}.summary b{display:block;color:var(--g);font-size:16pt;line-height:1.3}.summary small{font-size:8.8pt}
.caution{padding:3mm 4mm;background:#fff5e6;color:#6e4927;border-left:3px solid #d99541;font-size:9.6pt;line-height:1.65;margin-top:3.5mm}
.tasks{display:grid;grid-template-columns:14mm 1fr;gap:1.5mm 1.6mm;margin:2mm 0 0}
.tasks b{color:var(--warm)}
.twins{display:flex;flex-direction:column;justify-content:space-between;flex:1;gap:4.6mm}
.track{border:1px solid #ccdfdb;border-radius:3mm;padding:4.7mm 5mm;display:flex;flex-direction:column;gap:2.5mm;flex:1}
.track h2{font-size:14.8pt}.track .score{font-size:17pt;color:var(--g);line-height:1}
.track .score.warn{color:var(--warm)}
.tag{font-size:11.5pt;font-weight:600;color:white;background:#12695f;padding:.7mm 2.5mm;border-radius:1.5mm}
.track .evidence{background:#eef7f4;padding:2.6mm 3mm;border-radius:1.6mm;font-size:9.9pt;line-height:1.65}
.dims{font-size:9.6pt;line-height:1.6}.dims thead{background:none;font-size:8.8pt;color:#517073}
.dims td,.dims th{padding:1.7mm 1mm}.dims td:nth-child(1){font-weight:600;width:23mm}
.dims td:nth-child(2){width:23mm;color:var(--g);font-weight:600}.dims td:nth-child(3){width:15mm;color:var(--warm)}
.dims td:last-child,.dims th:last-child{text-align:left}
.line{font-size:9.5pt;line-height:1.6}.line b{color:var(--g);margin-right:2.2mm}
.track .meta{margin-top:auto;padding-top:.5mm}
.audit{flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:2.6mm;padding:1mm 0 0}
.audit th,.audit td{font-size:9.4pt;padding:1.35mm 1mm}.audit p{font-size:9.8pt}.audit .caution{margin-top:0}
.process{font-size:9.25pt;line-height:1.46;table-layout:fixed}
.process th,.process td{text-align:left;vertical-align:top;padding:1.35mm 1.55mm}
.process tr:nth-child(even){background:#f6f9f8}.process td:first-child{font-weight:700;color:var(--g);font-size:9.0pt}
.process small{font-size:8.7pt;display:block}.process b{color:var(--g)}.process .test{font-size:8.6pt;margin-top:.45mm;color:var(--d)}
"""
def page(number,section,body,style=""):
    return f"""<article class="sheet"><header><b>洄声　/　MemoraX 记忆黑客松</b><span>{section}</span></header>
    <main class="{style}">{body}</main>
    <footer><span>七赛道模拟复评　·　非组委会评分　　2026 年 12 月 25 日</span><b>{number:02d} / 06</b></footer></article>"""


def overview(d):
    j=d["final"]
    logo=base64.b64encode((ROOT/"demo/whale.svg").read_bytes()).decode("ascii")
    scores=""
    for i,s in enumerate(j["scores"]):
        points="".join(f"<td>{n}</td>" for n in s["points"])
        color="current" if s["total"]>=90 else "current low"
        scores+=f"""<tr><td><b>{s['id']}</b>{esc(s['name'])}</td>{points}
        <td class="muted">{d['initial']['scores'][i]['total']}</td><td>{sum(s['was'])}</td>
        <td class="{color}">{s['total']}</td><td>+{s['delta']}</td></tr>"""
    risk="".join(f"<b>{s['id']}　{s['total']}</b><p>{s['limit']}</p>" for s in j["scores"] if s["id"] in ("T3","T4","T6"))
    return page(1,"第 31–40 轮　／　总评",f"""
    <section class="hero"><b>第四十轮　·　严格复评</b><h1>洄声 · 七赛道复评</h1>
    <p>T2、T7 并列最高。T3 找回决定的原文，T4 区分决定与补充材料，T6 用同一道题的不同卡点安排下一题。</p>
    <img src="data:image/svg+xml;base64,{logo}" alt=""></section>
    <div class="block"><h2>各赛道分项与总分<small>变化以第三十轮为基准</small></h2>
    <p class="intro">沿用命题手册第 19 页的原始权重，五项独立评分，未作赛道微调。手册未设 95 分线，分数按本轮实测与缺口逐项判断。若移除记忆后核心体验仍几乎完整，记忆核心性计零。</p>
    <table class="list"><thead><tr><th>赛道</th><th>核心性<br>30</th><th>完成度<br>25</th><th>创新性<br>20</th><th>技术<br>15</th><th>呈现<br>10</th>
    <th>初评</th><th>三十轮</th><th>四十轮</th><th>变化</th></tr></thead><tbody>{scores}</tbody></table></div>
    <section class="summary"><div><b>7 / 7</b><small>检索置空后任务改变</small></div><div><b>18 / 20</b><small>逐条遮蔽后任务改变</small></div><div><b>87 / 87</b><small>本轮测试复查通过</small></div></section>
    <h2>三项重点复核与保留的扣分</h2><div class="tasks">{risk}</div>
    <div class="caution"><b>证据边界　</b>MemoraX 读取预置合成样本。三次独立新增里，只有 T6 完成跨会话读回与使用。脚本操作使用规则回答，未开展真人试用。云端删除尚未核验。</div>
    <p class="muted block">评分依据为《Memorax 黑客松赛道命题手册 1216》第 3、5–20、22 页。</p>""")


def track(d,i):
    j=d["final"]
    s=j["scores"][i]
    ident=s["id"]
    score=s["total"]
    col="score" if score>=90 else "score warn"
    q=d["live"][ident]
    rows=""
    for label,lim,old,n,reason in zip(j["dimensions"],j["max"],s["was"],s["points"],s["loss"]):
        rows+=f"<tr><td>{label}</td><td>{old} → {n}</td><td>−{lim-n}</td><td>{esc(reason)}</td></tr>"
    return f"""<section class="track"><div class="row"><div class="row"><span class="tag">{ident}</span><h2>{esc(s['name'])}</h2></div>
      <div class="row"><small>三十轮 {sum(s['was'])}　→　</small><b class="{col}">{score} 分</b></div></div>
      <p class="evidence"><strong>复核证据　</strong>{esc(s['evidence'])}</p>
      <table class="dims"><thead><tr><th>维度</th><th>三十轮 → 本轮</th><th>扣分</th><th>扣分理由</th></tr></thead><tbody>{rows}</tbody></table>
      <p class="line"><b>现场验证</b>{esc(s['demo'])}</p>
      <p class="line"><b>尚待验证</b>{esc(s['next'])}</p>
      <div class="row meta"><small>手册第 {s['pages']} 页　·　第 {'、'.join(map(str,s['rounds']))} 轮</small>
       <small>联网 → 空检索　{q['hits']} → 0 条引用</small></div></section>"""


def audit(d):
    rows=""
    for tag,q in d["live"].items():
        m=q["individual"]
        rows+=f"""<tr><td><b>{tag}</b></td><td>{q['hits']} → 0</td><td>{m['task']}</td><td>{m['wording']}</td>
        <td>{m['unchanged']}</td><td>{'、'.join(q['control']['changes'])}</td></tr>"""
    return f"""<section class="audit">
    <h2>空实现与单条引用检查<small>七个默认场景　·　真实 MemoraX 读取</small></h2>
    <p>固定问题、身份与存档版本，先将检索结果整体替换为空。再从原结果中逐条遮蔽可见事实及依赖项。整组置空后，七项任务都发生变化。</p>
    <table><thead><tr><th>场景</th><th>引用数</th><th>任务改变</th><th>仅措辞</th><th>不变</th><th>整体置空影响</th></tr></thead><tbody>{rows}</tbody></table>
    <p>20 处是各页面引用的累计，包含跨页复用。T2 的称呼只改变措辞。T6 有两条同类错因，单独拿走其中一条时，另一条仍能支持原任务。遮蔽不会删除数据。</p>
    <div class="caution"><b>在线验证　</b>七项对照读取已授权的合成资料。重点赛道另做 7 组对照。另测 49 种遮蔽组合，其中 44 种改变任务。撤回只核验本机使用权。</div></section>"""


def timeline(d):
    minutes,seconds=divmod(round(read("browser-live40.json")["duration"]),60)
    rows=""
    for case,run in zip(d["final"]["rounds"],d["runs"]):
        rows+=f"""<tr><td>{case['index']}　{esc(case['name'])}<small>{case['tracks']}</small>
        <div class="test">{run['before']}/{run['ran']} → {run['ran']}/{run['ran']}</div></td>
        <td>{esc(case['problem'])}</td><td>{esc(case['change'])} <b>复核　</b>{esc(case['verification'])}</td></tr>"""
    return page(6,"第 31–40 轮　／　迭代记录",f"""<h1>十轮挑刺与修正</h1>
    <p class="intro">修改前后采用同一组测试方法。新增 87 项和 48 项补测均计入 {d['units']} 项自动化测试。</p>
    <table class="process"><colgroup><col style="width:24%"><col style="width:29%"><col style="width:47%"></colgroup>
    <thead><tr><th>轮次与通过数</th><th>评委指出的问题</th><th>修改和复核</th></tr></thead><tbody>{rows}</tbody></table>
    <p class="muted" style="margin-top:3mm">各轮修改前合计 4/87，修改后 87/87。还原 20 个阶段并复跑 174 次。第 34 轮修正测试目录后，在同一版程序重测。额外 20 个场地判断用例由 14 项通过提升至 20 项。</p>
    <div class="caution"><b>手册第 22 页　</b>已备源码与启动说明、约 {minutes} 分 {seconds} 秒实录、Windows 演示和一页记忆说明卡。尚未公开发布到 GitHub 或 Gitee。原始验证材料在源码的 docs/proof 目录。</div>""")


def document(data):
    pages=[overview(data)]
    for idx,label in enumerate(("叙事与陪伴","检索与组织交接","治理与学习")):
        pages.append(page(idx+2,f"分项复评　／　{label}",track(data,idx*2)+track(data,idx*2+1),"twins"))
    pages.extend([page(5,"分项复评　／　接力与检索核验",track(data,6)+audit(data),"twins"),timeline(data)])
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>洄声 · 第四十轮七赛道模拟复评</title><style>'+STYLE+'</style><body>'+''.join(pages)+'</body></html>'


def main():
    a=argparse.ArgumentParser()
    a.add_argument("--output",type=Path,default=ROOT.parent/"洄声_四十轮复评.pdf")
    a.add_argument("--preview",type=Path)
    a.add_argument("--channel",default="msedge")
    args=a.parse_args()
    data=checked_payload()
    if args.output.suffix.lower()!=".pdf":a.error("请输入 PDF 文件名。")
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"review.pdf"
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel=args.channel,headless=True)
            p=b.new_page()
            p.emulate_media(media="print")
            p.set_content(document(data),wait_until="load")
            p.evaluate("document.fonts.ready")
            assert p.evaluate("Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)")
            sizes=p.locator(".sheet").evaluate_all("""a=>a.map(s=>{
                let m=s.querySelector('main'),f=s.querySelector('footer');
                return [s.scrollHeight-s.clientHeight,s.scrollWidth-s.clientWidth,Math.round(f.getBoundingClientRect().top-m.getBoundingClientRect().bottom),
                        Math.round(s.getBoundingClientRect().bottom-f.getBoundingClientRect().bottom)]
            })""")
            print("页内溢出及页脚间距",sizes)
            p.pdf(path=str(src),format="A4",prefer_css_page_size=True,print_background=True,tagged=True,outline=True)
            b.close()
        with pymupdf.open(src) as doc:
            print("页数",len(doc))
            if args.preview:args.preview.mkdir(parents=True,exist_ok=True)
            for index,p in enumerate(doc):
                if args.preview:p.get_pixmap(matrix=pymupdf.Matrix(1.45,1.45)).save(str(args.preview/f"review-{index+1}.png"))
                assert abs(p.rect.height-842)<2 and abs(p.rect.width-595)<2
            if len(doc)!=6 or any(h>1 or w>1 or gap<10 or bottom<32 for h,w,gap,bottom in sizes):
                raise RuntimeError("页数、页脚或边距需要调整。")
            for i,s in enumerate(data["final"]["scores"]):
                text="".join(doc[1+i//2].get_text().split())
                assert s["id"] in text and str(s["total"])+"分" in text
                for line in s["loss"]:assert "".join(line.split()) in text,line
            assert all(x in "".join(doc[5].get_text().split()) for x in ["0/8→8/8","1/9→9/9","GitHub","尚未公开发布"])
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,args.output)
        print("通过 6 页、35 项扣分与版面检查。")


if __name__=="__main__":main()
