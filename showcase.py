"""Application boundary for the seven scenes. Local writes never invoke the network."""

from contextlib import closing
from collections import Counter
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4

if __package__:
    from . import effects,question_trial,combination
    from . import cloud_moments
    from . import relay_jobs
    from . import step_tutor
    from . import retention
    from .privacy import screen
    from . import club_tasks
    from . import club_inquiry,public_history
    from . import note_files, clue_search, club_clips, club_bridge, fraction_lab, study_month, profile_span, transfer_quiz
    from .track_memory import period
    from . import study_return
    from .tide_post import MOVES as POST_MOVES, FOG, fog_act, listen
    from . import relay_box
    from .goal_lab import GOALS,PROMPT,lesson
    from .fixtures import HISTORY, seed, BY_REF
    from .archive_notes import archive
    from .track_memory import advance_work,grade_review
    from .t2_memory import _hash,resolved_now
    from .privacy import clean, guard, fact_value, blocked
    from .retrieval import Retrieval
    from .track_memory import (
        Evidence,
        harbour,
        voyage,
        notebook,
        decisions,
        resolve,
        propose,
        handover_text,
        agent_work,
        transfer,
        receive,
        result,
        coach,
        grade,
        add_mistake,
        import_notes,
        T2Memory,
        ZONE,
        SLOTS,
        TITLES,
        PRACTICE,
        exercise,
    )
else:
    import effects,question_trial,combination
    import cloud_moments
    import relay_jobs
    import step_tutor
    import retention
    from privacy import screen
    import club_tasks
    import club_inquiry,public_history
    import note_files, clue_search, club_clips, club_bridge, fraction_lab, study_month, profile_span, transfer_quiz
    from track_memory import period
    import study_return
    from tide_post import MOVES as POST_MOVES, FOG, fog_act, listen
    import relay_box
    from goal_lab import GOALS,PROMPT,lesson
    from fixtures import HISTORY, seed, BY_REF
    from archive_notes import archive
    from track_memory import advance_work,grade_review
    from t2_memory import _hash,resolved_now
    from privacy import clean, guard, fact_value, blocked
    from retrieval import Retrieval
    from track_memory import (
        Evidence,
        harbour,
        voyage,
        notebook,
        decisions,
        resolve,
        propose,
        handover_text,
        agent_work,
        transfer,
        receive,
        result,
        coach,
        grade,
        add_mistake,
        import_notes,
        T2Memory,
        ZONE,
        SLOTS,
        TITLES,
        PRACTICE,
        exercise,
    )

OCCASIONS = (1, 7, 30)
USER = ("demo", "qq:FriendMessage:demo")
AUTH = {"viewer": "demo"}
PROFILE_EXAMPLES = {"C-" + _hash(*USER, "user", "seed-" + str(day))[:24] for day, _ in HISTORY}
ACTIONS = {
    1: {"失约", "兑现", "continue", "promise", "erase","shore","helm"} | POST_MOVES | FOG,
    2: {"remember", "fresh", "introduce"} | study_return.COMMANDS,
    3: {"import", "erase","load_archive","commit_file"},
    4: {"resolve", "propose", "withdraw","claim","complete","approve","archive_case","remove_archive"} | club_tasks.COMMANDS | club_clips.COMMANDS,
    5: {"save", "forget", "remember", "erase", "fresh","cancel_exam","retain","span_forget"},
    6: {"submit_quiz","grade", "mistake", "erase","grade_review"} | step_tutor.COMMANDS | fraction_lab.COMMANDS,
    7: {"resolve", "propose", "withdraw", "send", "receive",*relay_jobs.ACTIONS},
}
ROLE_CHOICES = {4: ("新成员", "访客", "林舟", "阿岚"), 7: ("产品", "调研", "写作")}
USE = {
    "称呼": "问候时使用",
    "目标": "安排学习内容",
    "偏好": "调整解题方式",
    "牵挂": "回访时轻声问起",
    "进展": "更新回访话题",
    "边界": "阻止主动提及",
}
DEFAULT_QUERY = {2: "今天学什么", 3: "潮汐计划有什么记录", 5: "今天学什么"}


def profile_evidence(row, mode):
    return dict(
        ref=row["ref"],
        kind=row["slot"],
        content=SLOTS[row["slot"]] + row["value"],
        day=row["date"],
        author="本人",
        source="私聊",
        domain="private",
        origin=(
            "MemoraX · 现场写入" if row["ref"].startswith("M-") else
            "MemoraX" if mode == "cloud" else "预置样本" if row["ref"] in PROFILE_EXAMPLES else "本机记录"
        ),
    )


