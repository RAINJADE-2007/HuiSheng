"""Check how the unchanged ordering rule behaves with sparse history.

All 20 target items and all 536 rows of the same CDM data are used.
For each excluded item, permute the other 19 positions deterministically
independently of answers. For each history size take every cyclic start.
Every input position occurs exactly k times among the 19 size-k histories.
This is retrospective. Item order is not a time axis. No fitting or per-row exports.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean
import json
from skill_replay import matrix,priority,root


SIZES=(0,1,3,7,12,19)


def windows(target,k):
    others=sorted((j for j in range(20) if j!=target),
        key=lambda j:sha256(f"hs30-history/{target}/{j}".encode("ascii")).digest())
    doubled=others*2
    parts=[tuple(doubled[i:i+k]) for i in range(1 if k in (0,19) else 19)]
    assert len(set(parts))==len(parts)
    assert all(len(set(p))==k and target not in p for p in parts)
    counts=Counter(j for p in parts for j in p)
    assert all(counts[j]*19==k*len(parts) for j in others)
    return parts


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    ref=json.loads((root/"docs/proof/skill-replay30.json").read_text("utf-8"))
    assert sha256((root/"skill_priority.py").read_bytes()).hexdigest()==ref["component"]
    raw,q=(matrix(a.folder/(key+".rda"),key,ref["source_sha256"][key])
           for key in ("fraction.subtraction.data","fraction.subtraction.qmatrix"))
    assert len(raw)==536 and len(q)==20 and all(len(row)==20 and set(row)<={0,1} for row in raw)
    groups=[frozenset(j for j,v in enumerate(row) if v) for row in q]
    out=dict(dataset=ref["dataset"],component=ref["component"],source_sha256=ref["source_sha256"],
             rows=len(raw),items=20,distinct_targets=len(raw)*20,chronological=False,
             method="Balanced cyclic windows in a fixed order independent of responses. Mean per target, then per worksheet. No tuning.",
             reference_item_mse=ref["mean_squared_error"]["others_by_item"],results=[])
    previous=None
    def counts(x,y):
        diff=[v-u for v,u in zip(x,y,strict=True)]
        return dict(better=sum(t< -1e-10 for t in diff),worse=sum(t>1e-10 for t in diff),
                    tied=sum(abs(t)<=1e-10 for t in diff))
    for k in SIZES:
        allparts=[windows(t,k) for t in range(20)]
        runs=len(allparts[0])
        alone,skill=[],[]
        for row in raw:
            hist=[(groups[i],1-x) for i,x in enumerate(row)]
            base=weighted=0.
            for target,parts in enumerate(allparts):
                error=hist[target][1]
                for batch in parts:
                    seen=[hist[i] for i in batch]
                    overall=(1+sum(x for _,x in seen))/(k+2)
                    base+=(error-overall)**2
                    weighted+=(error-priority(groups[target],seen))**2
            alone.append(base/(20*runs))
            skill.append(weighted/(20*runs))
        rec=dict(visible=k,windows=runs,own_overall=round(mean(alone),6),
                 own_skill_overlap=round(mean(skill),6),vs_overall=counts(skill,alone),
                 vs_previous=None if previous is None else counts(skill,previous))
        assert sum(rec["vs_overall"].values())==len(raw)
        if previous is not None:assert sum(rec["vs_previous"].values())==len(raw)
        previous=skill
        out["results"].append(rec)
        print(rec,flush=True)
    assert out["results"][0]["own_skill_overlap"]==.25
    last=out["results"][-1]
    assert last["vs_overall"]==ref["by_row"]
    assert all(last[key]==ref["mean_squared_error"][key] for key in ("own_overall","own_skill_overlap"))
    if a.report:a.report.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf8")


if __name__=="__main__":main()
