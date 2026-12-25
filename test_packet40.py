"""Challenge agreement, projected packets, anonymised two-way process bytes."""
import test_forty
import json
from test_thirty import Thirty

class CostAndDecision(Thirty):
    rule=test_forty.Round39.rule
    area=test_forty.Round39.area
    lean=test_forty.Round39.lean
    def test_verdict_with_negated_reason_halts_both_modes(self):
        self.call(7,'resolve',role="产品",choice="S-type",reason="大字方案暂不支持阅读或字幕。")
        n=self.area()["network"]
        self.assertEqual(len(n["estimate"]["steps"]),1)
        assert "适用" in n["estimate"]["stop"]
        stop=self.lean()["network"]
        self.assertEqual(stop["turns"],1)
        self.assertIn("S-type",stop["cautions"])
        self.assertNotEqual(stop["suggest"],"S-type")
        self.assertFalse(self.area(role="写作")["evidence"])
        assert 'cautions' not in self.area(role="写作")["network"]
        self.app.resume()
        self.assertEqual(self.area()["network"]["cautions"],stop["cautions"])
        self.area(action="run_agent",choice="S-type",ref=stop["ticket"])
        recovered=self.lean()
        self.assertEqual(recovered["network"]["turns"],2)
        final=self.area(role="写作",action="run_agent",ref=recovered["network"]["ticket"])
        self.assertIn("发布前请复核",final["answer"])
        self.assertTrue(final["network"]["review"])
    def test_estimate_also_checks_unconfirmed_condition(self):
        self.call(7,'resolve',role="产品",choice="S-audio",reason="如果能启用语音，应该能空出双手。")
        est=self.area("步道")["network"]["estimate"]
        self.assertEqual(len(est['steps']),1)
        self.assertTrue(est["stop"])
    def test_cannot_elevate_negations_as_new_proposal(self):
        r=self.call(7,'propose',role="产品",value="取消大字与字幕",reason="不保证安静阅读")
        ref=next(e["ref"] for e in r["evidence"] if e["content"]=="取消大字与字幕")
        self.rule(ref)
        halted=self.lean()["network"]
        self.assertEqual(halted["turns"],1)
        self.assertIn(ref,halted["cautions"])
        self.assertLessEqual(halted["scores"][ref],0)
    def test_accounting_recomputes_after_mixed_resume(self):
        self.rule()
        first=self.area()["network"]
        assert not first.get('traffic')
        self.area(action="auto_relay",ref=first["ticket"],budget=str(first["next_input"]),consent=True)
        d=self.lean()
        n=d['network']
        z=n["traffic"]
        self.assertEqual(z["completed_stages"],3)
        self.assertEqual(z["compressed_stages"],2)
        self.assertEqual(z["input_bytes"],sum(r['input'] for r in n['runs']))
        self.assertEqual(z["output_bytes"],sum(r['output'] for r in n["runs"]))
        self.assertEqual(z["measured_bytes"],z["input_bytes"]+z["output_bytes"])
        self.assertEqual(z["baseline_with_same_responses"],z["output_bytes"]+first["estimate"]["plain"])
        self.assertLess(z["measured_bytes"],z["baseline_with_same_responses"])
        self.assertEqual(z["baseline_with_same_responses"]-z["measured_bytes"],z["saved_bytes"])
        self.assertTrue(all(type(v)==int and v>=0 for v in z.values()))
        self.assertFalse([k for k in ('调研','大字','pid','S-type',n["ticket"]) if k in json.dumps(z,ensure_ascii=False)])
        self.app.resume()
        self.assertEqual(z,self.area()["network"]["traffic"])
    def test_uncompressed_stages_do_not_claim_scaled_saving(self):
        self.rule()
        before=self.area()["network"]
        x=self.area(action="auto_relay",ref=before["ticket"],budget="18000",consent=True)["network"]["traffic"]
        self.assertEqual(x["saved_bytes"],0)
        self.assertEqual(x["compressed_stages"],0)
        self.assertEqual(x["measured_bytes"],x["baseline_with_same_responses"])
        self.rule('S-audio')
        self.assertNotIn('traffic',self.area()["network"])