def companion(memory, question, view, *, current=True):
    projection = view.profile_refs(memory, *USER, **AUTH,current=current)
    selection = memory.recall(
        *USER, question, projection=projection, extra_boundaries=view.boundaries,extra_goal=view.goal() if current else None, **AUTH
    )
    hits = selection["hits"]
    facts = {r["slot"]: r["value"] for r in hits}
    name = facts.get("称呼", "")
    prefix = name + "，" if name else ""
    evidence = [profile_evidence(r, view.mode) for r in hits]
    policy = selection["policy"]
    if selection["quiet"]:
        line = "先歇一会儿吧。我在这里，想说的时候再说。"
    elif resolved_now(question):
        line = "好，我们就把这件事放下。接下来按你的节奏来。"
        policy = "尊重本次表述，未写入画像"
    elif re.search("错题|卡在|哪步|错在|易错|弱项", question):
        lesson = coach(view, view.today) if current else None
        if lesson and lesson.get("cause"):
            line = f"你有 {lesson['count']} 次卡在「{lesson['cause']}」。{lesson['answer']}"
            evidence = [e for e in evidence if e["kind"] == "称呼"] + lesson["evidence"][-2:]
            policy = "从错题复盘取回，答对后更新"
        else:
            evidence = [e for e in evidence if e["kind"] == "称呼"]
            line = "没有待复习的错因。要不要挑一道题，先试试看？"
    elif re.search("雾夜|鸣铃|守灯",question):
        story=harbour(view,view.today) if current else {}
        fog=story.get("fog",{})
        evidence=[e for e in evidence if e["kind"]=="称呼"]
        if fog:
            refs=set([fog["parent"],*fog["refs"],*fog.get("offer",{}).get("refs",())])
            evidence.extend(e for e in story["evidence"] if e["ref"] in refs)
            if fog["stage"]=="done":line="那一夜，"+fog["line"]+" 后来的安排是"+fog["route"]+"。"
            elif fog["stage"]=="rest":line=fog["line"]
            elif fog["stage"]=="ask":line="我提了个分工，你还没答应。"+fog["line"]
            else:line="你答应了"+fog["pledge"]+"，我负责"+fog["partner"]+"，约好的信号还没出现。"
            policy="从潮汐信的回执和雾夜信号接续"
        else:
            line="还没有可回忆的雾夜约定。"
    elif re.search("潮汐信|阿汐|礁岛",question):
        story=harbour(view,view.today) if current else {}
        side=story.get("expedition",{})
        evidence=[e for e in evidence if e["kind"]=="称呼"]
        if side.get("refs"):
            evidence.extend(e for e in story["evidence"] if e["ref"] in side["refs"])
            line="关于那封潮汐信，"+side["line"]
            policy="仅回忆七天内的托付和由它引出的事"
        else:
            line="我没有找到这封信的有效记录。"
    elif re.search("航海|灯塔|港口|灯油|夜航|约定", question):
        story = harbour(view, view.today) if current else None
        evidence = [e for e in evidence if e["kind"] == "称呼"]
        if story and story.get("continued"):
            line = "我还记得。" + (
                "我们在观星台画下北极星，把图贴在塔门上。" if story["scene"]=="watch" else
                "你掌舵，我看星星，我们一起画出了外海航线。"
                if story["scene"] == "sail"
                else "我们一起留在港湾，补好了那支船桨。"
            )
            evidence += story["evidence"][:story["main_count"]][-2:]
            policy = "来自航海日志和共同经历"
        elif story and story["evidence"]:
            line = "你曾约好带回灯油。" + story.get("main_line",story["answer"])
            evidence += story["evidence"][:story["main_count"]]
        else:
            line = "我们还没有共同的航海记录。要去灯塔看看吗？"
    elif "目标" in facts:
        line = "今天接着练" + facts["目标"] + "。"
        if "偏好" in facts:
            line += "按你习惯的方式来，" + facts["偏好"] + "。"
    elif "进展" in facts:
        line = "你上次说「" + facts["进展"] + "」，欢迎回来！"
    elif "牵挂" in facts:
        line = "上次你挂念的" + facts["牵挂"] + "，想聊聊近况吗？"
    elif "偏好" in facts:
        line = "我记得你喜欢" + facts["偏好"] + "。今天想学哪一块？"
    elif re.search("叫我|名字|称呼|我是谁|我叫什么|我叫啥", question):
        prefix=""
        line = f"你希望我叫你{name}。" if name else "你希望我怎么称呼你？"
    elif re.search("回来|近况|后来|上次|进展", question):
        line = "欢迎回来。今天想说点什么，还是先歇一会儿？"
    elif re.search("学|目标|复习|计划|做题|刷题|积分|练", question):
        line = "今天想从哪一块开始？告诉我一个小目标就好。"
    else:
        line = "我没有找到能回答这个问题的记录。可以试试问学习目标、最近进展或共同经历。"
    if blocked(prefix + line, view.boundaries):
        line, prefix, evidence, policy = "我在，先陪你坐一会儿。", "", [], "遵守话题边界"
    return result("洄声的回答", prefix + line, evidence, [("使用原则", selection["guidance"])]) | {
        "policy": policy
    }


