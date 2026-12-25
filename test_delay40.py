"""Delayed first responses have their own time and never count as independent worksheets."""
from datetime import timedelta,date
from unittest.mock import patch
from contextlib import contextmanager
from test_thirty import Thirty
import test_forty

class DelayedTimeline(Thirty):
    frac=test_forty.Round36.frac
    save=test_forty.Round36.save
    today=test_forty.Round36.today
    invite=test_forty.Round36.invite
    reserve=test_forty.Round36.reserve
    submit=test_forty.Round36.submit

    @contextmanager
    def at(self,n):
        with self.today(n),patch("step_tutor.today",return_value=date(2026,1,30)+timedelta(days=n)):
            yield
    def calendar(self,**params):
        return self.call(6,question="我的学习月历",**params)
    def first(self):
        book=self.reserve("3")
        with self.at(5):
            self.submit(book,"12751")
            self.app.resume()
            return self.calendar()

    def test_delayed_date_and_first_answer_are_local(self):
        d=self.first()
        answer=d["learning"]["returns"]
        self.assertEqual(len(answer),1)
        a=answer[0]
        self.assertEqual(a['days'],5)
        self.assertEqual(a['planned'],3)
        self.assertFalse(a["passed"])
        self.assertEqual(a['date'],"2026-02-04")
        self.assertEqual(a['cause'],"等值改写")
        self.assertNotIn("12751",str(d))
        self.assertNotIn("reason",a)
        self.assertEqual(d["learning"]["calendar"][-1]["returns"],1)
        self.assertEqual(d["learning"]["own"],1)
        self.assertEqual(d["learning"]["independent"],0)
        with self.at(5):
            out=self.call(6,"share_learning",question="我的学习月历",consent=True)
            self.assertEqual(set(out["summary"]),{"confirmed","independent","revised","assisted","retry"})
            self.assertEqual(out["summary"]["confirmed"],1)

    def test_last_answer_and_booking_can_be_retraced_or_removed(self):
        d=self.first()
        a=d['learning']['returns'][0]
        refs={r["ref"]:r["kind"] for r in d['evidence']}
        self.assertEqual(refs[a["booking"]],"隔日预约")
        self.assertEqual(refs[a["ref"]],"隔日首答")
        with self.at(5):
            l=self.call(6,'combine',question="我的学习月历",items=[a['ref'],a['booking']])
            self.assertEqual(l["minimal"],[[1],[2]])
            self.assertNotIn("等值改写",str(l["export"]))
            self.assertEqual(self.calendar(mode="empty")['learning']['returns'],[])
            self.call(5,"erase",ref=a["booking"])
            self.assertEqual(self.calendar()['learning']['returns'],[])
            self.assertFalse(any(r["kind"]=="隔日首答" for r in self.app.store.private_rows("小满")))

    def test_window_is_30_days_and_overdue_remains_a_single_answer(self):
        self.first()
        with self.at(34):
            self.assertEqual(len(self.calendar()["learning"]["returns"]),1)
            self.assertEqual(self.calendar()["learning"]["own"],0)
        with self.at(35):
            self.assertFalse(self.calendar()['learning']['returns'])

    def test_blocking_takes_entries_out_of_month(self):
        self.first()
        with self.at(5):
            self.call(2,'remember',value="请别再提隔日回看")
            d=self.calendar()
            self.assertEqual(d['learning']['returns'],[])
            self.assertFalse([r for r in d['evidence'] if r['kind'].startswith("隔日")])
            self.assertIsNone(self.invite())
