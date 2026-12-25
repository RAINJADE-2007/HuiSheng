"""Supplemental release checks beyond the ten frozen rounds."""
from test_thirty import Thirty
import sqlite3
from contextlib import closing


class ReleaseCheck(Thirty):
    def test_pending_may_be_withdrawn_by_sender(self):
        self.call(4,'resolve',role='林舟',choice='S-indoors')
        draft=self.call(4,'clip_submit',role='阿岚',value='今天 10:18 乔安: 决定更换接头。',consent=True,choice='1')['drafts'][0]
        for role in ('访客','新成员'):
            with self.assertRaises(PermissionError):self.call(4,'clip_cancel',role=role,ref=draft['ref'])
        self.call(4,'clip_cancel',role='阿岚',ref=draft['ref'])
        self.assertNotIn('更换接头',str(self.call(4,role='林舟')))
        with self.assertRaises(ValueError):self.call(4,'clip_approve',role='林舟',ref=draft['ref'])
        with closing(sqlite3.connect(self.app.store.path)) as c:
            self.assertEqual(0,c.execute('SELECT count(*) FROM events WHERE ref=?',(draft['ref'],)).fetchone()[0])

    def test_clip_uncertainty_cannot_be_mistaken_for_work(self):
        self.call(4,'resolve',role='林舟',choice='S-indoors')
        risky=['决定延期了吗','乔安负责吗','乔安负责的事仍有争议。','决定拒绝传播电话号码 13800000000。','决定由小安代班，家里有人生病。','待办已取消。','决定暂缓，勿外传。']
        for text in risky:
            r=self.call(4,'clip_preview',role='阿岚',value='今天 12:34 乔安: '+text)
            self.assertEqual(r['choices'],[],text)

    def test_clues_filter_authors_and_excluded_quotes(self):
        log='# 海风清单\n昨天\n09:03 乔安：决定通知码头维修。\n09:24 乔安：码头维修待确认。\n10:20 闻溪：乔安说明码头维修要做的事。'
        self.call(3,'commit_file',format='log',value=log,consent=True)
        r=self.find('“码头维修” @乔安 -“待确认”',src='群聊',when='昨天')
        self.assertEqual([(x['extra']['speaker'],x['extra']['clock']) for x in r['evidence']],[('乔安','09:03')])
        for q in ('@乔安 @闻溪 码头','“码头」','码头 -“维护','@闻溪'):
            with self.assertRaises(ValueError):self.find(q)

    def test_three_visible_per_page(self):
        refs={self.add('候鸟'+str(i),'请核对装卸货物'+str(i)) for i in range(8)}
        found=[]
        for n in range(1,4):
            result=self.find('页'+str(n)+'|装卸货物')
            self.assertEqual(result['clue']['page'],n)
            self.assertLessEqual(len(result['evidence']),3)
            self.assertEqual(len(result['guide']),len(result['evidence']))
            found.extend(x['ref'] for x in result['evidence'])
        self.assertEqual(refs,set(found))
        self.assertEqual(len(found),len(refs))
        self.assertEqual(self.find('页4|装卸货物')['clue']['page'],3)
        self.assertEqual(self.find('页2|装卸货物',mode='empty')['evidence'],[])

    def test_fraction_hint_is_relevant_even_after_help(self):
        import fraction_lab as f
        from types import SimpleNamespace
        for i in range(len(f.POOL)):
            rows=[dict(ref="root",kind="分数起点",extra={}),
                  dict(ref="attempt",kind="分数复盘",extra=dict(lesson=str(i),cause="等值改写",outcome="提示后完成",reason="数值核对"),parents=["root"])]
            view=SimpleNamespace(mode='local',boundaries=[],read=lambda *a,**k:rows)
            obj=f.sheet(view,self.day)[0]
            self.assertIn(obj['focus'],obj['task']['skills'])
