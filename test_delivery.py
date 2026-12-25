"""End-to-end checks added after running the final seven-track challenge."""
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
from test_review import Scenario
from test_iterations import attach
from showcase import Showcase
from study_return import today
import relay_jobs


class Delivery(Scenario):
    def test_same_day_minutes_stay_separate_and_can_be_retracted_by_host(self):
        prev=dict(person="陆予",value="改到北岸广场",reason="预报有雨",source="筹备会纪要",
                  due=str(self.demo.today-timedelta(days=1095)),consent=True)
        self.play(4,"archive_case",role="林舟",**prev)
        self.play(4,"archive_case",role="林舟",**dict(prev,value="选在礼堂",reason="投影齐全",source="会后记录"))
        d=self.play(4,"resolve",role="林舟",choice="S-indoors")
        saved=d["version"]
        self.assertTrue(all(r["parallel"] for r in d["precedents"]))
        self.assertIn("同日多份记录",self.play(4,role="新成员")["handbook"])
        self.assertNotIn("北岸广场",str(self.play(4,role="访客")))
        ref=next(r["ref"] for r in d["precedents"] if r["source"]==prev["source"])
        for role in ("新成员","访客","阿岚"):
            with self.assertRaises(PermissionError):
                self.play(4,"remove_archive",role=role,ref=ref,consent=True)
        with self.assertRaises(PermissionError):self.play(4,"remove_archive",role="林舟",ref="S-indoors",consent=True)
        with self.assertRaises(PermissionError):self.play(4,"remove_archive",role="林舟",ref=ref)
        d=self.play(4,"remove_archive",role="林舟",ref=ref,version=saved,consent=True)
        self.assertEqual(d["decision"],"图书馆报告厅")
        self.assertFalse(d["precedents"][0]["parallel"])
        with self.assertRaises(ValueError):
            self.play(4,"remove_archive",role="林舟",ref=ref,version=saved,consent=True)
        self.demo=Showcase(self.folder,reopen=True)
        after=self.play(4,role="新成员")
        self.assertIn("投影齐全",after["handbook"])
        self.assertNotIn("北岸广场",str(after))
        self.assertNotIn("同日多份记录",after["handbook"])

    def test_worked_example_is_previous_sheet_only_and_erasure_removes_it(self):
        q="按步骤复盘"
        d=self.play(6,question=q)["diagnostic"]
        self.assertNotIn("worked",d)
        response=dict(question=q,question_id=d["task"]["id"],bounds="391,392",factor="1/2",total="6")
        self.assertNotIn("worked",self.play(6,"inspect_steps",**response)["diagnostic"])
        saved=self.play(6,"save_steps",**response,cause="抄写失误",consent=True)
        example=saved["diagnostic"]["worked"]
        self.assertIn("抄写失误",example["focus"])
        self.assertEqual(example["exercise"],d["task"]["exercise"])
        self.assertNotIn("391,392",str(saved))
        self.assertTrue(example["lines"][-1].endswith("= 6"))
        self.assertNotEqual(example["exercise"],saved["diagnostic"]["task"]["exercise"])
        self.demo=Showcase(self.folder,reopen=True)
        self.assertEqual(self.play(6,question=q)["diagnostic"]["worked"],example)
        self.assertNotIn("diagnostic",self.play(6,question=q,mode="empty"))
        self.play(5,"erase",ref=example["ref"])
        self.assertNotIn("worked",self.play(6,question=q)["diagnostic"])

    def test_worked_example_respects_cloud_parent_and_stops_when_unavailable(self):
        wire=attach(self.demo)
        q=dict(mode="cloud",question="按步骤复盘")
        task=self.play(6,**q)["diagnostic"]["task"]
        saved=self.play(6,"save_steps",**q,question_id=task["id"],bounds="1,5",factor="1/2",total="6",consent=True)
        self.assertIn("worked",saved["diagnostic"])
        self.assertNotIn("task",saved["diagnostic"])
        wire.corrupt="none"
        self.assertNotIn("diagnostic",self.play(6,**q))
        self.assertNotIn("1,5",str(wire.requests))

    def test_negation_and_unavailable_index_are_not_ambiguous_assignments(self):
        csv=("日期,项目,作者,地点,类型,原文\n"
             "今天,赤岭工程,方宁,北桥,待办,方宁不负责拍照，田野负责取车。")
        self.play(3,"commit_file",format="csv",consent=True,value=csv)
        self.assertFalse(self.play(3,question="赤岭工程谁负责拍照")["evidence"])
        self.assertEqual(len(self.play(3,question="赤岭工程谁负责取车")["evidence"]),1)
        self.assertIn("没有可用",self.play(3,mode="empty",question="赤岭工程有什么记录")["answer"])
        self.assertIn("没有匹配",self.play(3,question="稻田工程有什么记录")["answer"])

    def test_unrelated_earlier_events_do_not_get_promoted_to_causes(self):
        self.assertIn("不能确认因果",self.play(3,question="潮汐计划为什么推迟")["warning"])
        for name,days,where in [("山地工程",2,"东坡"),("海边工程",40,"西坡")]:
            stamp=str(self.demo.today-timedelta(days=days))
            csv=("日期,项目,作者,地点,类型,原文\n"
                 f"{stamp},{name},方宁,{where},原因,停车场积水。\n"
                 f"今天,{name},方宁,西坡,决定,决定推迟课程。")
            self.play(3,"commit_file",format="csv",consent=True,value=csv)
            result=self.play(3,question=name+"为何推迟课程")
            self.assertEqual([r["kind"] for r in result["evidence"]],["决定"])
            self.assertIn("尚无直接记录",result["warning"])
            self.assertNotIn("停车场",result["answer"])

    def test_spoken_queries_match_only_supported_events(self):
        from tools.measure_search import measure
        results=measure(True)
        self.assertEqual(results["positive"],[24,24])
        self.assertEqual(results["negative"],[18,18])

    def test_followup_after_cloud_filtering_does_not_invent_a_move(self):
        wire=attach(self.demo)
        def ask(question,mode="cloud"):
            return self.play(3,mode=mode,previous="潮汐计划",question=question)
        wrong=ask("潮汐计划为何搬出教室")
        self.assertFalse(wrong["evidence"])
        self.assertIn("不推断",wrong["answer"])
        self.assertEqual([e["ref"] for e in ask("为什么推迟发布")["evidence"]],["S-journal","S-chat"])
        self.assertEqual([e["ref"] for e in ask("最早留下的记录是什么")["evidence"]],["S-journal"])
        self.assertFalse(ask("为什么推迟发布","empty")["evidence"])
        self.assertEqual(len(wire.requests),3)
        self.assertNotIn("搬出教室",str(wire.requests))
        wire.corrupt="none"
        self.assertFalse(ask("为什么推迟发布")["evidence"])

    def test_person_joins_visible_projects_never_infers_owner_from_sender(self):
        csv=("日期,项目,作者,地点,类型,原文\n"
             "昨天,秋叶行动,方宁,南桥,待办,王青负责签到。\n"
             "今天,春莺小组,王青,北桥,待办,请方宁接手登记，王青旁听。\n"
             "今天,春莺小组,方宁安,北桥,待办,方宁安负责布置。")
        self.play(3,"commit_file",format="csv",consent=True,value=csv)
        q="跨项目查方宁的任务"
        result=self.play(3,question=q)
        self.assertEqual([r["topic"] for r in result["evidence"]],["春莺小组"])
        self.assertEqual(self.play(3,question="跨项目查方宁说过什么")["evidence"][0]["topic"],"秋叶行动")
        self.assertFalse(self.play(3,mode="empty",question=q)["evidence"])
        api=attach(self.demo)
        self.assertFalse(self.play(3,mode="cloud",question=q)["evidence"])
        self.assertNotIn("方宁",str(api.requests))
        self.play(3,"erase",ref=result["evidence"][0]["ref"],question=q)
        self.assertFalse(self.play(3,question=q)["evidence"])

    def test_cross_project_results_go_through_normal_privacy_path(self):
        self.play(3,"load_archive")
        self.assertTrue(self.play(3,question="跨项目查闻溪的待办")["evidence"])
        self.play(2,"remember",value="请别再提闻溪")
        self.assertFalse(self.play(3,question="跨项目查闻溪的待办")["evidence"])
        self.assertNotIn("闻溪",str(self.play(3,question="星港计划的任务")["evidence"]))

    def test_goal_erasure_checks_lesson_and_exam_without_exporting_raw_values(self):
        self.play(2,"remember",value="我的目标是平面向量")
        ref=next(e["ref"] for e in self.play(2)["evidence"] if e["kind"]=="目标")
        self.play(2,"schedule",value=str(today()+timedelta(days=2)),consent=True,ref=ref,question="我回来了")
        receipt=self.play(5,"forget",slot="目标",ref=ref)["receipt"]
        changes={item["label"] for item in receipt["checks"] if item["changed"]}
        self.assertTrue({"T6 目标练习","T2 考前安排","T2 学习"}.issubset(changes))
        self.assertNotIn("平面向量",str(receipt))
        self.demo=Showcase(self.folder,reopen=True)
        self.assertNotIn("appointment",self.play(2,question="考前怎么安排"))
        self.assertNotIn("short_task",self.play(6,question="按当前目标练习"))

    def test_underlying_promise_erasure_with_tidal_letter_drops_both_paths(self):
        self.play(1,"letter")
        self.play(1,"失约")
        self.play(1,"continue")
        self.play(1,"post")
        receipt=self.play(1,"erase",ref="S-promise")
        changes={i["label"] for i in self.play(5)["receipt"]["checks"] if i["changed"]}
        self.assertTrue({"T1 港口","T2 潮汐信","T2 共同经历"}.issubset(changes))
        self.assertNotIn("搁浅",str(self.play(2,question="阿汐的潮汐信")))

    def test_approval_and_all_pending_items_individually_cited_and_mandatory(self):
        self.play(7,"resolve",role="产品",choice="S-audio",reason="这是全组确认的理由。")
        q="接力 · 展厅"
        def run(role):
            ticket=self.play(7,role=role,question=q)["network"]["ticket"]
            return self.play(7,"run_agent",ref=ticket,role=role,question=q)
        run("调研")
        run("产品")
        dispatch=relay_jobs.dispatch
        def broken(*args):
            packet,meter=dispatch(*args)
            return packet|dict(pending=[]),meter
        with patch.object(relay_jobs,"dispatch",side_effect=broken):
            with self.assertRaises(ValueError):run("写作")
        self.assertEqual(self.play(7,question=q)["network"]["turns"],2)
        final=run("写作")
        self.assertIn("全组确认",final["answer"])
        self.assertTrue(final["network"]["review"])
        refs=[final["evidence"][c["indices"][0]]["kind"] for c in final["network"]["checks"]]
        self.assertEqual(refs,["提案","裁决","待办"])
        self.assertTrue(self.play(7,"compare",question=q,role="写作")["comparison"]["task_changed"])

    def test_starting_new_checklist_removes_results_only_in_same_mode(self):
        api=attach(self.demo)
        self.play(4,"audit")
        self.play(3,"audit",mode="cloud")
        self.assertEqual(self.play(3,"audit_start",mode="cloud")["inspected"],0)
        self.assertEqual(self.play(4,"checklist")["inspected"],1)
        self.assertEqual(len(api.requests),1)
        self.assertNotIn("question",str(self.play(2,"checklist")))
