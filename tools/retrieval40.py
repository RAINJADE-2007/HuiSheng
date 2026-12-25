"""Test retrieval before/after, keeping corpus construction, tie ordering and masks identical.
Only summaries and rank checksums are exported. Do not persist source text or query labels.
"""
from pathlib import Path
import json,sys,argparse,hashlib
from math import log1p
from collections import defaultdict
from statistics import mean
from clue_loss import lose
from corpus_check import Index,root,sha
from clue_search import grams
HASH=("5cfe4414c28a8ecbb51670f78c0dc7d1049f286c2d5769b52f1f94bcc0752cf1",
      "d935a2d2c3ea8fef4b6b3d7f1c876f5870b720fc0c9caf4d14989f394a3d4745")

def previous(index,text):
    # Rank with the published round-30 weights. No feedback or snippet extensions.
    score=defaultdict(float)
    allowed=set()
    for term in sorted(set(grams(text))):
        docs=index.postings.get(term)
        if not docs:continue
        boost=(.17 if len(term)==1 and term[0]>='\u3400' else 1 if len(term)<3 else 1.25)
        weight=boost*log1p((index.n-len(docs)+.5)/(len(docs)+.5))
        for i,n in docs:
            score[i]+=weight*2.2*n/(n+1.2*(.35+.65*index.lengths[i]/index.avg))
            if len(term)>1 or term.isdigit():allowed.add(i)
    return sorted(allowed,key=lambda k:(-score[k],k))[:3]

def position(indices,gold):
    return indices.index(gold)+1 if gold in indices else 0

def trial(data):
    rows=sorted(data,key=lambda r:sha(r['context_text'].encode()))
    idx=Index(r['context_text'] for r in rows)
    runs={k:dict(old=[],new=[],old_macro=[],new_macro=[]) for k in ('full','lost')}
    for i,r in enumerate(rows):
        for a in runs.values():
            a['old_macro'].append([])
            a['new_macro'].append([])
        for item in r['qas']:
            text=item["query_text"]
            stripped,changed=lose(text,idx)
            for name,query in [('full',text),('lost',stripped)]:
                results=runs[name]
                for key,rank in [('old',previous(idx,query)),('new',[j for j,_ in idx.rank(query)])]:
                    n=position(rank,i)
                    results[key].append(n)
                    results[key+'_macro'][-1].append(int(n>0))
    report=dict(passages=len(rows),questions=len(runs['full']['old']))
    for name,a in runs.items():
        out=report[name]={}
        for key in ('old','new'):
            r=a[key]
            m=list(map(mean,a[key+'_macro']))
            out[key]=dict(top1=r.count(1),top3=sum(map(bool,r)),miss=r.count(0),macro=round(mean(m),6),
                passages_all_missed=m.count(0),rank_digest=sha(bytes(r)))
        out['gained']=sum(bool(y) and not x for x,y in zip(a['old'],a['new']))
        out['lost']=sum(bool(x) and not y for x,y in zip(a['old'],a['new']))
        assert out['old']['top3']+out['gained']-out['lost']==out['new']['top3']
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('dev',type=Path)
    p.add_argument('--extra',type=Path)
    p.add_argument('--report',type=Path)
    a=p.parse_args()
    def load(path,n):
        b=path.read_bytes()
        if sha(b)!=HASH[n]:raise ValueError("请使用 CMRC 2018 项目原始数据。")
        return json.loads(b)
    orig=load(a.dev,0)
    src=dict(component=sha((root/'clue_search.py').read_bytes()),sources=[HASH[0]],
        task='passage ranking only; fixed full and rare-clue mask; CMRC 2018')
    if not a.extra:
        src['dev']=trial(orig)
        ref=json.loads((root/'docs/proof/clue-loss30.json').read_text('utf8'))
        for name,key in [('full','initial_digest'),('lost','masked_digest')]:
            assert src['dev'][name]['old']['rank_digest']==ref[key]
    else:
        src['sources'].append(HASH[1])
        excluded={sha(r['context_text'].encode()) for r in orig}
        source=load(a.extra,1)
        fresh=[]
        for row in source:
            k=sha(row['context_text'].encode())
            if k not in excluded and row['qas']:
                fresh.append(row)
                excluded.add(k)
        src['removed']=len(source)-len(fresh)
        src['extra']=trial(fresh)
    print(json.dumps(src,ensure_ascii=False))
    if a.report:a.report.write_text(json.dumps(src,indent=2,ensure_ascii=False)+'\n','utf8')

if __name__=='__main__':main()
