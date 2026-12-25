"""Twenty rounds of challenges. No keys. All data in these tests are fictional."""
from pathlib import Path
from contextlib import closing
from datetime import date,timedelta
from test_review import Scenario, Wire, SampleService, QUERIES
from showcase import Showcase,USER,AUTH
from unittest.mock import patch
import json,sqlite3


def attach(instance):
    api=Wire()
    instance.cloud=SampleService(api,instance.folder/'test-receipts.sqlite')
    for g in QUERIES:instance.cloud.prepare(g,consent=True)
    api.requests.clear()
    return api


class Round01(Scenario):
    def test_same_route_without_search_results(self):
        api=attach(self.demo)
        for t in range(1,8):
            v=self.demo.version
            data=self.play(t,'compare',mode='cloud')
            pair=data['comparison']
            self.assertTrue(pair['same_version'] and pair['changed'])
            self.assertEqual(pair['without_hits'],0)
            self.assertEqual(pair['backend'],'search')
            self.assertEqual(pair['groups'],[s['group'] for s in data['trace']['remote']])
            self.assertEqual(self.demo.version,v)
        self.assertEqual([route for route,_ in api.requests],['search']*7)

    def test_pair_does_not_fabricate_difference(self):
        api=attach(self.demo)
        api.corrupt='none'
        for t in (2,3,6,7):
            r=self.play(t,'compare',mode='cloud')
            self.assertFalse(r['comparison']['changed'])
            self.assertFalse(r['evidence'])

    def test_local_pair_preserves_in_scene_changes(self):
        self.play(1,'失约')
        on=self.play(1,'compare')
        self.assertEqual(on['comparison']['backend'],'local')
        self.assertNotIn('修船',on['comparison']['without'])
        self.assertEqual(self.play(1)['scene'],'repair')
        with self.assertRaises(ValueError):self.play(5,'compare',mode='empty')


class Round02(Scenario):
    def test_no_more_worry_does_not_revive(self):
        for q in ('我已经不担心答辩了','我不再为答辩担心','答辩不用再操心了'):
            r=self.play(2,question=q)
            self.assertNotIn('想聊聊',str(r['snapshots']))
            self.assertNotIn('挂念的',r['answer'])
        self.assertNotIn('挂念的答辩',self.play(2,question='我在担心什么')['answer'])
        self.play(2,'remember',value='我担心演讲')
        self.assertIn('演讲',self.play(2,question='上次我在担心什么')['answer'])

    def test_review_before_selective_commit_and_reload(self):
        s='叫我阿禾，我在准备数列极限，我习惯先画图再计算。'
        version=self.demo.version
        p=self.play(2,'preview',value=s)
        self.assertEqual([x['slot'] for x in p['choices']],['称呼','目标','偏好'])
        self.assertEqual(version,self.demo.version)
        self.assertNotIn('阿禾',self.play(2)['answer'])
        self.play(2,'introduce',value=s,items=['称呼','偏好'],consent=True)
        d=Showcase(self.folder,reopen=True).run({'track':2})
        self.assertIn('阿禾',d['answer'])
        self.assertIn('换元积分',d['answer'])
        self.assertNotIn('数列极限',str(d))
        self.assertIn('画图',d['answer'])

    def test_no_partial_commit_no_implicit_publication(self):
        api=attach(self.demo)
        s='叫我小野，我喜欢先给提示'
        for q in ['叫我小野，我的目标是代数，我的目标是几何','叫我小野，手机号码是13800000000','叫我阿鱼，我不喜欢画图']:
            with self.assertRaises(ValueError):self.play(2,'preview',value=q)
        with self.assertRaises(PermissionError):self.play(2,'introduce',value=s,items=['称呼'])
        with self.assertRaises(PermissionError):self.play(2,'preview',mode='cloud',value=s)
        self.assertFalse(api.requests)
        original=self.m.observe
        def fail(*a,**kw):
            return False if '我喜欢' in a[3] else original(*a,**kw)
        with patch.object(self.m,'observe',side_effect=fail):
            with self.assertRaises(ValueError):self.play(2,'introduce',value=s,items=['称呼','偏好'],consent=True)
        self.assertIn('小满',self.play(2)['answer'])


class Round03(Scenario):
    def test_split_from_same_save_no_side_effect(self):
        v=self.demo.version
        earlier=self.demo.store.private_rows("小满")
        plan=self.play(1)['forecast']
        self.assertEqual([r['scene'] for r in plan['paths']],['sail','repair'])
        self.assertEqual(plan['expired']['scene'],'new')
        self.assertEqual(plan['expires'],(self.demo.today+timedelta(days=22)).isoformat())
        self.assertEqual(earlier,self.demo.store.private_rows("小满"))
        self.assertEqual(v,self.demo.version)
        for p in plan['paths']:
            self.play(1,p['choice'])
            d=self.play(1,'continue')
            self.assertEqual((d['headline'],d['answer']),(p['headline'],p['ending']))

    def test_preference_is_prospective_and_linked(self):
        self.play(1,'continue')
        d=self.play(1,'shore')
        self.assertEqual(d['scene'],'sail')
        self.assertEqual(d['forecast']['paths'][0]['scene'],'watch')
        self.play(1,'兑现')
        current=self.play(1,'continue')
        self.assertEqual(current['scene'],'watch')
        self.assertIn('观星台',self.play(2,question='记得我们的约定吗')['answer'])
        self.assertEqual(self.play(1,'helm')['forecast']['paths'][0]['scene'],'sail')
        r=self.play(1,'erase',ref=current['evidence'][0]['ref'])
        self.assertNotIn('forecast',r)
        self.assertNotIn('观星台',str(self.play(2,question='灯塔的约定')))

    def test_no_forecast_on_remote_miss(self):
        api=attach(self.demo)
        self.assertTrue(self.play(1,'shore',mode='cloud')['forecast']['preference'])
        self.assertEqual(self.play(1,'兑现',mode='cloud')['scene'],'watch')
        api.corrupt='none'
        for mode in ('empty','cloud'):
            r=self.play(1,mode=mode)
            self.assertEqual(r['scene'],'new')
            self.assertNotIn('forecast',r)
            self.assertNotIn('观星台',str(r))


class Round04(Scenario):
    def test_no_guess_for_new_or_mixed_topics(self):
        for q in ("水星小队后来有什么进展","潮汐计划和银河计划分别有什么决定","银河实验室的待办","这个项目和北川项目的进展"):
            d=self.play(3,previous="潮汐计划",question=q)
            self.assertFalse(d['evidence'])
            self.assertEqual(d['topic'],"")

    def test_two_month_archive_repeat_and_origin(self):
        d=self.play(3,'load_archive',question='星港计划为什么推迟')
        self.assertEqual(d['source_count'],2)
        self.assertEqual(d['filters']['intent'],'原因与决定')
        self.assertEqual(len(d['guide']),2)
        self.assertIn("24 条",d['notice'])
        again=self.play(3,'load_archive',question='星港计划为什么推迟')
        self.assertEqual(d['evidence'],again['evidence'])
        self.assertIn("新增 0 条",again['notice'])
        self.assertFalse(self.play(3,mode='empty',question='星港计划为什么推迟')['evidence'])
        api=attach(self.demo)
        self.assertFalse(self.play(3,mode='cloud',question='星港计划为什么推迟')['evidence'])
        with self.assertRaises(PermissionError): self.play(3,'load_archive',mode='cloud')

    def test_fixed_search_28(self):
        from tools.measure_search import measure
        report=measure()
        self.assertEqual(report['all'],[28,28])


class Round05(Scenario):
    def _decide(self):
        return self.play(4,'resolve',role='林舟',choice='S-indoors')

    def test_assign_and_verify_reopen(self):
        d=self._decide()
        self.assertEqual(d['work']['state'],'待认领')
        self.play(4,'claim',role='阿岚')
        self.play(4,'complete',role='阿岚',value='已试投影并备好转接线')
        d=self.play(4,'approve',role='林舟')
        self.assertEqual(d['work']['state'],'复核通过')
        d=Showcase(self.folder,reopen=True,lock_role='新成员').run({'track':4})
        self.assertIn('复核通过',d['handbook'])
        self.assertIn('转接线',d['handbook'])
        self.assertEqual([item['author'] for item in d['work']['history']],['阿岚','阿岚','林舟'])
        for item in d['work']['history']:
            self.assertIn(item['ref'],d['handbook'])
        self.assertNotIn('转接线',str(self.play(4,role='访客')))
        self.assertNotIn('work',self.play(4,role='新成员',mode='empty'))

    def test_authorization_and_order(self):
        with self.assertRaises(ValueError):self.play(4,'claim',role='阿岚')
        self._decide()
        for role in ('访客','新成员','林舟'):
            with self.assertRaises(PermissionError):self.play(4,'claim',role=role)
        self.play(4,'claim',role='阿岚')
        with self.assertRaises(ValueError):self.play(4,'approve',role='林舟')
        with self.assertRaises(PermissionError):self.play(4,'approve',role='阿岚')
        with self.assertRaises(ValueError):self.play(4,'complete',role='阿岚',value='电话是13800000000')

    def test_decision_change_resets_work_and_invalidates_visitor_export(self):
        self._decide()
        self.play(4,'claim',role='阿岚')
        self.play(4,'complete',role='阿岚',value='西门场地已核实')
        self.play(4,'approve',role='林舟')
        self.play(4,'resolve',role='林舟',choice='S-outdoors')
        d=self.play(4,role='新成员')
        self.assertEqual(d['work']['state'],'待认领')
        self.assertNotIn('西门场地',str(d))
        self.play(4,'claim',role='阿岚')
        self.play(4,'withdraw',role='阿岚',ref='S-outdoors')
        self.assertNotIn('work',self.play(4,role='新成员'))

    def test_cloud_fixed_actions_fail_closed(self):
        api=attach(self.demo)
        self.play(4,'resolve',mode='cloud',role='林舟',choice='S-indoors')
        self.play(4,'claim',mode='cloud',role='阿岚')
        self.play(4,'complete',mode='cloud',role='阿岚',value='不允许把这句写入云端')
        d=self.play(4,'approve',mode='cloud',role='林舟')
        self.assertNotIn('不允许把这句',str(d)+str(api.requests))
        self.assertEqual(d['work']['state'],'复核通过')
        api.corrupt='none'
        self.assertNotIn('work',self.play(4,role='新成员',mode='cloud'))


