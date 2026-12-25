"""Synthetic, predeclared cross-year search evaluation. No live accounts or user text."""
from datetime import date
from pathlib import Path
import argparse, hashlib, json, random, statistics, sys, time, tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from track_memory import Evidence, import_notes, notebook
from privacy import clean

CALENDAR=date(2027,1,7)
PEOPLE=("易溪","乔安","沈桐","秦玉","郁金","柯凡","何悦","余野","林静","俞明","苏湘","安澄","安澄宇")
LOCATIONS=("北站","海心桥","枫叶湾","杜鹃巷","灯岛","桥东","杉林","莲花湖")
HEADS=("南星","石竹","木棉","蒲公英","辰砂","银杏","青瓷","织云","石榴","松露","纸鸢","木槿")
TAILS=("计划","小队","项目","工程","工作室","实验室","小组","社团","社群","小站","二期","三期")


def fixture(seed=617,count=8):
    rng=random.Random(seed)
    data=[]
    tests=[]
    # Similar names, overlapping people/locations, and distractors outside the requested period.
    names=[a+b for a in HEADS for b in TAILS]
    rng.shuffle(names)
    for i,subject in enumerate(names[:count]):
        p,b,c=rng.sample(PEOPLE,3)
        here,there=rng.sample(LOCATIONS,2)
        start=len(data)
        rows=[
            ("2026-10-15","笔记","原因",f"{b}的试件因尺寸偏大被退回。"),
            ("2026-11-08","日记","原因",f"{p}在{here}排查后发现，原材料不足，暂停制作。"),
            ("2026-11-13","群聊","决定",f"{c}决定先封存方案，等供应恢复。"),
            ("2026-12-29","日记","进展",f"{b}在{there}核对旧图纸。"),
            ("2026-12-30","纪要","待办",f"{p}负责在{here}复核样件，抄送{b}。"),
            ("2026-12-31","笔记","进展",f"{c}在{here}完成样件复核。"),
            ("2027-01-03","日记","进展",f"{p}在{here}发现表面划伤。"),
            ("2027-01-05","纪要","待办",f"{c}负责在{there}补漆。{p}旁听。"),
            ("2027-01-06","群聊","决定",f"{b}决定重新启动，保留备件。"),
            ("2027-01-07","笔记","摘录",f"{p}摘录了一段关于纸张纹理的描述。"),
        ]
        data.extend(dict(topic=subject,day=day,source=src,kind=k,content=txt) for day,src,k,txt in rows)
        def test(group,q,expected,prior=None):
            tests.append([group,q,[start+j for j in expected],prior])
        test("中文月份",f"去年十一月{subject}为什么暂停",[2,3])
        test("跨年周间",f"{subject}上周二到周五的进展",[4,5,6])
        test("追问",f"上周谁负责复核样件",[5],subject)
        test("季度",f"{subject}去年第四季度的决定",[3])
        test("多来源",f"《{subject}》在去年12月的纪要和笔记里有什么记录",[5,6])
        test("强角色",f"{subject}里{p}负责的待办",[5])
        test("旁听不等于负责人",f"{subject}今年{p}负责什么",[])
        test("抄送不等于负责人",f"{subject}的{b}负责什么",[])
        test("跨年组合",f"{subject}在{here}的进展，从2026-12-30到2027-01-03",[5,6,7])
        test("漏字与异义",f"{subject}有没有断电",[])
        test("概念",f"{subject}有没有缺料",[2])
        test("原文摘录",f"{subject}的摘录",[10])
        test("来源冲突",f"{subject}上周二群聊的进展",[])
        test("陌生实体",f"云上山谷活动为什么推迟",[],subject)
        test("复查",f"最近3天{subject}做了什么决定",[9])
        test("前后决定",f"{subject}去年11月至今年1月决定了什么",[3,9])
        test("时间排除",f"{subject}去年十一月以后的决定",[9])
        test("邻近项目",f"{subject}和{names[(i+1)%count]}的决定",[])
        test("无主题续问","后来谁负责补漆",[8],subject)
        test("信息不足","之后为什么",[],None)
    return data,tests


def measure(seed=617,count=8):
    data,tests=fixture(seed,count)
    assert 2<=count<=len(HEADS)*len(TAILS)
    results=[]
    times=[]
    with tempfile.TemporaryDirectory() as folder:
        db=Evidence(Path(folder)/'notes.sqlite')
        for i in range(0,len(data),30):
            assert len(import_notes(db,CALENDAR,data[i:i+30]))==len(data[i:i+30])
        labels={(r["topic"],clean(r["content"])):i for i,r in enumerate(data,1)}
        for group,q,expected,previous in tests:
            start=time.perf_counter()
            try:
                d=notebook(db,CALENDAR,q,previous=previous)
                ids=[labels[(r["topic"],r["content"])] for r in d["evidence"]]
            except ValueError:
                ids=["日期或格式错误"]
            times.append(round(1000*(time.perf_counter()-start),3))
            results.append(dict(category=group,question=q,previous=previous,expected=expected,found=ids,exact=ids==expected))
    distinct=sorted(set(r["category"] for r in results))
    def score(items):
        return [sum(r["exact"] for r in items),len(items)]
    doc=json.dumps([data,tests],ensure_ascii=False,separators=(",",":")).encode()
    return dict(calendar=str(CALENDAR),seed=seed,notes=len(data),projects=count,manifest=hashlib.sha256(doc).hexdigest(),
            generator=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            scope="合成模板，同一组规则生成。严格核对引用和顺序，空结果也要完全一致。非用户盲测。时间只计本机检索。",
            all=score(results),positive=score([r for r in results if r["expected"]]),
            negative=score([r for r in results if not r["expected"]]),
            categories={g:score([r for r in results if r["category"]==g]) for g in distinct},
            median_ms=round(statistics.median(times),3),p95_ms=sorted(times)[int(.95*len(times))],results=results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path)
    p.add_argument("--projects",type=int,default=8)
    p.add_argument("--seed",type=int,default=617)
    args=p.parse_args()
    report=measure(args.seed,args.projects)
    print({k:v for k,v in report.items() if k not in ("results","scope")})
    if args.report:
        if args.report.exists() or args.report.suffix!=".json":p.error("请换一个新的文件名。")
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
