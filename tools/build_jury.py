"""Publish the scored review only if evidence, weighted sums and the previous edition agree."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"docs/proof"


def read(path):
    return json.loads((PROOF/path).read_text("utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_payload():
    initial,ten,previous,final=map(read,("initial.json","final.json","twenty.json","thirty.json"))
    assert digest(PROOF/"initial.json")==ten["baseline_sha256"]==previous["baseline_sha256"]==final["baseline_sha256"]
    assert digest(PROOF/"final.json")==previous["previous_sha256"]
    assert digest(PROOF/"twenty.json")==final["previous_sha256"]
    # The ten-round archive binds to the manual through the initial manifest only.
    assert previous["manual_sha256"]==initial["manual_sha256"]==final["manual_sha256"]
    for rev in (initial,ten,previous,final):
        assert rev["dimensions"]==initial["dimensions"]
        assert rev["max"]==[30,25,20,15,10] and len(rev["scores"])==7
    live=read("live30.json")
    assert live["mode"]=="MemoraX" and live["requests"]==dict(search=7,add=0,status=0)
    checks=live["checks"]
    assert len(checks)==7 and len(final["rounds"])==10
    current=[s["points"].copy() for s in previous["scores"]]
    runs=[]
    for n,entry in enumerate(final["rounds"],21):
        a,b=read(f"rounds/{n}-before.json"),read(f"rounds/{n}-after.json")
        assert entry["index"]==n and a["cases"]==b["cases"]
        assert a["ran"]==b["ran"]==len(a["cases"])==b["passed"] and not b["failed"]
        assert a["passed"]==a["ran"]-len(a["failed_methods"]) and a["at"]<b["at"]
        assert entry["before"]==list(map(sum,current))
        for delta in entry["regrade"].split("，"):
            tag,dim,value=delta.split()
            current[int(tag[1:])-1][final["dimensions"].index(dim)]+=int(value)
        assert entry["after"]==list(map(sum,current))
        runs.append(dict(index=n,before=a["passed"],after=b["passed"],ran=a["ran"]))
    assert sum(r["ran"] for r in runs)==71 and sum(r["before"] for r in runs)==1
    raw,corrected=read("rounds/29-initial-raw.json"),read("rounds/29-before.json")
    assert raw["cases"]==corrected["cases"]
    assert [k for k,v in raw["runtime_files"].items() if v!=corrected["runtime_files"].get(k)]==["test_thirty.py"]
    totals=dict(task=0,wording=0,unchanged=0)
    for i,s in enumerate(final["scores"]):
        base,early,old=[x["scores"][i] for x in [initial,ten,previous]]
        assert s['id']==base["id"]==old["id"]==early["id"]==f"T{i+1}"
        assert s['name']==old['name'] and s['was']==old['points'] and current[i]==s['points']
        assert all(sum(t["points"])==t["total"] for t in [base,early,old,s])
        assert s["delta"]==s["total"]-old["total"] and len(s["points"])==len(s["loss"])==5
        assert all(type(p) is int and 0<=p<=m for p,m in zip(s["points"],final["max"]))
        assert all((PROOF/(name+".json")).is_file() for name in s["proof"])
        r=checks[s["id"]]
        assert r['result']=='PASS' and r["control"]["same_version"] and r["control"]["task_changed"]
        assert r["empty_hits"]==0<r["hits"] and r["individual"]["complete"]
        assert r["hits"]==sum(r["individual"][k] for k in totals)
        for k in totals:totals[k]+=r["individual"][k]
    assert totals==dict(task=18,wording=1,unchanged=1)
    focus=read("focus30.json")
    assert focus['mode']=="MemoraX" and focus['calls']==dict(search=10,add=0,status=0)
    assert len(focus['checks'])==7 and all(c['actions_changed'] and c['same_version'] and c['without_hits']==0<c['hits'] for c in focus['checks'])
    release=read("release30.json")
    assert release["result"]=="PASS" and release["browser"]["layout_cases"]==35
    assert all(digest(ROOT/path)==sha for path,sha in release["files"].items()),"应用文件已变化，请重新验收。"
    assert sum(x['correct'] for x in release['frozen'].values())==111
    assert release['unit_tests']==257
    cb,ca=read("choices-before.json"),read("choices-after.json")
    assert cb["at"]<ca["at"] and cb["ran"]==ca["ran"]==8 and cb["result"]=="FAIL" and ca["result"]=="PASS"
    assert len({r["test"].split(" ")[0] for r in cb["failures"]})==8
    assert cb["files"]["test_recheck.py"]==ca["files"]["test_recheck.py"]
    assert all(digest(ROOT/f)==h for f,h in ca["files"].items())
    assert release['diagnostics']['measure_changes']==read('changes30-final.json')
    assert release['diagnostics']['check_transfer']==read('arithmetic30.json')
    assert read('changes20.json')['corpus']==read('changes30-final.json')['corpus']
    c=read('cmrc30-final.json')
    assert c['component']==digest(ROOT/'clue_search.py') and c['rank_digest']==read('cmrc30.json')['rank_digest']
    assert (c['n'],c['rank1'],c['top3'],c['outside3'])==(3219,3028,3162,57)
    sr,sp=read('skill-replay30.json'),read('skill-order30.json')
    assert digest(ROOT/'skill_priority.py')==sp['component']==sr['component']
    assert sr['total']==10720 and sp['cross_class_pairs']==30793 and sp['own_skill_overlap']['by_pair']<sp['others_by_item']['by_pair']
    masked,hist,race=read("clue-loss30.json"),read("skill-history30.json"),read("meeting-race30.json")
    assert masked['component']==c['component'] and masked['initial_digest']==c['rank_digest']
    assert masked['initial_top3']==c['top3'] and masked['n']==masked['changed']==3219
    assert masked['masked_top3']==c['top3']-masked['dropped_from_top3']+masked['entered_top3']==2369
    assert hist['component']==sr['component'] and hist['source_sha256']==sr['source_sha256']
    assert [r["visible"] for r in hist["results"]]==[0,1,3,7,12,19] and hist['rows']==536
    assert hist["results"][-1]["vs_overall"]==sr["by_row"] and hist["results"][1]["vs_overall"]["worse"]==200
    assert all(sum(r["vs_overall"].values())==hist["rows"] for r in hist["results"])
    assert all(digest(ROOT/f)==h for f,h in race['files'].items())
    assert race["concurrent_approved"]+race["concurrent_cancelled"]==race["concurrent_pairs"]==24
    assert race["serial_controls"]==["approve","cancel"]
    assert all(race[k] for k in ("one_writer_only","stale_notice_verified","guest_filtered","member_handbook_follows_result","removed_after_recheck"))
    m=read("study30.json")
    assert m["real_users"]==0 and m['synthetic'] and m['reopens']==58 and m['first'][-1]['due']!=m['second'][-1]['due']
    assert m['first'][0]['quiz']!=m['second'][0]['quiz'] and m['first'][1]['task']!=m['second'][1]['task']
    for key in ('pair-exe30.json','meeting-exe30.json','browser-exe30.json'):assert read(key)['binary']
    for p in (release["exchange"],read("pair-exe30.json")):
        assert p['processes']==2 and p['hosts']==1 and p['ack_verified'] and p['cleared_on_change'] and not p['errors']
    for p in (release['meeting'],read("meeting-exe30.json")):
        assert {d['width'] for d in p['runs']}=={1440,360} and all(d['actors']==4 and d['withdrawal_verified'] for d in p['runs'])
    for p in (release['extended'],read('browser-exe30.json')):
        assert {d['width'] for d in p['runs']}=={1440,360} and all(len(d['passed'])==6 for d in p['runs'])
    w=read('windows30.json')
    assert read('windows30-early.json')['live']['provider']=='MemoraX'
    extra=w["live"]["focus"]
    assert (extra["t3_filtered"],extra["t6_selection"])==([1,0],[2,0])
    assert extra["search_batches_including_t2"]==5 and extra["platform_writes"]==extra["t6_graded"]==0
    assert w['reopen']['reopened'] and w['live']['provider']=='MemoraX'
    cross=read("cross-exe30.json")
    assert cross["binary"] and {r["width"] for r in cross["runs"]}=={360,1440}
    for r in cross["runs"]:
        assert r["T3"]==dict(imported=10,retained=8,pages=3,compared=3,restored_on_switch=True)
        assert r["T6"]==dict(graded=1,assisted=1,eligible=0,deleted=3,after=0)
        assert r["T4"]==dict(stale_notice=True,editor_refreshed=True,withdrawn=True,host_export_filtered=True)
    layouts=read("layout-repeat30.json")["runs"]
    assert len(layouts)==12 and all(v['requests']==v['replies']==38 and not v['network'] and not v['exception'] for v in layouts)
    if (ROOT.parent/'bin/HuiSheng.exe').is_file():assert w['sha256']==digest(ROOT.parent/'bin/HuiSheng.exe')
    moment,film=read('moment-live.json'),read('browser-live30.json')
    assert moment["local_withdrawal"] and not moment["cloud_deletion_verified"]
    assert film["historical_round"]==19 and film["trial"]==moment["calls"] and film["trial"]["add"]==1
    assert film["checks"]["totals"]==totals and film["audit"]==dict(search=8,add=0,status=0) and 0<film["duration"]<600
    return dict(final=final,initial=initial,previous=previous,runs=runs,live=checks,totals=totals,
            stress=dict(clues=masked,history=hist,race=race,pairs=sp),extra=focus["checks"],units=release["unit_tests"],above=sum(s["total"]>=90 for s in final["scores"]))



def markdown(data):
    j=data['final']
    lines=["# 洄声 · 第三十轮七赛道模拟复评","",j["method"],"",
        "## 结果与争议点","",
        f"开发者按原权重模拟复评，{data['above']} 项达到自定目标 90 分。T2 最高。T3 因稀有线索缺失检验再扣 1 分，和 T6 均为 90 分。T6 缺少真人试用和长期跟踪，未计学习效果加分。","",
        "| 赛道 | 初评 | 第 20 轮 | 第 30 轮 | 变化 | 核心 30 | 产品 25 | 创新 20 | 技术 15 | 呈现 10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s,o in zip(j["scores"],data["initial"]["scores"]):
        fields=[s["id"]+" "+s["name"],o["total"],sum(s["was"]),s["total"],f"{s['delta']:+}",*s["points"]]
        lines.append("| "+" | ".join(map(str,fields))+" |")
    lines+=["","分值按每一项的可观察结果与局限判断。没有达到 90 分即获奖的规则，也没有访谈固定扣分。手册要求公开仓库，此项尚未完成，故不能视为已经完成正式提交。","",
          "[初评](proof/initial.json) · [十轮](十轮复评.md) · [上版评语](二十轮复评.md) · [本轮分数及修改记录](proof/thirty.json) · [公开数据与失败案例](独立验证.md)","",
          "## MemoraX 空实现检查","",
          "若拿走检索后核心体验仍几乎完整，该维度计零。固定问题、身份、日期和存档版本，从正常联网读取切换为相同接口返回空集合。随后使用同一次正常返回逐条遮蔽来源，观察具体任务与措辞。离线彩排有独立的本机模式，联网未命中不会回退到它。","",
          "| 场景 | 引用 | 置空 | 逐条改变任务 | 仅改措辞 | 无变化 | 整体置空影响 |","|---|---:|---:|---:|---:|---:|---|"]
    for tag,q in data["live"].items():
        m=q["individual"]
        lines.append(f"| {tag} | {q['hits']} | {q['empty_hits']} | {m['task']} | {m['wording']} | {m['unchanged']} | {'、'.join(q['control']['changes'])} |")
    lines+=["","20 处为各页引用的累计，含跨页复用。18 处分别遮蔽会改变任务。T2 的称呼只影响措辞。T6 的一条错因仍有同类依据支持，单独遮蔽时任务和措辞都没变。","",
            "[七赛道实际读取](proof/live30.json) · [重点赛道额外验证](proof/focus30.json) · [第 19 轮的一次写入](proof/moment-live.json) · [本版实录时间线](proof/browser-live30.json)","",
            "### 重点赛道的另外七个问题","",
            "以下额外验证进行了 10 次 Search。含建立裁决、检查访客和确认本机复盘所需的读取。原文只来自已授权的虚构样本，练习记录等派生结果在本机，缺少远端起点也不会放行。","",
            "| 赛道 | 核验对象 | 有效引用 → 置空 | 实际变化 |","|---|---|---:|---|"]
    for f in data["extra"]:
        lines.append(f"| T{f['track']} | {f['case']} | {f['hits']} → 0 | {'、'.join(f['actions_changed'])} |")
    lines+=["","## 第 21 至 30 轮的评委意见与修改","",
      f"按轮保留了相同测试方法修改前后的结果，共 71 项，修改前已有 1 项通过。合计通过数来自各轮自己的测试组，不能理解为某一时刻运行全部 71 项。交付阶段另补 5 项边界检查和 8 项自选题检查，均计入最终 {data['units']} 项单元测试。新增功能缺失和旧功能缺陷均列入反例。","",
      "| 轮次 | 严厉评委 | 开发修改 | 复核 | 原始记录 |","|---|---|---|---|---|"]
    for r,test in zip(j["rounds"],data["runs"]):
        n=r["index"]
        pair=f"[前 {test['before']}/{test['ran']}](proof/rounds/{n}-before.json) · [后 {test['after']}/{test['ran']}](proof/rounds/{n}-after.json)"
        lines.append(f"| {n} {r['name']} · {r['tracks']} | {r['problem']} | {r['change']} | {r['verification']} | {pair} |")
    lines+=["","第 29 轮首次使用了不存在的样本编号 S-large。改成有效编号 S-type 后，保持应用文件不变重跑修改前测试。两次都为 0/7。[首次原始记录](proof/rounds/29-initial-raw.json) 与 [更正后记录](proof/rounds/29-before.json) 均保留。第 23 轮补过数据库句柄清理，没有删改考题。历史记录含文件指纹，无法由指纹恢复完整的中间版本。","",
            "### 逐轮复评台账","",
            "以下按各轮改动及最终复验回溯分差。未解决的扣分保留，功能修复不自动加分。每行列该轮修改后的七项分数，修改前参照上一行。程序只校验算术与证据，不负责打分。","",
            "| 轮次 | T1 | T2 | T3 | T4 | T5 | T6 | T7 | 复评依据 |","|---|---:|---:|---:|---:|---:|---:|---:|---|",
            "| 20 | "+" | ".join(str(s['total']) for s in data['previous']['scores'])+" | 上版留存 |"]
    for r in j["rounds"]:
        lines.append(f"| {r['index']} | "+" | ".join(map(str,r['after']))+f" | {r['regrade']}。{r['justification']} |")
    lines+=["","交付复核另改了分日聊天选项、带引号排除词、署名过滤、三条一页、送审撤回、疑问判别、分数提示和月历星期位置。这些修复不再另加分。[补充反例](../test_finalcheck.py) · [自选题反例](../test_recheck.py) · [本机综合复测](proof/release30.json) · [独立程序](proof/windows30.json) · [跨页实测](proof/cross-exe30.json) · [浏览器两次异常与复测](ROADMAP.md)。",""]
    lines+=["**交付前的严审**　T3 删除一条稀有线索后，公开开发集前三找回率从 98.23% 降到 73.59%，扣回技术实现 1 分。界面允许人补原话、日期与来源，保留条件再对照。T4 同版收录与取消在 24 组并发检查中只会生效一项，补上重新读取与撤回提示。T6 只有一道历史题时，536 行里 200 行步骤加权误差更大。可自选步骤且不计错，不能将其解释成提分。三项交付修改均未额外加分。[复核细节](独立验证.md)",""]
    for s,o in zip(j["scores"],data["initial"]["scores"]):
        q=data["live"][s["id"]]
        lines+=[f"## {s['id']} {s['name']}　{sum(s['was'])} → {s['total']} 分","",
                f"手册第 {s['pages']} 页。涉及第 "+"、".join(map(str,s["rounds"]))+" 轮。","",
                "**支持提分的证据**　"+s["evidence"],"","**现场验证**　"+s["demo"],"",
                f"默认样本有 {q['hits']} 条引用，空检索 0 条。此次联网处理耗时 {q['duration_ms']} 毫秒，不能推算长期延迟。","",
                "| 维度 | 初评 | 二十轮 | 三十轮 | 扣分 | 评委理由 |","|---|---:|---:|---:|---:|---|"]
        for label,maximum,f,x,y,reason in zip(j["dimensions"],j["max"],o["points"],s["was"],s["points"],s["loss"]):
            lines.append(f"| {label} | {f} | {x} | {y} / {maximum} | −{maximum-y} | {reason} |")
        lines+=["","**还应核验**　"+s["next"],""," · ".join(f"[{k}](proof/{k}.json)" for k in s["proof"])]
        if s["id"] in ("T3","T4","T6"):lines+=["","[补测方法、数据出处与负面结果](独立验证.md)"]
        lines.append("")
    lines+=["## 提交边界","",
            "演示人物、历史和操作为已声明的虚构样本及脚本。回答、剧情、练习与进程协作由规则生成。公开语料和答题矩阵仅用于离线组件检验。本轮没有新增平台记忆，视频开头保留第 19 轮新增一条虚构目标的实测。","",
            "本机撤权与清除不覆盖平台副本、外部备份或导出文件。本轮没有真实用户反馈、学习成效或跨设备组织试用。未对外发布仓库。开源来源与初始化见 [README](../README.md)。"]
    return "\n".join(lines)+"\n"


def build(target):
    data=checked_payload()
    encoded=json.dumps(data,ensure_ascii=False).replace("<",r"\u003c")
    html=(ROOT/"tools/judge.html").read_text("utf-8").replace("__JURY__",encoded)
    (target/"七赛道复评.html").write_text(html,encoding="utf-8")
    (ROOT/"docs/三十轮复评.md").write_text(markdown(data),encoding="utf-8")
    return data["final"]


if __name__=="__main__":build(ROOT.parent)
