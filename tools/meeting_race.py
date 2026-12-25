"""T4. Two valid reviewers act on the same edition. No network requests or real data.
Use the four-seat application server's real in-process handler (including its version check).
Two fixed-order controls are reported separately from 24 concurrent runs.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from demo_server import Server


def exercise(server):
    host=server.execute("/seat",dict(action="join",ticket=server.meeting.host_ticket))["token"]
    def join(role):
        ticket=server.execute("/seat",dict(action="invite",person=role),host)["ticket"]
        return server.execute("/seat",dict(action="join",ticket=ticket))["token"]
    editor,member,guest=map(join,("阿岚","新成员","访客"))
    def view(seat,**kw):return server.execute("/demo",dict(track=4,**kw),seat)
    state=view(host,action="resolve",choice="S-indoors",version=view(host)["version"])
    def item(index,control=None):
        nonlocal state
        marker="在侧门摆放第"+str(index)+"块牌"
        entry="今天 10:20 易溪: 决定"+marker+"。"
        d=view(editor,action="clip_submit",value=entry,choice="1",consent=True,version=state["version"])
        assert len(d["drafts"])==1
        ref=d["drafts"][0]["ref"]
        assert marker not in str(view(guest)) and marker not in str(view(member))
        barrier=Barrier(2,timeout=20)
        def act(name):
            if not control:barrier.wait()
            seat=host if name=="approve" else editor
            try:
                return view(seat,action="clip_"+name,ref=ref,version=d["version"])
            except ValueError as error:
                assert "页面已过时" in str(error)
                return None
        order=["approve","cancel"]
        if control:
            order.sort(key=lambda n:n!=control)
            results={n:act(n) for n in order}
        else:
            if index%2:order.reverse()
            with ThreadPoolExecutor(max_workers=2) as pool:
                jobs={n:pool.submit(act,n) for n in order}
                results={name:job.result(timeout=30) for name,job in jobs.items()}
        won=[name for name,r in results.items() if r]
        assert len(won)==1
        winner=won[0]
        if control:assert winner==control
        state=view(host)
        assert state["version"]==results[winner]["version"] and not state["drafts"]
        assert state["version"]!=d["version"]
        assert marker not in str(view(guest))
        assert (marker in view(member)["handbook"])==(winner=="approve")
        if winner=="approve":
            state=view(editor,action="clip_revoke",ref=ref,version=state["version"])
        assert all(marker not in str(view(s)) for s in (host,editor,member,guest))
        return winner
    controls=[item(100,"approve"),item(101,"cancel")]
    results=Counter(item(i+1) for i in range(24))
    return dict(seats=4,simulated_actors=True,hosts=1,scope="in-process Server.execute; no network",
                serial_controls=controls,concurrent_pairs=sum(results.values()),
                concurrent_approved=results["approve"],concurrent_cancelled=results["cancel"],
                one_writer_only=True,stale_notice_verified=True,guest_filtered=True,
                member_handbook_follows_result=True,removed_after_recheck=True)


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    with TemporaryDirectory() as d,Server(d,meeting=True) as s:
        result=exercise(s)
    result["files"]={name:sha256((root/name).read_bytes()).hexdigest() for name in
                     ("demo_server.py","seats.py","showcase.py","club_clips.py")}
    print(json.dumps(result))
    if args.report:args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":main()
