"""Round 31–40 commitments. All test inputs are synthetic and stay local."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

from showcase import Showcase
from test_thirty import Thirty


class Round31(Thirty):
    def test_two_remembered_fragments(self):
        ref=self.add('海神旧站','青鲸绕过高塔，在桥边等待。')
        r=self.find('鲸 塔')
        self.assertEqual([x["ref"] for x in r["evidence"]],[ref])
        self.assertEqual(r["guide"][0]["basis"],"散字相近")
        self.assertEqual(set(r["guide"][0]["matches"]),{'鲸','塔'})
        self.assertIn('待核对',r["warning"])

    def test_reversed_words_require_nearness(self):
        self.add('远景设计','星图里亮起灯塔。'+'等了许多天。'*4+'青鲸出现了。')
        ref=self.add('近景设计','彩塔旁边停着青鲸。')
        self.assertEqual([r['ref'] for r in self.find('鲸 塔')['evidence']],[ref])

    def test_no_guess_from_one_symbol(self):
        self.add('旧诗','鲸鱼搁浅')
        for q in ('鲸','鲸 鲸','鲸 的'):
            with self.subTest(q=q),self.assertRaises(ValueError):self.find(q)
        self.assertFalse(self.find('鲸 桥')['evidence'])

    def test_filter_before_fallback(self):
        self.add('海神旧站','蓝鲸和白塔在同一个镜头里。','群聊',days=2)
        self.add('海神新站','灰鲸在白塔。','日记')
        self.assertEqual(len(self.find('鲸 塔','今天','日记')['evidence']),1)
        self.assertFalse(self.find('鲸 塔 -灰鲸','今天')['evidence'])
        self.assertFalse(self.find('鲸 塔 @苏玲')['evidence'])
        self.assertFalse(self.find('“鲸塔”')['evidence'])

    def test_exact_then_scattered(self):
        a=self.add('旧台','青鲸塔外有一封信。','笔记',days=2)
        b=self.add('新台','鲸和塔。')
        r=self.find('鲸塔')
        self.assertEqual([x["ref"] for x in r["evidence"]],[a,b])
        self.assertEqual([x["basis"] for x in r["guide"]],['连续匹配','散字相近'])

    def test_no_cross_line_join(self):
        self.add('冷雨','芸香在石板一角。')
        self.add('冷雨','白鹭留宿。')
        self.assertFalse(self.find('芸 鹭')['evidence'])

    def test_masked_fragment_vanishes(self):
        ref=self.add('边际','璧山有一棵橘树。')
        r=self.find('璧 橘',action='compare')
        self.assertEqual(r['comparison']['without_hits'],0)
        self.assertTrue(r['comparison']['task_changed'])
        self.assertNotIn(ref,self.find('璧 橘',action='lens',ref=ref)['lens']['remaining'])
        self.call(2,'remember',value='请别再提橘树')
        self.assertFalse(self.find('璧 橘')['evidence'])

    def test_strict_phrase_does_not_treat_fragments_as_proof(self):
        self.add('橘子桥','橘子生长在桥畔。')
        self.assertFalse(self.find('“橘桥”')['evidence'])
        r=self.find('橘子 雪岭')
        self.assertEqual(r['guide'][0]['basis'],'部分线索')
        self.assertEqual(r['guide'][0]['unmatched'],['雪岭'])


class Round32(Thirty):
    sample=("正文\t作者代号\t项目名称\t时间\t发言人\n"
            "\"决定调换指示牌。\n保留白色。\"\t舟一\t木桥记录\t昨天 08:07\t乔安\n"
            "决定换成蓝色。\t舟二\t木桥记录\t昨天 08:08\t乔安\n"
            "已完成线缆检查。\t舟一\t木桥记录\t今天 09:00\t乔安\n"
            "试灯时雨停了。\t南三\t盐田日志\t今天 10:15\t小乔")
    def save(self,value=None):
        return self.call(3,"commit_file",format="csv",value=self.sample if value is None else value,consent=True)
    def labels(self):
        return self.call(3,question="核对署名")["signatures"]
    def pick(self,keys,**opts):
        return self.call(3,question="核对署名|"+",".join(keys),**opts)
    def test_exported_table(self):
        d=self.call(3,"preview_file",format="csv",value=self.sample)
        self.assertEqual(d["count"],4)
        self.assertEqual(d["rows"][0]["day"],str(self.day-timedelta(days=1)))
        m=d["rows"][0]["extra"]
        self.assertEqual((m["line"],m["end"],m["clock"],m["tag"]),(2,3,"08:07","舟一"))
        self.assertEqual(d["rows"][0]["content"],"决定调换指示牌。 保留白色。")
        self.assertNotIn("木桥记录",self.call(3)["topics"])

    def test_same_display_name_two_speakers(self):
        self.save()
        catalog={s["tag"]:s for s in self.labels() if s["speaker"]=="乔安"}
        self.assertEqual(sorted(catalog),["舟一","舟二"])
        self.assertEqual(catalog['舟一']["count"],2)
        d=self.pick([catalog['舟一']['key']])
        self.assertEqual(len(d["evidence"]),2)
        self.assertNotIn("决定换成蓝色",str(d))
        self.assertIn("未确认",d["warning"])

    def test_new_alias_only_in_this_question(self):
        self.save()
        keys=[s["key"] for s in self.labels() if s["tag"] in ("舟一","南三")]
        r=self.pick(keys,action="compare")
        self.assertEqual(r["matched_topics"],2)
        self.assertTrue(r["comparison"]["task_changed"])
        self.assertEqual(r["comparison"]["without_hits"],0)
        self.assertEqual({s['extra']['speaker'] for s in r['evidence']},{"乔安","小乔"})
        self.assertEqual(self.call(3,question="核对署名")["picked"],[])
        self.assertNotIn('试灯时雨停了',str(self.call(3,question='跨项目查乔安说过什么')))

    def test_unavailable_anchor_does_not_retarget(self):
        self.save()
        key=next(s["key"] for s in self.labels() if s["tag"]=="舟一")
        row=self.pick([key])
        self.assertTrue(row["evidence"])
        self.call(3,"erase",ref=key)
        stale=self.pick([key])
        self.assertFalse(stale["evidence"])
        self.assertIn('重新选择',stale['answer'])
        self.assertFalse(self.pick([key],mode="empty")["signatures"])

    def test_distinct_authors_even_when_quotes_match(self):
        table="日期,项目,作者,代号,原文\n今天,海盐工程,蓝昕,甲,今晚不开工。\n今天,海盐工程,蓝昕,乙,今晚不开工。"
        self.save(table)
        self.save(table)
        records=self.app.store.read("小满","海盐工程",self.day)
        self.assertEqual({r['extra']['tag'] for r in records},{'甲','乙'})
        self.assertEqual(len(records),2)

    def test_unknown_or_duplicate_header_atomic(self):
        for bad in (self.sample.replace('时间','电话'),self.sample.replace('作者代号','作者'),
                    self.sample.replace('南三','13800000000'),self.sample.replace('09:00','26:01')):
            with self.assertRaises(ValueError):self.save(bad)
        self.assertNotIn('木桥记录',self.call(3)['topics'])

    def test_multiple_clocked_quotes_can_be_traced(self):
        self.save("日期,项目,作者,原文\n今天 09:02,候鸟观察,蓝昕,灯亮了。\n今天 09:16,候鸟观察,蓝昕,灯亮了。")
        label=next(s for s in self.labels() if s['topic']=='候鸟观察')
        self.assertEqual([r["extra"]["clock"] for r in self.pick([label["key"]])['evidence']],["09:16","09:02"])

    def test_removed_topics_not_in_speaker_menu(self):
        self.save()
        self.call(2,'remember',value='请别再提盐田日志')
        self.assertFalse(any(s["speaker"]=="小乔" for s in self.labels()))
        self.assertFalse(self.call(3,question='核对署名',mode='empty')['signatures'])


class ClubCase(Thirty):
    def host(self,act='show',**params):
        return self.call(4,act,role="林舟",**params)
    def settle(self,which='S-indoors'):
        return self.host('resolve',choice=which)
    def ask(self,text,role="新成员",action='show',**params):
        return self.call(4,action,role=role,question=text,**params)
    def submit(self,quote):
        d=self.call(4,'clip_submit',role='阿岚',value='今天 10:22 乔安: '+quote,choice='1',consent=True)
        return d['drafts'][-1]['ref']
    def past(self,days=1096,where='北区旧馆',source='三年前的会议记录'):
        return self.host('archive_case',due=str(self.day-timedelta(days=days)),source=source,
                         value=where,person='闻溪',reason='老楼当年处于停电检修期',consent=True)

class Round33(ClubCase):
    def test_unresolved_means_two_proposals(self):
        d=self.ask('今年场地谁定的？')
        v=d["inquiry"]
        self.assertEqual(v["state"],"分歧")
        self.assertEqual(set(v["refs"]),{"S-indoors","S-outdoors"})
        self.assertIn("未裁决",d["answer"])
    def test_resolved_answer_cites_current_not_supplement(self):
        d=self.settle()
        self.past()
        q=self.ask("为什么选报告厅，是谁决定的？")
        v=q["inquiry"]
        decision=next(x for x in d["evidence"] if x["kind"]=="裁决")
        self.assertEqual(v["refs"],[decision['ref'],"S-indoors"])
        for term in ('林舟',decision["day"],'雨天','报告厅'):self.assertIn(term,q["answer"])
        self.assertNotIn("停电",q["answer"])
        self.assertEqual(q["handbook"],self.ask("")["handbook"])
    def test_parallel_year_and_date_resolution(self):
        self.past()
        d=self.past(where='南区礼堂',source='值班簿第八页')
        archive=d['precedents']
        v=self.ask("三年前谁决定的")["inquiry"]
        self.assertEqual(v["state"],"多份记录")
        self.assertEqual(set(v["refs"]),{a["ref"] for a in archive})
        self.assertIn("南区礼堂",v["text"])
        self.assertIn("北区旧馆",v["text"])
        self.host("remove_archive",ref=archive[-1]["ref"],consent=True)
        item=self.ask('三年前的决议是什么')["inquiry"]
        self.assertEqual(len(item["refs"]),1)
        self.assertNotIn(archive[-1]['decision'],item["text"])
    def test_wrong_year_never_falls_through(self):
        self.settle()
        self.past()
        v=self.ask(f"{self.day.year-1}年在哪办的？")["inquiry"]
        self.assertEqual(v["refs"],[])
        self.assertNotIn("报告厅",v["text"])
        self.assertNotIn("北区旧馆",v["text"])
    def test_denied_reader_and_empty(self):
        self.settle()
        self.past()
        for d in (self.ask("三年前谁决定的","访客"),self.ask("三年前谁决定的",mode="empty")):
            self.assertNotIn("闻溪",str(d))
            self.assertEqual(d["inquiry"]["refs"],[])
        pair=self.ask("三年前谁决定的",action="compare")
        self.assertIn("追问出处",pair["comparison"]["changes"])
    def test_my_work_uses_latest_responsible_person(self):
        self.settle()
        w=self.host("assign",person="新成员",value="清点扩音器",due=str(self.day))['assignments'][0]
        self.assertIn('清点扩音器',self.ask("我要接手什么？")["inquiry"]["text"])
        self.host('delegate',ref=w['ref'],person="阿岚",reason="现场换班")
        self.assertNotIn('清点扩音器',self.ask("我要接手什么？")["answer"])
        self.assertIn('清点扩音器',self.ask("我要接手什么？","阿岚")["answer"])
    def test_conflicting_quote_blocked_even_for_host(self):
        self.settle()
        ref=self.submit("决定本届迎新场地改为露天广场。")
        d=self.host()
        self.assertIn(ref,d['conflicting_clips'])
        with self.assertRaisesRegex(ValueError,'场地'):self.host('clip_approve',ref=ref)
        self.assertNotIn('改为露天广场',self.ask("在哪里办")["handbook"])
        self.assertNotIn('改为露天广场',str(self.host("pair_preview")))
        self.host('clip_reject',ref=ref)
        self.assertEqual(self.host()['drafts'],[])
    def test_nonvenue_quote_and_false_premise(self):
        self.settle()
        ref=self.submit("决定安排侧门分流。")
        self.host('clip_approve',ref=ref)
        v=self.ask('不是在广场吗？')["inquiry"]
        self.assertIn("图书馆报告厅",v['text'])
        self.assertNotIn(ref,v['refs'])
        self.assertEqual(self.ask("听说谁挂科了")["inquiry"]["refs"],[])


class Round34(ClubCase):
    def setUp(self):
        super().setUp()
        self.other=Showcase(self.root/'receiver')
        self.settle()
        self.host("assign",value="只给后台看排班",person="阿岚",due=str(self.day))
        self.host("assign",value="清点绿旗",person="新成员",due=str(self.day))
    def member(self,action,**kw):
        return self.other.run(dict(track=4,role="新成员",action=action,**kw))
    def begin(self):
        self.code=self.member('pair_start')["code"]
        self.invite=self.host("pair_reserve",value=self.code,consent=True)["invite"]
        self.request=self.member("pair_request",value=self.invite)["request"]
    def release(self):
        return self.host('pair_release',value=self.request,consent=True)['sealed']
    def test_no_card_before_release(self):
        self.begin()
        from club_bridge import read
        offer=read(self.code,self.invite,'HS2-offer')
        self.assertEqual(set(offer),{"type","ref","until"})
        self.assertNotIn("清点绿旗",str(offer))
        self.assertNotIn("card",self.member("show"))
        with self.assertRaises(ValueError):self.member('pair_open',value=self.invite)
        with self.assertRaises(ValueError):self.member("pair_ack",consent=True)
    def test_reapproval_consumes_each_step(self):
        self.begin()
        item=self.release()
        with self.assertRaises(ValueError):self.release()
        out=self.member("pair_receive",value=item)
        self.assertEqual([t["name"] for t in out["card"]["tasks"]],["清点绿旗"])
        self.assertNotIn("后台",str(out))
        with self.assertRaises(ValueError):self.member("pair_receive",value=item)
        receipt=self.member("pair_ack",consent=True)["ack"]
        self.assertTrue(self.host("pair_verify",value=receipt)["verified"])
        self.assertTrue(self.host()["signoff"])
        self.settle("S-outdoors")
        self.assertFalse(self.host().get("signoff"))
    def test_cancellation_at_sender_stops_request(self):
        self.begin()
        self.host("pair_void")
        with self.assertRaises(ValueError):self.release()
    def test_revoked_note_blocks_entire_pending_delivery(self):
        ref=self.submit("决定把迎新指南放在桌角。")
        self.host('clip_approve',ref=ref)
        self.begin()
        self.call(4,'clip_revoke',role='阿岚',ref=ref)
        with self.assertRaises(ValueError):self.release()
        self.begin()
        self.assertNotIn('桌角',str(self.member("pair_receive",value=self.release())))
    def test_expiry_and_need_for_consent(self):
        self.begin()
        with self.assertRaises(PermissionError):self.host("pair_release",value=self.request)
        item=self.release()
        from time import time
        with patch("club_bridge.now",return_value=time()+125):
            with self.assertRaises(ValueError):self.member("pair_receive",value=item)
    def test_no_cross_envelopes(self):
        self.begin()
        earlier=self.request
        self.begin()
        with self.assertRaises(ValueError):self.host('pair_release',value=earlier,consent=True)
        with self.assertRaises(PermissionError):
            self.call(4,'pair_release',role="访客",value=self.request,consent=True)
        self.assertTrue(self.member("pair_receive",value=self.release())["card"])
    def test_receiver_cancellation(self):
        self.begin()
        self.member('pair_cancel')
        item=self.release()
        with self.assertRaises(ValueError):self.member("pair_receive",value=item)
    def test_no_stale_reservation_after_revoke_in_locked_room(self):
        from demo_server import Server
        room=self.root/'room'
        room.mkdir()
        with Server(room,meeting=True) as server:
            host=server.execute("/seat",{"action":"join","ticket":server.meeting.host_ticket})["token"]
            def do(action,**kw):
                return server.execute("/demo",dict(track=4,action=action,version=server.demo.version,**kw),host)
            do("resolve",choice="S-indoors")
            code=self.member("pair_start")["code"]
            invitation=do('pair_reserve',value=code,consent=True)["invite"]
            request=self.member('pair_request',value=invitation)["request"]
            server.execute("/seat",dict(action="revoke",person="新成员"),host)
            with self.assertRaises(ValueError):do('pair_release',value=request,consent=True)


class Round35(Thirty):
    def frac(self,act="show",**kw):
        return self.call(6,act,question="分数阶梯",**kw)
    def preview(self,**kw):
        key=self.frac()['fraction']['task']['id']
        return self.frac("frac_rank",**(dict(question_id=key,choice='example')|kw))
    def save(self,good,**extra):
        from math import lcm
        from fractions import Fraction
        t=self.frac()["fraction"]["task"]
        a,b,c,d=t["coeff"]
        m=lcm(b,d)
        return self.frac("frac_save",question_id=t["id"],base=str(m),left=str(a*m//b+(not good)),
                         right=str(c*m//d),total=str(Fraction(a,b)-Fraction(c,d)),consent=True,**extra)
    def test_unknown_not_a_failure(self):
        d=self.preview()
        self.assertEqual(d["used"],0)
        self.assertTrue(d["synthetic"])
        self.assertFalse(d["personalized"])
        self.assertTrue(all(x["shift"]==0 for x in d["options"]))
        self.assertFalse(self.frac()['fraction']['picked'])
    def test_prior_requires_express_choice(self):
        self.save(False)
        d=self.preview()
        self.assertEqual(d["used"],1)
        self.assertTrue(d["personalized"])
        self.assertTrue(any(v["shift"]>0 for v in d["options"]))
        self.assertEqual(self.frac()['fraction']['attempts'],1)
        t=self.frac()['fraction']['task']
        preferred=d["options"][0]
        chosen=self.frac("frac_pick",value=preferred["label"],question_id=t["id"],consent=True)
        self.assertEqual(chosen["fraction"]["task"]["index"],preferred["index"])
        self.assertEqual(chosen["fraction"]["attempts"],1)
        self.call(5,'erase',ref=chosen['evidence'][-1]['ref'])
        self.assertFalse(self.frac()['fraction']['picked'])
    def test_incorrect_with_hint_does_not_become_independent(self):
        t=self.frac()['fraction']['task']
        self.frac("frac_hint",question_id=t['id'],consent=True)
        self.save(False)
        self.assertEqual(self.frac()['fraction']['usable'],0)
        self.assertEqual(self.preview()['used'],0)
    def test_no_history_when_recalled_source_erased(self):
        r=self.save(False)
        self.assertEqual(self.preview()['used'],1)
        self.call(5,'erase',ref=r['evidence'][-1]['ref'])
        self.assertEqual(self.preview()['used'],0)
    def test_invalid_reference_rejected_without_writes(self):
        v=self.app.version
        for raw in ('[]','[{"student":"A","answers":[true]}]','{"n":3}','{}'):
            with self.assertRaises(ValueError):self.preview(choice="aggregate",value=raw)
        self.assertEqual(self.app.version,v)
        demo=self.preview()
        self.assertEqual(len(demo['options']),4)
    def test_only_same_anonymous_exercise_bank_is_allowed(self):
        import cohort_order as m
        payload=m.example()
        data=json.dumps(payload)
        d=self.preview(value=data,choice="aggregate")
        self.assertNotIn('both',d)
        self.assertNotIn('mistakes',d)
        for patchdata in [dict(bank='other'),dict(size=9),dict(user_id='x'),dict(mistakes=[1])]:
            with self.assertRaises(ValueError):self.preview(value=json.dumps(payload|patchdata),choice="aggregate")
        payload["both"][1][0]=payload["size"]+1
        with self.assertRaises(ValueError):self.preview(value=json.dumps(payload),choice="aggregate")
    def test_conditional_signal_crosses_difficulty(self):
        from cohort_order import Reference
        counts=Reference(100,[50,50,50],[[50,40,10],[40,50,12],[10,12,50]])
        self.assertEqual(counts.estimate(0,{}),.5)
        self.assertGreater(counts.estimate(1,{0:1}),counts.estimate(2,{0:1}))
        self.assertLess(counts.estimate(1,{0:0}),counts.estimate(2,{0:0}))
        with self.assertRaises(ValueError):counts.estimate(0,{0:1})
    def test_volatile_and_scoped(self):
        self.preview()
        self.assertFalse(list(self.root.glob("**/*cohort*")))
        with self.assertRaises((PermissionError,ValueError)):self.preview(mode='empty')
        with self.assertRaises(ValueError):self.preview(question_id="stale")
        orig=self.frac()["fraction"]["task"]
        self.frac('frac_check',question_id=orig['id'],base="12",left="1",right="2",total="7/12")
        with self.assertRaises(ValueError):self.preview()
        self.assertFalse(self.frac()["fraction"]["options"])
    def test_two_trajectories_different_advice(self):
        self.save(True)
        a=self.preview()
        self.app=Showcase(self.root/"independent")
        self.save(False)
        b=self.preview()
        self.assertNotEqual([v["shift"] for v in a["options"]],[v["shift"] for v in b["options"]])


class Round36(Thirty):
    frac=Round35.frac
    save=Round35.save
    def today(self,n):
        return patch("fraction_lab.wall_day",return_value=date(2026,1,30)+timedelta(days=n))
    def invite(self):
        return self.frac()["fraction"].get("delay")
    def reserve(self,n="3",cause="等值改写"):
        with self.today(0):
            self.save(False,cause=cause)
            s=self.invite()
            self.assertTrue(s,"需要真实错误后的自选隔日练习")
            self.assertEqual(s["status"],"可预约")
            return self.frac("frac_book",question_id=s["id"],value=n,reason=s["options"][0],
                             consent=True)["fraction"]["delay"]
    def submit(self,r,text="8",**kwargs):
        return self.frac("frac_return",**(dict(question_id=r["id"],value=text,consent=True)|kwargs))
    def test_unassisted_success_not_a_new_diagnosis(self):
        self.save(True)
        self.assertIsNone(self.invite())
        self.save(False,cause="还不确定")
        self.assertIsNone(self.invite())
    def test_optional_label_only(self):
        self.save(False)
        s=self.invite()
        self.assertIsNotNone(s)
        for k in [dict(consent=False),dict(reason="不应该保存一整段私密自述"),dict(value="2"),
                  dict(value="-1"),dict(question_id='other')]:
            req=dict(question_id=s['id'],consent=True,value='7',reason=s["options"][0])
            with self.assertRaises((PermissionError,ValueError)):self.frac("frac_book",**(req|k))
        self.assertFalse([r for r in self.app.store.private_rows('小满') if r["kind"]=="隔日预约"])
    def test_calendar_after_restart_does_not_give_answer(self):
        r=self.reserve()
        self.assertEqual((r["due"],r["status"]),("2026-02-02","等待"))
        self.assertNotIn("exercise",r)
        self.app.resume()
        with self.today(2):
            self.assertEqual(self.invite(),r)
            with self.assertRaises(ValueError):self.submit(r)
        with self.today(3):
            task=self.invite()
            self.assertEqual(task['status'],'到期')
            self.assertIn("2/5",task['exercise'])
            self.assertNotIn("solution",task)
            self.assertNotIn("answer",task)
            m=self.call(6,question='我的学习月历')['learning']
            self.assertEqual(m["fraction_due"],"2026-02-02")
            self.assertTrue(m["fraction_ready"])
            self.assertNotIn("reason",m)
    def test_pending_keeps_first_error_even_with_new_practice(self):
        r=self.reserve('1')
        with self.today(0):
            self.save(False,cause="分子相减")
            self.assertEqual(self.invite()['id'],r['id'])
            self.assertEqual(self.invite()['cause'],'等值改写')
            with self.assertRaises(ValueError):self.frac("frac_book",question_id=r['id'],value="1",reason=r["reason"],consent=True)
        with self.today(1):
            self.assertEqual(self.invite()["cause"],"等值改写")
    def test_first_attempt_only_and_rebook(self):
        r=self.reserve()
        with self.today(3):
            for raw in ("","0/0","abc","8.0","5/2"):
                with self.assertRaises(ValueError):self.submit(r,raw)
            with self.assertRaises(PermissionError):self.submit(r,consent=False)
            done=self.submit(r)["fraction"]["delay"]
            self.assertTrue(done["passed"])
            self.assertIn("8",done["solution"])
            with self.assertRaises(ValueError):self.submit(r,"7")
            self.assertEqual(done["suggestion"],"7")
            second=self.frac("frac_book",question_id=done["id"],value="7",reason=done["reason"],consent=True)
            self.assertEqual(second["fraction"]["delay"]["due"],"2026-02-09")
        with self.today(10):
            self.assertNotIn('2/5',self.invite()['exercise'])
    def test_no_answer_saved_or_shared(self):
        r=self.reserve()
        with self.today(7):
            d=self.submit(r,"12751")["fraction"]["delay"]
            self.assertFalse(d['passed'])
            self.assertEqual(d['suggestion'],'1')
            self.assertNotIn("12751",json.dumps(self.app.store.private_rows("小满"),ensure_ascii=False))
            with patch("step_tutor.today",return_value=date(2026,2,6)):
                public=self.call(6,"share_learning",question="我的学习月历",consent=True)["summary"]
                self.assertEqual(set(public),{'confirmed','independent','assisted','revised','retry'})
                self.assertEqual(public['confirmed'],1)
    def test_disappear_with_source_not_only_card(self):
        r=self.reserve()
        with self.today(3):
            self.submit(r)
            active=self.frac()
            root=next(x for x in active['evidence'] if x['kind']=='分数复盘')
            self.assertIn('隔日首答',[x["kind"] for x in active["evidence"]])
            self.assertNotIn('fraction',self.frac(mode="empty"))
            self.call(5,"erase",ref=root['ref'])
            self.assertIsNone(self.invite())
            self.assertFalse([e for e in self.app.store.private_rows("小满") if e["kind"].startswith('隔日')])
    def test_each_cause_has_its_own_inverse_task(self):
        questions=set()
        for i,cause in enumerate(("选公分母","等值改写","分子相减","约成最简")):
            self.app=Showcase(self.root/("kind"+str(i)))
            r=self.reserve("1",cause)
            with self.today(2):
                task=self.invite()
                self.assertEqual(task["cause"],cause)
                self.assertIn("□",task["exercise"])
                questions.add(task["exercise"])
                if i==3:
                    with self.assertRaises(ValueError):self.submit(r,"2/0")
        self.assertEqual(len(questions),4)
    def test_memory_lens_drops_pending_plan(self):
        r=self.reserve()
        with self.today(1):
            lens=self.frac("lens",ref=r["id"])["lens"]
            self.assertTrue(lens["action_changed"])
            self.assertEqual(self.invite()["id"],r["id"])


class Round37(Thirty):
    def open(self,repair=False,assist=False,watch=False):
        if watch:self.call(1,'shore')
        for move in ('letter','兑现' if watch else '失约','continue','assist' if assist else 'post',
                     'report_yes' if repair or watch and not assist else 'report_no','dawn'):
            r=self.call(1,move)
        if repair:r=self.call(1,'apologize')
        return r
    def reply(self,r,choice,**kwargs):
        return self.call(1,"fog_reply",**(dict(value=choice,question_id=r['fog']['parent'],consent=True)|kwargs))
    def test_recall_makes_the_first_move(self):
        r=self.open()
        a=r['fog']['offer']
        self.assertEqual(a['signal'],'鸣铃')
        self.assertIn('搁浅',a['why'])
        self.assertGreaterEqual(len(a['refs']),2)
        self.assertTrue(set(a['refs'])<=set(e['ref'] for e in r['evidence']))
        self.assertIn(a["request"],r["answer"])
        self.assertNotIn('雾夜约定',[e['kind'] for e in r['evidence']])
        self.assertEqual(self.call(1)['version'],r["version"])
    def test_consequence_of_repair_and_of_watch(self):
        a=self.open(True)['fog']['offer']
        self.assertIn("更正",a['why'])
        self.assertEqual(a['signal'],'守灯')
        self.app=Showcase(self.root/'watch')
        b=self.open(watch=True)['fog']['offer']
        self.assertIn("灯语",b['why'])
        self.assertEqual(b['signal'],'守灯')
        self.assertNotEqual(a['why'],b['why'])
    def test_exchange_jobs_changes_partnership_and_route(self):
        r=self.open()
        joint=self.reply(r,'换班')
        self.assertEqual(joint['fog']['pledge'],'守灯')
        self.assertEqual(joint['fog']['partner'],'鸣铃')
        self.app.resume()
        end=self.call(1,"fog_light")
        self.assertEqual(end['fog']['route'],'领航')
        self.assertIn('鸣铃',end['fog']['line'])
        self.assertIn('换班',self.call(2,question="还记得雾夜吗")['answer'])
    def test_decline_is_respected_and_revocable(self):
        r=self.open(assist=True)
        rest=self.reply(r,"休息")
        self.assertEqual(rest["fog"]["stage"],"rest")
        self.assertNotIn("pledge",rest["fog"])
        self.assertFalse(any(e['kind']=="雾夜约定" for e in rest['evidence']))
        self.assertIn("休息",self.call(2,question="还记得雾夜吗")["answer"])
        with self.assertRaises(ValueError):self.call(1,'fog_bell')
        with self.assertRaises(ValueError):self.reply(r,'照约')
        self.assertTrue(self.call(1,"lens",ref=rest["fog"]["ref"])["lens"]["action_changed"])
        self.call(1,"erase",ref=rest["fog"]["ref"])
        self.assertEqual(self.call(1)["fog"]["offer"],r["fog"]["offer"])
    def test_parallel_live_preview_no_memory_writes(self):
        r=self.open(True)
        matrix=r["fog"]["rehearsal"]
        self.assertEqual(len(matrix),4)
        row=next(p for p in matrix if p['reply']=='照约' and p["deed"]=='守灯')
        self.assertEqual(row['route'],'并肩值守')
        self.assertFalse(any(e['kind'].startswith("雾夜") for e in self.call(5)['events']))
        self.reply(r,"照约")
        end=self.call(1,'fog_light')
        self.assertEqual(end["fog"]["line"],row["line"])
        self.assertEqual(end["fog"]["partner"],row["partner"])
    def test_accept_requires_the_offer_and_current_ref(self):
        r=self.open()
        with self.assertRaises(PermissionError):self.reply(r,"照约",consent=False)
        with self.assertRaises(ValueError):self.reply(r,'也许吧')
        with self.assertRaises(ValueError):self.reply(r,'照约',question_id='stale')
        self.reply(r,"照约")
        with self.assertRaises(ValueError):self.reply(r,"换班")
        self.assertEqual(self.call(1,'fog_light')['fog']['route'],'重新约定')
    def test_spoken_accept_or_refusal_needs_clear_own_intention(self):
        r=self.open(True)
        for text in ['她说好，就这么办','照你说的？','不换班','我本想守灯，可我不干了','我先歇歇吧，明晚再说','“我愿意换班”','如果他不来我就鸣铃']:
            with self.assertRaises(ValueError):self.call(1,'fog_promise',value=text,consent=True)
        v=self.call(1,"fog_promise",value="那就按你说的来吧。",consent=True)
        self.assertEqual(v['fog']['pledge'],'守灯')
        self.assertNotIn('那就按你说的来吧',str(self.app.store.private_rows('小满')))
    def test_no_invitation_without_witnesses(self):
        r=self.open(True)
        self.assertIn('offer',r['fog'])
        self.reply(r,"照约")
        self.call(1,"fog_light")
        self.call(1,"erase",ref=r["expedition"]["ref"])
        self.assertNotIn("fog",self.call(1))
        self.assertNotIn("fog",self.call(1,mode="empty"))
        self.assertFalse(any(e['kind'].startswith("雾夜") for e in self.app.store.private_rows('小满')))
    def test_exchange_fades_on_the_vow_deadline(self):
        r=self.open()
        self.reply(r,"换班")
        self.app.today+=timedelta(days=6)
        self.assertEqual(self.call(1)["fog"]['partner'],'鸣铃')
        self.app.today+=timedelta(days=1)
        self.assertNotIn("fog",self.call(1))
        self.assertNotIn("换班",self.call(2,question="还记得雾夜吗")["answer"])


class Round38(Thirty):
    def pick(self,slot):
        return next(r for r in self.app.entries() if r['slot']==slot)
    def probes(self):
        return [dict(track=2,question='我的目标还是什么，先练哪一题'),dict(track=2,question='我叫什么名字'),
                dict(track=6,question='按我的习惯练习')]
    def test_skip_names_and_style_on_every_projection(self):
        base=self.call(2,question='今天学什么')
        self.assertTrue({'称呼','偏好','目标'}<=set(x['kind'] for x in base['evidence']))
        q='今天学什么，这次别叫我名字，这次别用我的偏好'
        r=self.call(2,question=q)
        self.assertEqual(r['this_time'],['称呼','偏好'])
        self.assertEqual(r['version'],base['version'])
        self.assertIn("换元积分",r["answer"])
        for snap in [r,*r['snapshots']]:
            self.assertNotIn('小满',snap['answer'])
            self.assertFalse({'称呼','偏好'}&set(e['kind'] for e in snap['evidence']))
        self.assertEqual(self.call(2,question="今天学什么")['answer'],base['answer'])
    def test_skip_goal_mutes_lesson_and_exam_not_permission_boundary(self):
        import study_return
        goal=self.pick('目标')
        exam=str(study_return.today()+timedelta(days=1))
        self.call(2,'schedule',ref=goal['ref'],value=exam,consent=True,question='我回来了')
        r=self.call(2,question='这回答复先别提目标，我回来了')
        self.assertNotIn('appointment',r)
        self.assertNotIn('next_lesson',r)
        self.assertIn('appointment',self.call(2,question='我回来了'))
        self.call(5,'save',slot='边界',ref='',value='换元积分')
        r=self.call(2,question='今天学什么，这次别用边界')
        self.assertNotIn("换元积分",r['answer'])
        self.assertNotIn('边界',r.get('this_time',[]))
    def test_unasked_or_quoted_does_not_change_long_term_record(self):
        before=self.app.entries()
        for query in ['他问这次别用偏好是什么意思','「这次别用称呼」，今天学什么','今天学什么，这次别用称呼吗？']:
            self.assertFalse(self.call(2,question=query).get('this_time'))
        self.assertEqual(before,self.app.entries())
    def test_preview_uses_arbitrary_questions_and_does_not_change_sources(self):
        goal=self.pick("目标")
        v=self.app.version
        choices=self.probes()
        audit=self.call(5,"question_trial",ref=goal['ref'],items=choices)
        self.assertEqual(v,audit['version'])
        self.assertEqual(self.pick("目标"),goal)
        a,b,c=audit['trials']
        self.assertTrue(a['answer_changed'])
        self.assertIn(goal['value'],a['before'])
        self.assertNotIn(goal['value'],a['without'])
        self.assertFalse(b['answer_changed'])
        self.assertNotIn('question',b)
        self.assertEqual(c['track'],6)
    def test_verified_after_reopen_no_removed_value_or_question_in_receipt(self):
        row=self.pick('目标')
        r=self.call(5,'forget',slot='目标',ref=row['ref'],items=self.probes(),consent=True)['receipt']
        self.assertEqual(len(r['custom']),3)
        self.assertTrue(all(v['matches_preview'] and v['source_absent'] for v in r['custom']))
        self.assertTrue(r['custom'][0]['answer_changed'])
        rendered=json.dumps(self.app.receipt,ensure_ascii=False)
        self.assertNotIn(row['value'],rendered)
        self.assertNotIn("先练哪一题",rendered)
        self.assertNotIn(row['ref'],str(self.app.entries()))
    def test_real_custom_note_and_unrelated_personal_question(self):
        ref=self.add("芦苇小组","紫色手电装进了帆布袋。")
        questions=[dict(track=3,question="芦苇小组有什么记录"),dict(track=2,question="我叫什么")]
        r=self.call(5,'question_trial',ref=ref,items=questions)
        self.assertIn("帆布袋",r['trials'][0]['before'])
        self.assertNotIn("帆布袋",r['trials'][0]['without'])
        receipt=self.call(5,'erase',ref=ref,items=questions,consent=True)['receipt']
        self.assertEqual([x['references_changed'] for x in receipt['custom']],[True,False])
        self.assertTrue(all(x['matches_preview'] for x in receipt['custom']))
    def test_trial_guards_validate_before_mutation(self):
        g=self.pick("目标")
        for items in [[],self.probes()*2,[dict(track=4,question='谁来交接')],[dict(track=2,question='我的密码是几位')],
                      [dict(track=2,question='我回来了',action='forget')],[dict(track=2,question='')]]:
            with self.assertRaises((ValueError,PermissionError)):
                self.call(5,'forget',slot='目标',ref=g['ref'],items=items,consent=True)
        self.assertEqual(self.pick('目标')['ref'],g['ref'])
        with self.assertRaises(PermissionError):self.call(5,'forget',slot='目标',ref=g['ref'],items=self.probes())
        self.assertEqual(self.pick('目标')['ref'],g['ref'])
    def test_never_bypass_a_boundary(self):
        self.call(5,'save',slot='边界',ref='',value="换元积分")
        with self.assertRaises(PermissionError):
            self.call(5,'question_trial',ref=self.pick("边界")['ref'],items=self.probes())
        r=self.call(5,'question_trial',ref=self.pick('目标')['ref'],items=self.probes())
        self.assertNotIn('换元积分',json.dumps(r,ensure_ascii=False))
        with self.assertRaises((ValueError,PermissionError)):
            self.call(5,'question_trial',ref=self.pick('目标')['ref'],items=self.probes(),mode="empty")
    def test_contextual_privacy_gate(self):
        from privacy import screen,guard
        for raw in ['快递放鸣沙花园二期三栋四零一室','妹妹刚做完手术，在恢复中','我妈下周要去化疗',
                    '我的号码是一三八、六七八九、零一二三','把东西寄到青梅公寓五号楼二单元']:
            self.assertEqual(screen(raw)['level'],'拦截',raw)
            self.assertNotIn(raw,str(screen(raw)))
            with self.assertRaises(ValueError):guard(raw)
        for raw in ('复习住院部标识设计','分析手术机器人误差','讨论花园项目的公共路线','学习化疗药物的命名方法'):
            self.assertEqual(screen(raw)['level'],'一般',raw)
        self.assertEqual(screen('我最近和伴侣分手了')['level'],'仅本人')


class Round39(Thirty):
    def area(self,area="展厅",role="产品",action="show",**kw):
        return self.call(7,action,question='接力 · '+area,role=role,**kw)
    def rule(self,option="S-type"):
        self.call(7,"resolve",role="产品",choice=option)
    def lean(self,area="展厅",budget=18000,**kw):
        ticket=self.area(area)["network"]["ticket"]
        return self.area(area,**(dict(action="lean_relay",ref=ticket,consent=True,budget=str(budget))|kw))
    def test_worksheet_only_no_early_visibility(self):
        self.rule()
        before=self.area()
        b=before["network"]["estimate"]
        self.assertEqual([x["role"] for x in b["steps"]],["调研","产品","写作"])
        self.assertLess(b["lean"],b["plain"])
        self.assertEqual(sum(x["lean"] for x in b["steps"]),b["lean"])
        self.assertFalse(before["evidence"])
        self.assertNotIn("大字优先",str(b))
        self.assertNotIn('estimate',self.area(role='写作')['network'])
        self.assertEqual(self.area()["version"],before["version"])
    def test_exact_budget_reaches_terminal_and_preserves_refs(self):
        self.rule()
        estimate=self.area()["network"]["estimate"]
        r=self.lean(budget=estimate["lean"])
        n=r["network"]
        self.assertEqual(n["turns"],3)
        self.assertEqual(n["processes"],3)
        self.assertEqual(sum(m['input'] for m in n['runs']),estimate["lean"])
        self.assertEqual(sum(m['plain'] for m in n['runs']),estimate["plain"])
        self.assertEqual([x['role'] for x in n["runs"]],["调研","产品","写作"])
        self.assertEqual(n["runs"][1]["refetch"],0)
        self.assertTrue(n["runs"][2]["refetch"]>0)
        self.assertEqual(len(n["checks"]),3)
        self.app.resume()
        self.assertEqual(self.area()['answer'],r['answer'])
    def test_one_byte_short_resumes_only_last_worker(self):
        import relay_jobs
        self.rule()
        b=self.area()["network"]["estimate"]
        partial=self.lean(budget=b["lean"]-1)
        self.assertEqual(partial["network"]["turns"],2)
        self.assertIn("预算",partial["notice"])
        with patch('relay_jobs.dispatch',wraps=relay_jobs.dispatch) as proc:
            self.assertEqual(self.lean(budget=b["steps"][-1]["lean"])["network"]["turns"],3)
            self.assertEqual(proc.call_count,1)
            self.assertEqual(proc.call_args[0][0],'写作')
    def test_no_outsourced_decision_or_removed_warning(self):
        self.assertEqual(len(self.area()["network"]["estimate"]["steps"]),1)
        self.assertIn("分歧",self.lean()["notice"])
        self.rule()
        state=self.lean('步道')
        self.assertIn("适用",state["notice"])
        self.assertEqual(state["network"]["turns"],1)
        self.assertFalse(state["network"]["estimate"]["steps"])
        self.rule("S-audio")
        self.assertEqual(self.lean("步道")["network"]["turns"],3)
    def test_same_actual_draft_and_evidence_as_verbose(self):
        self.rule()
        brief=self.lean()
        self.area(role="调研",action="restart_agents",consent=True)
        plain=self.area(action="auto_relay",consent=True,ref=self.area()["network"]["ticket"],budget="12000")
        for k in ("answer","evidence"):self.assertEqual(brief[k],plain[k])
        self.assertEqual(brief["network"]['checks'],plain["network"]['checks'])
        self.assertLess(sum(x["input"] for x in brief["network"]["runs"]),
                        sum(x["input"] for x in plain["network"]["runs"]))
    def test_actual_short_messages_drop_unneeded_bodies(self):
        import relay_jobs
        from relay_worker import encode
        self.rule()
        captured={}
        real=relay_jobs.dispatch
        def record(role,req):
            captured[role]=encode(req).decode()
            return real(role,req)
        with patch('relay_jobs.dispatch',side_effect=record):
            r=self.lean()
        self.assertIn("大字优先",captured["调研"])
        self.assertNotIn("大字优先",captured["产品"])
        self.assertNotIn("语音优先",captured["写作"])
        self.assertIn("大字优先",captured["写作"])
        self.assertEqual(sum(len(x.encode()) for x in captured.values()),sum(x["input"] for x in r["network"]["runs"]))
    def test_repricing_or_outdated_permission_never_committed(self):
        import sqlite3
        from contextlib import closing
        self.rule()
        initial=self.area()['network']['ticket']
        self.lean()
        with closing(sqlite3.connect(self.app.store.path)) as db,db:
            a=json.loads(db.execute("SELECT runs FROM relay_jobs WHERE area='展厅'").fetchone()[0])
            a[1]["input"]-=1
            db.execute("UPDATE relay_jobs SET runs=? WHERE area='展厅'",(json.dumps(a),))
        self.assertTrue(self.area()["network"]["invalid"])
        self.rule("S-audio")
        with self.assertRaises(ValueError):self.lean(ref=initial)
        self.assertEqual(self.area()['network']['turns'],0)
    def test_mixed_modes_and_process_interruption(self):
        import relay_jobs
        self.rule()
        first=self.area()["network"]
        self.area(action="auto_relay",consent=True,ref=first["ticket"],budget=str(first["next_input"]))
        orig=relay_jobs.dispatch
        def stop(role,req):
            if role=="写作":raise RuntimeError()
            return orig(role,req)
        with patch("relay_jobs.dispatch",side_effect=stop):
            stopped=self.lean()
        self.assertEqual(stopped['network']['turns'],2)
        self.assertNotIn("plain",stopped["network"]["runs"][0])
        self.assertIn("plain",stopped["network"]["runs"][1])
        self.app.resume()
        self.assertEqual(self.lean()['network']['turns'],3)
    def test_permissions_for_selecting_new_wire_format(self):
        for args in [{"role":"调研"},{"role":"写作"},{"consent":False}]:
            with self.assertRaises(PermissionError):self.lean(**args)
        with self.assertRaises(ValueError):self.lean(budget=0)
        self.assertEqual(self.area()['network']['turns'],0)


class Round40(Thirty):
    def lab(self,t,refs,**p):
        return self.call(t,'combine',items=refs,**p)
    def test_all_subsets_visible_for_every_default(self):
        for t in range(1,8):
            base=self.call(t)
            refs=[x['ref'] for x in base['evidence']][:5]
            self.assertTrue(refs)
            lab=self.lab(t,refs)
            self.assertEqual(len(lab["trials"]),2**len(refs)-1)
            self.assertEqual(lab['version'],base['version'])
            self.assertEqual(lab['selected'],len(refs))
            self.assertTrue(lab["same_snapshot"])
            self.assertEqual(lab["role"],base["role"])
            self.assertTrue(all(x["absent"] for x in lab["trials"]))
            self.assertEqual(self.call(t)["answer"],base['answer'])
    def test_two_notes_same_fact_not_two_different_results(self):
        q='汐音项目有什么记录'
        refs=[self.add("汐音项目","控制器进仓前先打包。",src,days=i) for i,src in enumerate(("日记","纪要"))]
        lab=self.lab(3,refs,question=q)
        self.assertEqual(lab['minimal'],[[1,2]])
        self.assertEqual(lab["repeated"],[[1,2]])
        self.assertEqual([x['changed'] for x in lab['trials']],[False,False,True])
        self.assertEqual([x['sources_changed'] for x in lab['trials']],[True,True,True])
        self.assertIn("打包",self.call(3,question=q)['answer'])
    def test_current_cause_can_be_backed_by_two_substitutes(self):
        latest=self.app.store.save("private","小满","换元法","错题",self.day,"练习册",
                       "末端点忘了更新。",cause="忘记换上下限")
        lab=self.lab(6,["S-error3",latest])
        self.assertEqual(lab['minimal'],[[1,2]])
        self.assertTrue(all(not x['changed'] for x in lab['trials'][:2]))
        self.assertIn('遗漏常数因子',lab['trials'][-1]['summary'])
        self.assertTrue(lab['trials'][-1]['gained']>=1)
        self.assertIn('忘记换上下限',self.call(6)['cause'])
    def test_real_club_dependencies_not_only_text(self):
        d=self.call(4,'resolve',role="林舟",choice="S-indoors")
        dec=next(e for e in d["evidence"] if e["kind"]=="裁决")
        r=self.lab(4,["S-outdoors",dec["ref"],"S-pitfall"],role='新成员')
        self.assertEqual(len(r["trials"]),7)
        self.assertIn([1],r['minimal'])
        self.assertIn([2],r['minimal'])
        self.assertNotIn([1,2],r['minimal'])
        self.assertNotIn([3],r['minimal'])
        self.assertGreaterEqual(r["trials"][0]["lost"],2)
        self.assertTrue(r['trials'][2]['details_changed'])
        self.assertEqual(self.call(4,role="新成员")['state'],"resolved")
    def test_viewer_cannot_choose_an_out_of_scope_fact(self):
        with self.assertRaises(PermissionError):self.lab(4,["S-indoors"],role="访客")
        visitor=self.call(4,role="访客")
        r=self.lab(4,[visitor['evidence'][0]['ref']],role="访客")
        self.assertNotIn('图书馆报告厅',str(r))
        self.assertNotIn("露天广场",str(r))
        with self.assertRaises(PermissionError):self.lab(6,['S-error2'])
    def test_once_per_remote_group_and_no_local_supplement(self):
        from test_iterations import attach
        api=attach(self.app)
        a=self.lab(3,["S-chat","S-journal","S-minutes"],mode="cloud")
        self.assertEqual(len(a['trials']),7)
        self.assertEqual([m for m,_ in api.requests],['search'])
        self.assertEqual(a['retrievals'],1)
        api.corrupt='none'
        with self.assertRaises(PermissionError):self.lab(3,["S-journal"],mode="cloud")
    def test_unsupported_requests_are_atomic(self):
        v=self.app.version
        for items in ([],{},['S-chat','S-chat'],[23],['S-chat']*6,['']): 
            with self.assertRaises(ValueError):self.lab(3,items)
        with self.assertRaises(PermissionError):self.lab(3,['S-chat'],mode='empty')
        self.assertEqual(v,self.app.version)
        self.assertEqual(self.call(3)['candidates'],3)
    def test_respects_this_answer_only_and_same_goal(self):
        q="今天学什么，这次别用偏好"
        a=self.call(2,question=q)
        name=next(x['ref'] for x in a['evidence'] if x["kind"]=="称呼")
        goal=next(x['ref'] for x in a['evidence'] if x["kind"]=="目标")
        result=self.lab(2,[name,goal],question=q)
        self.assertFalse(result['trials'][0]['changed'])
        self.assertTrue(result['trials'][0]['answer_changed'])
        self.assertEqual(result['minimal'],[[2]])
        self.assertNotIn("先独立试一次",str(result))
        self.assertNotIn("小满",json.dumps(result["export"],ensure_ascii=False))
        self.assertNotIn("换元积分",json.dumps(result["export"],ensure_ascii=False))
        self.assertNotIn(goal,json.dumps(result["export"]))
    def test_no_permanent_impact_on_user_supplied_fractions(self):
        r=Round35.save(self,False)
        t=r["fraction"]["task"]
        lab=self.lab(6,[r['evidence'][-1]['ref']],question="分数阶梯")
        self.assertTrue(lab['trials'][0]['changed'])
        self.assertEqual(t,self.frac()['fraction']['task'])
        self.assertEqual(self.frac()['fraction']['attempts'],1)
    frac=Round35.frac
    def test_summary_is_portable_without_private_content(self):
        ref=self.add('云岬备忘','纸袋藏着葡萄冰。')
        a=self.lab(3,[ref],question="云岬备忘有什么记录")
        s=json.dumps(a['export'],ensure_ascii=False)
        for token in ('云岬','葡萄','纸袋',ref,'小满',a["version"]):self.assertNotIn(token,s)
        self.assertEqual(a['export']['tested'],1)
        self.assertEqual(a['export']['changed'],1)
