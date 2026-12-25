"""Three paraphrased, published events. Catalog lookup is opt-in and offline.
An original URL is added only after exact matching of an authorized, stored row.
No lookup creates a memory or completes a missing search result.
"""
import csv,io,re
from unicodedata import normalize
CATALOG=(
    dict(code="xmu",scope="厦门大学",aliases=("厦大",),day="2023-09-04",published="2023-09-05",
         label="现场行动",source="厦门大学新闻网 · 迎新报道",person="校迎新指挥部",
         value="当天下午启用科艺中心一层的室内接待区",reason="降雨加剧，需要保护现场学生、家长和工作人员",
         title="欢迎你，新厦大人！",url="https://news.xmu.edu.cn/info/1002/446111.htm"),
    dict(code="scut",scope="华南理工大学",aliases=("华南理工","华工"),day="2023-08-31",published="2023-08-31",
         label="通知落款",source="华南理工大学 · 报到调整通知",person="学校办公室等四部门",
         value="仍按原定的9月2日和3日迎新，因台风无法按时抵达的新生可于4日或5日报到",
         reason="台风影响出行，需要给受影响的新生留出时间",
         title="关于2023级新生报到及相关考试安排调整的通知",
         url="https://www.scut.edu.cn/new/2024/0929/c236a52530/page.htm"),
    dict(code="dgut",scope="东莞理工学院",aliases=("东莞理工","莞工"),day="2023-08-31",published="2023-08-31",
         label="通知落款",source="东莞理工学院 · 研究生通第39号",person="研究生院",
         value="学硕新生的报到日由9月2日改到9月5日，按原计划抵达的另行对接",
         reason="台风苏拉临近，需调整开学安排",
         title="关于2023-2024学年秋季开学工作的紧急补充通知",
         url="https://yjs.dgut.edu.cn/old/info/1021/6316.htm")
)
TOPIC="三校迎新对照"
def lookup(v):
    for r in CATALOG:
        if v==r["code"]:return dict(r)
    raise ValueError("请从可核对的公开案例中选择一条。")

def citation(r):
    return {k:r[k] for k in ('label','title','scope','published','url')}

def note(r):
    return [r['day'],TOPIC,r['scope'],r['code'],"决定",
            f"公开资料转述 · {r['scope']}，{r['person']}，{r['value']}。背景是{r['reason']}。"]

def table():
    fp=io.StringIO(newline="")
    w=csv.writer(fp,lineterminator="\n")
    w.writerow(["日期","项目","作者","代号","类型","原文"])
    w.writerows(note(r) for r in CATALOG)
    return fp.getvalue()

def mark_notes(rows):
    for e in rows:
        meta=e.get("extra") or {}
        if meta.get("format")!="csv" or e["topic"]!=TOPIC or e["source"]!="纪要":continue
        if meta.get('clock') or meta.get('place'):continue
        key=[e["day"],e["topic"],meta.get('speaker'),meta.get('tag'),e["kind"],e["content"]]
        for item in CATALOG:
            if key==note(item):e['citation']=citation(item);break

def mark_archive(e):
    x=e["extra"]
    for item in CATALOG:
        if (x.get("edition")==item["code"] and e['day']==item['day'] and e['content']==normalize("NFKC",item['value']) and
            x.get("scope")==item["scope"] and x['person']==item['person'] and x['reason']==normalize("NFKC",item['reason'])
            and e['source']==item['source']):
            e['citation']=citation(item)
            return True
    return False

def requested(text,rows):
    # Form an ordered set of scope matches, never infer a contact by similar spelling.
    known={x['extra']['scope'] for x in rows if x['extra'].get('scope')}
    aliases={name:item['scope'] for item in CATALOG for name in (*item['aliases'],item['scope'])}
    aliases.update((s,s) for s in known)
    scopes=[]
    rest=text
    for name in sorted(aliases,key=lambda k:(-len(k),k)):
        if name and name in rest:
            scopes.append(aliases[name])
            rest=rest.replace(name," ")
    exact=re.findall("【([^】]+)】",text)
    if any(name not in known for name in exact):return False
    if re.search("大学|学院|中学|小学|研究所|高校|大专|附中",rest) and not re.search("各高校|各大学|所有高校",rest):
        return False
    return set(scopes)

def line(r):
    x=r['extra']
    if src:=r.get("citation"):
        return (f"{r['day']} · {src['label']} · {src['scope']} · 公开资料转述\n"
                f"{x['person']} · {r['content']}。{x['reason']}。"
                f"见《{src['title']}》，发布于 {src['published']}。")
    unit=(x["scope"]+" · ") if x.get("scope") else ""
    return f"{r['day']}　{unit}{x['person']} 决定「{r['content']}」。{x['reason']}。见《{r['source']}》。"