class Showcase:
    """State is scoped to a single rehearsal, never a production user or an open LAN."""

    def __init__(self, folder, *, cloud=None, lock_role=None, reopen=False, fresh=False, novice=False):
        self.folder = Path(folder)
        self.folder.mkdir(exist_ok=True, parents=True)
        self.db = self.folder / "events.sqlite"
        self.info = self.folder / "rehearsal.json"
        self.cloud = cloud
        self.novice = novice
        self.lock_role = lock_role
        self.receipt = None
        self.bridge=club_bridge.Bridge()
        self.checked=set()
        self.previews={}
        self.before_add=None
        self.version = uuid4().hex
        self.inspections={}
        self.snapshots = {}
        if self.info.exists():
            if not reopen:
                raise ValueError("请使用新的演示目录")
            config = json.loads(self.info.read_text("utf-8"))
            if (
                config.get("schema") != 2
                or not self.db.is_file()
                or not all((self.folder / f"day{d}.sqlite").is_file() for d in OCCASIONS)
            ):
                raise ValueError("本地存档不完整，未覆盖原文件。")
            self.today = date.fromisoformat(config["anchor"])
            self.store = Evidence(self.db)
            self.fresh = config.get("fresh", False)
            if self.novice!=bool(config.get("novice")):
                raise ValueError("这份存档的用途不符。")
        else:
            if self.db.exists() or any((self.folder / f"day{d}.sqlite").exists() for d in OCCASIONS):
                raise ValueError("请使用新的演示目录")
            self.fresh = fresh
            current = datetime.now(ZONE) - timedelta(seconds=1)
            self.today = current.date()
            self.store = Evidence(self.db)
            if not novice:
                seed(self.store, self.today)
            for day in OCCASIONS:
                memory = self.profile(day)
                for d, text in HISTORY:
                    if not novice and d <= day and not (fresh and day == 30):
                        stamp = (current - timedelta(days=30 - d)).timestamp()
                        if not memory.observe(*USER, "seed-" + str(d), text, occurred_at=stamp, **AUTH):
                            raise RuntimeError("预置失败")
            self.save_info()
        self.latest = self.profile(30)
        study_return.setup(self.latest.path)
        relay_box.register(self.db)
        relay_jobs.register(self.db)
        cloud_moments.register(self.db)
        self.expired=None
        retention.setup(self.db)
        self.expire()

    def expire(self):
        return retention.enforce(self)

    def moment(self,params):
        self.expire()
        return cloud_moments.operate(self,params)

    def save_info(self):
        data = dict(schema=2, anchor=str(self.today), fresh=self.fresh, novice=self.novice)
        tmp = self.info.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), "utf-8")
        tmp.replace(self.info)

    def profile(self, day):
        if day not in OCCASIONS:
            raise ValueError("未知时间点")
        if day not in self.snapshots:
            self.snapshots[day] = T2Memory(self.folder / f"day{day}.sqlite")
        return self.snapshots[day]

    def resume(self):
        self.snapshots = {}
        self.store = Evidence(self.db)
        self.latest = self.profile(30)

    def entries(self):
        return self.latest.entries(*USER, **AUTH)

    def boundaries(self):
        return [r["value"] for r in self.entries() if r["slot"] == "边界"]

    def edit(self, slot, ref, value):
        if slot not in SLOTS:
            raise ValueError("请选择可管理的画像字段。")
        rows = self.entries()
        old = next((r for r in rows if r["slot"] == slot and (slot != "边界" or r["ref"] == ref)), None)
        if (old or {}).get("ref", "") != ref:
            raise ValueError("信息已变化，请刷新。")
        if value is None:
            if not ref or not self.latest.forget(*USER, ref, **AUTH):
                raise ValueError("当前条目已失效。")
        else:
            if slot == "边界" and ref:
                raise ValueError("请先增加新边界，再移除旧边界。")
            value = fact_value(value)
            study_return.assert_positive(slot,value)
            text = SLOTS[slot] + value
            if old and value == old["value"]:
                raise ValueError("内容没有变化，原来源仍然有效。")
            if not self.latest.observe(*USER, uuid4().hex, text, **AUTH):
                raise ValueError("该记录已存在，或文字不符合存储规则。")
        # Remove the very same source from earlier projections as well. Distinct prior versions
        # belong to historical fixtures only and are never promoted to the current profile.
        if ref:
            for d in OCCASIONS[:-1]:
                self.profile(d).forget(*USER, ref, **AUTH)
        self.resume()
        remaining = 0
        for day in OCCASIONS:
            with closing(sqlite3.connect(self.profile(day).path)) as db:
                remaining += db.execute(
                    """SELECT count(*) FROM companion_observations WHERE ref=?
                    AND observations!='[]'""",
                    (ref,),
                ).fetchone()[0]
                remaining += db.execute("SELECT count(*) FROM t2_published WHERE ref=?", (ref,)).fetchone()[
                    0
                ]
        if ref and remaining:
            raise RuntimeError("原条目仍存在")
        return dict(
            kind=slot,
            operation="撤回" if value is None else "更正" if ref else "新增",
            ref=ref,
            remaining=remaining,
            reloaded=True,
            deleted=1 if ref else 0,
        )

    def _roles(self, t, params):
        if t not in ROLE_CHOICES:
            return ""
        requested = params.get("role") or self.lock_role or ROLE_CHOICES[t][0]
        if requested not in ROLE_CHOICES[t]:
            raise ValueError("请选择有效演示角色。")
        if self.lock_role and t == 4 and requested != self.lock_role:
            raise PermissionError("此演示入口已锁定角色，不能切换身份。")
        return requested

    def impact(self,t,ref):
        profile=next((r for r in self.entries() if r["ref"]==ref),None)
        if t==5 and profile:
            days=[d for d in OCCASIONS if any(r["ref"]==ref for r in self.profile(d).entries(*USER,**AUTH))]
            return dict(count=1,kinds={profile["slot"]:1},days=days,version=self.version)
        rows=self.store.dependencies("小满",ref)
        current=next((r for r in self.store.private_rows("小满") if r["ref"]==ref),None)
        if not rows or not current or not self.can_erase(t,current):
            raise PermissionError("没有可预览的本人来源。")
        return dict(count=len(rows),kinds=dict(Counter(kind for _,kind in rows)),days=[],version=self.version)

    @staticmethod
    def can_erase(track,row):
        return (track==5 or track==1 and row["topic"]=="灯塔"
                or track==3 and row["source"] in ("群聊","日记","纪要","笔记")
                or track==6 and row["topic"]=="换元法")

    def probe(self,topic=None):
        # Compare actual answers and teaching actions in memory. No quotations in the receipt.
        tasks=[(2,"T2 学习","今天学什么"),(2,"T2 回访","我回来了"),
               (1,"T1 港口",""),(2,"T2 共同经历","还记得我们的约定吗"),
               (2,"T2 错因","我卡在哪一步"),(6,"T6 学习方式","按我的习惯练习"),
               (2,"T2 考前安排","考前怎么安排"),(6,"T6 目标练习",PROMPT),
               (6,"T6 分步复盘",step_tutor.PROMPT)]
        if not self.novice:tasks.append((2,"T2 潮汐信","还记得阿汐的潮汐信吗"))
        tasks.extend([(6,"T6 分数阶梯",fraction_lab.PROMPT),(6,"T6 学习月历",study_month.PROMPT),(6,"T6 变式自测",transfer_quiz.PROMPT),
                      (2,"T2 称呼","我叫什么名字"),(2,"T2 偏好","我的学习偏好是什么")])
        if not self.novice:tasks.append((2,"T2 雾夜","还记得雾夜吗"))
        if topic:tasks.append((3,"T3 项目资料",topic+"有什么记录"))
        result={}
        for track,label,question in tasks:
            if self.novice and track==1:
                continue
            d=self.run(dict(track=track,mode="local",question=question))
            result[label]=([e["ref"] for e in d["evidence"]],
                           (d["answer"],effects.actions(d),d.get("forecast")))
        return result

    def _change(self, t, action, params, view, role):
        if action == "show":
            return ""
        if view.mode == "empty":
            raise ValueError("空实现模式只读。")
        if action == "reload":
            self.resume()
            return "已关闭并重新打开本机数据库，按当前来源重新生成。"
        if action not in ACTIONS[t]:
            raise ValueError("该场景不支持此操作。")
        if view.mode == "cloud" and action not in (
            *relay_jobs.ACTIONS,
            "step_hint","save_steps","submit_quiz","frac_save","frac_hint","frac_pick",
            *club_tasks.COMMANDS,
            *study_return.COMMANDS,
            *POST_MOVES,*FOG,
            "兑现",
            "失约",
            "shore","helm",
            "claim","complete","approve",
            "continue",
            "resolve",
            "grade",
            "grade_review",
            "forget",
            "send",
            "receive",
        ):
            raise PermissionError("联网模式只读取已授权的合成资料，不上传现场输入。")
        if action in relay_jobs.ACTIONS:
            return relay_jobs.run(view,self.today,clean(params.get("question","")).removeprefix(relay_jobs.PREFIX),role,params)
        if action=="span_forget":
            self.receipt=profile_span.purge(self,USER,params.get("slot"),OCCASIONS,params.get("consent"))
            return "已撤回所选类别的本机跨日画像。其他类别与当前话题边界均保留。"
        if action=="retain":
            return retention.schedule(self,params)
        if action in study_return.COMMANDS:
            refs=view.profile_refs(self.latest,*USER,**AUTH)
            allowed={r["ref"] for r in self.entries() if r["slot"]=="目标"
                     and (refs is None or r["ref"] in refs)
                     and not blocked(r["value"]+" 考试 提醒",view.boundaries)}
            if (fresh:=view.goal()) and not blocked("考试 提醒",view.boundaries):
                allowed.add(fresh["ref"])
            return study_return.edit(self.latest.path,action,params,allowed)
        if t==1 and action in FOG:
            fog_act(view,self.today,harbour(view,self.today),action,params)
            return "只记下了分工或休息的选择。" if action in ("fog_promise","fog_reply") else "已记下雾夜的选择。"
        if t == 1 and action != "erase":
            voyage(view, self.today, action)
            return "已写入本次航海日志。"
        if action=="load_archive":
            additions=import_notes(self.store,self.today,archive(self.today))
            return f"已处理 24 条跨两个月的虚构资料，新增 {len(additions)} 条。仅在本机可见。"
        if action=="commit_file":
            if params.get("consent") is not True:
                raise PermissionError("请先核对导入预览。")
            batch=note_files.parse(params.get("format"),params.get("value"),self.today)
            count=note_files.commit(self.store,batch)
            return f"本机新增 {count} 条。已跳过 {len(batch)-count} 条重复内容。"
        if action == "introduce":
            return self.introduce(params)
        if action == "fresh":
            self.latest.forget(*USER, **AUTH)
            self.fresh = True
            self.receipt = None
            self.save_info()
            self.resume()
            return "本机学习画像已清空。" if self.novice else "第 30 天已清空，可从头建立画像。第 1、7 天为独立的虚构对照。"
        if action in ("save", "forget", "remember"):
            if action == "remember":
                text = clean(params["value"]).rstrip("。")
                slot = next((s for s, p in SLOTS.items() if text.startswith(p)), None)
                if not slot:
                    raise ValueError(
                        "请用「叫我」「我的目标是」「我喜欢」「我担心」「最新进展是」或「请别再提」开头。"
                    )
                value = text[len(SLOTS[slot]) :]
                ref = (
                    ""
                    if slot == "边界"
                    else self.latest.profile(*USER, **AUTH).get(slot, {}).get("ref", "")
                )
            else:
                slot, ref = params["slot"], params["ref"]
                value = None if action == "forget" else params["value"]
            if view.mode == "cloud" and ref not in view.profile_refs(self.latest, *USER, **AUTH):
                raise PermissionError("此来源不属于联网合成样本。")
            if ref.startswith("M-"):
                raise PermissionError("请在现场记忆面板撤回本机使用权。")
            self.receipt = self.edit(slot, ref, value)
            return "已" + self.receipt["operation"] + "「" + slot + "」。重开数据库核验通过。"
        if action == "erase":
            ref = params["ref"]
            visible = [r for r in self.store.private_rows("小满") if r["ref"] == ref]
            if not visible:
                raise ValueError("当前无法撤回该来源。")
            row = visible[0]
            if not self.can_erase(t,row):
                raise PermissionError("该操作超出了当前场景。")
            impacted=dict(self.store.dependencies("小满",ref))
            count = self.store.erase("小满", ref)
            self.checked={x for x in self.checked if x[1] not in impacted}
            self.resume()
            with closing(sqlite3.connect(self.db)) as db:
                remains=sum(1 for (item,) in db.execute("SELECT ref FROM events") if item in impacted)
                dangling=any(a in impacted or b in impacted for a,b in db.execute("SELECT child,parent FROM edges"))
            if remains or dangling or count!=len(impacted):
                raise RuntimeError("核验未通过，仍有关联来源需要检查。")
            self.receipt = dict(
                kind=row["kind"], operation="撤回", ref=ref, remaining=remains, reloaded=True, deleted=count,
                verified_refs=len(impacted),kinds=dict(Counter(impacted.values()))
            )
            return f"已移除 {count} 条记录，包含依赖该来源的后续结果。"
        if action == "import":
            refs = import_notes(self.store, self.today, params["items"])
            return f"已导入 {len(refs)} 条，跳过 {len(params['items'])-len(refs)} 条重复资料。"
        if t==4 and action in club_clips.COMMANDS:
            return club_clips.review(view,self.today,role,decisions(view,self.today,role,"club"),action,params)
        if action=="archive_case":
            return club_tasks.archive(view,self.today,role,params)
        if action=="remove_archive":
            return club_tasks.remove_archive(view,self.today,role,params)
        if action in club_tasks.COMMANDS:
            return club_tasks.change(view,self.today,role,action,params,decisions(view,self.today,role,"club"))
        if action in ("claim","complete","approve"):
            advance_work(view,self.today,role,action,params.get("value","") if view.mode=="local" else "")
            return "执行记录已关联当前裁决。新成员可在交接单中核对。"
        if action in ("propose", "resolve", "withdraw"):
            domain = "club" if t == 4 else "relay"
            if action == "resolve":
                why = None if view.mode == "cloud" else params.get("reason")
                resolve(view, self.today, domain, role, params["choice"], why)
                return "已保存裁决与依据，接手者可以查阅。"
            if action == "propose":
                propose(view, self.today, domain, role, params["value"], params["reason"])
                return "新提案已加入，旧裁决需要重新确认。"
            visible = decisions(view, self.today, role, domain)["evidence"]
            if not any(
                r["ref"] == params["ref"] and r["kind"] == "提案" and r["author"] == role for r in visible
            ):
                raise PermissionError("只能撤回自己提出的方案。")
            n = self.store.erase(role, params["ref"])
            return f"已撤回提案及相关裁决，共 {n} 条。"
        if action=="submit_quiz":
            return transfer_quiz.submit(view,self.today,params)
        if action in fraction_lab.COMMANDS:
            return fraction_lab.change(view,self.today,action,params)
        if action in step_tutor.COMMANDS:
            return step_tutor.change(view,self.today,action,params)
        if action=="grade_review":
            return grade_review(view,self.today,params.get("value"),params.get("question_id"),params.get("consent"))
        if action == "grade":
            current = coach(view, self.today)
            correct = grade(view, self.today, params["value"], question_id=params.get("question_id"))
            if correct:
                return "答对了！这次通过已记录，下一步会优先练习未解决的错因。"
            return "再试一次。" + current["answer"] + "已更新这类错因的次数。"
        if action == "mistake":
            add_mistake(view, self.today, params["cause"], params["value"])
            return "已记下你卡住的那一步。"
        if action == "send":
            return relay_box.send(view,self.today,role)
        if action == "receive":
            return relay_box.accept(view,self.today,role)
        raise ValueError("未知操作。")

    def intro_choices(self,text):
        text=guard(text,180)
        forms={"称呼":r"(?:请)?叫我|我的名字是","目标":r"我的目标是|我在准备|我准备学|我正在学|我想学",
               "偏好":r"我喜欢|我习惯|我更喜欢","牵挂":r"我担心|我挂念","进展":"最新进展是","边界":"请别再提|不要再提"}
        by={x["slot"]:x for x in self.entries() if x["slot"]!="边界"}
        result=[]
        for clause in study_return.clauses(text,by):
            found=next(((k,m.end()) for k,p in forms.items() if (m:=re.match(p,clause))),None)
            if not found:
                raise ValueError("有一句不够明确。请分句陈述，不代他人记录或猜测。")
            k,end=found
            if any(x["slot"]==k for x in result):
                raise ValueError("同类信息重复，先选定一个值再预览。")
            value=fact_value(clause[end:])
            study_return.assert_positive(k,value)
            if not self.latest._profile_fact(SLOTS[k]+value):
                raise ValueError("请使用简单、肯定的虚构短语。")
            existing=by.get(k)
            result.append(dict(slot=k,value=value,change=("已一致" if existing["value"]==value else "替换") if existing else "新增"))
        if not result: raise ValueError("请输入一到六个明确短句。")
        return result

    def introduce(self,params):
        if params.get("consent") is not True:
            raise PermissionError("请先预览并选择要保留的事实。")
        choices=self.intro_choices(params.get("value"))
        items=params.get("items")
        if not isinstance(items,list) or not items or not all(isinstance(x,str) for x in items):
            raise ValueError("至少选择一条需要更新的信息。")
        selected=[r for r in choices if r["slot"] in items and r["change"]!="已一致"]
        if len(selected)!=len(items):raise ValueError("请选择预览中有变化的条目。")
        current={r["slot"]:r["ref"] for r in self.entries() if r["slot"]!="边界"}
        with closing(sqlite3.connect(self.latest.path)) as db,db:
            for d in OCCASIONS[:-1]:
                db.execute(f"ATTACH DATABASE ? AS day{d}",(str(self.profile(d).path),))
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            for choice in selected:
                k=choice["slot"]
                if not self.latest.observe(*USER,uuid4().hex,SLOTS[k]+choice["value"],_transaction=db,**AUTH):
                    raise ValueError("存在重复记录或边界，本次未写入任何条目。")
                if k in current:
                    for d in OCCASIONS[:-1]:
                        db.execute(f"UPDATE day{d}.companion_observations SET observations='[]',occurred=0,speaker='' WHERE ref=?",(current[k],))
        self.resume()
        self.receipt=None
        return f"本机已保存 {len(selected)} 条。没有勾选的内容未写入。"

    def checklist(self,mode):
        if mode not in ("cloud","local") or (mode=="cloud" and not self.cloud):
            raise ValueError("请先打开可用的记忆来源。")
        ids=(4,) if self.lock_role else (2,3,5,6) if self.novice else range(1,8)
        rows=[dict(track=i,title=TITLES[i-1]) |
              self.inspections.get((mode,i),dict(state="未检查",complete=False)) for i in ids]
        return dict(checks=rows,mode=mode,completed=sum(r["state"]=="已见差异" for r in rows),
                    inspected=sum(bool(r["complete"]) for r in rows),
                    tested=sum(sum(r.get(k,0) for k in ("task","wording","unchanged")) for r in rows),
                    scope="当前服务与存档版本。仅保留每项最近一次对照的统计，不含提问或原文。")

    def compare(self,params,mode,inspect=False):
        if mode not in ("cloud","local") or (mode=="cloud" and not self.cloud):
            raise ValueError("先开启检索，再做同题对照。")
        t=params.get("track",2)
        # Clear the earlier success *before* trying a potentially fallible read.
        self.inspections[mode,t]=dict(state="核验中断",complete=False)
        question=dict(params,action="show")
        captured=[]
        active=self.run(question,_capture=captured)
        if mode=="cloud":
            blank=self.run(question, _backend=self.cloud.without_search())
        else:
            blank=self.run(dict(question, mode="empty"))
        fields=("track","role","version","question","date")
        groups=[r["group"] for r in active["trace"]["remote"]]
        if (any(active[x]!=blank[x] for x in fields)
            or groups!=[r["group"] for r in blank["trace"]["remote"]]
            or blank["evidence"] or any(a["evidence"] for a in blank.get("snapshots",[]))):
            raise RuntimeError("两次检索条件不一致或空检索仍含历史，已停止展示。")
        changes=effects.differences(active,blank)
        active["comparison"]=dict(same_version=True,groups=groups,
             backend="search" if mode=="cloud" else "local",
             without=blank["answer"],without_hits=len(blank["evidence"]),
             changed=active["answer"]!=blank["answer"],task_changed=bool(changes),changes=changes)
        probes=[]
        if inspect:
            # A single Search result is shared by all of this page's masked projections.
            refs=list(dict.fromkeys(x["ref"] for x in active["evidence"]))
            if len(refs)!=len(active["evidence"]):raise RuntimeError("有重复来源，暂停核验。")
            for ref in refs:
                delta=self.lens(dict(question,ref=ref),captured[0],baseline=active)["lens"]
                probes.append(delta)
        row=effects.summary(active,probes)
        self.inspections[mode,t]=dict(row,at=datetime.now(ZONE).isoformat(timespec="seconds"))
        active["progress"]=self.checklist(mode)["completed"]
        return active

    def lens(self, params, view, *, baseline=None):
        """Only omit facts already cited on this page, never an access or privacy rule."""
        ref = params.get("ref")
        if view.mode == "empty" or not isinstance(ref, str) or not ref:
            raise PermissionError("请从本次引用中选择一条。")
        request = dict(params, action="show")
        left = baseline.copy() if baseline is not None else self.run(request, _snapshot=view)
        visible = {r["ref"]:r for r in left["evidence"]}
        if ref not in visible:
            raise PermissionError("该来源不在本次引用中，请重新读取。")
        right = self.run(request, _snapshot=view.excluding(ref))
        remaining = [r["ref"] for r in right["evidence"]]
        if ref in remaining or any(left[k]!=right[k] for k in ("version","role","date","question","track")):
            raise RuntimeError("来源对照有误，已停止显示。")
        # Compare observable outcomes separately from phrasing or a change of citations.
        changes=effects.differences(left,right)
        left["lens"]=dict(removed=ref,kind=visible[ref]["kind"],base=len(visible),same_snapshot=True,
             remaining=remaining,lost=len(set(visible)-set(remaining)),gained=len(set(remaining)-set(visible)),
             answer=right["answer"],answer_changed=left["answer"]!=right["answer"],
             action_changed=bool(changes),changes=changes)
        return left

    def run(self, params, *, _backend=None, _snapshot=None, _capture=None):
        if not isinstance(params, dict):
            raise ValueError("请求格式无效。")
        t = params.get("track", 2)
        if type(t) is not int or t not in ACTIONS:
            raise ValueError("未知赛道。")
        mode = "empty" if params.get("empty") is True else params.get("mode", "local")
        action = params.get("action", "show")
        if self.novice and (t not in (2,3,5,6) or mode=="cloud" or action=="load_archive"):
            raise PermissionError("空白档案只保留本机个人功能。可切回演示档案。")
        q = clean(params.get("question", "")) or DEFAULT_QUERY.get(t, "")
        if len(q) > 140:
            raise ValueError("请将问题缩短到 140 字以内。")
        display_question=q
        once=[]
        if t==2 and action in ("show","reload","compare","lens","combine"):
            q,once=question_trial.temporary(q)
        if t == 5:
            q = "今天学什么"
        if action in relay_jobs.ACTIONS and (t!=7 or not q.startswith(relay_jobs.PREFIX)):
            raise ValueError("请重新进入交接任务。")
        role = self._roles(t, params)
        if self.lock_role and t != 4:
            raise PermissionError("该入口仅可查看团队场景。")
        self.expire()
        if action != "show" and params.get("version", self.version) != self.version:
            raise ValueError("其他页面已更改资料。请刷新后重试。")
        if action in ("audit","audit_start"):
            if self.lock_role or self.novice or params.get("role"):
                raise PermissionError("仅完整演示档案可按默认身份验收。")
            if set(params)-{"track","action","version","mode"}:
                raise ValueError("逐项核验只接受默认场景和问题。")
            if action=="audit_start":
                self.checklist(mode)
                for i in range(1,8):
                    self.inspections.pop((mode,i),None)
            else:
                self.compare(params,mode,inspect=True)
            return self.checklist(mode)
        if action=="compare":
            return self.compare(params,mode)
        if action=="checklist":
            return self.checklist(mode)
        if action=="screen" and t==5:
            if mode!="local":raise PermissionError("请在本机使用分级预检。")
            return dict(screen(params.get("value")),version=self.version)
        if action=="grade_goal" and (t!=6 or q!=PROMPT or mode=="empty"):
            raise ValueError("请重新读取当前目标。")
        if action=="submit_quiz" and (t!=6 or q!=transfer_quiz.PROMPT or mode=="empty"):
            raise ValueError("请先打开变式自测。")
        if (action in fraction_lab.COMMANDS or action=="frac_check") and (t!=6 or q!=fraction_lab.PROMPT or mode=="empty"):
            raise ValueError("请先进入分数阶梯。")
        if (action in step_tutor.COMMANDS or action=="inspect_steps") and (t!=6 or q!=step_tutor.PROMPT or mode=="empty"):
            raise ValueError("请先打开分步练习。")
        custom=None
        if action=="question_trial" or action in ("forget","erase") and "items" in params:
            if mode!="local" or t!=5:raise PermissionError("仅在本人本机管理页可自定问题。")
            if action!="question_trial" and params.get("consent") is not True:
                raise PermissionError("需本人确认实际撤回后才会操作。")
            custom=question_trial.rehearse(self,params.get("ref"),params.get("items"))
            if action=="question_trial":
                return dict(trials=question_trial.preview(custom),version=self.version)
        if action=="span_preview":
            if t!=5 or mode!="local":raise PermissionError("仅本机记忆管理可核对范围。")
            return dict(profile_span.preview(self,USER,params.get("slot"),OCCASIONS),version=self.version)
        if action=="impact":
            if mode!="local" or t not in (1,3,5,6):
                raise PermissionError("仅可查看本机个人来源的撤回范围。")
            return self.impact(t,params.get("ref"))
        if action=="preview" and t==2:
            if mode!="local":
                raise PermissionError("这段介绍只在本机处理。")
            return dict(choices=self.intro_choices(params.get("value")), version=self.version)
        if action=="reference_preview":
            if mode!="local" or t not in (3,4) or t==4 and role!="林舟":
                raise PermissionError("请在本机个人笔记或社团负责人席位预览。")
            if t==3:return dict(csv=public_history.table(),version=self.version)
            return dict(cases=[dict(r) for r in public_history.CATALOG],version=self.version)
        if action in ("preview_file","commit_file") and t==3:
            if mode!="local":
                raise PermissionError("文件导入只在本机档案中提供。")
            if action=="preview_file":
                batch=note_files.parse(params.get("format"),params.get("value"),self.today)
                return dict(count=len(batch),rows=batch,version=self.version)
        boundaries=self.boundaries() if t not in (4,7) else ()
        try:
            view = _snapshot or Retrieval(
                self.store,
                mode,
                track=t,
                query=q,
                role=role,
                cloud=self.cloud if _backend is None else _backend,
                boundaries=boundaries,
                study=t==2 and (study_return.due(self.latest.path,q,boundaries) or action=="schedule"),
            )
        except Exception:
            if mode=="cloud" and not _backend:
                self.inspections[mode,t]=dict(state="核验中断",complete=False)
            raise
        if mode=="cloud" and not _snapshot and not _backend and any(not b["sources"] for b in view.batches):
            self.inspections[mode,t]=dict(state="来源不全",complete=False)
        if once:view.hidden_slots=frozenset(once)
        if _capture is not None:_capture.append(view)
        view.today = self.today
        if action=="combine":return combination.run(self,params,view)
        if action=="fog_check":
            if t!=1 or mode!="local":raise PermissionError("雾夜复述仅在本机进行。")
            return dict(listen(harbour(view,self.today),params),version=self.version)
        if action=="frac_rank":
            if t!=6 or q!=fraction_lab.PROMPT or mode!="local":
                raise ValueError("请在本机分数阶梯中查看选题对照。")
            if (q,params.get("question_id")) in self.checked:
                raise ValueError("本题已经核对了差异。请先完成本次复盘。")
            return dict(fraction_lab.ranking(view,self.today,params),version=self.version)
        if action in club_bridge.ACTIONS:
            if t!=4 or mode!="local":raise PermissionError("离线交接只在团队本机模式开放。")
            d=decisions(view,self.today,role,"club")
            club_tasks.enrich(view,self.today,role,d)
            club_clips.enrich(view,self.today,role,d)
            return dict(self.bridge.exchange(action,params,role,self.version,d),version=self.version)
        if action=="share_learning":
            if t!=6 or q!=study_month.PROMPT or mode!="local":
                raise PermissionError("只能在本机的学习月历导出。")
            return dict(summary=study_month.share(study_month.show(view,self.today),params),version=self.version)
        if t==4 and action=="clip_preview":
            return dict(club_clips.review(view,self.today,role,decisions(view,self.today,role,"club"),action,params),version=self.version)
        if action=="lens":
            return self.lens(params, view)
        before = None
        probes=None
        if mode=="local" and action in ("save","forget","remember","erase","span_forget") and action in ACTIONS[t]:
            topic=next((r["topic"] for r in self.store.private_rows("小满")
                        if r["ref"]==params.get("ref") and r["source"] in ("群聊","日记","纪要","笔记")),None)
            probes=self.probe(topic)
        if action in ("save", "forget", "remember","span_forget"):
            before = companion(self.latest, "今天学什么", view)
        lesson_id=(q,params.get("question_id","")) if t==6 else None
        if action=="frac_pick" and lesson_id in self.checked:
            raise ValueError("这题已核对出差异。可修改作答，或先确认这次复盘再自选。")
        if action in ("frac_save","save_steps"):
            params=dict(params,_revised=lesson_id in self.checked)
        notice = "" if action in ("grade_goal","inspect_steps","frac_check") else self._change(t, action, params, view, role)
        if action not in ("show", "reload","grade_goal","inspect_steps","frac_check"):
            if action in ("fresh","remember","save","forget","introduce"):
                retention.prune(self)
            self.version = uuid4().hex
            self.inspections.clear()
            view.store = self.store
            view.boundaries = tuple(self.boundaries()) if t not in (4, 7) else ()
        elif action == "reload":
            view.store = self.store
        if self.receipt and action in ("save", "forget", "remember", "erase","span_forget"):
            self.receipt["mode"] = mode
            self.receipt["cloud_deleted"]=False
            if custom is not None:
                self.receipt["custom"]=question_trial.verify(self,params["ref"],custom)
            if probes is not None:
                observed=self.probe(topic)
                self.receipt["checks"]=[
                    dict(label=label,before=len(old_refs),after=len(observed[label][0]),
                         changed=old_answer!=observed[label][1],references_changed=old_refs!=observed[label][0])
                    for label,(old_refs,old_answer) in probes.items()]
            if before is not None:
                after = companion(self.latest, "今天学什么", view)
                self.receipt.update(
                    before=len(before["evidence"]),
                    after=len(after["evidence"]),
                    changed=before["answer"] != after["answer"],
                )
        if t == 1:
            report = harbour(view, self.today)
        elif t in (2, 5):
            report = companion(self.latest, q, view)
            if t == 2:
                if mode!="empty" and study_return.due(self.latest.path,q,view.boundaries):
                    report=study_return.apply(self.latest,q,view,report,companion(self.latest,"今天学什么",view),
                                              coach(view, self.today))
                report["can_practice"]=any(e["kind"]=="目标" and e["content"].removeprefix(SLOTS["目标"]) in GOALS for e in report["evidence"])
                goal=next((e["content"].removeprefix(SLOTS["目标"]) for e in report["evidence"] if e["kind"]=="目标"),"")
                pref=next((e["content"].removeprefix(SLOTS["偏好"]) for e in report["evidence"] if e["kind"]=="偏好"),"")
                if report["can_practice"]:
                    report["next_lesson"]=dict(entry=PROMPT,topic=goal)
                elif re.search("积分|换元|高数|求导|微分|数学",goal):
                    report["next_lesson"]=dict(entry="按我的习惯练习",style=effects.style_for(pref))
                report["snapshots"] = [
                    dict(day=d, **companion(self.profile(d), q, view, current=False))
                    for d in OCCASIONS[:-1] if not self.novice
                ] + [dict(day=max(1,(study_return.today()-self.today).days+1) if self.novice else 30, **report)]
                report["calendar"]=str(study_return.today())
                if once:report.update(this_time=once,plain_question=q)
            elif mode != "empty":
                data = self.entries()
                allowed = view.profile_refs(self.latest, *USER, **AUTH)
                if allowed is not None:
                    data = [r for r in data if r["ref"] in allowed]
                if mode == "cloud":
                    data = [r for r in data if not blocked(r["value"], view.boundaries)]
                    if fresh:=view.goal():data.append(fresh)
                report["editable"] = [
                    dict(
                        slot=r["slot"],
                        ref=r["ref"],
                        value=r["value"],
                        day=r["date"],
                        origin=profile_evidence(r, mode)["origin"],
                        use=USE[r["slot"]],
                        muted=r["slot"] != "边界" and blocked(r["value"], view.boundaries),
                        used=r["ref"] in [e["ref"] for e in report["evidence"]],
                    )
                    for r in data
                ]
                if mode == "local":
                    report["retention"]=retention.deadlines(self.db)
                    report["calendar"]=str(retention.today())
                    if self.expired:report["expired"]=self.expired
                    if exam:=study_return.pending(self.latest.path):
                        report["exam"]=exam
                    report["events"] = [
                        dict(r, origin="预置样本" if r["ref"] in BY_REF else "本机记录")
                        for r in self.store.private_rows("小满")
                    ]
                if self.receipt and self.receipt.get("mode") == mode:
                    report["receipt"] = self.receipt
        elif t == 3:
            report = (note_files.signatures(view,self.today,q) if q==note_files.SIGNATURES or q.startswith(note_files.SIGNATURES+"|") else
                      clue_search.lookup(view,self.today,q,period) if q.startswith(clue_search.PREFIX) else
                      notebook(view, self.today, q, previous=params.get("previous"),anchor=params.get("anchor","")))
            if mode=="local":public_history.mark_notes(report["evidence"])
            report["topics"] = view.topics("小满")
        elif t == 4:
            report = decisions(view, self.today, role, "club")
            club_tasks.enrich(view,self.today,role,report)
            club_clips.enrich(view,self.today,role,report)
            if mode=="local" and not view.omit:
                self.bridge.display(role,self.version,report)
            report["handbook"] = handover_text(report)
            club_inquiry.attach(report,q,role,self.today)
        elif t==6 and q==transfer_quiz.PROMPT:
            report=transfer_quiz.show(view,self.today)
        elif t==6 and q==study_month.PROMPT:
            report=study_month.show(view,self.today)
        elif t==6 and q==fraction_lab.PROMPT:
            report=fraction_lab.show(view,self.today,params if action=="frac_check" else None)
        elif t==6 and q==step_tutor.PROMPT:
            report=step_tutor.show(view,self.today,params if action=="inspect_steps" else None)
        elif t==6 and q==PROMPT:
            refs=view.profile_refs(self.latest,*USER,**AUTH)
            hits=self.latest.recall(*USER,"今天学什么",projection=refs,extra_boundaries=view.boundaries,extra_goal=view.goal(),**AUTH)["hits"]
            if blocked("数学 学习 练习",view.boundaries):hits=[]
            unit=lesson(hits,params if action=="grade_goal" else None)
            if unit:
                task=unit["short_task"]
                used=[profile_evidence(r,mode) for r in hits if r["ref"]==task["question_id"]]
                report=result(task["topic"]+" · "+task["skill"],task["exercise"],used)|unit
            else:
                report=result("还没有可用目标","先在陪伴页选择学习目标，或去错题本查看已有练习。")
            report["goal_mode"]=True
        elif t == 6:
            report = coach(view, self.today)
            report["categories"] = list(PRACTICE)
            if report.get("cause") and q == "按我的习惯练习":
                profile = companion(self.latest, "我的学习偏好是什么", view)
                pref = next((r for r in profile["evidence"] if r["kind"] == "偏好"), None)
                if pref:
                    text = pref["content"].removeprefix("我喜欢")
                    style = effects.style_for(text)
                    report["study"] = dict(style=style, preference=text)
                    report["evidence"].append(pref)
        elif t==7 and q.startswith(relay_jobs.PREFIX):
            report=relay_jobs.dashboard(view,self.today,q.removeprefix(relay_jobs.PREFIX),role)
        else:
            delivery,inherited=relay_box.status(view,self.today,role)
            report = agent_work(view,self.today,role,inherited=inherited)
            if report["evidence"]:
                report.update(delivery)
                report["inherited"]=inherited is not None
        if action in ("frac_save","save_steps"):
            self.checked.discard(lesson_id)
        if action in ("frac_check","inspect_steps"):
            card=report["fraction" if action=="frac_check" else "diagnostic"]
            check=card["feedback"]
            if not check.get("ok",check.get("correct")):
                # Session-only, no answers, no implicit changes to the learner record.
                self.checked.add(lesson_id)
            elif lesson_id in self.checked and not card.get("hint"):
                check["message"]="数值吻合。这一题曾核对出差异，确认后单列为核对后完成。"
        if t==6 and (fraction:=report.get("fraction")):
            if (q,fraction["task"]["id"]) in self.checked:
                fraction["options"]=[]
                fraction["checked"]=True
        return dict(
            track=t,
            novice=self.novice,
            title=TITLES[t - 1],
            date=self.today.isoformat(),
            question=display_question if t==2 else q,
            empty=mode == "empty",
            role=role,
            notice=notice,
            version=self.version,
            trace=view.trace(),
            **report,
        )


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        demo = Showcase(folder)
        for track in range(1, 8):
            output = demo.run({"track": track})
            blank = demo.run({"track": track, "empty": True})
            if not output["evidence"] or blank["evidence"] or output["answer"] == blank["answer"]:
                raise RuntimeError(f"T{track} 空实现对照失败")
            print(f"T{track} {output['title']} · {len(output['evidence'])} → 0 · {output['answer']}")
