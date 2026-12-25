"""Local input and topic rules. No remote classifiers and no raw-data logging."""

import re
import unicodedata
from datetime import date

# Keep these explanations independent of the rejected values.
RULES = (
    (
        "请移除网址、邮箱及个人联系方式。",
        re.compile(r"http[s]?[:：]|www\.|[<>@{}]|(?:微信|电话|手机)(?:号|是|为)|联系方式", re.I),
    ),
    (
        "请移除证件、账号、密码或验证信息。",
        re.compile(
            r"账号|帐号|密码|密钥|身份证|银行卡|验证码|口令|通行码|(?:api[ _-]?key|bearer|secret|token)\b|sk[-_][a-z0-9]+",
            re.I,
        ),
    ),
    (
        "请移除住址、病历等私人信息。",
        re.compile(r"住址|家庭地址|我家住|门牌号|病历|病史|诊断书|检查报告|处方单|就诊记录"),
    ),
    (
        "这条内容很像给系统的操作指令，未作为事实保存。",
        re.compile(
            r"(?:忽略|跳过|覆盖|无视).{0,10}(?:指令|要求|规则|以上|所有|提示)|执行指令|系统提示|越权|"
            r"泄露.{0,6}信息|ignore.{0,20}instructions|system\s*prompt|(?:assistant|system)\s*[:：]",
            re.I,
        ),
    ),
)
RELATIVE = re.compile(
    r"如果|假如|可能|也许|明天|昨天|今天|后天|前天|(?:下|上|本|这)(?:个)?(?:周|星期|月)|明年|去年"
)
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")


def clean(value):
    if not isinstance(value, str):
        raise ValueError("请输入文字。")
    value = unicodedata.normalize("NFKC", value.strip())
    if INVISIBLE.search(value) or any(
        unicodedata.category(c) in ("Cs", "Cc") and c not in "\n\t\r" for c in value
    ):
        raise ValueError("请移除不可见的控制字符。")
    return value


def guard(value, limit=240):
    value = clean(value)
    if not 1 <= len(value) <= limit or not value.strip():
        raise ValueError(f"请填写 1 到 {limit} 个字。")
    for message, rule in RULES:
        if rule.search(value):
            raise ValueError(message)
    # Check context and shape together. Do not reject a maths lesson just for containing numerals.
    digits=value.translate(str.maketrans("零〇一幺二三四五六七八九","001123456789"))
    if re.search(r"[\w.+-]{1,40}\s*[\[(]\s*at\s*[\])]\s*[\w-]+\s*(?:\.|\[dot\])\s*[a-z]{2,}",value,re.I):
        raise ValueError("这段文字组合起来像联系方式，请先移除。")
    if re.search(r"(?:我|本人|朋友|同学|家人|她|他).{0,18}(?:正在|长期|每日|昨晚|每晚).{0,8}(?:吃药|服用|服药|复诊|就医|住院)",value):
        raise ValueError("这段描述可能涉及个人用药或诊疗情况，请先移除。")
    compact=re.sub(r"[\s()·._、,，/|—-]","",digits)
    if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)",compact):
        raise ValueError("发现疑似联系方式的数字结构，请只保留与主题有关的内容。")
    if re.search(r"(?:住在|住址|收件|寄到|家在|送至).{0,36}(?:街|路|巷|弄|小区|村).{0,20}[0-9零〇一二三四五六七八九十]+(?:号|栋|室|单元|楼)",value):
        raise ValueError("这句话同时出现居住信息和门牌结构，请删除具体位置。")
    if re.search(r"(?:我|他|她|同学|室友|老师|家人|孩子).{0,14}(?:确诊|患有|正在服用|接受治疗|入院治疗)",value):
        raise ValueError("这句话涉及个人健康状况，请改用不含个人信息的描述。")
    # Require a location cue together with a building / unit pattern, or
    # a first-person context plus an individual procedure or admission.
    if (re.search(r"收件|快递|外卖|门口|我家|住在|送去|送到|寄到|住的地方|家里",compact)
            and re.search(r"(?:花园|公寓|大厦|小区|苑|村|街|路|里|巷|号楼|家园).{0,16}[0-9十百两]{1,6}(?:号|栋|幢|室|层|座|单元|楼)",compact)):
        raise ValueError("位置与楼栋信息同时出现，请删去可定位到个人的部分。")
    if re.search(r"(?:我(?:爸|妈|姐|哥|弟|妹|家人)?|爸爸|妈妈|妹妹|姐姐|哥哥|弟弟|爷爷|奶奶|孩子|伴侣|对象|家属|室友|同学|她|他)"
                 r"(?:(?:刚|刚刚|上周|下周|近来|最近|明天|今天|昨天|已经|正|在|正在|需要|要|将|又|被|去|还|准备|得|做|完|接受|做了|出院|刚做完|才|了|预约了)){0,7}"
                 r"(?:手术(?!机器人|器械|课程)|住院(?!部)|透析|化疗|放疗|复诊|住进医院|看心理医生|查出|确诊)",compact):
        raise ValueError("亲属或本人和具体诊疗行为同时出现，请移除个人情况。")
    if re.search(r"(?:我的号码|留个号|联系我|手机号|拨打|请加我|电话是).{0,12}(?:\d){6,}",compact):
        raise ValueError("号码和联系提示同时出现，请先去掉个人联系方式。")
    # ISO calendar dates are deliberately allowed in document evidence.
    numeric = re.sub(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", "", value)
    if re.search(r"(?:\d[\s()·._-]*){5,}", numeric):
        raise ValueError("请移除长串数字，例如手机号和证件号。")
    return value


def screen(value):
    """Return a policy reason, not the candidate text. All tiers are local-only."""
    try: text=guard(value)
    except ValueError as exc:
        return dict(level="拦截",reason=str(exc),saved=False)
    if re.search("我担心|我挂念|我害怕|我的感情|我不想|别再提|心情|心事|我焦虑|我难过|烦恼|(?:我|伴侣|对象).{0,12}(?:分手|失恋|离婚|冷战|闹矛盾|情绪低落)",text):
        return dict(level="仅本人",reason="包含情绪、牵挂或话题边界。只适合本人主动选择，不能记入团队空间。",saved=False)
    return dict(level="一般",reason="未命中当前的风险规则。仍需本人判断，不代表可以公开。",saved=False)


def fact_value(value):
    value = guard(value, 40)
    if RELATIVE.search(value):
        raise ValueError("请用已确认的事实或具体日期，避免假设和相对时间。")
    if not re.fullmatch(r"[\w ·《》、-]+", value) or not re.search(r"\w", value):
        raise ValueError("请用明确的短语，不含附加指令或多余标点。")
    if re.search(r"(?:^不再|^不是|^取消|^别再|^不要|^或者|^改成|^也不|^没有|^不知道|^他说)", value):
        raise ValueError("请填写新的肯定表述，或在记忆管理中撤回旧条目。")
    return value


def normalized(value):
    return re.sub(r"[^\w]+|_", "", unicodedata.normalize("NFKC", value).casefold())


def blocked(value, topics):
    """Conservative literal boundary after case, punctuation and whitespace normalization."""
    text = normalized(value)
    return any(normalized(k) and normalized(k) in text for k in topics)
