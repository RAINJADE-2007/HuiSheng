"""Rehearse every T1 invitation against a real save. Scripted fictional actions."""
import json,sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import timedelta
from hashlib import sha256
from argparse import ArgumentParser
from itertools import product
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from showcase import Showcase
from tide_post import interpretation

# Authored after the rule was implemented. These are visible engineering probes,
# not speech collected from a user and not a blind population sample.
phrases={
    "守灯":"我来护住灯芯|这回，我愿意看好塔灯！|今夜我负责点亮灯塔|我来照看灯芯|我会让灯一直亮着|塔灯那边交给我吧|今晚我一定守灯|我决定守好塔灯",
    "鸣铃":"我负责敲响引航铃|今晚我来拉响铜铃！|我来摇铃|我答应敲铃|我会拉铃的|这次，我决定敲响铜铃|我可以来鸣铃|铃归我了",
    "照约":"行，听你的吧|按你说的来|好，就照这么办|那就听你的|可以，照办吧|我同意这个安排|就依你吧|好，照你说的办！",
    "换班":"我们换个班吧|我想跟你换一下|咱们互换一下吧|对调一下|我守你那边，你守我这边|能换个岗吗|我们换班|换一换吧",
    "休息":"今晚，我先歇一下|我想休息一晚|这回我想先歇歇|今晚我就先休息吧|我需要休息|我想请个假|我打算歇一歇|今夜我先休息一下",
    "unsure":"我说过要守灯吗|我不会再守灯|他答应敲铃|谁说我来守灯|换班？|可能要换班|我愿意守灯才怪|不想听你的|你想休息就去吧|听你的，才怪|他说听你的|我会守灯或者敲铃|我愿意守灯吗？|我从没说过我会守灯|好像能行|我负责守灯？|我先歇一下再去|我想休息但是不能|歇一下吗|行了别说了|你去休息|让我再想想|我们要不要换|好呀，只要不下雨|要是我会守灯就好了|有人说我负责敲铃|我答应自己不守灯|我来守灯（开玩笑）|我今晚来还是不来|我会鸣铃吗|给我讲讲守灯|就这么办？|给我一个例子|我不负责守灯|我听他的|你会照你说的办吗|不如你来敲铃，我还没想好|我可以来摇铃吗|换班之前先问阿汐|听你的？"
}
def words():
    report={}
    for group,lines in phrases.items():
        c=Counter()
        for phrase in lines.split('|'):
            for offered in ('守灯','鸣铃'):
                try:
                    signal,reply=interpretation(phrase,offered)
                    value=signal if reply=='自己约定' else reply
                except ValueError:value="unsure"
                c['match' if value==group else 'abstain' if value=='unsure' else 'false_accept' if group=='unsure' else 'wrong']+=1
        report[group]=dict(c)
    return report

def scene(folder,receipt,repair,reply,deed):
    demo=Showcase(folder)
    def do(action='show',**kw):
        return demo.run(dict(track=1,action=action,**kw))
    if receipt=='灯语':do("shore")
    received=receipt in ("灯语","签收")
    for a in ("letter","兑现" if received else "失约","continue","assist" if receipt=="救援" else "post",
              "report_yes" if received!=repair else "report_no","dawn"):
        r=do(a)
    if repair:r=do("apologize")
    assert r["expedition"]["receipt"]==receipt
    fog=r["fog"]
    do("fog_reply",value=reply,question_id=fog["parent"],consent=True)
    demo.resume()
    demo.today+=timedelta(days=1)
    if reply=="休息":
        assert do()["fog"]["stage"]=="rest"
        route="休息"
    else:
        row=next(p for p in fog["rehearsal"] if p["reply"]==reply and p["deed"]==deed)
        final=do("fog_bell" if deed=="鸣铃" else "fog_light")["fog"]
        assert all(row[k]==final[k] for k in row)
        route=final["route"]
    demo.today+=timedelta(days=6)
    assert 'fog' not in do()
    return route

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    a=p.parse_args()
    out=dict(components={f:sha256((root/f).read_bytes()).hexdigest() for f in ["tide_post.py","tools/harbour40.py"]},
          synthetic=True,real_days=False,unique_phrases=sum(len(x.split('|')) for x in phrases.values()),offers_per_phrase=2,words=words())
    print(out["words"],flush=True)
    jobs=list(product(["搁浅","救援","灯语","签收"],[False,True],["换班","照约"],["守灯","鸣铃"]))
    jobs.extend(product(["搁浅","救援","灯语","签收"],[False,True],["休息"],[None]))
    routes=Counter()
    for job in jobs:
        with TemporaryDirectory() as path:
            routes[scene(path,*job)]+=1
    out.update(routes=dict(routes),real_local_runs=len(jobs),matches=32,rest=8,simulated_expiry_checks=len(jobs))
    print(routes)
    if a.report:a.report.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
