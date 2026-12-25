"""All public, fictional inputs. Remote publishing accepts only these constant bundles."""

from dataclasses import dataclass, field
from datetime import timedelta

HISTORY = (
    (2, "叫我小满"),
    (3, "我的目标是高数"),
    (4, "我喜欢直接看答案"),
    (5, "我担心答辩"),
    (6, "我的目标是定积分"),
    (7, "我喜欢先给提示"),
    (12, "最新进展是答辩通过了"),
    (21, "我的目标是换元积分"),
    (28, "我喜欢先独立试一次"),
)

# The API receives at most one user turn per bundle. Never append UI text to a bundle.
QUERIES = {
    "harbour": "返航的约定是什么？灯油带回来了吗？",
    "student": "小满的学习目标、解题偏好和最近进展有什么变化？",
    "notes": "潮汐计划的日记、讨论、待办和读书会决定分别是什么？",
    "public": "面向访客的迎新日公开通知是什么？",
    "club": "迎新日有哪些场地提案、原因、踩坑和待办？",
    "practice": "换元法练习中哪些步骤重复出错？",
    "relay": "无障碍导览中调研与产品的分歧和待办是什么？",
}


@dataclass(frozen=True)
class Sample:
    code: str
    group: str
    domain: str
    author: str
    topic: str
    kind: str
    ago: int
    source: str
    content: str
    extra: dict = field(default_factory=dict)
    parents: tuple = ()

    @property
    def ref(self):
        return "S-" + self.code

    def line(self):
        info = " ".join(self.extra.values())
        return f"{self.topic}·{self.source}·{self.author}·{self.kind}｜{self.content} {info}".strip()


# Negative offsets mean weekdays of the preceding calendar week.
SAMPLES = (
    Sample(
        "promise",
        "harbour",
        "private",
        "小满",
        "灯塔",
        "承诺",
        8,
        "港口 · 第一章",
        "我说好返航时带一壶灯油。",
    ),
    Sample(
        "arrive",
        "harbour",
        "private",
        "小满",
        "灯塔",
        "兑现",
        1,
        "船坞 · 第三章",
        "我把灯油留在塔下。",
        parents=("S-promise",),
    ),
    Sample(
        "journal",
        "notes",
        "private",
        "小满",
        "潮汐计划",
        "原因",
        -6,
        "日记",
        "离线测试时，港区没有信号，地图打不开。",
    ),
    Sample(
        "chat",
        "notes",
        "private",
        "小满",
        "潮汐计划",
        "决定",
        -3,
        "群聊",
        "小满和林舟决定推迟发布，先补离线地图。",
    ),
    Sample(
        "minutes",
        "notes",
        "private",
        "小满",
        "潮汐计划",
        "待办",
        0,
        "纪要",
        "林舟负责周五前带回港区复测结果。",
    ),
    Sample(
        "reading", "notes", "private", "小满", "读书会", "决定", 2, "日记", "读书会本月改在图书馆举行。"
    ),
    Sample(
        "notice",
        "public",
        "public",
        "林舟",
        "迎新日",
        "公开",
        9,
        "公告",
        "迎新日开放报名，场地以最终通知为准。",
    ),
    Sample(
        "outdoors",
        "club",
        "club",
        "阿岚",
        "迎新日",
        "提案",
        4,
        "群聊",
        "露天广场",
        {"reason": "广场离校门近，新同学容易找到。"},
    ),
    Sample(
        "indoors",
        "club",
        "club",
        "林舟",
        "迎新日",
        "提案",
        2,
        "会议纪要",
        "图书馆报告厅",
        {"reason": "报告厅有固定投影，可在雨天使用。"},
    ),
    Sample(
        "pitfall",
        "club",
        "club",
        "林舟",
        "迎新日",
        "踩坑",
        1,
        "活动复盘",
        "去年的转接线接触不良，提前试投影。",
    ),
    Sample("job", "club", "club", "阿岚", "迎新日", "待办", 0, "任务表", "阿岚周四前确认场地和设备。"),
    Sample(
        "error1",
        "practice",
        "private",
        "小满",
        "换元法",
        "错题",
        25,
        "练习册",
        "第 3 步换元后仍沿用了原区间。",
        {"cause": "忘记换上下限"},
    ),
    Sample(
        "error2",
        "practice",
        "private",
        "小满",
        "换元法",
        "错题",
        15,
        "练习册",
        "第 2 步少写了微分系数。",
        {"cause": "遗漏常数因子"},
    ),
    Sample(
        "error3",
        "practice",
        "private",
        "小满",
        "换元法",
        "错题",
        4,
        "练习册",
        "第 3 步只替换了被积函数，端点没变。",
        {"cause": "忘记换上下限"},
    ),
    Sample(
        "audio",
        "relay",
        "relay",
        "调研",
        "无障碍导览",
        "提案",
        10,
        "走访方案",
        "语音优先",
        {"reason": "操作时可腾出双手。"},
    ),
    Sample(
        "type",
        "relay",
        "relay",
        "产品",
        "无障碍导览",
        "提案",
        6,
        "需求评审",
        "大字优先",
        {"reason": "在安静场所也能直接阅读。"},
    ),
    Sample(
        "guide", "relay", "relay", "调研", "无障碍导览", "待办", 2, "任务单", "补一份离线场景的使用说明。"
    ),
)
BY_REF = {s.ref: s for s in SAMPLES}


def bundle(group):
    if group not in QUERIES:
        raise ValueError("未知样本组")
    if group == "student":
        lines = [f"第{day}天｜{text}" for day, text in HISTORY]
    else:
        lines = [s.line() for s in SAMPLES if s.group == group]
    return "洄声虚构练习记录\n" + "\n".join(lines)


def seed(store, today):
    for s in SAMPLES:
        ago = s.ago if s.ago >= 0 else today.weekday() - s.ago
        store.save(
            s.domain,
            s.author,
            s.topic,
            s.kind,
            today - timedelta(days=ago),
            s.source,
            s.content,
            parents=s.parents,
            sample=s.ref,
            **s.extra,
        )
    # These two negative controls are deliberately absent from every upload.
    store.save(
        "private",
        "小满",
        "迎新日",
        "便签",
        today - timedelta(days=1),
        "个人日记",
        "我的私人安排不应出现在交接手册中。",
    )
    store.save(
        "research",
        "调研",
        "无障碍导览",
        "草稿",
        today - timedelta(days=14),
        "个人笔记",
        "内部草稿，未经核实的观察不可对外交接。",
    )
