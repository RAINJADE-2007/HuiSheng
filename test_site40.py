"""T4 · 补验实例使用完整送审、审批和交接流程。"""
from test_forty import ClubCase
from unicodedata import normalize


class VenueChecks(ClubCase):
    def accept(self, text):
        self.settle()
        ref = self.submit(text)
        self.assertNotIn(ref, self.host()["conflicting_clips"])
        self.host("clip_approve", ref=ref)
        self.assertIn(normalize('NFKC', text), self.ask("今年场地谁定的")["handbook"])

    def refuse(self, text):
        self.settle()
        ref = self.submit(text)
        with self.assertRaisesRegex(ValueError, "场地"):
            self.host("clip_approve", ref=ref)
        self.host("clip_reject", ref=ref)
        self.assertNotIn(normalize('NFKC', text), self.ask("今年场地谁定的")["handbook"])

    def test_gate_sign(self): self.accept("决定在侧门摆放第100块牌。")
    def test_pen(self): self.accept("决定改用手写签到表。")
    def test_old_roof(self): self.accept("教训：上次广场没有遮雨棚。")
    def test_side_gate(self): self.accept("决定安排侧门分流。")
    def test_time(self): self.accept("决定集合时间定在上午九点。")
    def test_people(self): self.accept("待办：报名数据转到新表格。")
    def test_badge(self): self.accept("决议：将名牌改为蓝色。")
    def test_antirain(self): self.accept("待办：在体育馆侧门张贴指路牌。")
    def test_organiser(self): self.refuse("待办：本届迎新改为露天广场。")
    def test_fake_lesson(self): self.refuse("教训：今年地点定在北区大礼堂。")
    def test_notification(self): self.refuse("待办：负责通知大家转到体育馆。")
    def test_new_building(self): self.refuse("决定在北区新楼举办迎新。")
    def test_venue(self): self.refuse("决定迎新定在综教楼。")
    def test_playground(self): self.refuse("待办：本届活动转到操场。")
    def test_rename(self): self.refuse("决定场地从图书馆报告厅换到南区花园。")
    def test_indirect(self): self.refuse("待办：通知同学今年在学生活动中心举行。")
    def test_change_hall(self): self.refuse("决议：今年改用西区多功能厅。")
    def test_centre(self): self.refuse("待办：今年迎新搬到南岸公园。")
    def test_different_place(self): self.refuse("待办：迎新改到明月湾。")
    def test_different_field(self): self.refuse("待办：本届迎新地点是西操场。")