class Round06(Scenario):
    def test_event_impact_verified_after_reopening(self):
        self.play(1,'shore')
        self.play(1,'兑现')
        self.play(1,'continue')
        v=self.demo.version
        preview=self.play(1,'impact',ref='S-promise')
        self.assertEqual(preview['count'],5)
        self.assertEqual(preview['kinds']['兑现'],2)
        self.assertEqual(v,self.demo.version)
        self.assertNotIn('灯油',str(preview))
        r=self.play(5,'erase',ref='S-promise')['receipt']
        self.assertEqual(r['deleted'],5)
        self.assertEqual(r['remaining'],0)
        self.assertEqual(r['verified_refs'],5)
        self.assertEqual({e['label'] for e in r['checks'] if e['changed']},{'T1 港口','T2 共同经历'})
        self.assertNotIn('观星台',str(r))
        self.assertFalse(Showcase(self.folder,reopen=True).run({'track':1})['evidence'])

    def test_cross_scene_change_no_old_text(self):
        d=self.play(5,'remember',value='我喜欢先画扇形图')
        ref=next(r['ref'] for r in d['editable'] if r['slot']=='偏好')
        impact=self.play(5,'impact',ref=ref)
        self.assertNotIn('扇形图',str(impact))
        r=self.play(5,'forget',ref=ref,slot='偏好')['receipt']
        self.assertTrue({'T2 学习','T6 学习方式'}.issubset({c['label'] for c in r['checks'] if c['changed']}))
        self.assertTrue(all('before' in c and 'after' in c for c in r['checks']))
        self.assertNotIn('先画扇形图',str(r))
        self.assertFalse(r['cloud_deleted'])

    def test_only_own_local_sources_can_be_previewed(self):
        for t,ref,mode in [(1,'S-job','local'),(5,'S-type','local'),(5,'S-promise','empty'),(3,'S-promise','local')]:
            with self.assertRaises(PermissionError):self.play(t,'impact',ref=ref,mode=mode)
        d=self.play(3,'erase',ref='S-chat')
        self.assertTrue(any(r['label']=='T3 项目资料' and r['changed'] for r in self.play(5)['receipt']['checks']))

    def test_contextual_screening(self):
        for content in ['我住在青云路二十一号','号码一三八 零零零零 一二三四','我住在霞光街18栋501室','她昨天确诊了某种疾病']:
            with self.assertRaises(ValueError):
                self.play(3,'import',items=[dict(day='今天',topic='风筝组',kind='摘录',source='笔记',content=content)])
        d=self.play(3,'import',items=[dict(day='昨天',topic='风筝组',kind='摘录',source='笔记',content='一二三四五是本次课程的口算练习')],question='风筝组有什么记录')
        self.assertEqual(len(d['evidence']),1)


class Round07(Scenario):
    def _solve(self,mode='local'):
        self.play(6,'grade',value='1,5',mode=mode)
        return self.play(6,'grade',value='1/3',mode=mode)

    def test_scheduled_review_after_midnight_does_not_forge_future_event(self):
        first=self._solve()['review']
        self.assertIn('3x+2',first['exercise'])
        self.assertEqual(first['due'],str(self.demo.today+timedelta(days=7)))
        d=self.play(6,'grade_review',question_id=first['question_id'],value='2,11',consent=True)
        self.assertEqual(d['stats']['rechecked'],1)
        self.assertEqual(d['stats']['retained'],1)
        self.assertIn('模拟',d['notice'])
        with self.assertRaises(ValueError):
            self.play(6,'grade_review',question_id=first['question_id'],value='2,11',consent=True)
        d=self.play(6,'grade_review',question_id=d['review']['question_id'],value='1/4',consent=True)
        self.assertEqual(d['stats']['retained'],2)
        self.assertNotIn('review',d)
        self.assertTrue(all(x['day']<=str(self.demo.today) for x in self.demo.store.private_rows('小满')))
        self.assertEqual(Showcase(self.folder,reopen=True).run({'track':6})['stats']['retained'],2)

    def test_wrong_followup_reopens_specific_cause_and_respects_erase(self):
        r=self._solve()['review']
        d=self.play(6,'grade_review',question_id=r['question_id'],value='2,9',consent=True)
        self.assertEqual(d['cause'],'忘记换上下限')
        self.assertEqual(d['stats']['retained'],0)
        self.assertEqual(d['stats']['rechecked'],1)
        self.assertIn('上下限',self.play(2,question='我卡在哪一步')['answer'])
        self.play(5,'erase',ref=r['question_id'])
        self.assertEqual(self.play(6)['stats']['rechecked'],0)

    def test_review_needs_explicit_simulation_or_due_date(self):
        api=attach(self.demo)
        r=self._solve('cloud')['review']
        with self.assertRaises(ValueError):self.play(6,'grade_review',mode='cloud',question_id=r['question_id'],value='2,11')
        with self.assertRaises(ValueError):self.play(6,'grade_review',mode='cloud',question_id=r['question_id'],value='2+/5',consent=True)
        api.corrupt='none'
        self.assertNotIn('review',self.play(6,mode='cloud'))
        self.assertNotIn('review',self.play(6,mode='empty'))
        self.play(5,'remember',value='请别再提数学')
        self.assertNotIn('review',self.play(6))


class Round08(Scenario):
    def _resume(self):
        self.demo=Showcase(self.folder,reopen=True)

    def test_durable_receipt_real_payload_length_and_delivery(self):
        self.play(7,'resolve',role='产品',choice='S-type')
        d=self.play(7,'send',role='产品')
        self._resume()
        waiting=self.play(7,role='写作')
        self.assertTrue(waiting['pending']['valid'])
        self.assertFalse(waiting['pending']['verified'])
        self.assertNotIn('导览方式',waiting['output'])
        self.assertFalse(waiting['inherited'])
        self.play(7,'receive',role='写作')
        self._resume()
        delivered=self.play(7,role='写作')
        self.assertTrue(delivered['pending']['verified'] and delivered['inherited'])
        self.assertIn('大字优先',delivered['output'])
        self.assertNotIn('内部草稿',str(delivered))
        self.assertEqual([a['event'] for a in delivered['history']],['发送','验收'])
        with closing(sqlite3.connect(self.demo.db)) as db:
            body=db.execute("SELECT payload FROM relay_delivery WHERE mode='local'").fetchone()[0]
        self.assertNotIn('大字优先',body)
        meter=delivered['pending']['meter']
        self.assertEqual(meter['packet'],len(body.encode("utf-8")))
        self.assertEqual(meter['delta'],meter['full']-meter['packet'])
        self.assertLessEqual(meter['packet'],1024)

    def test_revision_change_then_undo_does_not_restore(self):
        self.play(7,'send',role='调研')
        new=self.play(7,'propose',role='产品',value='高对比',reason='阳光下更清楚')
        ref=next(r['ref'] for r in new['evidence'] if r['content']=='高对比')
        self.play(7,'withdraw',role='产品',ref=ref)
        self._resume()
        self.assertFalse(self.play(7,role='产品')['pending']['valid'])
        with self.assertRaises(ValueError):self.play(7,'receive',role='产品')

    def test_real_calendar_wins_over_saved_anchor(self):
        self.play(7,'send',role='产品')
        self._resume()
        with patch('relay_box.wall_day',return_value=self.demo.today+timedelta(days=1)):
            self.assertFalse(self.play(7,role='写作')['pending']['valid'])
            with self.assertRaises(ValueError):self.play(7,'receive',role='写作')

    def test_bounded_history_private_and_cloud_isolated(self):
        api=attach(self.demo)
        for _ in range(14):self.play(7,'send',role='调研')
        self.assertEqual(len(self.play(7,role='产品')['history']),12)
        self.assertNotIn('pending',self.play(7,mode='cloud',role='产品'))
        self.play(7,'send',mode='cloud',role='调研')
        self.play(7,'receive',mode='cloud',role='产品')
        self.assertFalse(self.play(7,role='产品')['pending']['verified'])
        api.corrupt='none'
        for mode in ('empty','cloud'):
            blank=self.play(7,mode=mode,role='产品')
            self.assertFalse(blank['evidence'])
            self.assertNotIn('pending',blank)
            self.assertNotIn('history',blank)


