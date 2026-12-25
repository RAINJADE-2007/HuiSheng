"""Clarification without commitment, per-answer privacy and the erasure boundary."""
import test_forty
from test_thirty import Thirty
import json

class Clarify(Thirty):
    open=test_forty.Round37.open
    def preview(self,f,words,**p):
        return self.call(1,"fog_check",**(dict(value=words,question_id=f['parent'])|p))
    def test_explain_reply_without_saving_words(self):
        f=self.open(True)["fog"]
        v=self.app.version
        for raw,role in [("塔灯那边交给我吧","守灯"),("铃归我了","鸣铃"),("我需要休息","休息"),
                         ("就依你吧","守灯"),("今晚我负责拉铃","鸣铃")]:
            d=self.preview(f,raw)
            self.assertEqual(d["understood"],True)
            self.assertEqual(d["decision"],role)
            self.assertNotIn(raw,str(d))
            self.assertEqual(self.app.version,v)
        result=self.call(1)
        self.assertEqual(result['fog']['stage'],'ask')
        self.assertFalse([e for e in self.app.store.private_rows('小满') if e['kind'].startswith("雾夜")])

    def test_do_not_infer_consent_from_a_question_or_conditional(self):
        f=self.open()['fog']
        for raw in ("能换个岗吗","如果你需要，我就换班","他说灯交给我吧","铃归我了？","我休息，那你呢"):
            d=self.preview(f,raw)
            self.assertFalse(d['understood'])
            self.assertNotIn("decision",d)
            self.assertEqual(self.call(1)['fog']['stage'],"ask")
        with self.assertRaises(ValueError):self.preview(f,"我来守灯",question_id="stale")
        with self.assertRaises(PermissionError):self.preview(f,"我来守灯",mode="empty")

    def test_confirmation_uses_offer_and_player_can_correct(self):
        f=self.open(True)["fog"]
        r=self.preview(f,"我愿意看好塔灯")
        self.assertEqual(r['decision'],"守灯")
        self.call(1,"fog_reply",value="换班",consent=True,question_id=f["parent"])
        with self.assertRaises(ValueError):self.preview(f,"我来守灯")
        self.app.resume()
        self.assertEqual(self.call(1)["fog"]["pledge"],"鸣铃")

    def test_compound_omit_is_one_turn_only(self):
        before=self.app.entries()
        for q in ("这次先别提我的名字和习惯。今天学什么？","今天学什么？这次不要用偏好、名字！",
                  "今天学什么，这次别叫我名字，也别参考我的偏好","本次不引用【称呼、偏好】。今天学什么"):
            r=self.call(2,question=q)
            self.assertEqual(set(r.get("this_time",[])),{"称呼","偏好"},q)
            for snapshot in r["snapshots"]:
                self.assertNotIn("小满",snapshot['answer'])
                self.assertFalse({x['kind'] for x in snapshot['evidence']}&{"称呼","偏好"})
        self.assertEqual(self.app.entries(),before)
        self.assertIn("小满",self.call(2,question='今天学什么')['answer'])
    def test_selection_cannot_unmute_boundary_or_disappear_in_check(self):
        from test_iterations import attach
        attach(self.app)
        for mode in ["local","cloud"]:
            q="本次不引用【目标、偏好】。今天学什么"
            a=self.call(2,"compare",question=q,mode=mode)
            self.assertEqual(a['this_time'],['目标','偏好'])
            self.assertNotIn("换元积分",str(a['snapshots']))
            self.assertFalse(a.get("next_lesson"))
            self.assertFalse(a.get("appointment"))
        self.call(5,"save",slot="边界",ref="",value="换元积分")
        for query in ("本次不引用【边界】。今天学什么","她说，这次别提偏好","这次别用我的名字吗？","假如这次别提目标呢"):
            d=self.call(2,question=query)
            self.assertNotIn("换元积分",d["answer"])
            self.assertFalse(d.get("this_time"))
    def test_redacted_custom_erase_is_reproducible_after_reload(self):
        entry=next(r for r in self.app.entries() if r["slot"]=="偏好")
        questions=[dict(track=2,question=q) for q in ("今天学什么，这次别用名字和偏好","今天学什么")]
        trials=self.call(5,"question_trial",ref=entry['ref'],items=questions)
        self.assertEqual([r['answer_changed'] for r in trials['trials']],[False,True])
        r=self.call(5,"forget",slot="偏好",ref=entry["ref"],items=questions,consent=True)['receipt']
        self.assertTrue(all(c['matches_preview'] and c["source_absent"] for c in r["custom"]))
        self.assertNotIn("今天学什么",json.dumps(r["custom"],ensure_ascii=False))
        self.app.resume()
        self.assertNotIn(entry["value"],str(self.call(2,question="今天学什么")["evidence"]))
