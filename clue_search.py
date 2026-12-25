"""Clue lookup. Select the allowed corpus before computing document frequencies.
No persistent corpus copy. A match is a quotation, never an inferred answer.
"""
from collections import Counter, defaultdict
from math import log1p
import re
import unicodedata

PREFIX="循线找|"
SOURCES=("日记","笔记","群聊","纪要")
WHEN=("不限","上周","上月","近7天","近30天","近90天","昨天","今天","明天")
TOKEN=re.compile(r"[a-z]+(?:[.][a-z]+)*|\d+|[\u3400-\u9fff]+")
SKIP=frozenset("的了是个和与把能有什么在哪吗呢这及为我")


def fold(text):
    return unicodedata.normalize("NFKC",text).casefold()


def grams(text):
    for word in TOKEN.findall(fold(text)):
        if word[0]<'\u3400':
            yield word
            continue
        for i,c in enumerate(word):
            if c not in SKIP:
                yield c
            if i:
                yield word[i-1:i+1]
            if i>1:
                yield word[i-2:i+1]


class Index:
    """Per-snapshot BM25 with length normalization and character n-grams."""
    def __init__(self,documents):
        self.postings=defaultdict(list)
        self.lengths=[]
        self.texts=[]
        for i,doc in enumerate(documents):
            self.texts.append(fold(doc))
            terms=Counter(grams(doc))
            self.lengths.append(sum(terms.values()))
            for term,n in terms.items():
                self.postings[term].append((i,n))
        self.n=len(self.lengths)
        self.avg=sum(self.lengths)/max(1,self.n) or 1

    def rank(self,query,limit=3):
        """Rank exact terms and allow a weaker clue only within one local text window."""
        original=fold(query)
        score=defaultdict(float)
        matches=defaultdict(list)
        singles={}
        terms=sorted(set(grams(original)))
        gaps=[(left[-1],right[0]) for left,right in zip(original.split(),original.split()[1:])
              if left[-1]!=right[0] and all('\u3400'<=c<='\u9fff' for c in (left[-1],right[0]))]
        for term in terms:
            docs=self.postings.get(term)
            if not docs:continue
            solo=len(term)==1 and term[0]>='\u3400'
            idf=log1p((self.n-len(docs)+.5)/(len(docs)+.5))
            boost=(.72 if solo else 1 if len(term)<3 else 1.25)
            weight=boost*idf
            if solo:singles[term]=idf
            for i,n in docs:
                score[i]+=weight*2.2*n/(n+1.2*(.35+.65*self.lengths[i]/self.avg))
                if len(term)>1 or term.isdigit():
                    matches[i].append((weight,term))
        # Preserve word boundaries. A query may contain a missing phrase or a skipped character.
        # A boundary only promotes documents whose source text contains BOTH ends in that order.
        for left,right in sorted(set(gaps)):
            if left not in singles or right not in singles:continue
            near=re.compile(re.escape(left)+r'[^\n。！？.!?]{0,6}'+re.escape(right))
            scarce=min((left,right),key=lambda c:len(self.postings[c]))
            window=[i for i,_ in self.postings[scarce] if near.search(self.texts[i])]
            association=log1p((self.n-len(window)+.5)/(len(window)+.5))
            for i in window:score[i]+=2.5*association
        strong=[]
        tentative=[]
        unique=sorted(singles,key=lambda c:-singles[c])
        for i in sorted(score,key=lambda k:(-score[k],k)):
            if matches.get(i):
                hit=[t for _,t in sorted(matches[i],reverse=True)]
                strong.append((i,hit[:8]))
                if limit and len(strong)==limit:return strong
            elif len(unique)>1:
                tentative.append(i)
        # Never merge characters from two sources or quote an isolated character.
        if tentative and len(unique)>1:
            scarce=set(unique[:8])
            for i in tentative:
                prev=[]
                for j,c in enumerate(self.texts[i]):
                    if c in "。！？.!?\n":prev=[]
                    if c not in scarce:continue
                    pair=next((s for k,s in reversed(prev) if c!=s and j-k<=8),None)
                    if pair and (self.n<12 or min(len(self.postings[c]),len(self.postings[pair]))<=.25*self.n):
                        strong.append((i,[pair,c]))
                        break
                    prev.append((j,c))
                if limit and len(strong)==limit:break
        return strong


