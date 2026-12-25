"""Acceptance checks using a few manually paraphrased public notices. No outside service.
The records are filtered via the same user-facing archive and file import as local data.
"""
from test_forty import ClubCase
from datetime import timedelta
from unittest.mock import patch

class FieldReplay(ClubCase):
    def catalog(self):
        return self.host("reference_preview")["cases"]
    def load_case(self,code):
        return self.host("archive_case",public_case=code,consent=True)
    def fill(self):
        for code in ('scut','dgut','xmu'):self.load_case(code)

    def test_same_date_cannot_merge_independent_bodies(self):
        self.fill()
        q=self.ask("2023年8月31日的安排是谁定的？")["inquiry"]
        self.assertEqual(len(q["refs"]),2)
        self.assertIn("不同单位",q["text"])
        self.assertIn("华南理工",q["text"])
        self.assertIn("东莞理工",q["text"])
        u=self.ask("2023年华南理工大学是全体延期吗？")["inquiry"]
        self.assertEqual(len(u["refs"]),1)
        self.assertIn("仍按原定",u["text"])
        self.assertNotIn("学硕",u["text"])
        v=self.ask("2023年东莞理工学院怎么调整？")["inquiry"]
        self.assertEqual(len(v["refs"]),1)
        self.assertNotEqual(v["refs"],u["refs"])
        self.assertIn("学硕",v["text"])
        self.assertNotIn("华南理工",v["text"])

    def test_action_date_is_not_publication_date(self):
        self.fill()
        q=self.ask("2023年9月4日厦大怎么应对雨势？")["inquiry"]
        self.assertEqual(len(q["refs"]),1)
        self.assertIn("室内",q["text"])
        self.assertIn("2023-09-05",q["text"])
        self.assertEqual(self.ask("2023-09-05 厦门大学的决议")["inquiry"]["refs"],[])
        self.assertEqual(self.ask("2023年复旦大学谁决定的？")["inquiry"]["refs"],[])
        self.assertEqual(self.ask("2023年暨南大学为什么延期？")["inquiry"]["refs"],[])

    def test_archive_has_to_be_imported_and_can_be_revoked(self):
        self.assertEqual(self.ask("2023年厦大怎么应对？")["inquiry"]["refs"],[])
        self.load_case("xmu")
        report=self.ask("2023年厦大为什么改？")
        ref=report["inquiry"]["refs"][0]
        visible=next(r for r in report['evidence'] if r['ref']==ref)
        self.assertTrue(visible['citation']['url'].startswith("https://news.xmu.edu.cn/"))
        self.assertIn('转述',report['handbook'])
        self.assertEqual(len(self.ask("2023年厦大怎么应对？",action="compare")["inquiry"]["refs"]),1)
        self.assertNotIn("科艺中心",str(self.ask("2023年厦大怎么应对？",mode="empty")))
        self.assertNotIn("科艺中心",str(self.ask("2023年厦大怎么应对？","访客")))
        self.host('remove_archive',ref=ref,consent=True)
        self.assertNotIn("科艺中心",str(self.ask("2023年厦大怎么应对？")))

    def test_scope_cannot_be_supplied_as_arbitrary_link(self):
        with self.assertRaises(PermissionError):self.call(4,"reference_preview",role="新成员")
        with self.assertRaises(PermissionError):self.host("archive_case",public_case="dgut",consent=False)
        with self.assertRaises(ValueError):self.load_case("https://example.invalid")
        self.assertEqual(len(self.catalog()),3)
        self.load_case("dgut")
        with self.assertRaises(ValueError):self.load_case("dgut")
        self.assertEqual(self.ask("2023年华南理工大学的通知")["inquiry"]["refs"],[])
        self.assertNotIn("学硕",self.ask("今年谁决定的？")["answer"])

    def test_self_supplied_scope_and_date_filter(self):
        for title,note in (("青屿学院","布置南侧分流台"),("绿绮学院","布置北侧分流台")):
            self.host("archive_case",due="2023-08-31",value=note,person="小江",source="现场排班",
                      reason="入场人多",scope=title,consent=True)
        v=self.ask("2023年青屿学院是谁定的？")["inquiry"]
        self.assertEqual(len(v["refs"]),1)
        self.assertNotIn("北侧",v["text"])
        self.assertNotIn("http",str(v))
        self.assertIn("青屿学院",v["text"])

    def test_ambiguous_date_does_not_overwrite_decision(self):
        self.settle()
        self.past()
        year=self.day.year-3
        date=(self.day-timedelta(days=1096)).isoformat()
        for q in (date+" 与去年谁决定的？",date+" 和 2024-01-01 怎么选？",
                  f"{year}年和今年的决定", "明年和上周定在哪里？"):
            v=self.ask(q)["inquiry"]
            self.assertEqual(v['refs'],[],q)
            self.assertEqual(v['state'],"需澄清",q)

    def test_task_cannot_hide_an_unapproved_venue_change(self):
        self.settle()
        for text in ("待办：本届迎新改为露天广场。","教训：今年地点定在北区大礼堂。","待办：负责通知大家转到体育馆。"):
            r=self.submit(text)
            with self.assertRaisesRegex(ValueError,"场地"):self.host('clip_approve',ref=r)
            self.host('clip_reject',ref=r)
        self.assertNotIn("转到体育馆",self.ask("有什么教训？")["handbook"])
        r=self.submit("教训：上次广场没有遮雨棚。")
        self.host('clip_approve',ref=r)
        self.assertIn("遮雨棚",self.ask("有什么教训？")["answer"])

    def test_source_verification_on_local_file(self):
        data=self.call(3,"reference_preview")['csv']
        preview=self.call(3,'preview_file',format="csv",value=data)
        self.assertEqual(preview['count'],3)
        self.call(3,'commit_file',format="csv",value=data,consent=True)
        for hint,host in (('科艺中心','news.xmu.edu.cn'),('学硕','yjs.dgut.edu.cn'),('华南理工','www.scut.edu.cn')):
            hit=self.find("“"+hint+"”")
            self.assertEqual(len(hit['evidence']),1)
            self.assertIn(host,hit['evidence'][0]['citation']['url'])
            self.assertIn("转述",hit['evidence'][0]['content'])
        self.assertNotIn("科艺中心",str(self.find("学硕",mode='empty')))
        self.call(3,'commit_file',format="csv",value=data.replace("科艺中心","广播站"),consent=True)
        altered=self.find('“广播站”')['evidence'][0]
        self.assertNotIn("citation",altered)
