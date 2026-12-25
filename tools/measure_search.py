"""Run fixed hand-labelled development questions on an isolated calendar."""
from datetime import date,timedelta
from pathlib import Path
import sys,json,hashlib,re,argparse
from tempfile import TemporaryDirectory
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from track_memory import Evidence,import_notes,notebook
from fixtures import seed
from privacy import clean
from archive_notes import archive


def measure(premises=False):
    now=date(2026,12,24)
    cases=root/("tests_data/premises.json" if premises else "tests_data/search28.json")
    loaded=archive(now)
    labels={clean(r["content"]):i for i,r in enumerate(loaded,1)}
    results=[]
    with TemporaryDirectory() as folder:
        db=Evidence(Path(folder)/'notes.sqlite')
        seed(db,now)
        assert len(import_notes(db,now,loaded))==len(loaded)
        for kind,pattern,expected,*context in json.loads(cases.read_text('utf-8')):
            q=re.sub(r'\{(\d+)\}',lambda m:(now-timedelta(days=int(m[1]))).isoformat(),pattern)
            output=notebook(db,now,q,previous=next(iter(context),None))
            refs=[labels.get(r["content"],r["ref"]) for r in output["evidence"]]
            results.append(dict(type=kind,question=q,previous=next(iter(context),None),
                                expected=expected,found=refs,correct=expected==refs))
    def stats(records):
        return [sum(r["correct"] for r in records),len(records)]
    return dict(calendar=str(now),scope="固定合成开发集。严格匹配有序引用，非独立用户评测。编号对应 LOG 行序。",
                suite_sha256=hashlib.sha256(cases.read_bytes()).hexdigest(),
                archive_sha256=hashlib.sha256((root/'archive_notes.py').read_bytes()).hexdigest(),
                all=stats(results),positive=stats([r for r in results if r["expected"]]),
                negative=stats([r for r in results if not r["expected"]]),results=results)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--premises",action="store_true")
    args=p.parse_args()
    m=measure(args.premises)
    for r in m['results']:
        if not r['correct']:print(r['question'],r['found'],'expected',r['expected'])
    print('all',m['all'],'positive',m['positive'],'negative',m['negative'])
    if args.report:
        if args.report.exists() or args.report.suffix!='.json':p.error("Use a new JSON path.")
        args.report.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n','utf-8')
