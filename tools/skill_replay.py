"""External retrospective check. Only aggregate metrics are saved, never response rows.
Read two local .rda files from CRAN CDM 8.3-14 with rdata 1.1.0. See docs/独立验证.md.
Each held-out response is excluded from the entire learner history for its prediction.
Neither column order nor the Q matrix provides a calendar or a learner's explanation.
"""
from pathlib import Path
from hashlib import sha256
import argparse,json,sys
from math import sqrt
from statistics import mean,stdev
import rdata
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from skill_priority import priority


def matrix(path,key,checksum):
    if sha256(path.read_bytes()).hexdigest()!=checksum:raise ValueError("数据版本不符。")
    a=rdata.read_rda(path)[key]
    return [list(map(int,row)) for row in a.to_numpy()]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    d="fraction.subtraction.data"
    q="fraction.subtraction.qmatrix"
    hashes={d:"fd7528e3d33f29cfcd1ef0c5971db158d5d75a0d8a38a9deaca6b016c34192c6",
            q:"179032881458e082b2c8e74ff733a7692c826a0f8661000379dfec9e62584c1e"}
    raw,skills=(matrix(a.folder/(key+".rda"),key,hashes[key]) for key in [d,q])
    assert len(raw)==536 and len(skills)==20 and all(len(x)==20 and set(x)<={0,1} for x in raw)
    assert all(len(x)==8 and sum(x)>0 for x in skills)
    required=[frozenset(j for j,x in enumerate(row) if x) for row in skills]
    # Include two separate baselines. No subject ID or result from the target item
    # for the withheld person participates in any calculation of the prediction.
    item_misses=[sum(1-v for v in values) for values in zip(*raw)]
    outcomes={k:[] for k in ["no_history_half","others_by_item","own_overall","own_skill_overlap"]}
    wins=losses=ties=0
    for row in raw:
        parts={k:[] for k in outcomes}
        for i,observed in enumerate(row):
            target=1-observed
            seen=[(required[j],1-c) for j,c in enumerate(row) if j!=i]
            estimates=[.5,(item_misses[i]-target)/(len(raw)-1),
                       (1+sum(x[1] for x in seen))/(2+len(seen)),priority(required[i],seen)]
            for label,score in zip(parts,estimates):
                parts[label].append((target-score)**2)
        for k in outcomes:outcomes[k].append(mean(parts[k]))
        diff=mean(parts["own_skill_overlap"])-mean(parts["own_overall"])
        if diff< -1e-10:wins+=1
        elif diff>1e-10:losses+=1
        else:ties+=1
    delta=[x-y for x,y in zip(outcomes["own_skill_overlap"],outcomes["own_overall"])]
    half=1.96*stdev(delta)/sqrt(len(delta))
    result=dict(dataset="Tatsuoka · CDM 8.3-14",url="https://search.r-project.org/CRAN/refmans/CDM/html/fraction.subtraction.data.html",
        unit="one masked response from each 20-item worksheet",chronological=False,
        component=sha256((root/"skill_priority.py").read_bytes()).hexdigest(),source_sha256=hashes,
        rows=len(raw),items=len(skills),attributes=8,total=len(raw)*len(skills),
        mean_squared_error={k:round(mean(v),6) for k,v in outcomes.items()},
        skill_minus_overall=round(mean(delta),6),
        approximate_paired_interval_by_row=[round(mean(delta)+s*half,6) for s in [-1,1]],
        by_row=dict(better=wins,worse=losses,tied=ties))
    print(json.dumps(result,ensure_ascii=False))
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":main()
