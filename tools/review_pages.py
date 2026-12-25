"""Check the local release pages, chapter jumps, scoring details and day-by-day history."""
from argparse import ArgumentParser
from pathlib import Path
from datetime import datetime,timezone
from browser_check import sync_playwright,chromium,expect
import json

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--screens",type=Path)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    folder=args.root.resolve()
    if args.screens:args.screens.mkdir(exist_ok=True,parents=True)
    runs=[]
    errors=[]
    scores=json.loads((folder/"源码/docs/proof/thirty.json").read_text("utf8"))['scores']
    film=json.loads((folder/"源码/docs/proof/browser-live30.json").read_text("utf8"))
    with sync_playwright() as pw:
        b=chromium(pw)
        version=b.version
        for width in [1440,360,320,390,768,1050]:
            page=b.new_page(viewport=dict(width=width,height=904 if width>900 else 800),locale="zh-CN")
            page.on("pageerror",lambda e:errors.append(str(e)))
            def check(label,shot=False):
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(label,width)
                assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)"),label
                if args.screens and shot:page.screenshot(path=args.screens/(label+"-"+str(width)+".png"))
            def visit(name):
                page.goto((folder/(name+".html")).as_uri())
                page.evaluate("document.fonts.ready")
                check(name,True)
            el=page.locator
            visit("先看这里")
            movie=el("#movie")
            page.wait_for_function("document.querySelector('video').readyState>=1")
            duration=movie.evaluate('v=>v.duration')
            assert 0<duration<600 and abs(duration-film['duration'])<.12,duration
            assert el("#tabs button").count()==7
            for i,s in enumerate(scores):
                el("#tabs button").nth(i).click()
                expect(el("#scoreLink")).to_contain_text(str(s["total"])+" 分")
                expect(el("#metric")).to_contain_text("→ 0")
                check('tab'+str(i))
            count=el("#chapters button").count()
            assert count==20,count
            for i in range(count):
                item=el("#chapters button").nth(i)
                item.click()
                page.wait_for_function("!document.querySelector('video').seeking")
                movie.evaluate("v=>v.pause()")
                tm=movie.evaluate("v=>v.currentTime")
                assert abs(tm-page.evaluate("i=>JSON.parse(document.getElementById('data').textContent).chapters[i][0]",i))<2.5
                assert not movie.evaluate("v=>!!v.error")
            visit("七赛道复评")
            for i,s in enumerate(scores):
                el("#rows button").nth(i).click()
                expect(el("#focus h2")).to_contain_text(s['id'])
                expect(el("#focus .reason")).to_have_count(5)
                for loss in s["loss"]:expect(el("#focus")).to_contain_text(loss)
                check('score'+str(i))
                if i in (2,3,5):
                    labels={2:['98.23%','73.59%'],3:['始终看不到','整理人需重新读取'],
                            5:['持平 536 份','变大 200 份','变大 124 份','变大 118 份','变大 123 份','变大 143 份']}[i]
                    for k,expected in enumerate(labels):
                        el('#focus .probe button').nth(k).click()
                        expect(el('#focus .experiment')).to_contain_text(expected)
                        check('experiment'+str(i)+'-'+str(k))
                    if i==5:
                        for mark in ('30,793','72.71%','78.98%','平手计半分'):
                            expect(el('#focus .probe')).to_contain_text(mark)
                        if width<=390:
                            assert el('#focus .probe button').evaluate_all('a=>new Set(a.map(b=>b.offsetTop)).size')==2
                    if args.screens:
                        el('#focus .probe').screenshot(path=args.screens/('T'+str(i+1)+'-补测-'+str(width)+'.png'))
            el("#below").click()
            visible=el("#rows tr:visible")
            assert visible.count()==3
            assert [visible.nth(i).locator(".index").text_content() for i in range(3)]==["T3","T4","T6"]
            el("#all").click()
            for k in range(21,31):
                detail=el("#round-"+str(k))
                detail.locator('summary').click()
                expect(detail).to_contain_text("修改后")
                check("review"+str(k))
            visit("学习月历对照")
            for n in range(1,31):
                el('#slider').evaluate("(x,v)=>{x.value=v;x.dispatchEvent(new Event('input'))}",n)
                assert el('#day').text_content()==str(n)
                assert el('.ticks button[aria-current]').count()==2
                if n==2:
                    expect(el('#both article').nth(1)).to_contain_text("−3x")
                    expect(el('#both article').first).to_contain_text("3x")
                if n==7:expect(el('#both article').nth(1)).to_contain_text("到期未作答")
                if n==30:
                    for i,dt in enumerate(("2027-01-06","2027-01-07")):expect(el('#both article').nth(i)).to_contain_text(dt)
                check("day"+str(n))
            el(".ticks button").nth(6).click()
            assert el("#day").text_content()=="7"
            el("#jumps button").first.click()
            assert el("#day").text_content()=="1"
            # Exercise both directions between the evidence panel and the exact chapter.
            proof_count=0
            for i,s in enumerate(scores):
                page.goto((folder/"七赛道复评.html").as_uri()+"#"+s["id"])
                expect(el("#focus h2")).to_contain_text(s["id"])
                raw=el("#focus .proofLinks a").evaluate_all("links=>links.map(a=>a.getAttribute('href'))")
                assert raw==["源码/docs/proof/"+f+".json" for f in s["proof"]]
                for name in raw:
                    assert json.loads((folder/name).read_text("utf8"))
                    proof_count+=1
                el("#refs a").first.click()
                page.wait_for_function("document.querySelector('video')?.readyState>=1 && !document.querySelector('video').seeking")
                assert page.url.endswith("#"+s["id"]),page.url
                expect(el("#tabs button[aria-pressed=true]")).to_contain_text(s["id"])
                pos=page.evaluate("i=>JSON.parse(document.getElementById('data').textContent).starts[i]",i)
                assert abs(movie.evaluate('v=>v.currentTime')-pos)<1,s["id"]
                # A second in-document deep link must refresh both the comparison and the movie.
                sibling=(i+1)%7
                page.goto((folder/"先看这里.html").as_uri()+"#"+scores[sibling]["id"])
                expect(el("#tabs button[aria-pressed=true]")).to_contain_text(scores[sibling]["id"])
                page.wait_for_function("!document.querySelector('video').seeking")
                shifted=page.evaluate("i=>JSON.parse(document.getElementById('data').textContent).starts[i]",sibling)
                assert abs(movie.evaluate("v=>v.currentTime")-shifted)<1
                page.goto((folder/"先看这里.html").as_uri()+"#"+s["id"])
                expect(el("#tabs button[aria-pressed=true]")).to_contain_text(s["id"])
                el("#scoreLink").click()
                expect(el("#focus h2")).to_contain_text(s["id"])
                check('jump'+str(i))
            for f in ["答辩提纲","源码/README","源码/记忆说明卡","源码/docs/三十轮复评","源码/docs/独立验证","源码/docs/试用记录","源码/docs/ROADMAP","源码/docs/PROJECT_REPORT"]:
                page.goto((folder/(f+".html")).as_uri())
                check(f)
            assert not errors,errors
            runs.append(dict(width=width,chapters=count,video_seconds=duration,tracks=7,reason_count=35,days=30,rounds=10,chapter_links=7,evidence_links=proof_count,experiment_states=10))
            print(width,"PASS",flush=True)
            page.close()
        b.close()
    data=dict(at=datetime.now(timezone.utc).isoformat(),browser=version,runs=runs)
    if args.report:args.report.write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
