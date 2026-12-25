"""Reverse the recorded line edits in a disposable directory, with no repository overwrite.
Default: verify hashes only. --run-tests replays the exact synthetic challenges in
a separate Python process per phase; do this only with a trusted source package.
The digests are reproducibility checks, not third-party certification or signatures.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import json,os,sys,subprocess,zipfile,argparse,difflib
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1]
proof=root/"docs/proof"
delta=proof/"replay-deltas40.json"
phases=[str(n)+"-"+stage for n in reversed(range(31,41)) for stage in ("after","before")]

def read_proof(phase):
    return json.loads((proof/"rounds"/(phase+".json")).read_text("utf8"))

def acceptable(name):
    p=PurePosixPath(name)
    return p.as_posix()==name and not any(c in name for c in (":","\\")) and (
            len(p.parts)==1 and p.suffix==".py" or len(p.parts)==2 and p.parts[0]=="demo" and
            p.suffix in (".html",".svg",".css",".js"))

def digest(files):
    return {n:sha256(v).hexdigest() for n,v in files.items()}

def source():
    return {f.relative_to(root).as_posix():f.read_bytes() for f in [*root.glob("*.py"),*root.glob("demo/*")]
            if f.is_file() and acceptable(f.relative_to(root).as_posix())}

def difference(after,before):
    changes={}
    for n in sorted(set(after)|set(before)):
        if before.get(n)==after.get(n):continue
        if n not in before:changes[n]=None;continue
        left=after.get(n,b'').decode("utf8").splitlines(True)
        right=before[n].decode("utf8").splitlines(True)
        edits=difflib.SequenceMatcher(None,left,right,autojunk=False).get_opcodes()
        changes[n]=[[i,j,"".join(right[s:t])] for op,i,j,s,t in edits if op!="equal"]
    return changes

def generate(folder):
    buf=source()
    data=dict(start=digest(buf),steps={})
    for phase in phases:
        with zipfile.ZipFile(folder/("r"+phase+".zip")) as z:
            actual={n:z.read(n) for n in z.namelist()}
        if not all(map(acceptable,actual)) or digest(actual)!=read_proof(phase)['runtime_files']:
            raise ValueError("阶段文件不符 "+phase)
        data['steps'][phase]=difference(buf,actual)
        buf=actual
    delta.write_text(json.dumps(data,ensure_ascii=False,indent=1)+"\n",encoding="utf8")

def backwards(files,changes):
    result=files.copy()
    for path,ops in changes.items():
        if not acceptable(path):raise ValueError("不支持的文件")
        if ops is None:
            del result[path]
            continue
        lines=result.get(path,b'').decode("utf8").splitlines(True)
        ceiling=len(lines)
        for i,j,text in reversed(ops):
            if not 0<=i<=j<=ceiling:raise ValueError("行号越界")
            lines[i:j]=text.splitlines(True)
            ceiling=i
        result[path]="".join(lines).encode("utf8")
    return result

RUNNER="""
import io,sys,unittest,json,contextlib
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
out=io.StringIO()
with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
 s=unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
 ids=[t.id() for t in s]
 res=unittest.TextTestRunner(stream=out).run(s)
bad=sorted({getattr(t,'test_case',t).id() for t,msg in res.failures+res.errors})
print(json.dumps(dict(cases=ids,ran=res.testsRun,failed_methods=bad,skipped=len(res.skipped))))
"""

def check(phase,files,tests):
    data=read_proof(phase)
    if not all(map(acceptable,files)) or digest(files)!=data["runtime_files"]:raise RuntimeError("还原失败 "+phase)
    row=dict(phase=phase,matched_files=len(files),hashes_ok=True)
    if tests:
        with TemporaryDirectory(prefix="huisheng-check-") as tmp:
            path=Path(tmp)
            (path/"demo").mkdir()
            for n,raw in files.items():(path/n).write_bytes(raw)
            env={k:v for k,v in os.environ.items() if "MEMORAX" not in k.upper() and "KEY" not in k.upper()}
            which="test_forty.Round"+phase.split('-')[0]
            proc=subprocess.run([sys.executable,"-I","-B","-X","utf8","-c",RUNNER,which],cwd=path,env=env,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if proc.returncode:raise RuntimeError("复查进程失败 "+phase)
            observed=json.loads(proc.stdout)
            if observed["skipped"] or data["id"]!=which or any(data[k]!=observed[k] for k in ('ran','cases','failed_methods')):
                print("expected",data['failed_methods'],"observed",observed["failed_methods"])
                raise RuntimeError("复查结果不同 "+phase)
            row.update(ran=observed['ran'],passed=observed["ran"]-len(observed["failed_methods"]),same_failed_methods=True)
    print(phase,len(files),row.get("passed","checked"),flush=True)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-tests",action="store_true")
    p.add_argument("--report",type=Path)
    p.add_argument("--jobs",type=int,default=1,choices=range(1,5))
    p.add_argument("--build-from",type=Path,help="仅维护用。从本机既有阶段快照重建差量。")
    args=p.parse_args()
    if args.build_from:generate(args.build_from)
    saved=json.loads(delta.read_text("utf8"))
    files=source()
    if digest(files)!=saved["start"]:raise ValueError("当前源文件与归档起点不同，请使用原版源码。")
    futures=[]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for phase in phases:
            files=backwards(files,saved["steps"][phase])
            futures.append(pool.submit(check,phase,files,args.run_tests))
        rows=[f.result() for f in futures]
    report=dict(utc=datetime.now(timezone.utc).isoformat(),deltas_sha256=sha256(delta.read_bytes()).hexdigest(),
               scope="root Python modules and demo assets",tests_replayed=args.run_tests,
               ran=sum(x.get("ran",0) for x in rows),phases=rows)
    if args.report:args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("verified",len(rows),"phases",report["ran"],"test executions")
if __name__=="__main__":main()