class Round09(Scenario):
    def test_same_lesson_engine_local_and_remote(self):
        from live_lesson import LiveLesson, GOALS
        seen=set()
        for goal in GOALS:
            self.play(2,'remember',value='我的目标是'+goal)
            local=self.play(6,question='按当前目标练习')
            self.assertEqual(local['short_task']['topic'],goal)
            wire=Wire()
            lesson=LiveLesson(self.root,wire)
            lesson.run(dict(action='write',goal=goal,consent=True,version=lesson.version))
            r=lesson.run(dict(action='read',version=lesson.version))
            self.assertEqual(r['short_task']['topic'],goal)
            self.assertEqual(r['short_task']['skill'],local['short_task']['skill'])
            self.assertNotIn('expected',str(r))
            seen.add(r['short_task']['skill'])
            self.assertEqual(wire.written,1)
            self.assertNotIn('short_task',lesson.run(dict(action='erase',version=lesson.version)))
        self.assertEqual(len(seen),3)

    def test_grading_revalidates_access_and_never_publishes_answer(self):
        from live_lesson import LiveLesson
        wire=Wire()
        lesson=LiveLesson(self.root,wire)
        lesson.run(dict(action='write',goal='数列极限',consent=True,version=lesson.version))
        d=lesson.run(dict(action='read',version=lesson.version))
        grade=dict(action='grade',version=lesson.version,question_id=d['short_task']['question_id'],value='43217')
        r=lesson.run(grade)
        self.assertFalse(r['feedback']['correct'])
        self.assertNotIn('43217',str(wire.requests))
        wire.corrupt='other-session'
        with self.assertRaises(ValueError):lesson.run(dict(grade,version=lesson.version))
        self.assertNotIn('short_task',lesson.run(dict(action='read',version=lesson.version)))
        self.assertEqual(wire.written,1)

    def test_new_goal_changes_task_and_invalidates_old_question(self):
        self.play(2,'remember',value='我的目标是平面向量')
        query='按当前目标练习'
        task=self.play(6,question=query)['short_task']
        self.play(2,'remember',value='我的目标是线性代数')
        with self.assertRaises(ValueError):
            self.play(6,'grade_goal',question=query,question_id=task['question_id'],value='0')
        d=self.play(6,'compare',question=query)
        self.assertTrue(d['comparison']['changed'])
        self.assertEqual(d['short_task']['topic'],'线性代数')
        ref=next(r['ref'] for r in self.play(5)['editable'] if r['slot']=='目标')
        self.play(5,'forget',slot='目标',ref=ref)
        self.assertNotIn('short_task',self.play(6,question=query))

    def test_comparison_is_in_the_offline_and_live_verifiers(self):
        from tools.verify_tracks import verify
        wire=attach(self.demo)
        for mode in ('cloud','local'):
            r=verify(self.demo,2,mode)
            self.assertTrue(r['control']['same_version'] and r['control']['changed'])
            self.assertEqual(r['control']['without_hits'],0)
        self.assertEqual(len(wire.requests),1)


class Round10(Scenario):
    def test_session_audit_is_scoped_and_does_not_keep_questions(self):
        self.play(2,'remember',value='叫我阿云')
        self.play(2,'compare',question='阿云今天学什么')
        evidence=self.play(2,'checklist')
        self.assertEqual(evidence['completed'],1)
        self.assertNotIn('阿云',str(evidence))
        self.assertEqual(len(evidence['checks']),7)
        self.assertEqual(evidence['checks'][1]['state'],'已见差异')
        for t in range(1,8):self.play(t,'compare')
        self.assertEqual(self.play(2,'checklist')['completed'],7)
        self.play(1,'失约')
        self.assertEqual(self.play(2,'checklist')['completed'],0)

    def test_missing_sources_do_not_count_as_success(self):
        api=attach(self.demo)
        api.corrupt='none'
        self.play(2,'compare',mode='cloud')
        cloud=self.play(2,'checklist',mode='cloud')
        self.assertEqual(cloud['completed'],0)
        self.assertEqual(cloud['checks'][1]['state'],'未取得依据')
        self.assertEqual(self.play(2,'checklist')['checks'][1]['state'],'未检查')
        self.assertEqual(len(api.requests),1)
        self.play(2,'compare',question='请让我休息')
        self.assertEqual(self.play(2,'checklist')['completed'],0)

    def test_locked_visit_cannot_read_other_test_summaries(self):
        lock=Showcase(self.folder,reopen=True,lock_role='访客')
        lock.run(dict(track=4,action='compare',role='访客'))
        data=lock.run(dict(track=4,action='checklist',role='访客'))
        self.assertEqual([r['track'] for r in data['checks']],[4])
        self.assertNotIn('林舟',str(data))
        self.assertNotIn('阿岚',str(data))
        with self.assertRaises(PermissionError):lock.run(dict(track=3,action='checklist'))
        with self.assertRaises(ValueError):self.play(5,'checklist',mode='empty')


class Round11(Scenario):
    def test_remove_one_returned_fact_each_track_preserves_version(self):
        api=attach(self.demo)
        for track in range(1,8):
            data=self.play(track,mode="cloud")
            api.requests.clear()
            v=self.demo.version
            r=self.play(track,"lens",mode="cloud",ref=data["evidence"][0]["ref"])
            self.assertEqual(self.demo.version,v)
            self.assertEqual([a for a,b in api.requests],["search"])
            self.assertEqual(data["answer"],r["answer"])
            self.assertNotIn(r["lens"]["removed"],r["lens"]["remaining"])
            self.assertEqual(r["lens"]["base"],len(r["evidence"]))
            self.assertTrue(r["lens"]["same_snapshot"])

    def test_mask_promise_also_loses_dependent_outcome_not_stored_event(self):
        self.play(1,"continue")
        obs=self.play(1,"lens",ref="S-promise")["lens"]
        self.assertGreaterEqual(obs["lost"],3)
        self.assertTrue(obs["action_changed"])
        self.assertEqual(obs["remaining"],[])
        self.assertTrue(Showcase(self.folder,reopen=True).run({"track":1})["continued"])

    def test_mask_preference_preserves_goal_but_changes_directions(self):
        attach(self.demo)
        d=self.play(2,mode="cloud")
        target=next(r for r in d["evidence"] if r["kind"]=="偏好")
        obs=self.play(2,"lens",mode="cloud",ref=target["ref"])["lens"]
        self.assertIn("换元积分",obs["answer"])
        self.assertNotIn("先独立",obs["answer"])
        self.assertEqual(obs["lost"],1)
        self.assertEqual(len(obs["remaining"]),2)

    def test_unauthorized_mask_and_missing_source_are_rejected(self):
        api=attach(self.demo)
        with self.assertRaises(PermissionError):self.play(4,"lens",role="访客",ref="S-indoors")
        with self.assertRaises(PermissionError):self.play(2,"lens",ref="S-error3")
        with self.assertRaises(PermissionError):self.play(1,"lens",mode="empty",ref="S-promise")
        api.corrupt="none"
        with self.assertRaises(PermissionError):self.play(1,"lens",mode="cloud",ref="S-promise")

    def test_unchanged_answer_is_not_mislabelled_as_changed(self):
        obs=self.play(4,"lens",ref="S-job")["lens"]
        self.assertFalse(obs["answer_changed"])
        self.assertEqual(obs["lost"],1)
        self.assertTrue(obs["action_changed"])


