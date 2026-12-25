"""Prioritize problems that share skills with earlier mistakes. No population fit.
Observations are (required skills, missed). A higher number favors review.
The score is only used to rank alternatives, never displayed as a diagnosis.
"""


def priority(target,observations):
    # Anchor to this learner's history. Related mistakes count more, especially
    # ones sharing the whole skill set. Unknown histories stay neutral.
    mistakes=sum(int(missed) for _,missed in observations)
    prior=(mistakes+1)/(len(observations)+2)
    mass,total=2*prior,2.0
    target=set(target)
    for skills,missed in observations:
        overlap=len(target.intersection(skills))/max(1,len(target.union(skills)))
        weight=overlap**3
        mass+=weight*int(missed)
        total+=weight
    return mass/total
