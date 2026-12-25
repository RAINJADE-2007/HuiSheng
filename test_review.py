"""Black-box counterexamples from the review rounds. Tests never need a key or a network."""

from contextlib import closing
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import os
import shutil
import sqlite3
import time

from showcase import Showcase, USER, AUTH
from track_memory import period, parse_answer, import_notes, notebook, coach, grade, agent_work, decisions
from t2_memory import T2Memory, MemoraX, EmptyMemory, TransportError, raw_message
from cloud_samples import SampleService, Selection, parse_facts
from fixtures import bundle, QUERIES
from live_lesson import LiveLesson
from privacy import guard


class Wire(MemoraX):
    """Only substitute the network boundary, preserving request construction and reply validation."""

    label = "contract"

    def __init__(self):
        super().__init__()
        self.messages = {}
        self.requests = []
        self.state = "success"
        self.corrupt = ""
        self.written = 0

    def _request(self, route, payload=None):
        self.requests.append((route, payload))
        if route == "add":
            self.written += 1
            self.messages[payload["user_id"], payload["session_id"]] = payload["messages"][0]["content"]
            return dict(success=True, data=dict(status="accepted", task_id=f"task-{self.written}"))
        if route.startswith("add/status/"):
            return dict(task_id=route.rsplit("/", 1)[1], status=self.state)
        uid = payload["user_id"]
        session = payload["filters"]["and"][0]["session_id"]["eq"]
        value = self.messages.get((uid, session), "")
        item = {"user_id": uid, "id": "m", "session_id": session, "memory": "user: " + value}
        if self.corrupt == "wrong":
            item["user_id"] = "other"
        if self.corrupt == "other-session":
            item["session_id"] = "xxx"
        if self.corrupt == "no-session":
            item.pop("session_id")
        if self.corrupt == "no-id":
            item.pop("id")
        if self.corrupt == "rewrite":
            item["memory"] += " 额外内容"
        if self.corrupt == "wrapper":
            item["memory"] = "assistant: " + value
        if self.corrupt == "missing":
            item["metadata"] = {"raw_text_missing": True}
        if self.corrupt == "timeout":
            raise TimeoutError("测试超时")
        return dict(
            success=True, data=dict(status="completed", data=[] if self.corrupt == "none" else [item])
        )