class Round12(Scenario):
    def _letter(self,choice="兑现",post="post",mode="local"):
        self.play(1,"letter",mode=mode)
        self.play(1,choice,mode=mode)
        self.play(1,"continue",mode=mode)
        return self.play(1,post,mode=mode)["expedition"]

    def test_between_chapters_delivery_depends_on_oil_and_choice(self):
        for choice,method,receipt in [("兑现","post","签收"),("失约","post","搁浅"),("兑现","assist","救援")]:
            with self.subTest(choice=choice,method=method):
                self.setUp()
                d=self._letter(choice,method)
                self.assertEqual(d["receipt"],receipt)
                self.assertEqual(d["stage"],"return")
                self.assertNotIn("结局",d["line"])
                self.assertEqual(self.play(1,"report_yes")["expedition"]["stage"],"sealed")
                self.demo=Showcase(self.folder,reopen=True)
                self.assertEqual(self.play(1,"dawn")["expedition"]["stage"],"chart" if receipt=="签收" else "challenge")

    def test_challenge_has_no_silent_pardon_and_replay_is_read_only(self):
        d=self._letter("失约")
        refs=self.demo.store.private_rows("小满")
        self.assertEqual(self.play(1)["expedition"]["paths"],d["paths"])
        self.assertEqual(self.demo.store.private_rows("小满"),refs)
        self.assertEqual(d["paths"][0]["stage"],"challenge")
        self.assertEqual(d["paths"][1]["stage"],"defer")
        self.play(1,"report_yes")
        self.assertEqual(self.play(1,"dawn")["expedition"]["stage"],"challenge")
        self.assertIn("潮汐信",self.play(2,question="还记得潮汐信吗")["answer"])
        end=self.play(1,"apologize")["expedition"]
        self.assertEqual(end["stage"],"repair_trust")
        self.assertNotEqual(end["reward"],"双人航图")
        with self.assertRaises(ValueError):self.play(1,"dawn")

    def test_no_out_of_order_or_rewriting_when_route_changes(self):
        with self.assertRaises(ValueError):self.play(1,"post")
        self.play(1,"letter")
        with self.assertRaises(ValueError):self.play(1,"letter")
        with self.assertRaises(ValueError):self.play(1,"report_yes")
        self.play(1,"continue")
        self.play(1,"post")
        self.play(1,"失约")
        self.play(1,"report_yes")
        end=self.play(1,"dawn")
        self.assertEqual(end["expedition"]["stage"],"chart")
        self.assertEqual(end["scene"],"repair")
        self.assertIn("签收",end["expedition"]["line"])

    def test_the_other_vow_can_be_forgotten_independently(self):
        d=self._letter(post="assist")
        self.play(1,"report_no")
        self.assertEqual(self.play(1,"dawn")["expedition"]["stage"],"beacon")
        obs=self.play(1,"lens",ref=d["ref"])["lens"]
        self.assertIn("支线",obs["changes"])
        end=self.play(1,"erase",ref=d["ref"])
        self.assertEqual(end["expedition"]["stage"],"offer")
        self.assertTrue(end["continued"])
        self.assertNotIn("救援",str(self.play(2,question="潮汐信")))

    def test_expiry_empty_and_unverified_cloud_do_not_resurrect_letter(self):
        api=attach(self.demo)
        self._letter(mode="cloud")
        api.corrupt="none"
        for m in ("empty","cloud"):
            self.assertNotIn("expedition",self.play(1,mode=m))
        api.corrupt=""
        self.demo.today+=timedelta(days=7)
        r=self.play(1,mode="cloud")
        self.assertEqual(r["expedition"]["stage"],"offer")
        self.assertNotIn("签收",str(r["evidence"]))
        self.assertTrue(all(route=="search" for route,_ in api.requests))

    def test_watch_tower_has_a_distinct_way_to_deliver(self):
        self.play(1,"shore")
        self.assertEqual(self._letter()["receipt"],"灯语")
        self.play(1,"report_yes")
        r=self.play(1,"dawn")
        self.assertEqual(r["expedition"]["stage"],"constellation")
        self.assertIn("灯语",r["expedition"]["line"])


