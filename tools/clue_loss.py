"""CMRC source retrieval stress test. Remove the first occurrence of one uncommon clue.
Never use answers or gold passage IDs to choose the clue. Do not export text or queries.
"""
from corpus_check import Index,root,sha
from clue_search import grams,fold
from pathlib import Path
from argparse import ArgumentParser
import json


def lose(query,index):
    q=fold(query)
    clues=[t for t in set(grams(q)) if len(t)>=2 and index.postings.get(t)]
    if not clues:return q,False
    chosen=min(clues,key=lambda t:(len(index.postings[t]),-len(t),q.index(t),t))
    # Preserve the word boundary, so removing a phrase cannot create a new bigram.
    return q.replace(chosen," ",1),True


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("dev",type=Path)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    raw=a.dev.read_bytes()
    ref=json.loads((root/"docs/proof/cmrc30-final.json").read_text("utf-8"))
    assert sha(raw)==ref["sha256"] and sha((root/"clue_search.py").read_bytes())==ref["component"]
    records=sorted(json.loads(raw),key=lambda x:sha(x["context_text"].encode()))
    index=Index(x["context_text"] for x in records)
    def locate(text,correct):
        ranked=[i for i,_ in index.rank(text)]
        return (ranked.index(correct)+1 if correct in ranked else 0),not ranked
    initial=[]
    masked=[]
    changed=empty=skipped_hits=0
    for target,record in enumerate(records):
        for item in record["qas"]:
            query=item["query_text"]
            smaller,taken=lose(query,index)
            after,none=locate(smaller,target)
            before,_=locate(query,target)
            if not taken:
                assert after==before
                skipped_hits+=bool(after)
            changed+=taken
            empty+=none
            initial.append(before)
            masked.append(after)
    assert sha(bytes(initial))==ref["rank_digest"] and len(initial)==len(masked)==ref["n"]
    lost=sum(bool(x) and not y for x,y in zip(initial,masked))
    gained=sum(bool(y) and not x for x,y in zip(initial,masked))
    hits=sum(map(bool,masked))
    assert hits==ref["top3"]-lost+gained
    out=dict(dataset=ref["dataset"],source_sha256=ref["sha256"],component=ref["component"],
        method="Remove first occurrence of rarest in-index query term of length >=2. Ties: longest, earliest, lexical. Keep all queries.",
        n=len(initial),changed=changed,unchanged=len(initial)-changed,unchanged_top3=skipped_hits,
        initial_top3=ref["top3"],masked_top3=hits,masked_rank1=masked.count(1),no_results=empty,
        dropped_from_top3=lost,entered_top3=gained,initial_digest=ref["rank_digest"],masked_digest=sha(bytes(masked)))
    print(json.dumps(out,ensure_ascii=False))
    if a.report:a.report.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf8")


if __name__=="__main__":main()
