"""Additional paired-choice audit of the original skill ordering function.
Hold out both items. Compare all 190 item pairs in each worksheet. A tie earns 0.5.
Scores condition on exactly one error in the pair. These are not time series.
"""
from pathlib import Path
from itertools import combinations
import argparse,json,sys
from statistics import mean
from hashlib import sha256
from skill_replay import matrix,priority,root

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--report",type=Path)
    opt=p.parse_args()
    ref=json.loads((root/"docs/proof/skill-replay30.json").read_text("utf8"))
    assert ref["component"]==sha256((root/"skill_priority.py").read_bytes()).hexdigest()
    table=ref["source_sha256"]
    raw,Q=(matrix(opt.folder/(key+'.rda'),key,table[key]) for key in ("fraction.subtraction.data","fraction.subtraction.qmatrix"))
    outcomes=[[1-c for c in row] for row in raw]
    required=[frozenset(i for i,v in enumerate(row) if v) for row in Q]
    other=[sum(col) for col in zip(*outcomes)]
    def comparison(a,b,missed_a):
        if abs(a-b)<1e-10:return 1
        return 2*int((a>b)==bool(missed_a))
    totals=[[],[]]
    rows=[[],[]]
    for obs in outcomes:
        scores=[[],[]]
        for i,j in combinations(range(len(obs)),2):
            if obs[i]==obs[j]:continue
            seen=[(required[k],out) for k,out in enumerate(obs) if k not in (i,j)]
            scores[0].append(comparison(priority(required[i],seen),priority(required[j],seen),obs[i]))
            scores[1].append(comparison(other[i]-obs[i],other[j]-obs[j],obs[i]))
        for k in range(2):
            if scores[k]:
                rows[k].append(mean(scores[k])/2)
                totals[k].extend(scores[k])
    assert len(totals[0])==len(totals[1])
    data=dict(component=ref['component'],mode="external retrospective paired ranking",
            dataset=ref["dataset"],combinations_per_row=190,observations=18,
            cross_class_pairs=len(totals[0]),eligible_rows=len(rows[0]),all_rows=len(raw),
            chronological=False,tie_value=0.5,own_overall=0.5)
    for name,values,people in zip(["own_skill_overlap","others_by_item"],totals,rows):
        data[name]={"correct":values.count(2),"ties":values.count(1),"wrong":values.count(0),
            "by_pair":round(mean(values)/2,6),"by_row":round(mean(people),6)}
    print(json.dumps(data))
    if opt.report:opt.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
