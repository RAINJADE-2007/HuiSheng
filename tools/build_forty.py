"""Generate the judges' brief, clickable review and two local presentation guides."""
import json,shutil,hashlib,re
from html import escape as esc
from pathlib import Path
from build_jury import ROOT, PROOF, read, digest
from build_guide import article
from markdown_it import MarkdownIt

OUT=ROOT.parent

def checked_payload():
    prior=read("thirty.json")
    j=read("forty.json")
    assert j["previous_sha256"]==digest(PROOF/"thirty.json")
    assert j["manual_sha256"]==prior["manual_sha256"] and j["max"]==[30,25,20,15,10]
    assert j["dimensions"]==["记忆核心性","产品完成度","创新性","技术实现","现场呈现"]
    previous=[row['points'] for row in prior['scores']]
    runs=[]
    for n,t in enumerate(j["rounds"],31):
        assert n==t["index"] and t["raw_before"]==previous
        previous=t["raw_after"]
        for k in ("before","after"):assert t[k]==list(map(sum,t["raw_"+k]))
        x,y=(read(f"rounds/{n}-{stage}.json") for stage in ("before","after"))
        assert x["cases"]==y["cases"] and x["ran"]==y["ran"]==y["passed"]
        assert t["tested"]==[x["passed"],y["passed"],x["ran"]]
        runs.append(dict(before=x["passed"],ran=x["ran"]))
    assert len(runs)==10 and sum(r["before"] for r in runs)==4 and sum(r["ran"] for r in runs)==87
    assert len(j['scores'])==7
    for k,row in enumerate(j["scores"]):
        assert previous[k]==row["points"] and len(row["loss"])==len(row["points"])==5
        assert row["total"]==sum(row["points"]) and row["was"]==prior["scores"][k]["points"]
        assert row["delta"]==row["total"]-sum(row["was"])
        assert all(0<=n<=m for n,m in zip(row['points'],j["max"]))
        for n in row["proof"]:read(n+".json")
    live=read("live40.json")
    assert live["mode"]=="MemoraX" and len(live["checks"])==7
    assert all(r["hits"]>0 and r["empty_hits"]==0 and r["control"]["task_changed"] for r in live["checks"].values())
    joint=read("joint40.json")
    assert joint["trials"]==49 and sum(r["changed"] for r in joint["cases"])==44
    movie=read("browser-live40.json")
    assert movie["output_start"]==0 and movie["output_frames"]==round(25*movie["duration"]) and movie["duration"]<600
    for ext,k in (("mp4","video_sha256"),("srt","srt_sha256")):
        assert digest(OUT/("洄声_七赛道操作回放."+ext))==movie[k]
    assert movie["checks"]["totals"]==dict(task=18,wording=1,unchanged=1)
    replay=read("replay40.json")
    assert replay["ran"]==174 and replay["deltas_sha256"]==digest(PROOF/"replay-deltas40.json")
    supplement=[read(x+"40-after.json") for x in ("calendar","packet","field","dialog","site")]
    assert sum(r["ran"] for r in supplement)==43 and all(r["passed"]==r["ran"] for r in supplement)
    release=read("release40.json")
    assert release["result"]=="PASS" and release["unit_tests"]==392
    assert release["files"]==read("rounds/40-after.json")["runtime_files"]
    for f,h in release["files"].items():assert digest(ROOT/f)==h
    binary=digest(OUT/"bin/HuiSheng.exe")
    assert binary==read("windows40.json")["sha256"]==read("roadshow40.json")["exe_sha256"]==read("browser-exe40.json")["exe_sha256"]
    assert binary==read("platform40.json")["sha256"]==read("relay-platform40.json")["exe_sha256"]
    assert all(sum(r["actions"] for r in read(report+".json")["runs"] if not r["errors"])==396 for report in ("browser40","browser-exe40"))
    return dict(initial=read("initial.json"),final=j,live=live["checks"],runs=runs,units=release["unit_tests"])


