"""Four role-bound local seats in one meeting. No cloud, no saved invitations or file contents."""
from argparse import ArgumentParser
from pathlib import Path
from datetime import datetime,timezone
import json
from browser_check import Walk,chromium,sync_playwright
from pair_check import launch
from record_thirty import meeting

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--exe",type=Path)
    a=p.parse_args()
    runs=[]
    with sync_playwright() as pw:
        browser=chromium(pw)
        try:
            for width in (1440,360):
                with launch(a.exe) as srv:
                    errors=[]
                    segments=[]
                    w=Walk(browser,srv,errors,width=width,height=900)
                    try:
                        meeting(w,None,errors,segments)
                        assert not errors,errors
                        assert segments==['club','host','member','approval','newcomer','guest','withdraw']
                        runs.append(dict(width=width,actors=4,segments=segments,guest_export_filtered=True,
                              pending_excluded=True,reviewed_visible=True,withdrawal_verified=True))
                    finally:w.page.context.close()
        finally:browser.close()
    data=dict(at=datetime.now(timezone.utc).isoformat(),binary=bool(a.exe),scope="local role windows",runs=runs)
    print(json.dumps(data))
    if a.report:a.report.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":main()
