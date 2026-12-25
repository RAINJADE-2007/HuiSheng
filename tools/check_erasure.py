"""Check test markers across app-visible outputs, live SQLite files and reopened local archives."""
import argparse,json,os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone

HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME))
from demo_server import Server


def scan(folder,markers):
    files=list(folder.rglob("*"))
    def seen(name):
        signatures=(name.encode(),name.encode("utf-16le"),name.encode("utf-16be"),json.dumps(name)[1:-1].encode())
        return sum(any(t in file.read_bytes() for t in signatures) for file in files if file.is_file())
    return [seen(k) for k in markers]


def run(root,vault):
    markers=["先画一只粉红纸鹤","橡树下的黄色长椅","沿水岸折一只纸船"]
    guard="沿河保留的粉色路标"
    active=root/"live"
    active.mkdir()
    opts={"vault":root/"recheck.hsv"} if vault else {"save":root/"plain"}
    def play(t,action="show",**kw):
        return s.execute("/demo",dict(track=t,version=s.demo.version,action=action,**kw))
    def matrix():
        responses=[play(t) for t in range(1,8)]
        responses.extend((play(2,question="我回来了"),play(3,question="河岸计划有什么记录"),
                          play(6,question="按我的习惯练习"),play(5,"checklist")))
        return responses
    with Server(active,**opts) as s:
        play(2,"remember",value="我喜欢"+markers[0])
        play(2,"remember",value="我的目标是"+markers[1])
        notes=[dict(day=str(s.demo.today),kind="摘录",source="笔记",topic="河岸计划",content=x) for x in (markers[2],guard)]
        play(3,"import",items=notes,question="河岸计划有什么记录")
        initial=matrix()
        assert all(m in str(initial) for m in markers+[guard])
        baseline=scan(s.demo.folder,markers)
        assert min(baseline)>0,baseline
        records=initial[4]["editable"]
        event=next(e for e in initial[4]["events"] if e["content"]==markers[2])
        erased=[]
        for idx,slot in enumerate(("偏好","目标")):
            profile=next(e for e in records if e["slot"]==slot)
            r=play(5,"forget",ref=profile["ref"],slot=slot)
            assert r["receipt"]["remaining"]==0
            erased.append(len(r["receipt"]["checks"]))
        r=play(5,"erase",ref=event["ref"])
        erased.append(len(r["receipt"]["checks"]))
        cleared=scan(s.demo.folder,markers)
        after=matrix()
        assert not any(cleared) and all(m not in str(after) for m in markers) and guard in str(after),(cleared,)
    assert not list(active.rglob("*.sqlite*"))
    with Server(active,**opts) as s:
        opened=matrix()
        remaining=scan(s.demo.folder,markers)
        assert not any(remaining) and all(m not in str(opened) for m in markers) and guard in str(opened)
    assert not list(active.rglob("*.sqlite*"))
    return dict(mode="Windows protected" if vault else "local plaintext",stages=["偏好","目标","笔记"],
                matching_files_before=baseline,matching_files_after=cleared,matching_files_after_reopen=remaining,
                impact_checks=erased,responses_per_sweep=len(opened),unrelated_retained=True,
                temporary_sqlite_after_close=0)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    results=[]
    for vault in ([False,True] if os.name=="nt" else [False]):
        with TemporaryDirectory() as folder:results.append(run(Path(folder),vault))
    doc=dict(at=datetime.now(timezone.utc).isoformat(),checks=results,scope="三条独立虚构标记与一条保留对照。扫描存档工作目录中的 UTF-8、UTF-16LE、UTF-16BE、JSON 转义字节。仅检查应用可见文件和回答，排除已释放的磁盘扇区、进程内存、外部副本与云端。")
    print(doc)
    if args.report:args.report.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n","utf-8")