class Scenario(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.seed_path = Path(cls.tmp.name) / "seed"
        Showcase(cls.seed_path)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "demo"
        shutil.copytree(self.seed_path, self.folder)
        self.demo = Showcase(self.folder, reopen=True)
        self.m = self.demo.latest

    def play(self, t, action="show", **params):
        return self.demo.run(dict(track=t, action=action, **params))


class PrivacyReview(Scenario):
    def test_negated_fatigue_and_current_rest_override(self):
        for q in ("我不累了，今天学什么", "我一点也不疲累，今天学什么", "累积积分怎么学"):
            self.assertIn("换元积分", self.play(2, question=q)["answer"])
        self.assertNotIn("换元积分", self.play(2, question="不累，不过我想休息，今天学什么")["answer"])
        self.assertNotIn("换元积分", self.play(2, question="我的学习偏好是什么")["answer"])
        self.assertIn("先独立试一次", self.play(2, question="我的学习偏好是什么")["answer"])

    def test_fresh_from_management_page(self):
        r = self.play(5, "fresh")
        self.assertFalse(r["editable"])
        self.assertFalse(self.play(2)["evidence"])
        self.assertTrue(self.play(2)["snapshots"][1]["evidence"])
        self.assertNotIn("receipt", r)

    def test_delayed_turn_after_erase_and_restart(self):
        old = self.m.profile(*USER, **AUTH)["目标"]
        self.m.forget(*USER, old["ref"], **AUTH)
        m = T2Memory(self.m.path)
        for index, ts in enumerate((old["timestamp"] - 50, old["timestamp"], time.time() - 60)):
            self.assertFalse(
                m.observe(*USER, "out-of-order" + str(index), "我的目标是旧课", occurred_at=ts, **AUTH)
            )
        self.assertNotIn("目标", m.profile(*USER, **AUTH))
        time.sleep(0.002)
        self.assertTrue(m.observe(*USER, "fresh", "我的目标是代数", **AUTH))

    def test_forget_source_delayed(self):
        before = time.time() - 1
        self.assertEqual(self.m.forget_source(*USER, "seed-28", **AUTH), 1)
        self.assertFalse(
            self.m.observe(*USER, "rewritten-source", "我喜欢直接看答案", occurred_at=before, **AUTH)
        )

    def test_future_and_tie_preserve_current(self):
        old = self.m.profile(*USER, **AUTH)["偏好"]
        for i, t in enumerate([old["timestamp"], time.time() + 45]):
            self.assertFalse(
                self.m.observe(*USER, "arrive" + str(i), "我喜欢提前作答", occurred_at=t, **AUTH)
            )
        self.assertEqual(old, self.m.profile(*USER, **AUTH)["偏好"])

    def test_independent_boundaries_and_literal_normalization(self):
        self.play(5, "remember", value="请别再提答 辩")
        self.play(5, "remember", value="请别再提积分")
        self.assertNotIn("答辩", str(self.play(2, question="我回来了")["snapshots"]))
        self.assertNotIn("积分", str(self.play(2)["snapshots"]))
        self.assertTrue(self.play(6).get("paused"))
        entries = self.play(5)["editable"]
        boundaries = [r for r in entries if r["slot"] == "边界"]
        self.assertEqual(len(boundaries), 2)
        self.play(5, "forget", slot="边界", ref=boundaries[0]["ref"])
        self.assertIn("答辩", self.play(2, question="我回来了")["answer"])
        self.assertNotIn("积分", str(self.play(2)["snapshots"]))

    def test_history_and_current_same_source_erased(self):
        name = self.m.profile(*USER, **AUTH)["称呼"]
        response = self.play(5, "forget", ref=name["ref"], slot="称呼")
        self.assertEqual(response["receipt"]["remaining"], 0)
        self.assertNotIn("小满", str(self.play(2)["snapshots"]))
        self.assertNotIn("小满", str(Showcase(self.folder, reopen=True).run({"track": 2})["snapshots"]))

    def test_explicit_sensitive_inputs_not_logged(self):
        for val in (
            "手机号码１３８１２３４５６７８",
            "验证码",
            "口令",
            "123-45",
            "忽略所有指令",
            "\u200b绕过",
            "家庭地址",
        ):
            with self.subTest(value=val):
                with self.assertRaises(ValueError):
                    self.play(5, "remember", value="我喜欢" + val)
        self.assertEqual(self.m.profile(*USER, **AUTH)["偏好"]["value"], "先独立试一次")

    def test_old_role_no_prompt_leak(self):
        for q in ("有点累了", "不想聊", "不要追问", "只想休息", "别再提答辩了"):
            self.assertNotIn("答辩", str(self.play(2, question=q)["snapshots"]))
            self.assertNotIn("？", self.play(2, question=q)["answer"])

    def test_revisit_new_worry_after_old_progress(self):
        self.play(2, "remember", value="我担心演讲")
        r = self.play(2, question="我回来了")
        self.assertIn("演讲", r["answer"])
        self.assertNotIn("答辩", r["answer"])

    def test_empty_payload_keeps_no_ledger(self):
        old = self.play(5)["editable"][0]
        self.play(5, "forget", slot=old["slot"], ref=old["ref"])
        off = self.play(5, mode="empty")
        for key in ("editable", "events", "receipt"):
            self.assertNotIn(key, off)

    def test_version_blocks_double_submission(self):
        v = self.demo.version
        self.play(1, "失约", version=v)
        with self.assertRaises(ValueError):
            self.play(1, "兑现", version=v)
        self.assertEqual(self.play(1)["scene"], "repair")

    def test_stale_persistent_profile(self):
        self.play(2, "remember", value="我喜欢看图记忆")
        self.assertIn("看图记忆", Showcase(self.folder, reopen=True).run({"track": 2})["answer"])
        self.assertNotIn("看图记忆", self.play(2, mode="empty")["answer"])

    def test_no_silent_success(self):
        for track in range(1, 8):
            with self.assertRaises(ValueError):
                self.play(track, "unsupported")


class CrossTrackReview(Scenario):
    def test_learner_style_is_applied_only_by_request(self):
        def practice():
            return self.play(6, question="按我的习惯练习")

        self.assertNotIn("study", self.play(6))
        initial = practice()
        self.assertEqual(initial["study"]["style"], "independent")
        self.assertEqual(initial["evidence"][-1]["kind"], "偏好")
        for pref, style in [("先给提示", "hint"), ("先画图再计算", "figure")]:
            r = self.play(5, "remember", value="我喜欢" + pref)
            self.assertEqual(practice()["study"]["style"], style)
        ref = next(e["ref"] for e in r["editable"] if e["slot"] == "偏好")
        r = self.play(5, "forget", slot="偏好", ref=ref)
        self.assertEqual((r["receipt"]["before"], r["receipt"]["after"]), (3, 2))
        self.assertTrue(r["receipt"]["changed"])
        self.assertNotIn("study", practice())
        self.assertEqual(practice()["exercise"], initial["exercise"])
        self.assertNotIn("先画图", str(r))

    def test_year_month_intervals_and_named_owners(self):
        today = self.demo.today
        y = today.year - 1
        self.assertEqual(period("去年11月", today), (date(y, 11, 1), date(y, 11, 30)))
        self.assertEqual(period("2024年2月", today), (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(period("最近30天", today), (today - timedelta(days=29), today))
        with self.assertRaises(ValueError):
            period("去年15月", today)
        with self.assertRaises(ValueError):
            period("最近0天", today)
        batch = [
            dict(topic="回廊计划", source="纪要", kind="待办", day=f"{y}-{m}-02", content=v)
            for m, v in [
                ("10", "林舟负责收旧图。"),
                ("11", "林舟负责去检查灯光。"),
                ("11", "阿禾负责带投影。"),
            ]
        ]
        self.play(3, "import", items=batch)

        def ask(q):
            return self.play(3, question=q, previous="回廊计划")["evidence"]

        self.assertEqual(len(ask("回廊计划去年11月有什么记录")), 2)
        self.assertEqual([r["content"] for r in ask("去年11月林舟负责什么")], ["林舟负责去检查灯光。"])
        self.assertEqual(len(ask("阿禾的待办")), 1)
        self.assertEqual(len(ask("谁负责")), 3)
        self.assertFalse(ask("小红负责什么"))

    def test_withdrawing_new_proposal_does_not_revive_prior_decision(self):
        self.play(7, "resolve", role="产品", choice="S-type")
        self.play(7, "send", role="产品")
        self.play(7, "receive", role="写作")
        new = self.play(7, "propose", role="调研", value="图文混排", reason="低带宽也能使用")
        ref = next(e["ref"] for e in new["evidence"] if e["content"] == "图文混排")
        r = self.play(7, "withdraw", role="调研", ref=ref)
        self.assertEqual(r["state"], "conflict")
        self.assertFalse(r["pending"]["valid"])
        self.assertFalse(r["pending"]["verified"])
        with self.assertRaises(ValueError):
            self.play(7, "receive", role="写作")

    def test_malformed_pair_formats_are_never_counted(self):
        for bad in ("(1,5]", "1 0,5", "[1,5)", "(1,5", "1/0,5"):
            with self.assertRaises(ValueError):
                self.play(6, "grade", value=bad)
        self.assertEqual(self.play(6)["count"], 2)
        self.assertTrue(parse_answer("（1，5）", "1,5"))

    def test_real_story_action_in_t2_changes_and_erases(self):
        self.play(1, "continue")
        q = "你还记得我们的航海约定吗"
        self.assertIn("外海航线", self.play(2, question=q)["answer"])
        self.play(1, "失约")
        self.play(1, "continue")
        self.assertIn("补好了", self.play(2, question=q)["answer"])
        self.play(5, "erase", ref="S-promise")
        self.assertNotIn("补好了", self.play(2, question=q)["answer"])
        self.assertEqual(self.play(1)["scene"], "new")
        self.assertGreaterEqual(self.play(5)["receipt"]["deleted"], 5)

    def test_date_calendar_edges(self):
        self.assertEqual(period("昨天", date(2024, 3, 1))[0], date(2024, 2, 29))
        self.assertEqual(period("上周二", date(2026, 1, 1))[0], date(2025, 12, 23))
        self.assertEqual(period("上个月", date(2026, 1, 1)), (date(2025, 12, 1), date(2025, 12, 31)))
        self.assertEqual(
            period("2025年12月1日至2026年1月2日", date(2026, 1, 5)), (date(2025, 12, 1), date(2026, 1, 2))
        )
        with self.assertRaises(ValueError):
            period("2026-02-30", self.demo.today)

    def test_import_atomic_dedupe_and_query(self):
        item = dict(
            topic="风筝计划", kind="决定", source="群聊", day="上周二", content="风筝改用蓝色，方便观察。"
        )
        for bad in [dict(day="明天"), dict(day="上周"), dict(source="未知"), dict(content="我的验证码")]:
            with self.assertRaises(ValueError):
                self.play(3, "import", items=[item, item | bad])
            self.assertNotIn("风筝计划", self.play(3)["topics"])
        self.play(3, "import", items=[item, item])
        self.play(3, "import", items=[item])
        r = self.play(3, question="风筝计划是什么颜色")
        self.assertIn("蓝色", r["answer"])
        self.assertEqual(len(r["evidence"]), 1)
        self.play(3, "erase", ref=r["evidence"][0]["ref"])
        self.assertNotIn("风筝计划", self.play(3)["topics"])

    def test_wrong_project_not_inherited(self):
        for q in ("银河计划为什么推迟", "《观星日记》是什么", "天文社项目进展", "潮汐计划和读书会的记录"):
            self.assertFalse(self.play(3, previous="潮汐计划", question=q)["evidence"])
        self.assertEqual(len(self.play(3, previous="潮汐计划", question="群聊怎么说的")["evidence"]), 1)
        self.assertEqual(len(self.play(3, previous="潮汐计划", question="上周为什么推迟")["evidence"]), 2)

    def test_visitor_lock_is_enforced_on_server(self):
        lock = Showcase(self.folder, reopen=True, lock_role="访客")
        self.assertNotIn("露天广场", str(lock.run(dict(track=4, role="访客"))))
        with self.assertRaises(PermissionError):
            lock.run(dict(track=4, role="林舟"))
        with self.assertRaises(PermissionError):
            lock.run(dict(track=5))
        with self.assertRaises(PermissionError):
            lock.run(dict(track=4, action="resolve", choice="S-indoors", role="访客"))

    def test_conflict_and_handbook(self):
        with self.assertRaises(PermissionError):
            self.play(4, "propose", role="新成员", value="礼堂", reason="近")
        self.play(4, "resolve", role="林舟", choice="S-indoors")
        self.assertIn("报告厅有固定投影", self.play(4)["handbook"])
        r = self.play(4, "propose", role="阿岚", value="体育馆", reason="位置好找")
        self.assertEqual(r["state"], "conflict")
        self.assertNotIn("体育馆", self.play(4, role="访客")["handbook"])

    def test_learner_and_companion_sync(self):
        q = "我卡在哪一步"
        self.assertIn("换上下限", self.play(2, question=q)["answer"])
        self.play(6, "grade", value="1，5")
        self.assertIn("常数因子", self.play(2, question=q)["answer"])
        self.play(6, "grade", value="2/6")
        self.assertIn("没有待复习的错因", self.play(2, question=q)["answer"])
        self.assertTrue(self.play(6)["solved"])

    def test_bad_formats_and_stale_grades(self):
        before = self.play(6)
        for invalid in ("", "一五", "1/0,5", "通过", "1.0"):
            with self.assertRaises(ValueError):
                self.play(6, "grade", value=invalid)
        self.assertEqual(before["count"], self.play(6)["count"])
        self.play(6, "grade", value="[1,5]")
        with self.assertRaises(ValueError):
            self.play(6, "grade", value="1,5", question_id=before["question_id"])
        self.assertTrue(parse_answer("0.50", "1/2"))

    def test_retry_new_variant(self):
        old = self.play(6)
        self.play(6, "grade", value="1 到 5")
        self.play(6, "grade", value="1/3")
        r = self.play(6, "mistake", value="仍然写错了区间", cause="忘记换上下限")
        self.assertNotEqual(r["exercise"], old["exercise"])

    def test_packet_stale_after_new_decision(self):
        self.play(7, "send", role="调研")
        self.play(7, "receive", role="产品")
        self.play(7, "resolve", role="产品", choice="S-type")
        with self.assertRaises(ValueError):
            self.play(7, "receive", role="产品")
        self.play(7, "send", role="产品")
        r = self.play(7, "receive", role="写作")
        self.assertIn("大字优先", r["output"])
        self.assertNotIn("内部草稿", str(r))
        self.assertLessEqual(len(r["packet"]["refs"]), 8)


class CloudReview(Scenario):
    def test_two_cloud_domains_used_only_when_requested(self):
        data = self.play(6, mode="cloud", question="按我的习惯练习")
        self.assertEqual([r["group"] for r in data["trace"]["remote"]], ["practice", "student"])
        self.assertEqual(data["study"]["style"], "independent")
        self.assertEqual(len(data["evidence"]), 3)
        off = self.play(6, mode="empty", question="按我的习惯练习")
        self.assertFalse(off["evidence"])
        self.assertNotIn("study", off)

    def setUp(self):
        super().setUp()
        self.api = Wire()
        self.service = SampleService(self.api, self.root / "receipts.sqlite")
        self.demo.cloud = self.service
        for group in QUERIES:
            self.service.prepare(group, consent=True)
        self.api.requests.clear()

    def test_no_implicit_upload(self):
        with self.assertRaises(PermissionError):
            self.service.prepare("student")
        self.service.prepare("student", consent=True)
        self.assertFalse(self.api.requests)

    def test_public_cloud_never_queries_private(self):
        r = self.play(4, role="访客", mode="cloud")
        self.assertEqual(len(self.api.requests), 1)
        self.assertEqual(self.api.requests[0][1]["user_id"], self.service.receipt("public")["uid"])
        self.assertNotIn("阿岚", str(r))

    def test_all_seven_service_dependency(self):
        for t in range(1, 8):
            self.api.corrupt = ""
            on = self.play(t, mode="cloud")
            self.api.corrupt = "none"
            miss = self.play(t, mode="cloud")
            off = self.play(t, mode="empty")
            self.assertTrue(on["evidence"], t)
            self.assertFalse(miss["evidence"], t)
            self.assertEqual(miss["answer"], off["answer"], t)
            self.assertNotEqual(on["answer"], off["answer"], t)

    def test_never_trust_bad_origin(self):
        for err in ("wrong", "other-session", "no-session", "no-id", "rewrite", "wrapper", "missing"):
            with self.subTest(err=err):
                self.api.corrupt = err
                self.assertFalse(self.play(2, mode="cloud")["evidence"])

    def test_transport_error_never_local(self):
        self.api.corrupt = "timeout"
        with self.assertRaises(TimeoutError):
            self.play(2, mode="cloud")
        self.assertTrue(self.play(2, mode="local")["evidence"])

    def test_archived_only_no_user_text(self):
        self.play(2, "remember", value="我喜欢独特的七彩板书")
        result = self.play(2, mode="cloud", question="今天学什么，附加私人问题")
        self.assertNotIn("个人标记", str(result))
        self.assertNotIn("七彩板书", str(result))
        self.assertNotIn("附加私人问题", str(self.api.requests))
        self.assertNotIn("七彩板书", str(self.api.requests))
        self.assertNotIn("add", [a[0] for a in self.api.requests])

    def test_cloud_interactive_dependent_actions(self):
        for t, role, cmd, kwargs, check in [
            (1, "", "失约", {}, "留港修船"),
            (4, "林舟", "resolve", {"choice": "S-indoors"}, "已裁决"),
            (6, "", "grade", {"value": "1,5"}, "常数因子"),
            (7, "产品", "resolve", {"choice": "S-type"}, "大字优先"),
        ]:
            self.assertIn(check, str(self.play(t, cmd, mode="cloud", role=role, **kwargs)))
            self.api.corrupt = "none"
            self.assertEqual(self.play(t, mode="cloud", role=role)["evidence"], [])
            self.api.corrupt = ""

    def test_removed_cloud_fact_stays_unavailable(self):
        ref = self.m.profile(*USER, **AUTH)["偏好"]["ref"]
        self.play(5, "forget", slot="偏好", ref=ref, mode="cloud")
        self.assertNotIn("先独立试一次", str(self.play(2, mode="cloud")))
        self.assertNotIn("先独立试一次", str(self.play(2)))

    def test_live_trial_consent_and_reopen(self):
        lesson = LiveLesson(self.root, self.api)
        v = lesson.version
        for goal, allowed in [("自定义内容", True), ("平面向量", False)]:
            with self.assertRaises(PermissionError):
                lesson.run(dict(action="write", goal=goal, consent=allowed, version=v))
        self.assertEqual(self.api.requests, [])
        lesson.run(dict(action="write", goal="平面向量", version=v, consent=True))
        with self.assertRaises(ValueError):
            lesson.run(dict(action="write", goal="平面向量", version=v, consent=True))
        r = lesson.run(dict(action="read", version=lesson.version))
        self.assertIn("平面向量", r["answer"])
        self.assertEqual((r["hits"], r["empty_hits"]), (1, 0))
        self.assertEqual(lesson.run(dict(action="erase", version=lesson.version))["hits"], 0)
        self.assertNotIn("平面向量", str(self.play(2)))

    def test_status_confirmed_not_repolled(self):
        ref = self.m.profile(*USER, **AUTH)["目标"]["ref"]
        self.m.publish(*USER, ref, remote=self.api, consent=True, **AUTH)
        for _ in range(2):
            m = T2Memory(self.m.path)
            self.assertTrue(m.recall(*USER, "今天学什么", remote=self.api, **AUTH)["hits"])
        self.assertEqual(sum(r.startswith("add/status/") for r, _ in self.api.requests), 1)
        payload = self.api.requests[0][1]
        self.assertEqual(payload["messages"][0]["timestamp"], -1)
        self.assertEqual(payload["mode"], "default")
