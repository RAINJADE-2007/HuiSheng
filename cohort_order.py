"""Optional, local aggregate reference for choosing a practice question.

Uses a ridge-regularized linear projection of item residuals, not an estimate of
mastery. Inputs are totals for one fixed item bank, never individual worksheets.
"""
import json,random
from hashlib import sha256
from math import sqrt,isfinite

RIDGE=.04

def factor(matrix,extra):
    """Lower triangular factor. Validate finite, positive regularized pivots."""
    n=len(matrix)
    out=[[0.]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            v=matrix[i][j]-sum(out[i][k]*out[j][k] for k in range(j))
            if i==j:
                if not v+extra>0 or not isfinite(v):raise ValueError("统计关系不一致，请核对共同出错次数。")
                out[i][i]=sqrt(v+extra)
            else:out[i][j]=v/out[j][j]
    return out

def solve(m,b):
    n=len(b)
    a=[]
    for i in range(n):
        a.append((b[i]-sum(m[i][j]*a[j] for j in range(i)))/m[i][i])
    for i in reversed(range(n)):
        a[i]=(a[i]-sum(m[j][i]*a[j] for j in range(i+1,n)))/m[i][i]
    return a

class Reference:
    def __init__(self,n,mistakes,both):
        def count(k):return type(k)==int and 0<=k<=n
        if (type(n)!=int or not 50<=n<=1000000 or type(mistakes)!=list
                or not 2<=len(mistakes)<=32 or not all(count(v) for v in mistakes)
                or type(both)!=list or len(both)!=len(mistakes)):
            raise ValueError("需要相同题组至少 50 份完整作答的汇总。")
        for i,row in enumerate(both):
            if type(row)!=list or len(row)!=len(mistakes) or not all(count(v) for v in row) or row[i]!=mistakes[i]:
                raise ValueError("汇总中的题目数量或对角线不一致。")
        for i,row in enumerate(both):
            for j,x in enumerate(row):
                if x!=both[j][i] or not max(0,mistakes[i]+mistakes[j]-n)<=x<=min(mistakes[i],mistakes[j]):
                    raise ValueError("共同出错次数不一致。")
        self.rates=[k/n for k in mistakes]
        self.cov=[[b/n-self.rates[i]*self.rates[j] for j,b in enumerate(row)] for i,row in enumerate(both)]
        factor(self.cov,1.e-8)
        self.weights={}

    @classmethod
    def from_rows(cls,rows):
        """For the offline public check and the synthetic reference only."""
        n=len(rows)
        counts=[sum(x) for x in zip(*rows,strict=True)]
        m=len(counts)
        jointly=[[0]*m for _ in range(m)]
        for r in rows:
            pos=[i for i,x in enumerate(r) if x]
            for i in pos:
                for j in pos:jointly[i][j]+=1
        return cls(n,counts,jointly)

    def estimate(self,target,known):
        """Hold the target out, even when the learner tried that exact item earlier."""
        if target in known or type(target)!=int or not 0<=target<len(self.rates):raise ValueError("目标题不可参与自己的推断。")
        use=tuple(sorted(known))
        if any(type(k)!=int or not 0<=k<len(self.rates) or known[k] not in (0,1) for k in use):
            raise ValueError("记录格式无效。")
        if not use:return self.rates[target]
        key=(target,use)
        if key not in self.weights:
            matrix=[[self.cov[i][j] for j in use] for i in use]
            self.weights[key]=solve(factor(matrix,RIDGE),[self.cov[i][target] for i in use])
        guess=self.rates[target]+sum(b*(known[i]-self.rates[i]) for i,b in zip(use,self.weights[key]))
        return max(0.,min(1.,guess))

def bank():
    if __package__:from .fraction_lab import POOL
    else:from fraction_lab import POOL
    return sha256(json.dumps(POOL,separators=(',',':')).encode()).hexdigest()

def example():
    """Invented practice patterns, never used as evidence of a real class."""
    if __package__:from .fraction_lab import POOL,skills
    else:from fraction_lab import POOL,skills
    randomizer=random.Random(3540)
    n=512
    labels=sorted(set().union(*(set(skills(i)) for i in range(len(POOL)))))
    observations=[]
    for _ in range(n):
        shared=randomizer.random()
        parts={t:randomizer.random() for t in labels}
        row=[]
        for i in range(len(POOL)):
            required=skills(i)
            weight=.05+.25*shared+.31*mean_risk(parts,required)+.06*(len(required)-1)
            row.append(int(randomizer.random()<weight))
        observations.append(row)
    cols=list(map(list,zip(*observations)))
    return dict(bank=bank(),size=n,mistakes=list(map(sum,cols)),
        both=[[sum(a*b for a,b in zip(c,d)) for d in cols] for c in cols],synthetic=True)

def mean_risk(parts,items):
    return sum(parts[k] for k in items)/len(items)

def load(value):
    def distinct(fields):
        if len(fields)!=len(dict(fields)):raise ValueError("字段重复。")
        return dict(fields)
    try:
        if not isinstance(value,str) or len(value)>20000:raise ValueError()
        data=json.loads(value,object_pairs_hook=distinct)
        if type(data)!=dict or set(data)!={"bank","size","mistakes","both","synthetic"}:raise ValueError()
        if data["bank"]!=bank() or type(data["synthetic"])!=bool or len(data["mistakes"])!=24:raise ValueError()
        model=Reference(data['size'],data['mistakes'],data['both'])
        for i,a in enumerate(data["mistakes"]):
            for j,b in enumerate(data["mistakes"][:i]):
                x=data["both"][i][j]
                if min(x,a-x,b-x,data["size"]-a-b+x)<5:raise ValueError()
        return model,data["synthetic"]
    except (KeyError,TypeError,ValueError,RecursionError):
        raise ValueError("仅接受这 24 题的大组汇总。请核对字段、组合人数、题序和文件格式，无需个人答卷。") from None

def order(choices,seen,params):
    if params.get("choice")=="example":
        example_data=example()
        ref,simulated=load(json.dumps(example_data))
    elif params.get("choice")=="aggregate":
        ref,simulated=load(params.get("value"))
    else:raise ValueError("请选择本机演练或一份授权汇总。")
    ranked=[]
    for option in choices:
        i=option["index"]
        held={k:x for k,x in seen.items() if k!=i}
        base=ref.rates[i]
        score=ref.estimate(i,held)
        shown,start=round(100*score,1),round(100*base,1)
        ranked.append(dict(option,shift=round(shown-start,1),used=len(held),base=start,priority=shown))
    ranked.sort(key=lambda item:(-item["priority"],item["index"]))
    return dict(options=ranked,used=len(seen),personalized=any(x['shift'] for x in ranked),
                synthetic=simulated,bank=bank())
