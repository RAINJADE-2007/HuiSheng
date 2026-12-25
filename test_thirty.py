"""Round 21–30 jury challenges. Never contact the memory service."""
from datetime import date, timedelta
from contextlib import closing
from pathlib import Path
import json
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from showcase import Showcase


class Thirty(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.app=Showcase(self.root/'a')
        self.day=self.app.today

    def call(self,track,action='show',**kw):
        return self.app.run(dict(track=track,action=action,**kw))

    def find(self,text,when='不限',src='不限',**kw):
        return self.call(3,question=f'循线找|{when}|{src}|{text}',**kw)

    def add(self,topic,text,source='日记',days=0,kind='摘录'):
        return self.app.store.save('private','小满',topic,kind,self.day-timedelta(days=days),source,text)


class Round21(Thirty):
    def test_forgot_project(self):
        r=self.find('港区 信号 地图')
        self.assertEqual(r['evidence'][0]['ref'],'S-journal')
        self.assertIn('信号',r['guide'][0]['matches'])

    def test_exact_and_excluded(self):
        self.add('火柴小组','旧馆靠近港区，地图有标记。')
        r=self.find('“港区” -旧馆')
        self.assertEqual({x['ref'] for x in r['evidence']},{'S-journal','S-minutes'})

    def test_filter_first(self):
        self.add('火柴小组','港区地图新修路。','笔记')
        r=self.find('港区地图','上周','日记')
        self.assertEqual([x['ref'] for x in r['evidence']],['S-journal'])
        self.assertFalse(self.find('港区地图','明天')['evidence'])

    def test_trace_empty_and_drop(self):
        r=self.find('地图',action='compare')
        self.assertTrue(r['comparison']['task_changed'])
        self.assertEqual(r['comparison']['without_hits'],0)
        masked=self.find('地图',action='lens',ref='S-chat')['lens']
        self.assertNotIn('S-chat',masked['remaining'])
        self.assertIn('S-journal',masked['remaining'])

    def test_same_topic_not_all_private_events(self):
        self.app.store.save('private','小满','潮汐计划','错题',self.day,'练习','盐田速率')
        self.assertFalse(self.find('盐田速率')['evidence'])
        self.assertIn('线索',self.find('火星上空')['headline'])

    def test_ties_and_boundaries(self):
        for i in range(9):self.add('海盐小组'+str(i),'沉积速率逐年上升'+str(i))
        r=self.find('沉积速率')
        self.assertEqual(len(r['evidence']),3)
        self.assertEqual(r['evidence'],self.find('沉积速率')['evidence'])
        self.call(2,'remember',value='请别再提沉积速率')
        self.assertFalse(self.find('沉积速率')['evidence'])

class Round22(Thirty):
    log="# 海风清单\n昨天\n09:18 乔安：因为木梁松动，先围挡。\n  等待检测。\n09:21 易溪：决定在北桥集合。\n今天\n08:00 易溪：易溪负责联络。"

    def test_multiline_and_location(self):
        data=self.call(3,'preview_file',format='log',value=self.log)
        self.assertEqual([r["kind"] for r in data["rows"]],['原因','决定','待办'])
        first=data['rows'][0]
        self.assertEqual([first["extra"][k] for k in ('line','end','clock')],[3,4,'09:18'])
        self.assertEqual(first['content'],'因为木梁松动，先围挡。 等待检测。')
        self.assertEqual(first['day'],str(self.day-timedelta(days=1)))
        self.assertNotIn('海风清单',self.call(3)['topics'])

    def test_ambiguous_rejection_and_distinct_times(self):
        with self.assertRaises(ValueError):
            self.call(3,'commit_file',consent=True,format='log',value=self.log+'\n无署名的下一句话')
        self.assertNotIn('海风清单',self.call(3)['topics'])
        for _ in range(2):
            self.call(3,'commit_file',consent=True,format='log',value=self.log+'\n09:05 易溪：易溪负责联络。')
        records=self.app.store.read('小满','海风清单',self.day)
        self.assertEqual(len(records),4)

    def test_question_and_retracted_claims(self):
        for text in ('暂未决定去海边。','不再负责联络。','之前的决定作废。','还没完成复核。'):
            row=self.call(3,'preview_file',format='chat',value='昨天 21:15 安安：[石桥计划] '+text)['rows'][0]
            self.assertEqual(row['kind'],'摘录')

    def test_source_sequence(self):
        r=self.call(3,question='决策脉络|潮汐计划')
        self.assertEqual([x['ref'] for x in r['evidence']],['S-journal','S-chat','S-minutes'])
        self.assertEqual(r['thread']['state'],'有后续')
        self.assertTrue(r['thread']['why'])
        self.assertNotIn('因此',r['answer'])

    def test_conflicting_sources_not_hidden(self):
        item=self.add('潮汐计划','决定改用纸质地图。','纪要',0,'决定')
        r=self.call(3,question='决策脉络|潮汐计划')
        self.assertEqual(r['thread']['state'],'决定有多个版本')
        self.assertEqual({x['ref'] for x in r['evidence'] if x['kind']=='决定'},{item,'S-chat'})
        self.assertIn('待核',r['warning'])
        self.call(3,'erase',ref=item)
        self.assertEqual(self.call(3,question='决策脉络|潮汐计划')['thread']['state'],'有后续')

    def test_later_cause_and_earlier_task(self):
        self.add('鲸歌计划','禾禾负责灯光。','笔记',2,'待办')
        self.add('鲸歌计划','决定换场。','纪要',1,'决定')
        self.add('鲸歌计划','因为天气不佳。','日记',0,'原因')
        r=self.call(3,question='决策脉络|鲸歌计划')
        self.assertFalse(r['thread']['why'])
        self.assertEqual([x['kind'] for x in r['evidence']],['决定'])
        self.assertEqual(r['thread']['state'],'未见后续')

    def test_same_name_tasks_keep_context(self):
        for name,text in [('山林小组','鹿鸣负责路线。'),('蓝鲸小组','鹿鸣负责校对。')]:
            self.add(name,text,'纪要',0,'待办')
        r=self.call(3,question='跨项目查鹿鸣的待办')
        self.assertEqual(r['person_scopes'],['山林小组','蓝鲸小组'])
        r=self.call(3,question='只看项目|山林小组|跨项目查鹿鸣的待办')
        self.assertEqual([x['topic'] for x in r['evidence']],['山林小组'])

class Round23(Thirty):
    log='昨天 11:00 乔安: 我焦虑失眠。\n昨天 11:01 易溪: 决定安排侧门分流。\n今天 09:31 闻溪: 乔安负责疏散引导。\n今天 10:00 乔安: 踩坑：投影接口不匹配。\n今天 10:21 安安: 也许去后门？'

    def resolve(self):
        return self.call(4,'resolve',role='林舟',choice='S-indoors')

    def submit(self):
        self.resolve()
        return self.call(4,'clip_submit',role='阿岚',value=self.log,choice='2',consent=True)['drafts'][0]['ref']

    def test_no_raw_dumps(self):
        self.resolve()
        p=self.call(4,'clip_preview',role='阿岚',value=self.log)
        self.assertEqual([x['type'] for x in p['choices']],['决议','待办','踩坑'])
        self.assertEqual(p['omitted'],2)
        self.assertNotIn('失眠',str(p))
        self.assertNotIn('侧门',self.call(4,role='林舟')['handbook'])

    def test_unpublished_until_review(self):
        ref=self.submit()
        self.assertNotIn('侧门',str(self.call(4,role='新成员')))
        self.assertNotIn('侧门',self.call(4,role='林舟')['handbook'])
        self.assertFalse(any(r["ref"]==ref for r in self.app.store.read("新成员","迎新日",self.day)))
        with self.assertRaises(PermissionError):
            self.call(4,'clip_approve',role='阿岚',ref=ref)
        self.call(4,'clip_approve',role='林舟',ref=ref)
        new=self.call(4,role='新成员')
        self.assertIn('侧门',new['handbook'])
        self.assertEqual(new['decision'],'图书馆报告厅')
        self.assertIn('易溪',new['handbook'])
        self.assertNotIn('侧门',str(self.call(4,role='访客')))

    def test_decline_then_remove(self):
        ref=self.submit()
        self.call(4,'clip_reject',role='林舟',ref=ref)
        self.assertNotIn('侧门',str(self.call(4,role='阿岚')))
        with closing(sqlite3.connect(self.app.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM events WHERE ref=?",(ref,)).fetchone()[0],0)

    def test_revoked_source_after_publishing(self):
        ref=self.submit()
        self.call(4,'clip_approve',role='林舟',ref=ref)
        with self.assertRaises(PermissionError):
            self.call(4,'clip_revoke',role='新成员',ref=ref)
        self.call(4,'clip_revoke',role='阿岚',ref=ref)
        self.assertNotIn('侧门',str(self.call(4,role='林舟')))

    def test_binding_and_repeat(self):
        ref=self.submit()
        with self.assertRaises(ValueError):
            self.call(4,'clip_submit',role='阿岚',value=self.log,choice='2',consent=True)
        self.call(4,'resolve',role='林舟',choice='S-outdoors')
        self.assertNotIn('侧门',str(self.call(4,role='林舟')))
        with self.assertRaises(ValueError):
            self.call(4,'clip_approve',role='林舟',ref=ref)

    def test_no_preview_for_visitors(self):
        self.resolve()
        for who in ('新成员','访客','林舟'):
            with self.assertRaises(PermissionError):
                self.call(4,'clip_preview',role=who,value=self.log)
        with self.assertRaises(PermissionError):
            self.call(4,'clip_submit',role='阿岚',value=self.log,choice='2')

    def test_personal_and_vague_facts(self):
        self.resolve()
        for text in ('他周末正在住院。','邻居听说闻溪负责文案。','他情绪不稳定，决定换人。','没有决定明天出席。','电话号为 123456 负责采购'):
            out=self.call(4,'clip_preview',role='阿岚',value='今天 12:10 乔安: '+text)
            self.assertEqual(out['choices'],[])
            self.assertNotIn(text,str(out))

class Round24(Thirty):
    def pairing(self):
        self.other=Showcase(self.root/'b')
        self.call(4,'resolve',choice='S-indoors',role='林舟')
        self.call(4,'assign',person='阿岚',role='林舟',due=str(self.day),value='后台核查名单')
        self.call(4,'assign',person='新成员',role='林舟',due=str(self.day),value='绘制路线图')
        self.code=self.receive('pair_start')['code']
        out=self.call(4,'pair_seal',role='林舟',value=self.code,consent=True)
        self.packet=out['sealed']
        return out

    def receive(self,action,**kw):
        return self.other.run(dict(track=4,action=action,role='新成员',**kw))

    def test_separate_instances_minimal_data(self):
        self.pairing()
        self.assertNotIn('路线图',self.packet)
        r=self.receive('pair_open',value=self.packet)
        self.assertIn('绘制路线图',str(r))
        self.assertIn('图书馆报告厅',str(r))
        self.assertNotIn('后台',str(r))
        self.assertNotIn('露天广场',str(r))
        self.assertNotIn('小满',str(r))
        self.assertFalse(self.call(4,role='林舟').get('signoff'))

    def test_active_receipt_and_replay(self):
        self.pairing()
        self.receive('pair_open',value=self.packet)
        ack=self.receive('pair_ack',consent=True)['ack']
        self.call(4,'pair_verify',role='林舟',value=ack)
        self.assertTrue(self.call(4,role='林舟')['signoff'])
        self.assertNotIn('signoff',self.call(4,role='访客'))
        with self.assertRaises(ValueError):self.call(4,'pair_verify',role='林舟',value=ack)
        self.call(4,'resolve',role='林舟',choice='S-outdoors')
        self.assertNotIn('signoff',self.call(4,role='林舟'))

    def test_wrong_or_changed_package(self):
        self.pairing()
        with self.assertRaises(ValueError):self.receive('pair_open',value=self.packet[:22]+'ZZZZ'+self.packet[26:])
        self.receive('pair_start')
        with self.assertRaises(ValueError):self.receive('pair_open',value=self.packet)

    def test_single_use_and_expiry(self):
        self.pairing()
        self.receive('pair_open',value=self.packet)
        with self.assertRaises(ValueError):self.receive('pair_open',value=self.packet)
        with patch('club_bridge.now',return_value=10**10):
            with self.assertRaises(ValueError):self.receive('pair_ack',consent=True)

    def test_old_task_receipt_disallowed(self):
        self.pairing()
        self.receive('pair_open',value=self.packet)
        ack=self.receive('pair_ack',consent=True)['ack']
        self.call(4,'assign',person='新成员',role='林舟',due=str(self.day),value='开场引导')
        with self.assertRaises(ValueError):self.call(4,'pair_verify',role='林舟',value=ack)

    def test_scoped_and_confirmed(self):
        self.pairing()
        for who in ('阿岚','访客','新成员'):
            with self.assertRaises(PermissionError):
                self.call(4,'pair_seal',role=who,value=self.code,consent=True)
        with self.assertRaises(PermissionError):
            self.call(4,'pair_seal',role='林舟',value=self.code)
        with self.assertRaises(PermissionError):
            self.call(4,'pair_start',role='访客')
        with self.assertRaises(PermissionError):
            self.call(4,'pair_start',role='新成员',mode='empty')

class Round25(Thirty):
    def frac(self,action='show',**kw):
        return self.call(6,action,question='分数阶梯',**kw)

    def submit(self,action="frac_save",**overrides):
        sheet=self.frac()['fraction']['task']
        return self.frac(action,**(dict(question_id=sheet['id'],base="12",left="9",right="2",total="7/12",consent=True)|overrides))

    def test_from_evidence_not_from_air(self):
        r=self.frac()
        self.assertEqual(r["fraction"]["task"]["coeff"],[3,4,1,6])
        self.assertEqual([e['ref'] for e in r['evidence']],['S-error2'])
        self.assertTrue(r["fraction"]["initial"])
        self.assertFalse(self.frac(mode='empty').get('fraction'))
        self.assertTrue(self.frac('compare')['comparison']['task_changed'])
        self.assertNotIn('fraction',self.frac(mode='empty'))

    def test_valid_nonminimal_common_base(self):
        r=self.submit('frac_check',base='24',left='18',right='4')
        self.assertTrue(r['fraction']['feedback']['correct'])
        r=self.submit(base='24',left='18',right='4')
        self.assertEqual(r['fraction']['independent'],1)
        self.assertIn("7/12",r['fraction']['worked'][-1])
        self.assertNotEqual(r["fraction"]["task"]["coeff"],[3,4,1,6])

    def test_final_right_but_lost_factor(self):
        r=self.submit('frac_check',left='3')
        self.assertEqual(r['fraction']['feedback']['first'],'等值改写')
        self.assertTrue(r['fraction']['feedback']['checks'][-1])
        r=self.submit(left='3')
        self.assertEqual(r["fraction"]["focus"],'等值改写')
        self.assertIn('等值改写',r['fraction']['task']['skills'])
        self.assertNotIn('7/12',str(self.app.store.private_rows("小满")))

    def test_equivalent_unreduced_distinct(self):
        r=self.submit(total='14/24')
        self.assertEqual(r['fraction']['focus'],'约成最简')
        self.assertIn('约成最简',r['fraction']['task']['skills'])
        self.assertEqual(r['fraction']['independent'],0)

    def test_format_no_write(self):
        for values in (dict(base='0'),dict(base='2.1'),dict(left='五'),dict(total='1/0'),dict(total='3.4')):
            with self.assertRaises(ValueError):self.submit(**values)
        self.assertEqual(self.frac()['fraction']['attempts'],0)
        with self.assertRaises(PermissionError):self.submit(consent=False)

    def test_hints_reopen_and_forget(self):
        ref=self.frac()['fraction']['task']['id']
        self.frac('frac_hint',question_id=ref,consent=True)
        self.app=Showcase(self.root/'a',reopen=True)
        r=self.submit()
        self.assertEqual(r['fraction']['assisted'],1)
        self.assertEqual(r['fraction']['independent'],0)
        self.call(6,'erase',ref='S-error2')
        self.assertNotIn('fraction',self.frac())
        self.assertFalse(any(x['kind']=='分数复盘' for x in self.app.store.private_rows('小满')))

    def test_learner_controls_label(self):
        r=self.submit(left='3',cause='抄写失误')
        self.assertEqual(r['fraction']['focus'],'抄写失误')
        self.assertTrue(r['fraction']['relabelled'])
        self.call(2,'remember',value='请别再提分数')
        self.assertNotIn('fraction',self.frac())

    def test_no_history_is_a_choice(self):
        self.app=Showcase(self.root/'blank',novice=True)
        self.assertNotIn('fraction',self.frac())
        r=self.frac('frac_begin',consent=True)
        self.assertEqual(r['fraction']['attempts'],0)
        self.assertEqual(r['evidence'][0]['kind'],'分数起点')

class Round26(Thirty):
    def step(self,action='show',**kwargs):
        return self.call(6,action,question='按步骤复盘',**kwargs)

    def attempt(self,correct=False):
        ident=self.step()['diagnostic']['task']['id']
        return dict(question_id=ident,bounds="1,5" if correct else "0,2",factor="1/2",total="6")

    def month(self,action='show',**kw):
        return self.call(6,action,question='我的学习月历',**kw)

    def test_correcting_after_preview_not_independent(self):
        self.step('inspect_steps',**self.attempt())
        r=self.step('save_steps',**self.attempt(True),consent=True)
        self.assertEqual(r['diagnostic']['independent'],0)
        self.assertEqual(r['diagnostic']['revised'],1)
        self.assertIn('task',r['diagnostic'])
        self.assertEqual(self.month()['learning']['revised'],1)

    def test_modified_fractions(self):
        f=lambda act,**kw:self.call(6,act,question="分数阶梯",**kw)
        p=dict(base='12',left='3',right='2',total='7/12',question_id=f('show')['fraction']['task']['id'])
        f('frac_check',**p)
        r=f('frac_save',consent=True,**dict(p,left='9'))
        self.assertEqual(r['fraction']['independent'],0)
        self.assertEqual(self.month()['learning']['revised'],1)

    def test_day_one_and_sample(self):
        new=Showcase(self.root/'first',novice=True)
        self.assertEqual(new.run(dict(track=6,question='我的学习月历'))['learning']['own'],0)
        r=self.month()
        self.assertEqual(r['learning']['seed'],3)
        self.assertEqual(r['learning']['own'],0)
        self.assertEqual(len(r['learning']['calendar']),30)
        self.assertEqual(self.month(mode='empty')['learning']['seed'],0)
        self.assertTrue(self.month('compare')['comparison']['task_changed'])

    def test_own_pattern_and_parent_removal(self):
        r=self.step('save_steps',**self.attempt(),consent=True,thought="直接沿用原区间")
        self.assertEqual(self.month()['learning']['strategies'][0]['label'],'直接沿用原区间')
        self.assertEqual(self.month()['learning']['own'],1)
        self.assertEqual(self.month()['learning']['next'],'按步骤复盘')
        self.call(6,'erase',ref=r['evidence'][0]['ref'])
        self.assertEqual(self.month()['learning']['own'],0)
        self.assertNotIn('直接沿用原区间',str(self.month()))
        with self.assertRaises(ValueError):self.step('save_steps',**self.attempt(),consent=True,thought="任意输入")

    def test_minimal_export_is_opt_in(self):
        self.step('save_steps',**self.attempt(),consent=True,thought="直接沿用原区间")
        with self.assertRaises(PermissionError):self.month("share_learning")
        private=self.month('share_learning',consent=True)['summary']
        for term in ('小满','区间','S-error','个人','直接沿用','原因','202','上周'):
            self.assertNotIn(term,str(private))
        self.assertEqual(private['confirmed'],1)
        self.assertNotIn('summary',self.month())
        self.call(2,'remember',value='请别再提数学')
        self.assertEqual(self.month()['learning']['own'],0)
        with self.assertRaises(PermissionError):self.month('share_learning',consent=True)

    def test_real_time_review_boundary(self):
        start=date(2027,12,30)
        with patch("step_tutor.today",return_value=start):
            self.step('save_steps',**self.attempt(True),consent=True)
        with patch("step_tutor.today",return_value=start+timedelta(days=1)):
            m=self.month()['learning']
            self.assertTrue(m['due_now'])
            self.assertEqual(m['independent'],1)
            self.assertEqual(m['next'],'按步骤复盘')
        with patch("step_tutor.today",return_value=start+timedelta(days=30)):
            m=self.month()['learning']
            self.assertEqual(m['own'],0)
            self.assertTrue(m["due_now"])

    def test_hint_date_not_a_completed_item(self):
        self.step("step_hint",consent=True,question_id=self.attempt()['question_id'])
        self.assertEqual(self.month()['learning']['own'],0)
        self.step('save_steps',**self.attempt(True),consent=True)
        x=self.month()['learning']
        self.assertEqual((x['assisted'],x['independent'],x['own']),(1,0,1))

class Round27(Thirty):
    def opening(self,lie=True,apology=True):
        for move in ("letter","失约","continue","post","report_yes" if lie else "report_no","dawn"):
            r=self.call(1,move)
        if lie and apology:r=self.call(1,"apologize")
        return r

    def vow(self,words='这次我答应守好塔灯'):
        return self.call(1,"fog_promise",value=words,consent=True)

    def test_cannot_skip_repair(self):
        self.opening(apology=False)
        with self.assertRaises(ValueError):self.vow()
        r=self.call(1,'apologize')
        self.assertEqual(r['fog']['stage'],'ask')
        self.assertEqual(r['fog']['trust'],'重建')

    def test_own_promise_conflict_and_unambiguous(self):
        self.opening()
        for v in ('也许我会守灯','我不想守灯','他说我答应守灯','我答应守灯，也答应鸣铃','我答应守灯吗','我答应守灯但其实不去'):
            with self.assertRaises(ValueError):self.vow(v)
        r=self.vow('今夜我来敲响铜铃')
        self.assertEqual(r['fog']['pledge'],'鸣铃')
        self.assertEqual(r['fog']['stage'],'choose')
        with self.assertRaises(ValueError):self.vow()

    def test_promises_change_the_same_deed(self):
        self.opening()
        first=self.vow()
        ref=first['fog']['ref']
        r=self.call(1,'fog_light')
        self.assertEqual(r['fog']['route'],'并肩值守')
        self.call(1,'erase',ref=ref)
        self.vow('我保证鸣铃')
        other=self.call(1,'fog_light')
        self.assertEqual(other['fog']['route'],'重新约定')
        self.assertNotEqual(r['answer'],other['answer'])

    def test_apology_and_honesty_different_next_role(self):
        self.opening(lie=False)
        r=self.vow()
        self.assertEqual(r['fog']['trust'],'坦诚')
        self.assertEqual(self.call(1,'fog_light')['fog']['route'],'领航')

    def test_follow_up_and_withdraw(self):
        r=self.opening()
        self.vow()
        self.call(1,'fog_light')
        q='还记得雾夜吗'
        self.assertIn('并肩值守',self.call(2,question=q)['answer'])
        self.call(1,'erase',ref=r['expedition']['ref'])
        self.assertNotIn('并肩值守',str(self.call(2,question=q)))
        self.assertNotIn('fog',self.call(1))

    def test_forgetting_and_lens(self):
        self.opening()
        r=self.vow()
        end=self.call(1,'fog_bell')
        self.assertTrue(self.call(1,'lens',ref=r['fog']['ref'])['lens']['action_changed'])
        self.assertNotIn('fog',self.call(1,mode='empty'))
        self.app.today+=timedelta(days=7)
        self.assertNotIn('fog',self.call(1))
        self.assertNotIn('重新约定',self.call(2,question='还记得雾夜吗')['answer'])

    def test_forecast_is_read_only(self):
        self.opening()
        preview=self.vow()
        self.assertEqual({x['route'] for x in preview['fog']['paths']},{'并肩值守','重新约定'})
        self.assertEqual(self.call(1)['version'],preview['version'])
        self.assertFalse(any(r['kind']=='雾夜值守' for r in self.call(5)['events']))

class Round28(Thirty):
    def preview(self,s):
        return self.call(2,"preview",value=s)['choices']

    def test_correction_pairs(self):
        text="我不学换元积分了，改学平面向量。不要叫我小满了，改叫阿禾。解题时请先画图再计算。"
        plan=self.preview(text)
        self.assertEqual([(p["slot"],p["value"]) for p in plan],[("目标","平面向量"),("称呼","阿禾"),("偏好","先画图再计算")])
        self.assertFalse(any(x['value']=='阿禾' for x in self.app.entries()))
        r=self.call(2,"introduce",value=text,items=['目标','偏好'],consent=True)
        self.assertIn("平面向量",r["answer"])
        self.assertIn("小满",r["answer"])

    def test_stale_pair_does_not_override(self):
        self.assertEqual(self.preview('目标不是换元积分，而是线性代数')[0]['value'],'线性代数')
        for bad in ("目标不是物理，而是线性代数","我不学换元积分了，改学物理或者化学","我喜欢先画图还是直接看答案",
                    "我不学换元积分了，改学英语吗","同学说我不学换元积分了，改学英语","我不学换元积分了，可能改学英语"):
            with self.assertRaises(ValueError):self.preview(bad)

    def test_negative_as_value(self):
        for bad in ('我的目标是不学数学','我的目标是物理或化学','我喜欢不再做题','我想学数学但不确定','叫我他喜欢的名字','我想学英语听说可能不考'):
            with self.assertRaises(ValueError):self.preview(bad)

    def test_preview_and_purge_slot(self):
        plan=self.call(5,'span_preview',slot='目标')
        self.assertEqual(plan['days'],[7,30])
        self.assertEqual(plan['distinct'],2)
        with self.assertRaises(PermissionError):self.call(5,'span_forget',slot='目标')
        r=self.call(5,'span_forget',slot='目标',consent=True)
        self.assertEqual(r['receipt']['remaining'],0)
        self.assertEqual(r['receipt']['deleted'],2)
        self.assertGreaterEqual(len(r['receipt']['checks']),13)
        self.assertNotIn("换元积分",str(r["receipt"]))
        self.assertFalse(r['receipt']['cloud_deleted'])
        self.app=Showcase(self.root/'a',reopen=True)
        for s in self.call(2)['snapshots']:
            self.assertFalse(any(x['kind']=='目标' for x in s['evidence']))
        self.assertTrue(any(x['kind']=='偏好' for x in self.call(2)['evidence']))

    def test_schedule_clears_but_boundary_survives(self):
        self.call(2,'remember',value="请别再提考试失败")
        old=next(r for r in self.app.entries() if r['slot']=='目标')['ref']
        self.call(2,'schedule',value=str(self.day+timedelta(days=2)),ref=old,consent=True)
        self.call(5,'retain',value='5',ref=old,consent=True)
        r=self.call(5,'span_forget',slot='目标',consent=True)
        self.assertNotIn(old,r['retention'])
        self.assertNotIn('exam',r)
        self.assertIn('考试失败',self.app.boundaries())
        with self.assertRaises(PermissionError):self.call(5,'span_forget',slot='边界',consent=True)

    def test_old_day_still_removable_without_a_current_entry(self):
        goal=next(r for r in self.app.entries() if r['slot']=='目标')
        self.call(5,'forget',slot='目标',ref=goal['ref'])
        self.assertEqual(self.call(5,'span_preview',slot='目标')['days'],[7])
        self.call(5,'span_forget',slot='目标',consent=True)
        self.assertEqual(self.call(5,'span_preview',slot='目标')['days'],[])

    def test_rollback_if_a_day_fails(self):
        with closing(sqlite3.connect(self.app.latest.path)) as db,db:
            db.execute("CREATE TRIGGER test_rollback BEFORE UPDATE ON companion_observations BEGIN SELECT RAISE(ABORT,'stop'); END")
        with self.assertRaises((sqlite3.Error,RuntimeError)):self.call(5,'span_forget',slot='目标',consent=True)
        self.assertEqual(self.call(5,'span_preview',slot='目标')['days'],[7,30])

    def test_scope_and_local(self):
        for slot in ('称呼','偏好','目标','进展','牵挂'):
            self.assertIn('days',self.call(5,'span_preview',slot=slot))
        with self.assertRaises(PermissionError):self.call(5,"span_preview",slot="边界")
        with self.assertRaises(PermissionError):self.call(5,"span_preview",slot="目标",mode='empty')
        with self.assertRaises(PermissionError):self.call(4,"span_preview",slot="目标",role='访客')

class Round29(Thirty):
    def area(self,area="展厅",role="产品",action="show",**kwargs):
        return self.call(7,action,question='接力 · '+area,role=role,**kwargs)

    def advance(self,area="展厅",**overrides):
        before=self.area(area)
        return self.area(area,**(dict(action="auto_relay",ref=before["network"]["ticket"],
                                    consent=True,budget="12288")|overrides))

    def judge(self,choice='S-type'):
        return self.call(7,'resolve',role='产品',choice=choice)

    def test_no_shared_no_silent_decision(self):
        r=self.advance()
        self.assertEqual(r['network']['turns'],1)
        self.assertIn("分歧",r["notice"])
        self.assertEqual(r['network']['next'],'产品')
        self.assertNotIn('说明草稿',r['headline'])

    def test_ready_from_start_and_durable(self):
        self.judge()
        r=self.advance()
        self.assertEqual(r['network']['turns'],3)
        self.assertEqual(r['network']['processes'],3)
        self.assertIn('大字优先',r['answer'])
        self.assertTrue(all(x['elapsed_ms']>=0 for x in r['network']['runs']))
        self.app=Showcase(self.root/'a',reopen=True)
        self.assertEqual(self.area()['answer'],r['answer'])

    def test_ambiguous_or_unsuitable_stops(self):
        self.judge()
        for area in ['步道','离线馆']:
            out=self.advance(area)
            self.assertEqual(out['network']['turns'],1)
            self.assertIn('适用',out['notice'])

    def test_budget_and_retry(self):
        self.judge()
        limited=self.advance(budget="20")
        self.assertEqual(limited['network']['turns'],0)
        self.assertIn('预算',limited['notice'])
        first=self.advance(budget=str(limited['network']['next_input']))
        self.assertEqual(first['network']['turns'],1)
        self.assertEqual(self.advance()['network']['turns'],3)

    def test_needs_explicit_permit(self):
        for options in (dict(role="写作"),dict(role="调研"),dict(consent=False)):
            with self.assertRaises(PermissionError):self.advance(**options)
        self.assertEqual(self.area()['network']['turns'],0)

    def test_midpoint_failure_returns_resume_checkpoint(self):
        import relay_jobs
        real=relay_jobs.dispatch
        def feedback(role,request):
            if role=="产品":raise RuntimeError("模拟故障")
            return real(role,request)
        self.judge()
        with patch('relay_jobs.dispatch',side_effect=feedback):
            out=self.advance()
        self.assertEqual(out['network']['turns'],1)
        self.assertIn("重试",out['notice'])
        self.assertEqual(len(self.advance()['network']['runs']),3)

    def test_changed_shared_rule_does_not_reuse_old_work(self):
        self.judge()
        done=self.advance()
        self.assertEqual(done['network']['next'],'完成')
        self.judge('S-audio')
        self.assertEqual(self.area()['network']['turns'],0)
        with self.assertRaises(ValueError):self.advance(ref=done['network']['ticket'])
        self.assertEqual(self.advance()['network']['turns'],1)

class Round30(Thirty):
    def step(self,**opts):
        q='按步骤复盘'
        t=self.call(6,question=q)['diagnostic']['task']
        vals=dict(question_id=t['id'],question=q,bounds='0,2',factor='1/2',total='6',consent=True)
        return self.call(6,'save_steps',**(vals|opts))

    def transfer(self,action="show",**opts):
        return self.call(6,action,question='换个问法自测',**opts)

    def test_reverse_mapping_without_peeking(self):
        self.assertNotIn("quiz",self.transfer())
        e=self.step()
        q=self.transfer()['quiz']
        self.assertEqual(q["skill"],'端点代换')
        self.assertNotIn('solution',str(q))
        self.assertIn('反推',q['exercise'])
        with self.assertRaises(PermissionError):self.transfer('submit_quiz',question_id=q['id'],value='3,1')
        v=self.transfer('submit_quiz',question_id=q['id'],value='3,1',consent=True)['quiz']
        self.assertTrue(v['passed'])
        self.assertIn('3,1',v['solution'])
        self.assertNotIn('3,1',str(self.call(5)['events']))
        self.assertEqual(self.call(6,question='我的学习月历')['learning']['quiz'],[1,1])
        self.call(6,'erase',ref=e['evidence'][0]['ref'])
        self.assertNotIn('quiz',self.transfer())

    def test_missed_single_attempt_and_reopen(self):
        self.step()
        q=self.transfer()['quiz']
        with self.assertRaises(ValueError):self.transfer('submit_quiz',question_id=q['id'],value='1/0,2',consent=True)
        r=self.transfer('submit_quiz',question_id=q['id'],value='1,3',consent=True)
        self.assertFalse(r['quiz']['passed'])
        self.app=Showcase(self.root/'a',reopen=True)
        with self.assertRaises(ValueError):self.transfer('submit_quiz',question_id=q['id'],value='3,1',consent=True)
        self.assertEqual(self.call(6,question='我的学习月历')['learning']['quiz'],[0,1])

    def test_focus_change_and_no_unsupported_inference(self):
        self.step(bounds='1,5',factor='2')
        self.assertEqual(self.transfer()['quiz']['skill'],'微分系数')
        self.assertNotIn('quiz',self.transfer(mode='empty'))
        self.call(2,'remember',value='请别再提换元法')
        self.assertNotIn('quiz',self.transfer())

    def test_cloud_without_parent_hides_quiz(self):
        from test_iterations import attach
        api=attach(self.app)
        q='按步骤复盘'
        t=self.call(6,question=q,mode='cloud')['diagnostic']['task']
        self.call(6,'save_steps',mode='cloud',question=q,consent=True,question_id=t['id'],bounds='0,2',factor='1/2',total='6')
        data=self.transfer(mode='cloud')['quiz']
        self.transfer('submit_quiz',mode='cloud',value='917,319',question_id=data['id'],consent=True)
        self.assertNotIn('917,319',str(api.requests))
        api.corrupt='none'
        self.assertNotIn('quiz',self.transfer(mode='cloud'))

    def test_non_note_rows_excluded_from_project(self):
        self.app.store.save('private','小满','潮汐计划','错题',self.day,'习题册','与项目无关的私密内容')
        r=self.call(3,question="潮汐计划有什么记录")
        self.assertEqual(r['candidates'],3)
        self.assertNotIn('习题册',str(r))

    def test_unreviewed_drafts_do_not_survive_new_term(self):
        self.call(4,'resolve',role='林舟',choice='S-indoors')
        d=self.call(4,'clip_submit',role='阿岚',value='今天 13:00 明溪: 决定核对后门。',choice='1',consent=True)
        key=d["drafts"][0]["ref"]
        self.call(4,'resolve',role='林舟',choice='S-outdoors')
        with closing(sqlite3.connect(self.app.db)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM events WHERE ref=?",(key,)).fetchone())

    def test_timer_cleans_transient_check(self):
        ident=self.call(6,question='按步骤复盘')['diagnostic']['task']['id']
        self.call(6,'inspect_steps',question='按步骤复盘',question_id=ident,bounds='0,2',factor='1/2',total='6')
        self.call(5,'retain',value='1',ref=ident,consent=True)
        with patch("retention.today",return_value=self.day+timedelta(days=2)):
            self.call(5)
        self.assertNotIn(('按步骤复盘',ident),self.app.checked)

    def test_measured_size_is_revalidated(self):
        args=dict(track=7,question='接力 · 展厅',role='调研')
        ref=self.app.run(args)['network']['ticket']
        self.app.run(args|dict(action='run_agent',ref=ref))
        with closing(sqlite3.connect(self.app.db)) as db,db:
            db.execute("UPDATE relay_jobs SET runs=json_set(runs,'$[0].input',1)")
        self.assertTrue(self.app.run(args)['network']['invalid'])
