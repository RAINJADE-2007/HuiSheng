"""Seven synthetic days, no live accounts, network or persistent files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from t2_memory import T2Memory

class Fake:
    def __init__(self):
        self.records = []
    def add(self, uid, row):
        self.records.append(row['slot']+'：'+row['value'])
        return 'mock'
    def search(self, uid, query):
        return self.records

def run(path):
    m = T2Memory(path)
    user = ('demo','qq:FriendMessage:demo')
    auth = dict(viewer='demo')
    now = time.time()-1
    q = '今天学什么'
    print('虚构第1天', m.brief(*user, query=q, **auth))
    assert not m.recall(*user, q, **auth)['hits']
    for i, text in enumerate(['叫我小满','我的目标是高数','我喜欢直接看答案','我担心答辩',
                              '我的目标是定积分','我喜欢先给提示','最新进展是答辩通过了']):
        assert m.observe(*user, str(i), text, occurred_at=now-(6-i)*86400, **auth)
    m = T2Memory(path)
    context = m.brief(*user, query=q, **auth)
    print('虚构第7天', context)
    assert '定积分' in context and '先给提示' in context and '答案' not in context
    assert '答辩通过了' in m.brief(*user, query='我回来了', **auth)
    assert '答辩' not in m.brief(*user, query='我回来了，有点累', **auth)
    assert not m.brief(*user, query=q, viewer='other')
    assert not m.profile(*user, is_group=True, **auth)
    assert not m.profile(user[0], 'qq:FriendMessage:other', **auth)
    cloud = Fake()
    ref = m.profile(*user, **auth)['目标']['ref']
    assert not m.recall(*user, q, remote=cloud, **auth)['hits']
    assert m.publish(*user, ref, remote=cloud, consent=True, **auth)=='mock'
    assert len(m.recall(*user, q, remote=cloud, **auth)['hits'])==1
    assert m.forget(*user, ref, **auth)==1
    assert not m.observe(*user, '4','我的目标是定积分', **auth)
    assert not m.recall(*user, q, remote=cloud, **auth)['hits']
    assert '目标' not in m.profile(*user, **auth)
    assert m.observe(*user, '7','请别再提答辩', **auth)
    assert '答辩' not in m.brief(*user, query='我回来了', **auth)
    m.forget(*user, **auth)
    assert not T2Memory(path).profile(*user, **auth)
    print('PASS')

if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        run(Path(tmp)/'demo.db')
