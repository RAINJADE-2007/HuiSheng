"""Offline source retrieval only. No external questions or passages included.
Cui et al. CMRC 2018 original dev split, https://github.com/ymcui/cmrc2018 .
This is not official answer span EM or a benchmark of personal memory.
"""
from pathlib import Path
import json,sys,hashlib,argparse
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from clue_search import Index

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dev",type=Path)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    data=a.dev.read_bytes()
    if sha(data)!="5cfe4414c28a8ecbb51670f78c0dc7d1049f286c2d5769b52f1f94bcc0752cf1":
        raise ValueError("请使用 CMRC 2018 原始开发集。")
    records=json.loads(data)
    # IDs and answer text are not in the index. Break any ordering advantage.
    records.sort(key=lambda x:sha(x["context_text"].encode()))
    corpus=[x["context_text"] for x in records]
    index=Index(corpus)
    result=[]
    for i,x in enumerate(records):
        for item in x["qas"]:
            ranked=[n for n,_ in index.rank(item["query_text"])]
            result.append(ranked.index(i)+1 if i in ranked else 0)
    out=dict(dataset="CMRC 2018 • dev",url="https://github.com/ymcui/cmrc2018",sha256=sha(data),
             component=sha((root/"clue_search.py").read_bytes()),measure="source passage retrieval only",
             n=len(result),passages=len(records),unique=len(set(corpus)),rank1=result.count(1),
             top3=len(result)-result.count(0),outside3=result.count(0),rank_digest=sha(bytes(result)))
    print(json.dumps(out,ensure_ascii=False))
    if a.report:a.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":main()
