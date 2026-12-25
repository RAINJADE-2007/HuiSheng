"""Offline replication, CDM 8.3-14. Five mutually exclusive row folds.

Sets of visible responses are retrospective masks, never a simulated timeline.
Predictions use only other sheets' aggregate counts and this sheet's visible cells.
The small in-app 24-item demonstration does not store, import or reuse CDM answers.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from statistics import mean
import json
from skill_replay import matrix,priority,root
from skill_history import windows,SIZES
from cohort_order import Reference,RIDGE

def contrast(first,second,lower=False):
    diff=[(x-y)*(-1 if lower else 1) for x,y in zip(first,second,strict=True)]
    return dict(better=sum(x>1e-10 for x in diff),worse=sum(x< -1e-10 for x in diff),
                same=sum(abs(x)<=1e-10 for x in diff))

def mark(a,b,missed_a):
    if abs(a-b)<1e-10:return .5
    return float((a>b)==bool(missed_a))

def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    ap.add_argument("--report",type=Path)
    args=ap.parse_args()
    digest=lambda fn:sha256((root/fn).read_bytes()).hexdigest()
    ref=json.loads((root/"docs/proof/skill-replay30.json").read_text("utf8"))
    assert digest("skill_priority.py")==ref["component"] and RIDGE==.04
    raw,q=(matrix(args.folder/(key+".rda"),key,ref["source_sha256"][key]) for key in
           ("fraction.subtraction.data","fraction.subtraction.qmatrix"))
    data=[[1-x for x in row] for row in raw]
    assert len(data)==536 and len(q)==20 and all(len(row)==20 and set(row)<={0,1} for row in data)
    steps=[frozenset(i for i,v in enumerate(row) if v) for row in q]
    rows=sorted(range(len(data)),key=lambda i:sha256(f"hs40/r35/{i}".encode()).digest())
    out=dict(dataset=ref["dataset"],source_sha256=ref["source_sha256"],ridge=RIDGE,chronological=False,
        components={f:digest(f) for f in ["cohort_order.py","skill_priority.py","tools/rank_school.py","tools/skill_history.py"]},
        method="Retrospective masks. Row order by SHA256(hs40/r35/index), then interleaved 5-fold split. No response used for fold selection.",
        folds=[],tie_value=.5,items=20,worksheets=len(data),same_bank_as_product=False)
    runs={k:[windows(j,k) for j in range(20)] for k in SIZES}
    all_pairs=[[],[],[]]
    all_sheets=[[],[],[]]
    mse={k:[[],[],[]] for k in SIZES}
    for fold in range(5):
        held=set(rows[fold::5])
        source=[x for i,x in enumerate(data) if i not in held]
        assert len(held)+len(source)==536
        model=Reference.from_rows(source)
        fold_scores=[[],[],[]]
        for ix in sorted(held):
            row=data[ix]
            result=[[],[],[]]
            for a,b in combinations(range(20),2):
                if row[a]==row[b]:continue
                known={i:x for i,x in enumerate(row) if i not in (a,b)}
                hist=[(steps[i],x) for i,x in known.items()]
                for n,(x,y) in enumerate([(priority(steps[a],hist),priority(steps[b],hist)),
                                     (model.rates[a],model.rates[b]),
                                     (model.estimate(a,known),model.estimate(b,known))]):
                    result[n].append(mark(x,y,row[a]))
            for n,v in enumerate(result):
                if v:
                    all_sheets[n].append(mean(v))
                    all_pairs[n].extend(v)
                    fold_scores[n].extend(v)
            for k,parts in runs.items():
                scores=[0.,0.,0.]
                for t,subsets in enumerate(parts):
                    for mask in subsets:
                        known={i:row[i] for i in mask}
                        hist=[(steps[i],x) for i,x in known.items()]
                        for n,guess in enumerate([priority(steps[t],hist),model.rates[t],model.estimate(t,known)]):
                            scores[n]+=(row[t]-guess)**2
                for n,s in enumerate(scores):
                    mse[k][n].append(s/(20*len(parts[0])))
        record=dict(train=len(source),held_out=len(held),pairs=len(fold_scores[0]),own_steps=round(mean(fold_scores[0]),6),
                    group_only=round(mean(fold_scores[1]),6),combined=round(mean(fold_scores[2]),6))
        out['folds'].append(record)
        print(record,flush=True)
    assert len(all_pairs[0])==30793
    out['pairs']=len(all_pairs[0])
    out['eligible_sheets']=len(all_sheets[0])
    for name,x,y in zip(("own_steps","group_only","combined"),all_pairs,all_sheets):
        out[name]=dict(right=x.count(1.),wrong=x.count(0.),ties=x.count(.5),by_pair=round(mean(x),6),
                       by_sheet=round(mean(y),6))
    out["vs_group_only"]=dict(by_pair=contrast(all_pairs[2],all_pairs[1]),by_sheet=contrast(all_sheets[2],all_sheets[1]))
    out["mse"]=[]
    for k,(own,group,combined) in mse.items():
        assert len(own)==len(group)==len(combined)==536
        out["mse"].append(dict(visible=k,windows=len(runs[k][0]),own_steps=round(mean(own),6),
                       group_only=round(mean(group),6),combined=round(mean(combined),6),
                       sheets_vs_group_only=contrast(combined,group,True)))
    assert mse[0][1]==mse[0][2]
    print(out['combined'],out["vs_group_only"],flush=True)
    if args.report:args.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
