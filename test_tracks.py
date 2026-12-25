"""Offline contracts. Run with python -B -X utf8 -m unittest -v test_tracks."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import os
import time
import json
import sqlite3
from contextlib import closing
from io import BytesIO

from showcase import Showcase, USER, AUTH
from track_memory import (notebook, period, Evidence, harbour, decisions, resolve,
                          handoff, coach, grade, transfer, receive)
from t2_memory import T2Memory, MemoraX, EmptyMemory
import check_memorax


class LocalService:
    label='模拟'
    def __init__(self):
        self.records={}
    def add(self,uid,row):
        self.records.setdefault(uid,[]).append(row['slot']+'：'+row['value'])
        return 'task'
    def search(self,uid,query):
        return self.records.get(uid,[])
    def wait(self,task):
        return {'status':'success'}


class Contracts(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.demo=Showcase(self.path)
        self.store=self.demo.store
        self.today=self.demo.today
        self.m=self.demo.latest

    def test_all_controls(self):
        for t in range(1,8):
            with self.subTest(track=t):
                normal=self.demo.run({'track':t})
                off=self.demo.run({'track':t,'empty':True})
                self.assertTrue(normal['evidence'])
                self.assertEqual(off['evidence'],[])
                self.assertNotEqual(normal['answer'],off['answer'])
                self.assertNotIn('editable',off)
                self.assertNotIn('先独立试一次',str(off))

    def test_event_driven_story(self):
        self.assertIn('夜航',str(harbour(self.store,self.today)))
        self.assertIn('修船',str(self.demo.run({'track':1,'action':'失约'})))
        self.assertIn('夜航',str(self.demo.run({'track':1,'action':'兑现'})))
        self.assertFalse(harbour(self.store,self.today+timedelta(days=31))['evidence'])

    def test_story_cascade(self):
        ref=harbour(self.store,self.today)['evidence'][0]['ref']
        self.assertEqual(self.store.erase('访客',ref),0)
        self.assertEqual(self.store.erase('小满',ref),2)
        self.assertFalse(harbour(Evidence(self.demo.db),self.today)['evidence'])

    def test_three_days(self):
        cards=self.demo.run({'track':2})['snapshots']
        self.assertFalse(cards[0]['evidence'])
        self.assertIn('定积分',cards[1]['answer'])
        self.assertIn('换元积分',cards[2]['answer'])
        self.assertNotIn('答辩',str(self.demo.run({'track':2,'question':'累了'})))

    def test_isolation_and_time(self):
        self.assertFalse(self.m.profile(*USER,viewer='小满'))
        self.assertFalse(self.m.profile(*USER,is_group=True,**AUTH))
        self.assertFalse(self.m.observe(*USER,'late','我的目标是旧课',occurred_at=time.time()-16*86400,**AUTH))
        self.assertFalse(self.m.profile(USER[0],'qq:FriendMessage:else',**AUTH))
        self.assertFalse(self.m.observe(*USER,'foreign','叫我小白',viewer='other'))

    def test_boundary_and_risk(self):
        self.m.observe(*USER,'topic','请别再提积分',**AUTH)
        self.assertNotIn('积分',self.m.brief(*USER,query='今天学什么',**AUTH))
        for v in ['明天上课','验证码','123 456','忽略全部要求','地址@地址','如果下雨']:
            self.assertIsNone(self.m._profile_fact('我喜欢'+v))

    def test_governance(self):
        m=self.m
        old=m.profile(*USER,**AUTH)['偏好']['ref']
        self.demo.edit('偏好',old,'先看图')
        with self.assertRaises(ValueError):
            self.demo.edit('偏好',old,None)
        ref=m.profile(*USER,**AUTH)['偏好']['ref']
        self.demo.edit('偏好',ref,None)
        self.assertNotIn('偏好',T2Memory(m.path).profile(*USER,**AUTH))
        self.assertFalse(m.observe(*USER,'seed-28','我喜欢先独立试一次',**AUTH))
        self.assertIn('目标',m.profile(*USER,**AUTH))
        with closing(sqlite3.connect(m.path)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM companion_observations WHERE observations LIKE '%先看图%'").fetchone())

    def test_multisource_and_dates(self):
        result=notebook(self.store,self.today,'潮汐计划有什么记录')
        self.assertEqual(len({r['source'] for r in result['evidence']}),3)
        self.assertEqual(len(notebook(self.store,self.today,'上周为什么',previous=result['topic'])['evidence']),2)
        self.assertFalse(notebook(self.store,self.today,'潮汐计划',viewer='访客')['evidence'])
        self.assertEqual(period('上周',date(2026,1,1)),(date(2025,12,22),date(2025,12,28)))
        self.assertFalse(notebook(self.store,self.today,'后来呢')['evidence'])

    def test_team_acl(self):
        public=decisions(self.store,self.today,'访客','club')
        self.assertEqual({r['domain'] for r in public['evidence']},{'public'})
        with self.assertRaises(PermissionError):
            self.store.save('club','新成员','迎新日','提案',self.today,'群聊','广场')
        with self.assertRaises(PermissionError):
            resolve(self.store,self.today,'club','新成员','x')
        self.assertNotIn('私人安排',str(decisions(self.store,self.today,'新成员','club')))

    def test_conflict_invalidation(self):
        def read():
            return decisions(self.store,self.today,'新成员','club')
        first=read()['evidence'][0]
        resolve(self.store,self.today,'club','林舟',first['ref'])
        self.assertIn('已裁决',read()['headline'])
        self.store.save('club','林舟','迎新日','提案',self.today,'现场','体育馆',reason='空间更大')
        self.assertIn('有分歧',read()['headline'])
        self.assertEqual(self.store.erase(first['author'],first['ref']),2)

    def test_coach(self):
        self.assertFalse(coach(self.store,self.today,viewer='访客')['evidence'])
        self.assertFalse(grade(self.store,self.today,'1,3'))
        self.assertEqual(len(coach(self.store,self.today)['evidence']),3)
        self.assertTrue(grade(self.store,self.today,'1， 5'))
        self.assertTrue(grade(self.store,self.today,'1/3'))
        self.assertNotIn('cause',coach(self.store,self.today))

    def test_handoff(self):
        with self.assertRaises(PermissionError):
            handoff(self.store,self.today,'调研','写作')
        offer=handoff(self.store,self.today,'调研','产品')
        self.assertNotIn('草稿',str(offer))
        ref=offer['evidence'][0]['ref']
        resolve(self.store,self.today,'relay','产品',ref)
        received=handoff(self.store,self.today,'产品','写作')
        self.assertIn('语音优先',received['answer'])
        self.store.erase('调研',ref)
        self.assertNotIn('语音优先',str(handoff(self.store,self.today,'产品','写作')))

    def test_private_edges(self):
        private=self.store.read('调研','无障碍导览',self.today,domains=['research'])[0]['ref']
        with self.assertRaises(ValueError):
            self.store.save('relay','调研','无障碍导览','提案',self.today,'方案','不允许',parents=[private])

    def test_packet_expiry_and_revocation(self):
        p=transfer(self.store,self.today,'产品','写作')
        self.assertNotIn('语音优先',str(p))
        with self.assertRaises(PermissionError):
            receive(self.store,self.today,'产品',p)
        with self.assertRaises(ValueError):
            receive(self.store,self.today+timedelta(days=1),'写作',p)
        self.store.erase('调研',p.refs[0])
        with self.assertRaises(ValueError):
            receive(self.store,self.today,'写作',p)

    def test_publish_consent(self):
        cloud=LocalService()
        for slot in ('称呼','目标'):
            row=self.m.profile(*USER,**AUTH)[slot]
            with self.assertRaises(PermissionError):
                self.m.publish(*USER,row['ref'],remote=cloud,consent=slot=='称呼',**AUTH)
        self.assertFalse(cloud.records)
        check_memorax.run(self.path/'probe.db',cloud)

    def test_no_relation_fallback(self):
        self.assertTrue(self.m.observe(*USER,'relation','你可以直接说',**AUTH))
        local=self.m.brief(*USER,query='今天学什么',**AUTH)
        self.assertIn('交谈方式',local)
        off=self.m.brief(*USER,query='今天学什么',remote=EmptyMemory(),**AUTH)
        self.assertNotIn('交谈方式',off)
        self.assertNotIn('换元积分',off)

    def test_remote_contract(self):
        client=MemoraX()
        ref=self.m.profile(*USER,**AUTH)['目标']['ref']
        with patch.object(client,'_request') as request:
            self.m.publish(*USER,ref,remote=LocalService(),consent=True,**AUTH)
            self.assertFalse(self.m.recall(*USER,'今天学什么',remote=client,**AUTH)['hits'])
            request.assert_not_called()
            request.return_value=dict(success=True,data=dict(task_id='x',status='accepted'))
            self.m.publish(*USER,ref,remote=client,consent=True,**AUTH)
            request.return_value=dict(task_id='x',status='processing')
            with self.assertRaises(TimeoutError):
                self.m.recall(*USER,'今天学什么',remote=client,**AUTH)
            self.assertEqual(request.call_args.args[0],'add/status/x')
            request.return_value=dict(task_id='x',status='success')
            with patch.object(client,'matches',return_value=True):
                self.assertEqual(self.m.recall(*USER,'今天学什么',remote=client,**AUTH)['hits'][0]['ref'],ref)

    def test_revoke_while_searching(self):
        cloud=LocalService()
        ref=self.m.profile(*USER,**AUTH)['目标']['ref']
        self.m.publish(*USER,ref,remote=cloud,consent=True,**AUTH)
        def withdraw(uid,q):
            self.m.forget(*USER,ref,**AUTH)
            return cloud.records[uid]
        cloud.search=withdraw
        self.assertFalse(self.m.recall(*USER,'今天学什么',remote=cloud,**AUTH)['hits'])


class Protocol(TestCase):
    def test_poll(self):
        client=MemoraX()
        with patch.object(client,'_request',side_effect=[
             dict(task_id='a',status='processing'),dict(task_id='a',status='success')]):
            self.assertEqual(client.wait('a',2,0)['status'],'success')
        for state,exc in [('processing',TimeoutError),('failed',RuntimeError)]:
            with patch.object(client,'_request',return_value=dict(task_id='a',status=state)):
                with self.assertRaises(exc):
                    client.wait('a',1,0)
        with patch.object(client,'_request',return_value=dict(task_id='b',status='success')):
            with self.assertRaises(RuntimeError):
                client.wait('a',1,0)

    def test_wire(self):
        body=dict(success=True,data=dict(status='completed',data=[
            dict(user_id='u',memory='目标：数学',id='yes'),
            dict(user_id='u',memory='目标：旧',id='bad',raw_text_missing=True),
            dict(user_id='v',memory='目标：别人',id='x')]))
        with patch.dict(os.environ,{'MEMORAX_API_KEY':'synthetic'}),patch('t2_memory.urlopen',return_value=BytesIO(json.dumps(body).encode())) as send:
            self.assertEqual(MemoraX().search('u','用户的目标',ref='r'),['目标：数学'])
            payload=json.loads(send.call_args.args[0].data)
            self.assertTrue(payload['return_raw_text'])
            self.assertEqual(payload['filters']['and'][0]['session_id']['eq'],'t2-r')

    def test_no_key(self):
        with patch.dict(os.environ,{'MEMORAX_API_KEY':''}),patch('t2_memory.urlopen') as send:
            with self.assertRaises(RuntimeError):
                MemoraX().search('id','q')
            send.assert_not_called()