class Round13(Scenario):
    def _schedule(self,days=2,mode="local",anchor=date(2027,1,10)):
        ref=next(e["ref"] for e in self.play(2,mode=mode)["evidence"] if e["kind"]=="目标")
        return self.play(2,"schedule",value=str(anchor+timedelta(days=days)),consent=True,
                         ref=ref,question="我回来了",mode=mode)

    def test_exam_knows_specific_error_and_study_style_no_old_simulated_cards(self):
        with patch("study_return.today",return_value=date(2027,1,10)):
            d=self._schedule()
            self.assertEqual(d["appointment"]["days"],2)
            self.assertIn("忘记换上下限",d["answer"])
            self.assertIn("先独立",d["answer"])
            self.assertNotIn("考前",str(d["snapshots"][:2]))
            self.assertEqual(d["appointment"]["count"],2)
            self.assertFalse(self.play(2,question="我回来了，有点累")["evidence"])
            self.assertNotIn("appointment",self.play(2,question="累了，别聊了"))
            self.assertNotIn("appointment",self.play(2,mode="empty",question="我回来了"))
            self.assertNotIn("appointment",self.play(2,question="我叫什么名字"))
            self.assertTrue(any(e["kind"]=="考试" for e in d["evidence"]))

    def test_snooze_resume_expire_and_erase_when_goal_changes(self):
        with patch("study_return.today",return_value=date(2027,1,10)):
            ref=self._schedule()["appointment"]["ref"]
            quiet=self.play(2,"snooze",ref=ref,question="我回来了")
            self.assertNotIn("考前",quiet["answer"])
        self.demo=Showcase(self.folder,reopen=True)
        with patch("study_return.today",return_value=date(2027,1,11)):
            self.assertEqual(self.play(2,question="我回来了")["appointment"]["days"],1)
        with patch("study_return.today",return_value=date(2027,1,13)):
            self.assertNotIn("appointment",self.play(2,question="我回来了"))
            self._schedule(8,anchor=date(2027,1,13))
            self.play(2,"remember",value="我的目标是平面向量")
            self.assertNotIn("appointment",self.play(2,question="我回来了"))
            with closing(sqlite3.connect(self.demo.latest.path)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM exam_dates").fetchone()[0],0)

    def test_no_upload_of_exam_and_goal_miss_disables_it(self):
        api=attach(self.demo)
        with patch("study_return.today",return_value=date(2027,1,10)):
            d=self._schedule(mode="cloud")
            self.assertEqual(d["appointment"]["count"],2)
            self.assertNotIn("2027-01-12",str(api.requests))
            self.assertTrue(all(a=="search" for a,_ in api.requests))
            ref=next(e["ref"] for e in d["evidence"] if e["kind"]=="考试")
            self.assertNotIn("考前",self.play(2,"lens",mode="cloud",ref=ref,question="我回来了")["lens"]["answer"])
            api.corrupt="none"
            self.assertNotIn("appointment",self.play(2,mode="cloud",question="我回来了"))
            api.requests.clear()
            self.play(2,mode="cloud",question="我回来了，暂时别提醒我")
            self.assertEqual(api.requests,[])

    def test_consent_short_date_window_and_topic_boundaries(self):
        with patch("study_return.today",return_value=date(2027,1,10)):
            for days in (-1,181):
                with self.assertRaises(ValueError):self._schedule(days)
            with self.assertRaises(PermissionError):self.play(2,"schedule",value="2027-01-15")
            a=self._schedule()
            self.play(2,"remember",value="请别再提考试")
            self.assertNotIn("appointment",self.play(2,question="我回来了"))
            self.assertNotIn("忘记换上下限",self.play(2,question="我回来了")["answer"])
            self.play(2,"cancel_exam",ref=a["appointment"]["ref"])
            self.assertNotIn("exam",self.play(5))

    def test_natural_corrections_and_negated_or_speculative_rejections(self):
        p=self.play(2,"preview",value="以后叫我小禾吧，我想把目标从换元积分改成平面向量，做题时请先让我画图。")
        self.assertEqual([c["value"] for c in p["choices"]],["小禾","平面向量","先让我画图"])
        with self.assertRaises(ValueError):self.play(2,"preview",value="我想把目标从物理改成平面向量")
        for text in ("我想学代数还是几何","我在准备可能会取消的测试","我想学英语吗","我喜欢图像但也许是别人喜欢"):
            with self.assertRaises(ValueError):self.play(2,"preview",value=text)
        self.assertFalse(self.play(2,question="今天先不要提醒我考试")["evidence"])
        self.assertIn("换元积分",self.play(2,question="我不想休息，今天学什么")["answer"])

    def test_empty_personal_book_is_separate_reopenable_and_no_fixture_crossover(self):
        from demo_server import Server
        s=Server(self.root,save=self.folder)
        self.addCleanup(s.server_close)
        def call(action="show",t=2,**kw):
            return s.execute("/demo",dict(track=t,action=action,version=s.demo.version,**kw))
        b=call("switch_book",value="first")
        self.assertTrue(b["novice"])
        self.assertEqual(len(b["snapshots"]),1)
        for t in (2,3,5,6):self.assertFalse(call(t=t)["evidence"])
        with self.assertRaises(PermissionError):call(t=4)
        with self.assertRaises(PermissionError):call(mode="cloud")
        call("remember",value="叫我阿禾")
        self.assertIn("阿禾",call()["answer"])
        self.assertIn("小满",call("switch_book",value="sample")["answer"])
        s.server_close()
        s=Server(self.root,save=self.folder)
        self.addCleanup(s.server_close)
        again=call("switch_book",value="first")
        self.assertIn("阿禾",again["answer"])
        self.assertNotIn("小满",str(again))


class Round14(Scenario):
    def test_160_fixed_queries_before_and_after_and_legacy_labels(self):
        from tools.challenge_search import measure
        from tools.measure_search import measure as legacy
        d=measure()
        self.assertEqual(d["manifest"],"5138007d172c5517e1a4cb7c1e2716284066a299e370b08d9ca765874491974d")
        self.assertEqual(d["all"],[160,160],d["categories"])
        self.assertEqual(legacy()["all"],[28,28])

    def _csv(self):
        return "日期,项目,作者,地点,类型,原文\n昨天,海盐工程,乔安,北港,决定,决定给堤岸补灯。\n今天,海盐工程,易溪,北港,待办,易溪负责调查。"

    def test_file_preview_is_dry_then_traces_each_speaker_and_row(self):
        text=self._csv()
        d=self.play(3,"preview_file",format="csv",value=text)
        self.assertEqual(d["count"],2)
        self.assertNotIn("海盐工程",self.play(3)["topics"])
        with self.assertRaises(PermissionError):self.play(3,"commit_file",format="csv",value=text)
        d=self.play(3,"commit_file",format="csv",value=text,consent=True,question="海盐工程在北港的决定")
        self.assertEqual(len(d["evidence"]),1)
        e=d["evidence"][0]
        self.assertEqual((e["extra"]["speaker"],e["extra"]["line"]),("乔安",2))
        d=self.play(3,"commit_file",format="csv",value=text,consent=True,question="海盐工程里乔安说过什么")
        self.assertIn("新增 0 条",d["notice"])
        self.assertEqual(d["evidence"],[e])
        self.assertFalse(self.play(3,question="海盐工程里乔安负责什么")["evidence"])

    def test_markdown_multiline_and_chat_extract_kind_with_author(self):
        a="## 昨天 | 石桥工程 | 何夕 | 南港 | 自动\n因为雨太大，\n旧站暂时关闭。\n\n## 今天 | 石桥工程 | 易溪 | 东码头 | 摘录\n潮水已经退了。"
        b="今天 12:30 梅雨: [石桥工程] 决定将讲座移到室内。"
        for fmt,text in (("md",a),("chat",b)):
            self.play(3,"commit_file",format=fmt,value=text,consent=True,question="石桥工程为什么")
        r=self.play(3,question="石桥工程为什么")
        self.assertEqual({e["kind"] for e in r["evidence"]},{"原因","决定"})
        self.assertEqual({e["extra"]["speaker"] for e in r["evidence"]},{"何夕","梅雨"})
        self.assertEqual(len(self.play(3,question="石桥工程何夕说了什么")["evidence"]),1)

    def test_anchor_followup_no_cross_topic_time_or_forgotten_reference(self):
        d=self.play(3,"commit_file",format="csv",value=self._csv(),consent=True,question="海盐工程有什么记录")
        ref=d["evidence"][0]["ref"]
        follow=dict(previous="海盐工程",anchor=ref,question="这之后的待办")
        r=self.play(3,**follow)
        self.assertEqual([e["kind"] for e in r["evidence"]],["待办"])
        self.assertEqual(r["anchor"]["ref"],ref)
        self.assertFalse(self.play(3,**dict(follow,question="潮汐计划这之后的待办"))["evidence"])
        self.play(3,"erase",ref=ref)
        self.assertFalse(self.play(3,**follow)["evidence"])

    def test_malformed_atomic_and_no_remote_reads(self):
        api=attach(self.demo)
        value=self._csv()+"\n今天,海盐工程,木子,南站,待办,手机号是13800000000"
        with self.assertRaises(ValueError):self.play(3,"commit_file",format="csv",value=value,consent=True)
        self.assertNotIn("海盐工程",self.play(3)["topics"])
        with self.assertRaises(PermissionError):self.play(3,"preview_file",mode="cloud",format="csv",value=value)
        self.assertFalse(api.requests)

    def test_chinese_quarter_leap_day_disallowed_reverse_and_disjoint_period(self):
        from track_memory import period
        anchor=date(2028,3,12)
        self.assertEqual(period("今年二月二十九日",anchor),(date(2028,2,29),)*2)
        self.assertEqual(period("去年第四季度",anchor),(date(2027,10,1),date(2027,12,31)))
        self.assertEqual(period("上周二至周五",anchor),(date(2028,2,29),date(2028,3,3)))
        for q in ("去年二月二十九日","上周五到周一","本周二或上周五","去年第五季度"):
            with self.assertRaises(ValueError):period(q,anchor)


class Round15(Scenario):
    def _board(self,mode="local"):
        self.play(4,"resolve",mode=mode,role="林舟",choice="S-indoors")
        return self.play(4,"assign",mode=mode,role="林舟",value="确认无障碍入口",choice="入口引导",
                         person="阿岚",due=str(self.demo.today+timedelta(days=2)))

    def test_two_independent_tasks_and_signed_transfer_survive_restart(self):
        one=self._board()["assignments"][0]
        two=self.play(4,"assign",role="林舟",value="核对签到名单总数",person="新成员",due=str(self.demo.today))
        self.assertEqual(len(two["assignments"]),2)
        self.play(4,"take",role="阿岚",ref=one["ref"])
        self.play(4,"delegate",role="林舟",ref=one["ref"],person="新成员",reason="轮值交班")
        with self.assertRaises(PermissionError):self.play(4,"deliver",role="阿岚",ref=one["ref"])
        self.play(4,"take",role="新成员",ref=one["ref"])
        self.play(4,"deliver",role="新成员",ref=one["ref"],value="已核对西门坡道")
        self.play(4,"return_work",role="林舟",ref=one["ref"],reason="补齐下雨备选")
        self.play(4,"deliver",role="新成员",ref=one["ref"],value="雨天改走室内通道")
        self.play(4,"verify_task",role="林舟",ref=one["ref"])
        d=Showcase(self.folder,reopen=True).run({"track":4,"role":"新成员"})
        self.assertEqual([a["state"] for a in d["assignments"]],["已验收","待接手"])
        self.assertIn("轮值交班",d["handbook"])
        self.assertIn("雨天改走室内通道",d["handbook"])
        self.assertNotIn("轮值交班",str(self.play(4,role="访客")))
        self.assertNotIn("轮值交班",str(self.play(4,"resolve",role="林舟",choice="S-outdoors")))

    def test_scope_courtesy_and_active_decision_constraints(self):
        one=self._board()["assignments"][0]
        for role in ("访客","新成员","林舟"):
            with self.assertRaises(PermissionError):self.play(4,"take",role=role,ref=one["ref"])
        with self.assertRaises(ValueError):self.play(4,"deliver",role="阿岚",ref=one["ref"],value="跳过签收")
        for txt in ("听说某成员私生活混乱","阿岚的家事和病史","这个成员能力太差","手机号是13800000000"):
            with self.assertRaises(ValueError):self.play(4,"assign",role="林舟",value=txt,person="阿岚",due=str(self.demo.today))
        with self.assertRaises(ValueError):self.play(4,"propose",role="阿岚",value="露台",reason="某成员私生活有问题")
        self.assertEqual(len(self.play(4)["assignments"]),1)
        self.play(4,"resolve",role="林舟",choice="S-outdoors")
        with self.assertRaises(ValueError):self.play(4,"take",role="阿岚",ref=one["ref"])

    def test_cloud_miss_voids_new_tasks_personal_notes_never_sent(self):
        api=attach(self.demo)
        d=self._board("cloud")
        self.assertEqual(d["assignments"][0]["title"],"入口引导")
        self.assertNotIn("确认无障碍入口",str(api.requests)+str(d))
        api.corrupt="none"
        self.assertFalse(self.play(4,mode="cloud").get("assignments"))
        self.assertFalse(self.play(4,mode="empty").get("assignments"))

    def test_session_tickets_one_use_expiry_impersonation_and_revocation(self):
        from seats import Meeting
        now=[100.]
        m=Meeting(clock=lambda:now[0])
        owner=m.join(m.host_ticket)
        invite=m.invite(owner,"阿岚")
        seat=m.join(invite)
        self.assertEqual(m.role(seat),"阿岚")
        with self.assertRaises(PermissionError):m.join(invite)
        with self.assertRaises(PermissionError):m.invite(seat,"访客")
        with self.assertRaises(PermissionError):m.invite(owner,"林舟")
        late=m.invite(owner,"访客")
        now[0]+=121
        with self.assertRaises(PermissionError):m.join(late)
        m.revoke(owner,"阿岚")
        with self.assertRaises(PermissionError):m.role(seat)

    def test_room_enforces_identity_and_optimistic_concurrency_on_http(self):
        from http.client import HTTPConnection
        from test_server import running
        from concurrent.futures import ThreadPoolExecutor
        with running(self.root,meeting=True) as s:
            def call(path,payload,token="",status=200):
                c=HTTPConnection("127.0.0.1",s.server_port,timeout=8)
                try:
                    c.request("POST" if payload else "GET",path,json.dumps(payload).encode() if payload else None,
                              {"Content-Type":"application/json","Origin":s.origin,"X-Seat":token})
                    r=c.getresponse()
                    body=json.loads(r.read())
                    if status:self.assertEqual(r.status,status,body)
                    return body if status else r.status
                finally:c.close()
            call("/settings",None,status=403)
            call("/demo",{"track":4},status=403)
            host=call("/seat",dict(action="join",ticket=s.meeting.host_ticket))["token"]
            ticket=call("/seat",dict(action="invite",person="访客"),host)["ticket"]
            guest=call("/seat",dict(action="join",ticket=ticket))["token"]
            visit=call("/demo",dict(track=4),guest)
            self.assertEqual(visit["state"],"public")
            self.assertNotIn("阿岚",str(visit))
            call("/demo",dict(track=4,role="林舟"),guest,403)
            call("/demo",dict(track=2),host,403)
            call("/demo",dict(track=4,action="reset",version=visit["version"]),host,403)
            def vote(choice):
                return call("/demo",dict(track=4,action="resolve",version=visit["version"],choice=choice),host,0)
            with ThreadPoolExecutor(max_workers=2) as ex:
                self.assertEqual(sorted(ex.map(vote,["S-outdoors","S-indoors"])),[200,400])
            call("/seat",dict(action="revoke",person="访客"),host)
            call("/demo",dict(track=4),guest,403)

    def test_archived_decision_not_confused_with_current_one(self):
        past=str(self.demo.today-timedelta(days=1020))
        d=self.play(4,"archive_case",role="林舟",person="阿岚",value="移到东楼",
                    reason="原场地停电",source="往届会议纪要",due=past,consent=True)
        self.assertEqual(d["state"],"conflict")
        self.assertIn("原场地停电",self.play(4,role="新成员")["handbook"])
        self.assertNotIn("原场地停电",str(self.play(4,role="访客")))
        self.assertNotIn("原场地停电",str(self.play(4,mode="empty")))
        with self.assertRaises(PermissionError):self.play(4,"archive_case",role="新成员",person="林舟",
            value="移动",reason="需要",source="纪要",due=past,consent=True)


class Round16(Scenario):
    def test_timed_expiry_survives_reopen_and_cascades_in_all_modes(self):
        api=attach(self.demo)
        self.play(1,"letter")
        self.play(1,"continue")
        self.play(1,"post")
        expected=self.play(5,"impact",ref="S-promise")["count"]
        with patch("retention.today",return_value=date(2027,2,27)):
            r=self.play(5,"retain",ref="S-promise",value="2",consent=True)
            self.assertEqual(r["retention"]["S-promise"],"2027-03-01")
            self.assertTrue(self.play(1,mode="cloud")["evidence"])
        with patch("retention.today",return_value=date(2027,3,1)):
            self.demo=Showcase(self.folder,reopen=True,cloud=self.demo.cloud)
            self.assertFalse(self.play(1,mode="cloud")["evidence"])
            self.assertFalse(self.play(1)["evidence"])
            d=self.play(5)
            self.assertEqual(d["expired"]["removed"],expected)
            self.assertNotIn("灯油",str(d["expired"]))
            self.assertNotIn("S-promise",d["retention"])
            self.assertFalse(d["expired"]["cloud_deleted"])
            self.assertTrue(self.play(6)["evidence"])
        self.assertTrue(all(a=="search" for a,_ in api.requests))

    def test_user_boundary_does_not_expire_and_replaced_preference_does_not_inherit_expiry(self):
        d=self.play(5,"remember",value="请别再提椰子")
        ref=next(e["ref"] for e in d["editable"] if e["slot"]=="边界")
        with self.assertRaises(PermissionError):self.play(5,"retain",ref=ref,value="1",consent=True)
        old=next(e["ref"] for e in d["editable"] if e["slot"]=="偏好")
        with self.assertRaises(PermissionError):self.play(5,"retain",ref=old,value="1")
        with self.assertRaises(PermissionError):self.play(5,"retain",ref="S-indoors",value="1",consent=True)
        for n in ("-1","1.2","366"):
            with self.assertRaises(ValueError):self.play(5,"retain",ref=old,value=n,consent=True)
        self.play(5,"retain",ref=old,value="1",consent=True)
        d=self.play(5,"save",slot="偏好",ref=old,value="先画个圈")
        self.assertNotIn(old,d["retention"])
        self.assertIn("先画个圈",self.play(2)["answer"])

    def test_profile_deadline_revokes_exam_and_rejects_old_screen(self):
        with patch("retention.today",return_value=date(2027,3,28)):
            ref=next(e["ref"] for e in self.play(5)["editable"] if e["slot"]=="目标")
            from study_return import today
            self.play(2,"schedule",ref=ref,consent=True,value=str(today()+timedelta(days=1)))
            v=self.play(5,"retain",ref=ref,value="1",consent=True)["version"]
        with patch("retention.today",return_value=date(2027,3,29)):
            with self.assertRaises(ValueError):self.play(5,"save",version=v,slot="目标",ref=ref,value="数列极限")
            self.assertNotIn("换元积分",self.play(2)["answer"])
            self.assertNotIn("exam",self.play(5))
            self.assertFalse(self.play(6,question="按当前目标练习").get("short_task"))

    def test_screening_never_persists_the_candidate_or_uses_cloud(self):
        api=attach(self.demo)
        for text,level in [("家在临江巷十四栋","拦截"),("联系我 tina [at] dawn.example","拦截"),
                           ("我正在长期服用某种处方药","拦截"),("我担心资格答辩","仅本人"),
                           ("明天预习积分","一般")]:
            d=self.play(5,"screen",value=text)
            self.assertNotIn(text,str(d))
            self.assertEqual(d["level"],level)
            if level=="拦截":
                with self.assertRaises(ValueError):
                    self.play(3,"import",items=[dict(topic="岸边小队",kind="摘录",source="笔记",day="今天",content=text)])
        with self.assertRaises(PermissionError):self.play(5,"screen",mode="cloud",value="不应发送")
        self.assertEqual(api.requests,[])
        self.assertNotIn("资格答辩",str(self.play(5)))

    def test_protected_save_reopens_and_checks_deletion_without_plaintext_archive(self):
        import sys
        if sys.platform!="win32":self.skipTest("Windows-only DPAPI")
        from demo_server import Server
        vault=self.root/"加密存档.hsv"
        value="先画一个紫色菱形"
        with Server(self.root,vault=vault) as server:
            self.assertTrue(server.settings()["protected"])
            v=server.demo.version
            server.execute("/demo",dict(track=2,version=v,action="remember",value="我喜欢"+value))
            self.assertTrue(vault.is_file())
            self.assertNotIn(value.encode(),vault.read_bytes())
            with self.assertRaises(RuntimeError):Server(self.root,vault=vault)
        with Server(self.root,vault=vault) as s:
            self.assertIn(value,s.execute("/demo",{"track":2})["answer"])
            e=next(e for e in s.execute("/demo",{"track":5})["editable"] if e["slot"]=="偏好")
            s.execute("/demo",dict(track=5,action="forget",slot=e["slot"],ref=e["ref"],version=s.demo.version))
        with Server(self.root,vault=vault) as s:
            self.assertNotIn(value,str(s.execute("/demo",{"track":5})))
        self.assertFalse(any(p.is_dir() and p.name!="demo" for p in self.root.iterdir()))

    def test_corrupt_or_unknown_vault_never_overwritten(self):
        from demo_server import Server
        vault=self.root/"误选.hsv"
        for body in (b"unrelated data",b"HUI-V1\x00corrupt"):
            vault.write_bytes(body)
            with self.assertRaises((RuntimeError,ValueError)):
                with Server(self.root,vault=vault):pass
            self.assertEqual(vault.read_bytes(),body)


class Round17(Scenario):
    prompt="按步骤复盘"

    def _task(self,action="show",**params):
        return self.play(6,action,question=self.prompt,**params)

    def _solve(self,mode="local"):
        from fractions import Fraction
        step=self._task(mode=mode)["diagnostic"]["task"]
        a,b,l,h,n=step["coeff"]
        x,y=a*l+b,a*h+b
        return dict(question_id=step["id"],bounds=f"{x},{y}",factor=str(Fraction(1,a)),
                    total=str(Fraction(y**(n+1)-x**(n+1),a*(n+1))),mode=mode)

    def test_lucky_correct_total_does_not_pass_wrong_work_and_preview_is_dry(self):
        p=self._solve()
        v=self.demo.version
        r=self._task("inspect_steps",**dict(p,bounds="0,2"))
        self.assertEqual(self.demo.version,v)
        check=r["diagnostic"]["feedback"]
        self.assertTrue(check["checks"][-1]["ok"])
        self.assertFalse(check["ok"])
        self.assertEqual(check["suggestion"],"端点代换")
        with self.assertRaises(PermissionError):self._task("save_steps",**p)
        self.assertEqual(self._task()["diagnostic"]["attempts"],0)
        for bad in ("x+1","0/0",""):
            with self.assertRaises(ValueError):self._task("inspect_steps",**dict(p,factor=bad))

    def test_corrected_diagnosis_alters_focus_and_old_sheet_is_rejected(self):
        p=self._solve()
        d=self._task("save_steps",**dict(p,factor="1"),cause="抄写失误",consent=True)["diagnostic"]
        self.assertEqual(d["focus"],"抄写失误")
        self.assertEqual(d["corrections"],1)
        self.assertNotEqual(self._solve()["question_id"],p["question_id"])
        self.assertEqual(self._task()["diagnostic"]["attempts"],1)
        with self.assertRaises(ValueError):self._task("save_steps",**p,consent=True)
        self.assertNotIn(p["bounds"],str(self.play(5)["events"]))
        with self.assertRaises(ValueError):self._task("save_steps",**self._solve(),cause="端点代换",consent=True)

    def test_hints_persist_but_do_not_count_as_independent_recall(self):
        p=self._solve()
        a=self._task("step_hint",question_id=p["question_id"],consent=True)["diagnostic"]
        self.assertIn("hint",a)
        self.demo=Showcase(self.folder,reopen=True)
        b=self._task("save_steps",**p,consent=True)["diagnostic"]
        self.assertEqual((b["assisted"],b["independent"]),(1,0))
        self.assertNotIn("due",b)
        r=self._task("save_steps",**self._solve(),consent=True)["diagnostic"]
        self.assertEqual(r["independent"],1)
        self.assertNotIn("task",r)

    def test_calendar_reviews_expand_then_a_miss_restarts(self):
        day=date(2027,12,30)
        for index,gap in enumerate((1,3,7,14)):
            with patch("step_tutor.today",return_value=day):
                p=self._solve()
                r=self._task("save_steps",**p,consent=True)["diagnostic"]
                self.assertEqual(r["due"],str(day+timedelta(days=gap)))
                self.assertEqual(r["independent"],index+1)
                with self.assertRaises(ValueError):self._task("save_steps",**p,consent=True)
            day+=timedelta(days=gap)
        with patch("step_tutor.today",return_value=day):
            r=self._task("save_steps",**dict(self._solve(),factor="919"),consent=True)["diagnostic"]
            self.assertEqual(r["focus"],"微分系数")
            self.assertEqual(r["streak"],0)
            self.assertIn("task",r)

    def test_loss_of_original_cause_hides_derived_diagnosis_server_and_offline(self):
        api=attach(self.demo)
        p=self._solve("cloud")
        d=self._task("save_steps",**dict(p,bounds="381,382"),consent=True)["diagnostic"]
        self.assertEqual(d["attempts"],1)
        self.assertNotIn("381",str(api.requests))
        api.corrupt="none"
        self.assertNotIn("diagnostic",self._task(mode="cloud"))
        self.assertNotIn("diagnostic",self._task(mode="empty"))
        api.corrupt=""
        self.play(5,"erase",ref="S-error3")
        self.assertEqual(self._task(mode="cloud")["diagnostic"]["attempts"],0)
        self.assertTrue(all(a=="search" for a,_ in api.requests))

    def test_personal_first_attempt_is_not_a_fake_error_and_topic_boundary_stops_it(self):
        self.demo=Showcase(self.root/"first",novice=True)
        self.assertNotIn("diagnostic",self._task())
        self._task("choose_topic",consent=True)
        self.assertEqual(self._task()["diagnostic"]["attempts"],0)
        self.assertFalse(self.play(6).get("cause"))
        self.play(5,"remember",value="请别再提积分")
        self.assertNotIn("diagnostic",self._task())


class Round18(Scenario):
    def net(self,role="调研",area="展厅",command="show",**params):
        return self.play(7,command,role=role,question="接力 · "+area,**params)

    def advance(self,role,area="展厅",mode="local",**kw):
        d=self.net(role,area,mode=mode)
        return self.net(role,area,"run_agent",mode=mode,ref=d["network"]["ticket"],**kw)

    def test_independent_workers_restore_across_reopen_without_raw_private_notes(self):
        r=self.advance("调研")
        self.assertEqual(r["network"]["next"],"产品")
        self.assertNotIn("内部草稿",str(r))
        self.assertFalse(self.net("写作")["evidence"])
        self.demo=Showcase(self.folder,reopen=True)
        with self.assertRaises(ValueError):self.advance("产品")
        self.advance("产品",choice="S-type")
        self.demo=Showcase(self.folder,reopen=True)
        d=self.advance("写作")
        self.assertEqual(d["network"]["next"],"完成")
        self.assertIn("大字优先",d["answer"])
        self.assertIn("离线",d["answer"])
        self.assertNotIn("语音优先",d["answer"])
        self.assertNotIn("内部草稿",str(d))
        self.assertEqual([r["role"] for r in d["network"]["runs"]],["调研","产品","写作"])
        self.assertEqual(d["network"]["processes"],3)
        for r in d["network"]["runs"]:
            self.assertGreater(r["input"],r["refetch"])
            self.assertLessEqual(r["packet"],1024)
            self.assertGreater(r["output"],0)
        self.assertGreater(d["network"]["runs"][-1]["refetch"],0)

    def test_different_project_choices_cannot_cross_even_in_parallel(self):
        for a in ("展厅","步道"):self.advance("调研",a)
        inside=self.net("产品","展厅")["network"]
        outside=self.net("产品","步道")["network"]
        self.assertNotEqual(inside["suggest"],outside["suggest"])
        with self.assertRaises(ValueError):
            self.net("产品","步道","run_agent",ref=inside["ticket"],choice="S-type")
        self.advance("产品","展厅",choice="S-type")
        self.advance("产品","步道",choice="S-audio")
        self.assertIn("大字优先",self.advance("写作","展厅")["answer"])
        self.assertIn("语音优先",self.advance("写作","步道")["answer"])
        self.assertNotIn("步道",self.net("写作","展厅")["answer"])

    def test_only_one_result_commits_concurrently_and_retries_do_not_duplicate(self):
        from concurrent.futures import ThreadPoolExecutor
        a=self.net()["network"]["ticket"]
        instances=[Showcase(self.folder,reopen=True) for i in range(2)]
        def attempt(d):
            try:
                return d.run(dict(track=7,question="接力 · 展厅",action="run_agent",role="调研",ref=a))["notice"]
            except ValueError:
                return "已更新"
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses=list(executor.map(attempt,instances))
        self.assertEqual(len(self.net("产品")["network"]["runs"]),1,responses)
        repeat=self.net("调研","展厅","run_agent",ref=a)
        self.assertIn("不重复",repeat["notice"])
        self.assertEqual(len(self.net("产品")["network"]["runs"]),1)

    def test_corrupt_packet_or_changed_verdict_blocks_final_text(self):
        self.advance("调研")
        self.advance("产品",choice="S-type")
        with closing(sqlite3.connect(self.demo.db)) as db,db:
            db.execute("UPDATE relay_jobs SET packet='{}' WHERE area='展厅'")
        self.assertTrue(self.net("写作")["network"]["invalid"])
        self.assertNotIn("大字优先",self.net("写作")["answer"])
        with self.assertRaises(ValueError):self.advance("写作")
        self.net("调研","展厅","restart_agents",consent=True)
        self.advance("调研")
        self.play(7,"resolve",role="产品",choice="S-audio")
        self.assertFalse(self.net("产品")["evidence"])
        self.advance("调研")
        with self.assertRaises(ValueError):self.advance("产品",choice="S-type")
        self.advance("产品")
        self.assertIn("语音优先",self.advance("写作")["answer"])

    def test_empty_remote_and_seven_day_timeout_return_no_work_product(self):
        from relay_jobs import today
        api=attach(self.demo)
        for role in ("调研","产品","写作"):
            self.advance(role,mode="cloud",**({"choice":"S-type"} if role=="产品" else {}))
        self.assertFalse(self.net("写作",mode="local")["evidence"])
        api.corrupt="none"
        for mode in ("cloud","empty"):
            d=self.net("写作",mode=mode)
            self.assertNotIn("network",d)
            self.assertNotIn("大字优先",str(d))
        api.corrupt=""
        with patch("relay_jobs.today",return_value=today()+timedelta(days=7)):
            self.assertNotIn("大字优先",self.net("写作",mode="cloud")["answer"])

    def test_worker_failure_does_not_publish_or_advance(self):
        with patch("relay_jobs.dispatch",side_effect=RuntimeError("模拟工作进程中断")):
            with self.assertRaises(RuntimeError):self.advance("调研")
        self.assertFalse(self.net("产品")["evidence"])
        self.assertEqual(self.advance("调研")["network"]["next"],"产品")


class Round19(Scenario):
    def _mark(self,t,choice=None,**kwargs):
        def send(action,**more):
            return self.demo.moment(dict(track=t,version=self.demo.version,action=action,**more))
        options=send("status")["options"]
        p=send("draft",choice=choice or options[0])
        accepted=send("publish",ref=p["ref"],consent=True)
        self.assertEqual(accepted["state"],"accepted")
        self.assertNotIn(p["text"],str(accepted))
        r=send("confirm")
        self.assertEqual(r["state"],"ready")
        return p

    def test_dynamic_student_flow_no_local_plaintext_and_reopen(self):
        api=attach(self.demo)
        p=self._mark(2,"平面向量")
        self.assertEqual([r for r,_ in api.requests].count("add"),1)
        self.assertNotIn(p["text"].encode(),self.demo.db.read_bytes())
        self.assertNotIn("平面向量".encode(),self.demo.db.read_bytes())
        self.demo=Showcase(self.folder,reopen=True,cloud=self.demo.cloud)
        d=self.play(2,"compare",mode="cloud")
        self.assertIn("平面向量",d["answer"])
        self.assertNotIn("换元积分",d["answer"])
        self.assertNotIn("平面向量",d["comparison"]["without"])
        self.assertTrue(d["trace"]["live"])
        self.assertIn("换元积分",self.play(2)["answer"])
        lesson=self.play(6,question="按当前目标练习",mode="cloud")
        self.assertEqual(lesson["short_task"]["topic"],"平面向量")
        entry=self.play(5,mode="cloud")
        self.assertEqual(next(e for e in entry["editable"] if e["slot"]=="目标")["value"],"平面向量")
        self.demo.moment(dict(track=5,version=self.demo.version,consent=True,action="detach"))
        d=self.play(2,mode="cloud")
        self.assertNotIn("平面向量",d["answer"])
        self.assertNotIn("换元积分",d["answer"])
        self.assertNotIn("short_task",self.play(6,question="按当前目标练习",mode="cloud"))
        self.assertFalse(self.demo.moment(dict(track=2,action="status"))["cloud_deleted"])

    def test_new_facts_change_other_five_scenes_but_guest_never_sees_club(self):
        api=attach(self.demo)
        for track in (1,3,4,6,7):self._mark(track)
        self.assertEqual(self.play(1,mode="cloud")["forecast"]["paths"][0]["scene"],"watch")
        self.assertEqual(self.play(1,"兑现",mode="cloud")["scene"],"watch")
        note=self.play(3,mode="cloud",question="潮汐计划后来有什么进展")
        self.assertTrue(any(e["ref"].startswith("M-") for e in note["evidence"]))
        self.assertIn("雨棚",self.play(4,mode="cloud")["handbook"])
        self.assertNotIn("雨棚",str(self.play(4,role="访客",mode="cloud")))
        self.assertEqual(self.play(6,mode="cloud")["cause"],"遗漏常数因子")
        self.assertIn("字幕",str(self.play(7,mode="cloud")["evidence"]))
        self.assertNotIn("字幕",str(self.play(7)["evidence"]))
        for t in (1,3,4,6,7):
            r=self.play(t,"compare",mode="cloud")
            self.assertTrue(r["comparison"]["changed"])
            self.assertFalse(r["comparison"]["without_hits"])

    def test_altered_remote_source_fails_closed_without_promoting_stale_goal(self):
        api=attach(self.demo)
        p=self._mark(2,"数列极限")
        key=next(k for k,v in api.messages.items() if v==p["text"])
        api.messages[key]=p["text"].replace("数列极限","平面向量")
        d=self.play(2,mode="cloud")
        self.assertNotIn("数列极限",d["answer"])
        self.assertNotIn("换元积分",d["answer"])
        self.assertNotIn("平面向量",d["answer"])
        self.assertTrue(any(b["sources"]==0 for b in d["trace"]["remote"]))
        self.assertFalse(self.play(2,mode="cloud",question="我累了")["trace"]["remote"])

    def test_strict_preview_consent_and_uncertain_add_never_retried(self):
        api=attach(self.demo)
        def send(action,**more):
            return self.demo.moment(dict(track=3,action=action,version=self.demo.version,**more))
        with self.assertRaises(ValueError):send("draft",choice="这是外来未授权的文本")
        p=send("draft",choice=send("status")["options"][0])
        for extra in (dict(ref=p["ref"]),dict(ref="E-xyz",consent=True)):
            with self.assertRaises(PermissionError):send("publish",**extra)
        with patch.object(api,"write_fact",side_effect=TimeoutError("test lost ACK")) as interrupted:
            with self.assertRaises(TimeoutError):send("publish",ref=p["ref"],consent=True)
            with self.assertRaises(ValueError):send("publish",ref=p["ref"],consent=True)
            self.assertEqual(interrupted.call_count,1)
        self.assertEqual(send("status")["state"],"uncertain")
        self.assertFalse(api.requests)

    def test_server_never_publishes_from_local_or_locked_account(self):
        from demo_server import Server
        wire=attach(self.demo)
        for kwargs in ({},{"allow_trial":True,"lock_role":"林舟"}):
            with Server(self.root,cloud=self.demo.cloud,**kwargs) as s:
                with self.assertRaises(PermissionError):
                    s.execute("/moment",dict(track=2,action="draft",choice="平面向量",version=s.demo.version))
        self.assertFalse(wire.requests)

    def test_timed_out_confirmation_resume_and_detached_children_stay_out(self):
        api=attach(self.demo)
        def send(action,**kwargs):
            return self.demo.moment(dict(track=1,action=action,version=self.demo.version,**kwargs))
        p=send("draft",choice=send("status")["options"][0])
        send("publish",ref=p["ref"],consent=True)
        with patch.object(api,"wait",side_effect=TimeoutError()):
            self.assertTrue(send("confirm")["waiting"])
        self.demo=Showcase(self.folder,reopen=True,cloud=self.demo.cloud)
        send("confirm")
        self.play(1,"兑现",mode="cloud")
        self.play(1,"continue",mode="cloud")
        r=send("detach",consent=True)
        self.assertGreaterEqual(r["removed"],3)
        self.assertNotIn("观星台",str(self.play(1,mode="cloud")["answer"]))
        self.assertNotIn("观星台",str(self.play(2,question="还记得我们的约定吗",mode="cloud")))
        self.assertEqual([r for r,_ in api.requests].count("add"),1)


class Round20(Scenario):
    def test_seven_single_source_diagnostics_no_repeat_queries_and_no_text(self):
        api=attach(self.demo)
        v=self.demo.version
        for t in range(1,8):
            r=self.play(t,"audit",mode="cloud")
            self.assertEqual(r["inspected"],t)
            row=r["checks"][t-1]
            self.assertTrue(row["task_changed"])
            self.assertEqual(row["hits"],row["task"]+row["wording"]+row["unchanged"])
            self.assertGreater(row["task"],0)
            self.assertTrue(row["complete"])
        self.assertEqual(self.demo.version,v)
        self.assertEqual([k for k,_ in api.requests],["search"]*7)
        self.assertEqual(r["tested"],20)
        for field in ("answer","evidence","question","小满","换元积分","S-","C-","阿岚","星星"):
            self.assertNotIn(field,str(r))

    def test_does_not_grade_a_salutation_or_an_unused_duplicate_as_a_task_change(self):
        result=self.play(2,"compare")
        self.assertEqual(result["next_lesson"]["style"],"independent")
        self.assertEqual(result["next_lesson"]["entry"],"按我的习惯练习")
        name=next(e["ref"] for e in result["evidence"] if e["kind"]=="称呼")
        probe=self.play(2,"lens",ref=name)["lens"]
        self.assertFalse(probe["action_changed"])
        self.assertTrue(probe["answer_changed"])
        r=self.play(2,"audit")["checks"][1]
        self.assertEqual((r["task"],r["wording"],r["unchanged"]),(2,1,0))
        r=self.play(6,"audit")["checks"][5]
        self.assertEqual((r["task"],r["wording"],r["unchanged"]),(1,0,1))
        salute=self.play(2,"compare",question="我叫什么名字")
        self.assertIn("你希望我叫你小满",salute["answer"])
        self.assertFalse(salute["comparison"]["task_changed"])
        self.assertFalse(self.play(2,"checklist")["checks"][1]["complete"])
        self.assertNotIn("next_lesson",self.play(2,question="我好累"))
        self.assertNotIn("next_lesson",self.play(2,mode="empty"))

    def test_unavailable_cloud_replaces_pass_on_retry_even_if_no_result_to_render(self):
        api=attach(self.demo)
        self.play(2,"compare",mode="cloud")
        with patch.object(api,"search_records",side_effect=TimeoutError("do not show me")):
            with self.assertRaises(TimeoutError):self.play(2,"compare",mode="cloud")
        r=self.play(2,"checklist",mode="cloud")
        self.assertEqual(r["completed"],0)
        self.assertEqual(r["checks"][1]["state"],"核验中断")
        self.assertNotIn("do not show me",str(r))
        self.play(2,"compare",mode="cloud")
        api.corrupt="none"
        self.play(2,mode="cloud")
        self.assertFalse(self.play(2,"checklist",mode="cloud")["completed"])

    def test_partial_source_loss_is_not_a_success_despite_answer_difference(self):
        api=attach(self.demo)
        r=self.play(2,"compare",mode="cloud",question="我上次错在哪步")
        self.assertEqual(len(r["trace"]["remote"]),2)
        uid=self.demo.cloud.receipt("practice")["uid"]
        for k in api.messages:
            if k[0]==uid:api.messages[k]="empty"
        r=self.play(2,"compare",mode="cloud",question="我上次错在哪步")
        self.assertTrue(r["comparison"]["changed"])
        self.assertTrue(r["evidence"])
        summary=self.play(2,"checklist",mode="cloud")
        self.assertEqual(summary["completed"],0)
        self.assertEqual(summary["checks"][1]["state"],"来源不全")
        self.assertFalse(summary["checks"][1]["complete"])

    def test_cannot_mix_mutated_snapshot_or_member_view_or_store_the_query(self):
        api=attach(self.demo)
        v=self.demo.version
        self.play(3,"audit")
        self.play(2,"remember",value="叫我阿云")
        r=self.play(2,"checklist")
        self.assertFalse(r["tested"])
        with self.assertRaises(ValueError):self.play(2,"audit",version=v)
        with self.assertRaises(ValueError):self.play(1,"audit",mode="empty")
        lock=Showcase(self.folder,cloud=self.demo.cloud,reopen=True,lock_role="访客")
        with self.assertRaises(PermissionError):lock.run(dict(track=4,role="访客",mode="cloud",action="audit"))
        with self.assertRaises(PermissionError):self.play(4,"audit",mode="cloud",role="林舟")
        with self.assertRaises(ValueError):self.play(2,"audit",mode="cloud",question="阿云的提问")
        self.assertFalse(api.requests)

    def test_retraction_is_reflected_in_downstream_actions_and_assignment_when_reopened(self):
        self.play(5,"forget",slot="偏好",ref=next(x["ref"] for x in self.play(5)["editable"] if x["slot"]=="偏好"))
        self.demo=Showcase(self.folder,reopen=True)
        self.assertEqual(self.play(2)["next_lesson"]["style"],"unspecified")
        self.play(5,"forget",slot="目标",ref=next(x["ref"] for x in self.play(5)["editable"] if x["slot"]=="目标"))
        self.assertNotIn("next_lesson",self.play(2))
        r=self.play(2,"audit")["checks"][1]
        self.assertEqual(r["task"],0)
        self.assertFalse(r["task_changed"])
        self.assertFalse(r["complete"])

    def test_full_default_audit_stops_if_no_cloud_evidence_and_never_awards_premature_credit(self):
        api=attach(self.demo)
        api.corrupt="none"
        for t in range(1,8):r=self.play(t,"audit",mode="cloud")
        self.assertTrue(all(row["state"]=="未取得依据" for row in r["checks"]))
        self.assertFalse(r["inspected"] or r["completed"] or r["tested"])
        self.assertEqual(len(api.requests),7)
        self.assertNotIn("S-",str(r))
        api.corrupt=""
        self.play(2,"audit",mode="cloud")
        self.play(2,"compare",mode="cloud",question="我累了")
        self.assertFalse(self.play(2,"checklist",mode="cloud")["inspected"])