def review():
    j=read("forty.json")
    lines=["# 洄声 · 第 31–40 轮七赛道复评",
           "这是项目自评，沿用命题手册第 19 页的原始权重。每轮保留修改前后的同一组测试，再以当时能看到的功能和本轮新增反证回看分差。没有按目标分倒推，也没有把历史版本的评分算作实测。", 
           "**核心性判据**　若把 MemoraX 换成空实现后关键任务仍几乎完整，记忆核心性记零。七个默认问题在相同身份、存档版本下置空后均无引用，任务都改变。编辑器、权限与题库仍能单独工作。单项测试通过数不会直接换算为分数。",
           "## 七项得分","| 赛道 | 核心性 30 | 完成度 25 | 创新性 20 | 技术 15 | 呈现 10 | 30 轮 | 本轮 | 变化 |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in j["scores"]:
        lines.append("|"+"|".join(map(str,[r["id"]+" "+r["name"],*r["points"],sum(r["was"]),f"**{r['total']}**",f"+{r['delta']}"]))+"|")
    lines+=["","## 各轮判分轨迹","| 阶段 | T1 | T2 | T3 | T4 | T5 | T6 | T7 | 该轮测试 |","|---|---:|---:|---:|---:|---:|---:|---:|---|","|30|"+"|".join(map(str,j["rounds"][0]["before"]))+"|基线|"]
    for case in j["rounds"]:
        a,b,c=case['tested']
        lines.append(f"|{case['index']}|"+"|".join(map(str,case['after']))+f"|{a}/{c} → {b}/{c}|")
    lines+=["","87 个专项方法逐轮合计由 4 项通过到 87 项通过。所列分数是事后按证据重评。第 34 轮第一次运行的测试目录有误，修正后使用原程序重跑。另有 48 个补测方法，均含在 392 项之内。", 
           "[上版原始分数](proof/thirty.json) · [每轮五维分与分差](proof/forty.json) · [20 个阶段的 174 次重跑](proof/replay40.json) · [第 34 轮初次运行节选](proof/rounds/34-initial-sanitized.json)"]
    for c in j["rounds"]:
        n=c["index"]
        lines.extend([f"### 第 {n} 轮 · {c['tracks']}　{c['name']}","**评委**　"+c["problem"],"**优化**　"+c["change"],"**复评**　"+c["verification"]+c["justification"],"**分差**　"+c["regrade"],f"[修改前](proof/rounds/{n}-before.json) · [修改后](proof/rounds/{n}-after.json) · [专项记录](proof/{c['source']}.json)"])
    lines+=["## 逐维扣分与复核方法"]
    for r in j["scores"]:
        lines+=[f"### {r['id']} · {r['name']}　{r['total']} 分",f"手册第 {r['pages']} 页。"+r["evidence"],"| 维度 | 上轮基线 | 得分 | 扣分 | 仍缺什么 |","|---|---:|---:|---:|---|"]
        for m,v,o,k,line in zip(j["dimensions"],r["points"],r["was"],j["max"],r["loss"]):lines+= [f"| {m} | {o} | {v} | {k-v} | {line} |"]
        lines+=["","**现场操作**　"+r["demo"],"**尚待验证**　"+r["next"]," · ".join(f"[{s}](proof/{s}.json)" for s in r["proof"])]
    lines+=["## 交付前复核","T4 误将“决定在侧门摆放第 100 块牌”归为改场地。修正后 20 条分辨样例全部通过，保留 [修改前](proof/site40-before.json)、[修改后](proof/site40-after.json)、[并发处理](proof/meeting-race40.json)。原来的竞态样例未改。",
            "独立版较早的一次 360 像素测试等待响应超过 9 秒上限。重跑保留相同等待上限。仅将通过记录用于说明已覆盖路径，不能推断每次操作都无延迟。",
            "手册第 22 页的公开视频长度、一页记忆说明卡、可运行演示和源码说明已备齐。GitHub 或 Gitee 公开发布未执行，仍需权利人确认许可、仓库与参赛项目。", 
            "[联网对照](proof/live40.json) · [组合核验](proof/joint40.json) · [路演排练](proof/roadshow40.json) · [公开数据方法](独立验证.md) · [验收范围](PROJECT_REPORT.md)"]
    body="\n\n".join(lines).replace("|\n\n|","|\n|")
    (ROOT/"docs/四十轮复评.md").write_text(body+"\n","utf8")
    return body

STEPS=[
    ("00:00–00:45","T2","同一句话","点“今天学什么”，比较第 1、7、30 天。点“同题对照”。","第 30 天想先独立试一次。把记忆拿走，这个判断还站得住吗？"),
    ("00:45–02:00","T6","答对也能定位卡点","选“分数阶梯”，依次填 12、8、2、7/12。核对分数 → 确认分数复盘 → 对照选题依据 → 使用模拟汇总 → 保留原题。","结果对了，左分子写了 8，应该填 9。把下一题交给学习者决定。"),
    ("02:00–02:45","T3","找到当时的原话","点“循线找”，输入「信 图」再点“查找原文”，展开第一条引用。","两字相近只作候选。请看原句和日期，再决定是不是要找的那件事。"),
    ("02:45–03:35","T4","谁能看见什么","先看两种主张。切“林舟” → 确认图书馆报告厅 → 新成员 → 访客。","同一份裁决，新成员能接班，访客只需知道去哪儿。"),
    ("03:35–05:00","T5","撤回后再问","撤回目标 → 用自己的问题核对。填「今天的目标是什么，先练哪一题」，再加一问「我叫什么名字」。点“只预演，不撤回”。","目标会变，称呼保留。按 Esc 退出，点重置样本并确认。")]
CHAPTER=[
    ("T6 · 新增","T6 写入后换题","实测","live"),
    ("T6 · 月历","T6 隔日首答","模拟日期","T6"),
    ("T3 · 寻找","T3 同名与原话","本机","T3"),
    ("T4 · 交接","T4 变更和交接","本机","T4"),
    ("T3 · 新增","T3 新原文缺失","改版前","lost"),
    ("T4 · 新增","T4 请求退回","改版前","bad"),
    ("实测汇总","三次新增的结果","汇总","limits"),
    ("T1 · 雾夜","T1 守灯与鸣铃","本机","T1"),
    ("T2 · 陪伴","T2 三次相遇","本机","T2"),
    ("T5 · 撤回","T5 撤回再问","本机","T5"),
    ("T7 · 接力","T7 接力少一字节","本机","T7"),
    ("T6 · 组合","T6 两条错因","本机","joint"),
    ("七项复核","七项空检索核验","实测","audit")]
def linktime(t):return f"{int(t)//60:02d}:{int(t)%60:02d}"

def pitch():
    movie=read("browser-live40.json")
    timing={r["title"]:r["at"] for r in movie["chapters"]}
    clips=[[0,"开场","说明","start"]]+[[timing[k],title,mode,key] for k,title,mode,key in CHAPTER]
    assert all(x[0]<y[0] for x,y in zip(clips,clips[1:]))
    markup="".join(f'<article class="sheet"><time>{t}</time><h3><b>{code}</b>　{title}</h3><p>{tip}</p><p class="note">{line}</p><button data-go="{code}">看这一段</button></article>' for t,code,title,tip,line in STEPS)
    html=(ROOT/"tools/pitch40.html").read_text("utf8").replace("__STEPS__",markup).replace("__CLIPS__",json.dumps(clips,ensure_ascii=False))
    (OUT/"01-路演助手.html").write_text(html,"utf8")
    text=["# 洄声 · 五分钟路演","**先准备**　完整解压，双击“00-双击开始路演.cmd”。浏览器开场后保留终端。右上角应显示“本机演示”。另开“01-路演助手.html”作放映备份，可按 F11 全屏。不要在台上录入真实材料。","**开场**　“同一个人问了三次‘今天学什么’。我想请大家看一下，哪条记忆真的改变了这一次回答。”","切换前先关弹窗，点输入框外部，再按赛道数字或点左栏。以下使用全新本机样本。"]
    for t,code,title,tip,line in STEPS:text += [f"## {t}　{code} · {title}",tip,"“"+line+"”"]
    text+=["## 评委追问时","**真正联网了吗**　助手里点“T6 写入后换题”和“七项空检索核验”。录像使用虚构样本。T6 重开后换题，T3 处理完成后没取回原文，T4 旧模式提交退回，更改后未重发。","**现场还可以看什么**　T1 选答应送信，再试空手返航。T7 确认大字优先，展示精简交接与断点续交。两个入口也可以用章节按钮放映。","**能证明帮人学会了吗**　现有结果支持离线选题排序。没有做本产品真人回访，不能推断学习效果。","**撤回就是删净了吗**　本机预演、确认和重开分别展示。远端删除与外发副本均无法据此证明。","## 恢复与退出","如果浏览器没有自动打开，打开启动窗口里的本机网址。卡在弹窗先按 Esc。改乱样本点“重置样本 → 确认重置”。正常结束请从右上角来源菜单选“结束本次演示”。受限电脑可直接用系统播放器打开 MP4。"]
    (ROOT/"docs/答辩提纲.md").write_text("\n\n".join(text)+"\n","utf8")
    table="".join(f'<section><div><b>{code}</b><small>{t}</small></div><div><h2>{title}</h2><p>{tip}</p><p class="say">{line}</p></div></section>' for t,code,title,tip,line in STEPS)
    logo=(ROOT/"demo/whale.svg").read_text("utf8")
    timingrow="　 · 　".join(linktime(timing[k])+" "+label for k,label in [("T6 · 新增","联网"),("T3 · 寻找","原话"),("T4 · 交接","交接"),("实测汇总","三次新增"),("七项复核","置空")])
    card="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>洄声 · 上台速记</title><style>
    @page{size:A4;margin:0} *{box-sizing:border-box} body{margin:0;padding:12mm 14mm 10mm;color:#123946;font:10.9pt/1.6 'Microsoft YaHei',sans-serif;-webkit-print-color-adjust:exact}
    h1,h2,p{margin:0}h1{font-size:23pt}h2{font-size:12.5pt}b{color:#076f65}header{background:#103b49;color:#fff;position:relative;padding:6mm;border-radius:4mm;overflow:hidden}header div{width:31%;position:absolute;right:0;bottom:-3mm}header svg{width:100%;height:auto}header p{font-size:10pt;color:#dbf7ec}
    section{display:grid;grid-template-columns:31mm auto;gap:3mm;border-top:1px solid #d5e4df;padding:3.5mm 0}section b{font-size:17pt;display:block}section small{font-size:9.5pt;color:#446167}section p{margin-top:1mm}.say{color:#057369}.setup{margin:4mm 0}.extra{padding:3.6mm 4mm;background:#e9f6f1;border-radius:3mm;font-size:10.2pt}.extra p+p{margin-top:2mm}footer{margin-top:3mm;color:#49656d;font-size:9.4pt}
    </style><body><header><div>"""+logo+"""</div><p>洄声　/　五分钟路演速记</p><h1>忘掉一条，下一次会怎样？</h1><p>合成样本 · 本机操作 · 真实联网部分用录像说明</p></header>
    <p class="setup"><b>投影前</b>　解压后双击“00-双击开始路演.cmd”，保留启动窗口。另打开“01-路演助手.html”备用。切换前先关弹窗、点输入框外，再按数字键 1–7。</p>"""+table+"""
    <div class="extra"><p><b>回放定位</b>　"""+timingrow+"""</p>
    <p><b>追问时</b>　七项置空都改变任务。T6 新增读回并换题，T3 未读回新增原文，T4 旧提交退回。未验证云端删除，没有真人学习效果结论。</p></div>
    <footer>应急　Esc 关弹窗　/　重置样本恢复开场　/　独立程序受限时直接播放同目录 MP4</footer></body></html>"""
    import pymupdf
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel="msedge",headless=True)
        p=b.new_page()
        p.set_content(card)
        p.evaluate("document.fonts.ready")
        pdf=p.pdf(format="A4",print_background=True,prefer_css_page_size=True,tagged=True)
        b.close()
    with pymupdf.open(stream=pdf,filetype="pdf") as doc:
        print("路演速记",len(doc),"页")
        assert len(doc)==1 and "独立程序受限" in doc[0].get_text()
    (OUT/"洄声_路演速记.pdf").write_bytes(pdf)

STYLE="""
*{box-sizing:border-box}body{margin:0;background:#f1f6f4;color:#133745;font:16px/1.78 "Microsoft YaHei UI",sans-serif}
nav,main,footer{width:min(1120px,94%);margin:auto}nav,footer,.links,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}nav,footer{padding:20px 0}
a{color:#07675f;text-underline-offset:4px}nav strong{font-size:24px}a:focus-visible{outline:3px solid #cc7331}
header{background:linear-gradient(108deg,#0f3240,#126861);position:relative;padding:clamp(20px,4vw,44px);overflow:hidden;border-radius:20px;color:white}
header h1{font-size:clamp(29px,4vw,45px);line-height:1.4;margin:4px 0 12px}
header b,header p{color:#cceedf}header>*{position:relative;z-index:1;max-width:64%}
header img{position:absolute;width:38%;right:0;bottom:-8px;z-index:0}
button,.pill{display:inline-block;text-decoration:none;padding:8px 14px;background:#d6f3e5;color:#074e4b;font-weight:700;border-radius:9px;margin:6px 8px 0 0}
h2{font-size:23px;line-height:1.4;margin:26px 0 14px}h3{font-size:19px;margin:0}
article,.panel{background:white;border:1px solid #cbdfd8;padding:clamp(15px,2.4vw,26px);border-radius:15px;margin:14px 0;overflow-wrap:anywhere}
b,.green{color:#076e61}strong.total{color:#006d61;font-size:28px}article:target{border-color:#007262;box-shadow:0 0 0 2px #338879}
summary{cursor:pointer;padding:7px 0;color:#086c61;font-weight:700}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:15px}.grid .panel{margin:0}
p{margin:10px 0}small,footer{color:#4b666d;font-size:14px}.box{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;min-width:510px}
td,th{padding:8px 10px;border-bottom:1px solid #e3ede9;vertical-align:top}th{background:#edf6f3;font-size:14px;color:#305a62}
td:first-child{white-space:nowrap}td a{font-weight:600}article h2{margin:0}
.call{padding:14px 19px;background:#fff4dc;border-left:4px solid #edb464;border-radius:5px;color:#71461b;margin:17px 0}
footer{border-top:1px solid #ccddda;margin-top:28px}.choices a{display:inline-block;margin:4px 18px 4px 0}a.pill:hover{background:#b6ebd9}
@media(max-width:760px){header>*{max-width:100%}header img{display:none}.grid{grid-template-columns:1fr}body{font-size:15px}h2{font-size:20px}nav .links{font-size:14px}}
@media print{nav,footer{display:none}article,.panel{break-inside:avoid}html,body{background:white}}
"""

def make_html(title,content):
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>洄声 · """+title+"""</title><style>"""+STYLE+"""</style><body id="top"><nav><strong>洄声</strong><div class="links"><a href="先看这里.html">交付总览</a><a href="01-路演助手.html">路演助手</a><a href="七赛道复评.html">七项评分</a><a href="洄声_路演速记.pdf">一页提词</a></div></nav><main>"""+content+"""</main><footer><span>洄声　/　第四十轮　·　自评与演示资料</span><a href="源码/README.html">源码说明</a><a href="源码/docs/独立验证.html">公开数据与反例</a><a href="#top">回到顶部</a></footer></body></html>"""

def build():
    d=checked_payload()
    j=d['final']
    review()
    for path in (ROOT/"README.md",ROOT/"记忆说明卡.md",*sorted((ROOT/"docs").glob("*.md"))):
        back="../先看这里.html" if path.parent==ROOT else "../../先看这里.html"
        article(path,path.with_suffix(".html"),back)
    article(ROOT/"docs/答辩提纲.md",OUT/"答辩提纲.html","先看这里.html")
    study=(PROOF/"study30.json").read_text("utf8").replace("<",r"\u003c")
    calendar=(ROOT/"tools/learning.html").read_text("utf8").replace("__STUDY__",study).replace("先看这里.html#T6","01-路演助手.html#T6")
    (OUT/"学习月历对照.html").write_text(calendar,"utf8")
    rows=""
    cases=""
    for s in j['scores']:
        key=s['id']
        hits=d["live"][key]["hits"]
        rows+=f"""<tr><td><a href="七赛道复评.html#{key}">{key}　{s['name']}</a></td><td>{sum(s['was'])}</td><td><b>{s['total']}</b></td><td>{hits} → 0</td><td><a href="01-路演助手.html#{key}">定位录像</a></td></tr>"""
        body="".join(f"<tr><td>{k}</td><td>{o} → {v}</td><td>−{m-v}</td><td>{esc(r)}</td></tr>" for k,o,v,m,r in zip(j['dimensions'],s['was'],s['points'],j['max'],s['loss']))
        refs="".join(f'<a href="源码/docs/proof/{n}.json">{n}</a>' for n in s["proof"])
        cases+=f"""<article id="{key}"><div class="row"><h2>{key}　{s['name']}</h2><strong class="total">{s['total']} 分</strong></div><small>手册第 {s['pages']} 页　/　联网 → 空检索　{hits} → 0　/　较第 30 轮 +{s['delta']}</small>
        <p>{s['evidence']}</p><div class="box"><table><thead><tr><th>维度</th><th>30 → 40 轮</th><th>扣分</th><th>依据与缺口</th></tr></thead><tbody>{body}</tbody></table></div>
        <p><b>现场操作</b>　{s['demo']}　<a href="01-路演助手.html#{key}">看回放</a></p><p><b>待验证</b>　{s['next']}</p>
        <details><summary>查原始测试记录</summary><div class="choices">{refs}</div></details></article>"""
    table="""<div class="box"><table><thead><tr><th>点击查看扣分</th><th>30 轮</th><th>40 轮</th><th>联网 → 置空</th><th>回放</th></tr></thead><tbody>"""+rows+"""</tbody></table></div>"""
    hero="""<header><img src="源码/demo/whale.svg" alt=""><b>洄声　/　MemoraX 记忆黑客松</b><h1>同一句话，三次相遇</h1>
    <p>小满第 1、7、30 天都问“今天学什么”。哪一条记忆，让洄声换了下一道题？</p>
    <div><a class="pill" href="01-路演助手.html">看回放与现场提词</a><a class="pill" href="七赛道复评.html">看逐项复评</a></div></header>"""
    guide=hero+"""<h2>现场第一步</h2><div class="grid">
    <div class="panel"><h3>亲手操作　/　Windows 离线</h3><p>请先完整解压，在文件夹中双击 <b>00-双击开始路演.cmd</b>。浏览器自动打开。启动窗口不要关，若未自动打开，复制其中的本机网址。</p>
    <p>按数字 1–7 切换。建议从 T2 出发，依次按 6、3、4、5。结束前先退出输入框，再点右上角“重置样本”恢复开场。</p><a href="答辩提纲.html">五分钟讲稿</a>　<a href="洄声_路演速记.pdf">打印速记</a></div>
    <div class="panel"><h3>现场追问　/　联网证据</h3><p>录像带字幕，长 7 分 44 秒。现场演示使用虚构场景，错因回访采用模拟日期。请从这几个位置核对实际验证过的内容。</p>
    <p class="choices"><a href="01-路演助手.html#live">T6 真实写入</a><a href="01-路演助手.html#limits">三项新增实测</a><a href="01-路演助手.html#audit">七项置空</a></p>
    <a href="洄声_七赛道操作回放.mp4">直接播放 MP4</a>　<a href="学习月历对照.html">模拟学习月历</a></div></div>
    <div class="call">联网演示需要本机已授权的项目、七组回执和凭据，查询可能消耗配额。演示包不含密钥与回执。现场优先使用离线程序。若要现场访问平台，请先看 <a href="源码/README.html">初始化说明</a>。</div>
    <section class="panel"><h2>七赛道模拟复评</h2>"""+table+"""<small>手册第 19 页原权重。每行引用均来自一个默认问题，数字是页面引用数。未进行官方评审。</small></section>
    <div class="panel"><h3>评审材料</h3><p class="choices"><a href="洄声_记忆说明卡.pdf">一页记忆说明卡</a><a href="洄声_四十轮复评.pdf">六页复评报告</a><a href="源码/docs/四十轮复评.html">每轮分差与反例</a><a href="源码/docs/PROJECT_REPORT.html">测试范围</a><a href="源码/docs/ROADMAP.html">复现指南</a><a href="源码/docs/试用记录.html">试用空模板</a></p>
    <small>T6 新增读回后换题。T3 新原文未读回。T4 旧提交被退回。未验证云端擦除。尚未公开发布代码仓库。</small></div>"""
    (OUT/"先看这里.html").write_text(make_html("交付总览",guide),"utf8")
    verdict="""<header><img src="源码/demo/whale.svg" alt=""><b>手册第 19 页原权重　/　项目自评</b><h1>七赛道复评</h1>
    <p>记忆核心性 30、产品完成度 25、创新性 20、技术实现 15、现场呈现 10。每项扣分可以回到测试记录核验。</p>
    <div><a class="pill" href="洄声_四十轮复评.pdf">打印复评</a><a class="pill" href="源码/docs/四十轮复评.html">看十轮分差</a></div></header><div class="panel">"""+table+"""</div>"""+cases
    (OUT/"七赛道复评.html").write_text(make_html("七赛道复评",verdict),"utf8")
    print("七项得分", [q["total"] for q in j["scores"]], "自动化回归",d["units"])

if __name__=="__main__":
    build()