def parse(terms):
    page=1
    if m:=re.match(r"^页([1-9]\d{0,4})\|",terms):
        page=int(m[1])
        terms=terms[m.end():]
    # Keep quoted phrases intact, including a preceding minus sign.
    pairs={'"':'"','“':'”','「':'」'}
    must,exclude,words=[],[],[]
    author=""
    rest=terms.strip()
    while rest:
        neg=rest.startswith("-")
        if neg:rest=rest[1:]
        if not rest or rest[0].isspace():raise ValueError("请在减号后写出排除词。")
        if rest[0] in pairs:
            stop=rest.find(pairs[rest[0]],1)
            if stop<=1 or not rest[1:stop].strip() or re.search('[“”「」"]',rest[1:stop]):
                raise ValueError("请补全短语的引号。")
            (exclude if neg else must).append(rest[1:stop].strip())
            rest=rest[stop+1:].lstrip()
        else:
            m=re.match(r'[^“”「」"\s]+',rest)
            if not m:raise ValueError("请补全短语的引号。")
            word=m[0]
            if not neg and word.startswith("@"):
                if author or not re.fullmatch(r"@[\w·]{2,16}",word):
                    raise ValueError("一次只能限定一位原文作者，请填写 @ 和完整的署名。")
                author=word[1:]
            else:(exclude if neg else words).append(word)
            rest=rest[m.end():].lstrip()
    return page,terms,author,must,exclude," ".join(words+must)


def lookup(view,day,question,period):
    try:
        _,when,src,terms=question.split("|",3)
    except ValueError:
        raise ValueError("请从“循线找”选择时间、来源并填写线索。") from None
    if when not in WHEN and not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:至\d{4}-\d{2}-\d{2})?",when):
        raise ValueError("请使用明确日期或列表内的时间。")
    if src not in (*SOURCES,"不限"):raise ValueError("请选择一种来源或不限。")
    start,end=period(when,day)
    end=min(end,day)
    requested,terms,author,exact,omit,query=parse(terms)
    chars={t for t in grams(query) if len(t)==1 and t[0]>='\u3400'}
    if len(chars)<2 and not any(len(x)>=2 or x.isdigit() for x in grams(query)):
        raise ValueError("请提供两个不同的实义汉字、一个词或连续数字。")
    pool=[]
    for topic in view.topics("小满"):
        if start>end:break
        for r in view.read("小满",topic,end,since=start,domains=["private"]):
            if r["source"] not in SOURCES or (src!="不限" and r["source"]!=src):continue
            if author and fold(r["extra"].get("speaker",""))!=fold(author):continue
            text=fold(r["content"])
            if not all(fold(t) in text for t in exact) or any(fold(t) in text for t in omit):continue
            pool.append(r)
    pool.sort(key=lambda r:(r["day"],r["topic"],r["ref"]),reverse=True)
    ranked=Index(r["content"] for r in pool).rank(query,None)
    pages=max(1,(len(ranked)+2)//3)
    page=min(pages,requested)
    visible=ranked[(page-1)*3:page*3]
    rows=[pool[i] for i,_ in visible]
    guide=[]
    for i,m in visible:
        raw=pool[i]["content"]
        missing=[t for t in query.split() if fold(t) not in fold(raw)]
        scatter=all(len(t)==1 and not t.isdigit() for t in m)
        basis="散字相近" if scatter else ("部分线索" if missing else "连续匹配")
        guide.append(dict(brief=raw,matches=m,basis=basis,unmatched=missing))
    projects={r["topic"] for r in rows}
    warning="按原文字词和稀有度排列，可能只符合部分线索。点开后可沿日期追问。"
    if any(r["basis"]=="散字相近" for r in guide):
        warning="散字相近的条目待核对。两个字出现在同一句的近处，不保证是同一个词。加引号可限定原话。"
    return dict(headline="可核对的原文" if rows else "没找到对应线索",
        answer="\n".join(f"{r['topic']} · {r['day']} · {r['content']}" for r in rows) or "在可见资料中没有匹配。请换个词或放宽时间。",
        guide=guide,evidence=rows,details=[],cross=True,topic=rows[0]["topic"] if len(projects)==1 else "",
        source_count=len({r["source"] for r in rows}),matched_topics=len(projects),
        candidates=len(ranked),clue=dict(terms=terms,when=when,source=src,page=page,pages=pages,author=author,
            window=[str(start) if start.year>1 else "",str(end)]),warning=warning)
