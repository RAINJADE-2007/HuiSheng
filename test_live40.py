"""Regression for a processed Add with no usable Search result. No external API calls."""
from unittest.mock import patch
from test_iterations import attach
from test_thirty import Thirty

class LivePractice(Thirty):
    def start(self,track):
        wire=attach(self.app)
        def moment(action="status",**params):
            return self.app.moment(dict(action=action,track=track,version=self.app.version,**params))
        draft=moment("draft",choice=moment()["options"][0])
        moment("publish",ref=draft["ref"],consent=True)
        moment("confirm")
        return wire,moment,draft

    def test_demonstrated_facts_keep_exact_original(self):
        wire,_,draft=self.start(3)
        req=[r for k,r in wire.requests if k=="add"]
        self.assertEqual(len(req),1)
        self.assertEqual(req[0]["mode"],"default")
        self.assertEqual(req[0]["messages"][0]["content"],draft["text"])

    def test_added_card_can_be_missing_despite_success_status(self):
        wire,moment,draft=self.start(3)
        original=wire.search_records
        def delayed(uid,query,session):
            return [] if uid.startswith("hs-fresh-") else original(uid,query,session)
        with patch.object(wire,"search_records",side_effect=delayed):
            a=self.call(3,mode="cloud")
            self.assertTrue(a["trace"]["pending_live"])
            self.assertEqual(len(a["evidence"]),3)
            self.assertFalse([e for e in a['evidence'] if e["ref"].startswith("M-")])
            self.assertEqual(moment()["state"],"ready")
            with self.assertRaises(ValueError):moment("publish",ref=draft["ref"],consent=True)
        b=self.call(3,mode="cloud")
        self.assertFalse(b["trace"]["pending_live"])
        self.assertTrue([e for e in b['evidence'] if e["ref"].startswith("M-")])
        self.assertEqual(sum(k=="add" for k,r in wire.requests),1)

    def test_unauthorized_role_never_sees_absence_of_live_club_fact(self):
        wire,_,_=self.start(4)
        wire.requests.clear()
        result=self.call(4,mode="cloud",role="访客")
        self.assertFalse(result["trace"]["pending_live"])
        self.assertFalse(any(req["user_id"].startswith("hs-fresh-") for k,req in wire.requests if k=="search"))
        self.assertFalse(result["trace"]["live"])

    def test_http422_is_distinct_from_lost_reply_and_blocks_resubmission(self):
        from t2_memory import MemoraX
        from urllib.error import HTTPError
        from cloud_moments import find
        wire=attach(self.app)
        self.app.cloud.api=MemoraX()
        def step(action,**values):
            return self.app.moment(dict(track=4,action=action,version=self.app.version,**values))
        draft=step('draft',choice="雨棚复核")
        with patch('t2_memory.service_key',return_value='test'),patch('t2_memory.urlopen',
              side_effect=HTTPError('https://example.invalid',422,"sensitive",None,None)) as call:
            reply=step('publish',ref=draft['ref'],consent=True)
            self.assertEqual(reply['state'],'rejected')
            self.assertNotIn("sensitive",str(reply))
            self.assertEqual(step('status')['state'],'rejected')
            row=find(self.app.db,'club')
            self.assertFalse(any(row[k] for k in ("ref","uid","session","checksum","task")))
            with self.assertRaises(ValueError):step('publish',ref=draft['ref'],consent=True)
            self.assertEqual(call.call_count,1)
            self.assertEqual(step('detach',consent=True)['state'],'detached')

    def test_new_text_uses_supported_dialogue_and_old_previews_remain_readable(self):
        from cloud_moments import parse
        wire,_,d=self.start(6)
        add=next(r for k,r in wire.requests if k=="add")
        self.assertEqual(add['mode'],'default')
        self.assertTrue(add['async_mode'])
        self.assertEqual(add['content_type'],'auto')
        self.assertIn('换元法',d['text'])
        self.assertEqual(parse(d["text"],'practice')[0],"遗漏常数因子")
        self.assertIn('离线地图',parse('洄声虚构练习 11223344｜复测通过｜林舟在向晚码头完成了离线地图复测，结果通过。','notes')[1])
        with self.assertRaises(ValueError):parse(d["text"]+"附加文本",'practice')
