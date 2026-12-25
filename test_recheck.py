"""Extra counterexamples for the final T6 release review, separate from the 71 round methods."""
from test_thirty import Thirty
from showcase import Showcase
from test_iterations import attach
from fraction_lab import LABELS,skills,worked
from math import lcm
from fractions import Fraction


class PersonalChoice(Thirty):
    def fractions(self,action="show",**kw):
        return self.call(6,action,question="分数阶梯",**kw)

    def pick(self,name="分子相减",*,mode="local",consent=True):
        v=self.fractions(mode=mode)["fraction"]["task"]
        return self.fractions("frac_pick",mode=mode,question_id=v["id"],value=name,consent=consent)

    def complete(self,d,**extra):
        t=d["task"]
        a,b,c,e=t["coeff"]
        m=lcm(b,e)
        return self.fractions("frac_save",**(dict(question_id=t["id"],base=str(m),
                 left=str(a*m//b),right=str(c*m//e),total=str(Fraction(a,b)-Fraction(c,e)),consent=True)|extra))

    def test_options_match_their_actual_steps(self):
        with self.subTest("start"):
            initial=self.fractions()["fraction"]
            self.assertEqual(initial["usable"],0)
            self.assertEqual([o["label"] for o in initial["options"]],list(LABELS))
        for n,label in enumerate(LABELS):
            self.app=Showcase(self.root/str(n))
            d=self.pick(label)["fraction"]
            self.assertEqual(d["picked"],label)
            self.assertNotEqual(d["task"]["index"],0)
            self.assertIn(label,skills(d["task"]["index"]))
            self.assertEqual(d["focus"],label)
            self.assertEqual(d["options"],[])
            self.assertEqual(d["attempts"],0)

    def test_choice_is_not_an_error_or_an_attempt(self):
        prior=self.call(6,question="我的学习月历")["learning"]
        chosen=self.pick()
        self.assertEqual(chosen["evidence"][-1]["kind"],"分数自选")
        self.assertNotIn("cause",chosen["evidence"][-1]["extra"])
        after=self.call(6,question="我的学习月历")["learning"]
        for key in ("retry","own","hot","independent","revised","assisted"):
            self.assertEqual(prior[key],after[key])
        self.assertEqual(after["next"],"分数阶梯")

    def test_choice_survives_reopen_then_returns_to_normal(self):
        chosen=self.pick("约成最简")["fraction"]
        self.app=Showcase(self.root/"a",reopen=True)
        self.assertEqual(self.fractions()["fraction"]["task"],chosen["task"])
        out=self.complete(chosen)["fraction"]
        self.assertFalse(out["picked"])
        self.assertEqual(out["worked"],worked(chosen["task"]["index"]))
        self.assertEqual(out["usable"],1)
        self.assertNotEqual(chosen["task"]["index"],out["task"]["index"])

    def test_same_question_cannot_be_swapped_after_a_hint(self):
        t=self.fractions()["fraction"]["task"]
        d=self.fractions("frac_hint",question_id=t["id"],consent=True)["fraction"]
        self.assertEqual(d["options"],[])
        with self.assertRaises(ValueError):self.pick()
        done=self.complete(d)["fraction"]
        self.assertEqual((done["assisted"],done["independent"],done["usable"]),(1,0,0))

    def test_removing_a_choice_removes_its_practice(self):
        chosen=self.pick()
        ref=chosen["evidence"][-1]["ref"]
        d=chosen["fraction"]
        d=self.fractions("frac_hint",question_id=d["task"]["id"],consent=True)["fraction"]
        self.assertEqual(d["focus"],"分子相减")
        self.assertEqual(self.complete(d)["fraction"]["assisted"],1)
        self.call(5,"erase",ref=ref)
        left=self.fractions()["fraction"]
        self.assertEqual(left["attempts"],0)
        self.assertEqual(left["task"]["index"],0)
        self.assertNotIn("hint",left)
        self.assertFalse(left["picked"])

    def test_explicit_consent_and_stale_attempt(self):
        original=self.fractions()["fraction"]
        with self.assertRaises(PermissionError):self.pick(consent=False)
        for invalid in ("其他","",None):
            with self.assertRaises(ValueError):self.pick(invalid)
        self.pick()
        with self.assertRaises(ValueError):self.pick()
        with self.assertRaises(ValueError):self.complete(original)
        self.assertFalse(self.fractions(mode="empty").get("fraction"))
        self.call(2,"remember",value="请别再提分数")
        self.assertNotIn("fraction",self.fractions())

    def test_correction_cannot_be_replaced_and_labelled_independent(self):
        t=self.fractions()["fraction"]["task"]
        self.fractions("frac_check",question_id=t["id"],base="12",left="3",right="2",total="7/12")
        self.assertFalse(self.fractions()["fraction"]["options"])
        with self.assertRaises(ValueError):self.pick()
        saved=self.complete(self.fractions()["fraction"])["fraction"]
        self.assertEqual((saved["revised"],saved["usable"]),(1,0))

    def test_cloud_choice_depends_on_an_actual_root_using_mock_transport(self):
        attach(self.app)
        chosen=self.pick(mode="cloud")
        self.assertEqual(chosen["evidence"][-1]["origin"],"本机操作")
        self.assertEqual(chosen["evidence"][0]["origin"],"MemoraX")
        masked=self.fractions("lens",mode="cloud",ref=chosen["evidence"][0]["ref"])
        self.assertEqual(masked["lens"]["remaining"],[])
        self.assertTrue(masked["lens"]["action_changed"])
        self.assertEqual(self.fractions("compare",mode="cloud")["comparison"]["without_hits"],0)
