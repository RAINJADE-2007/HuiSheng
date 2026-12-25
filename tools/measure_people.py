"""Explicitly synthetic, hand-authored out-of-project retrieval checks."""
from datetime import date,datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,hashlib,json,sys
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME))
from track_memory import Evidence,import_notes,notebook
from privacy import clean

def measure():
    spec=HOME/"tests_data"/"people.json"
    d=json.loads(spec.read_text("utf-8"))
    today=date.fromisoformat(d["anchor"])
    notes=[dict(day=day,topic=topic,source=source,kind=kind,content=content) for day,topic,source,kind,content in d["rows"]]
    ids={clean(row["content"]):i for i,row in enumerate(notes,1)}
    with TemporaryDirectory() as folder:
        db=Evidence(Path(folder)/"lab.sqlite")
        assert len(import_notes(db,today,notes))==len(notes)
        tests=[]
        for q,expected in d["cases"]:
            try:
                r=notebook(db,today,q)
                hit=[ids[e["content"]] for e in r["evidence"]]
            except ValueError:hit=["invalid"]
            tests.append(dict(query=q,expected=expected,found=hit,correct=expected==hit))
    def result(items):return [sum(t["correct"] for t in items),len(items)]
    return dict(utc=datetime.now(timezone.utc).isoformat(),scope=d["scope"],manifest=hashlib.sha256(spec.read_bytes()).hexdigest(),
                all=result(tests),positive=result([t for t in tests if t["expected"]]),
                negative=result([t for t in tests if not t["expected"]]),cases=tests)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--report",type=Path)
    a=ap.parse_args()
    r=measure()
    print("All",r["all"],"positive",r["positive"],"empty",r["negative"])
    for t in r["cases"]:
        if not t["correct"]:print(t["query"],t["expected"],"->",t["found"])
    if a.report:
        with a.report.open("x",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=False,indent=2)
