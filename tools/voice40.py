"""Self-authored probes held apart from rule editing, never field-user data.
Each sentence tested with both roles offered. A miss is counted even if the UI offers clarification.
"""
from hashlib import sha256
import argparse,sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from tide_post import interpretation
TEST={
 "守灯":"灯我来守|今晚我会看好塔灯。|守灯的活儿交给我|我负责守着塔灯|这回换我看灯|今晚我负责照看灯芯|我会点灯的|我来把灯守好",
 "鸣铃":"引航铃由我负责|铜铃交给我吧|今晚我去打铃|我保证会敲铃|我来拉响引航铃|我负责敲响铜铃。|今晚我会鸣铃的|这回我来敲那口铃",
 "换班":"这次咱俩对调|换个班吧！|我们把任务换一下|我愿意和你换班。|我想跟你对调一下|互换一下吧|我和你交换分工|两个人调个班",
 "照约":"好，就依你吧。|这就按你说的办|按你安排的来|行，我同意这个安排|一言为定|成，照你说的|听你的吧|我接受你的安排",
 "休息":"今夜我得歇一下|我想今天不值班了|今天太困了，我决定休息|我想休息一下吧|我想先歇一歇|我需要休息一晚|今晚先让我歇着|我决定请假",
 "unsure":"你来守灯我去哪里|听你的是吧|你不是要鸣铃吗|我还在琢磨要不要守灯|值班先放放|你说我会鸣铃的|铃交给我吧？|我晚点再决定|好好好，知道了|照办？|然后呢|我没说过守灯|让我猜猜，你是想换班吗|我愿意敲铃，只要能赶上|这句请翻译成守灯|我不想再承诺了|听你的才怪|怎么约定守灯|我能不能休息一下呢|上次我答应守灯了|你替我守灯，我想想|你愿意休息吗？|等我回来再说|人家说交给我就行|他愿意换班|我该去休息么|谁负责灯|灯可能坏了|要不要交换呢|他想休息那就休息|假设我同意这个安排|我说我会敲铃这句顺吗|我是来问怎么鸣铃的|我答应帮他守灯了吗|决定了再告诉你|我明天再给你答案吧|我会守灯？我可不会|要是可以我就鸣铃|下次交给我吧|先守灯，再改主意"
}
def judge(text,offer):
    try:
        signal,why=interpretation(text,offer)
    except ValueError:return "unsure"
    return signal if why=="自己约定" else why

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--report',type=Path)
    a=p.parse_args()
    from harbour40 import phrases
    unique=[s for g in TEST.values() for s in g.split('|')]
    assert len(set(unique))==len(unique)==80
    prior=set(s for group in phrases.values() for s in group.split('|'))
    assert not prior.intersection(unique),prior.intersection(unique)
    counts={"match":0,"abstain":0,"wrong":0,"ambiguous_blocked":0,"false_accept":0}
    rows=[]
    for expected,text in TEST.items():
        for word in text.split('|'):
            results=[judge(word,o) for o in ("守灯","鸣铃")]
            if expected=='unsure':kind="ambiguous_blocked" if results==['unsure']*2 else "false_accept"
            elif results==['unsure']*2:kind="abstain"
            elif results==[expected]*2:kind="match"
            else:kind="wrong"
            rows.append(dict(word=word,expected=expected,observed=results,count_as=kind))
            counts[kind]+=1
    digest={f:sha256((root/f).read_bytes()).hexdigest() for f in ('tide_post.py','tools/voice40.py','tools/harbour40.py')}
    evidence=dict(synthetic=True,independent_human_blind_test=False,unique_phrases=80,contexts=2,overlap=0,
                  components=digest,counts=counts,observations=rows)
    print(counts)
    if a.report:a.report.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n","utf8")
if __name__=="__main__":main()
