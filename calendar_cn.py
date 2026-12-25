"""Closed date ranges for Chinese personal note queries. Reject ambiguous unions."""
from datetime import date, timedelta
from calendar import monthrange
import re

DIGITS="〇一二三四五六七八九"
ORDINAL=r"[〇零一二三四五六七八九十两]{1,3}"
WEEKDAY=r"[一二三四五六日天1-7]"
SPAN=re.compile(r"(上上|上|这|本|下)(?:个)?(?:周|星期|礼拜)("+WEEKDAY+r")\s*(?:到|至|~|—|-)\s*(?:周|星期|礼拜)?("+WEEKDAY+")")
QUARTER=re.compile(r"(?:(去年|今年|前年|\d{4}年))?第?(\d+)季度")
END_MONTH=re.compile(r"(?:(去年|今年|前年|\d{4}年))?(\d{1,2})月(之后|以后|之前|以前)")


def number(term):
    word=term.replace("两","二").replace("零","〇")
    if word.count("十")==1:
        a,b=word.split("十")
        if len(a)<=1 and len(b)<=1:
            return 10*(DIGITS.index(a) if a else 1)+(DIGITS.index(b) if b else 0)
    if "十" not in word:
        return int("".join(str(DIGITS.index(c)) for c in word))
    raise ValueError("日期序数无法识别。")


def dates(q):
    q=re.sub(r"("+ORDINAL+r")(?=月(?:份)?|季度)",lambda m:str(number(m[1])),q)
    q=re.sub(r"(?<=月)("+ORDINAL+r")(?=[日号])",lambda m:str(number(m[1])),q)
    return q


def trim_time(q):
    q=SPAN.sub("",q)
    q=QUARTER.sub("",q)
    q=END_MONTH.sub("",q)
    return q


def interval(q, today, year_number):
    if re.search(r"(?:星期|周|礼拜|月|季度|[-/]\d{1,2})(?:\w)?(?:或者|或|以及|和|、)(?=(?:上|本|这|下|去|今|周|星期|前|\d{1,4}(?:月|[-/])))",q):
        raise ValueError("请把不相连的日期拆成两个问题。")
    if m:=SPAN.search(q):
        def idx(x):
            return int(x)-1 if x.isdigit() else "一二三四五六日".index(x.replace("天","日"))
        left,right=map(idx,(m[2],m[3]))
        if left>right:
            raise ValueError("周内范围需按时间先后填写。")
        start=today-timedelta(days=today.weekday())+timedelta(weeks={"上上":-2,"上":-1,"本":0,"这":0,"下":1}[m[1]])
        return start+timedelta(days=left),start+timedelta(days=right)
    if m:=QUARTER.search(q):
        year=year_number(m[1],today)
        quarter=int(m[2])
        if not 1<=quarter<=4:
            raise ValueError("一年只有四个季度。")
        month=3*quarter
        return date(year,month-2,1),date(year,month,monthrange(year,month)[1])
    if m:=END_MONTH.search(q):
        y=year_number(m[1],today)
        month=int(m[2])
        if not 1<=month<=12:
            raise ValueError("月份应为 1 到 12。")
        if m[3] in ("之后","以后"):
            end=date(y,month,monthrange(y,month)[1])
            if end==date.max:raise ValueError("超出支持的日期范围。")
            return end+timedelta(days=1),today
        first=date(y,month,1)
        if first==date.min:raise ValueError("超出支持的日期范围。")
        return date.min,first-timedelta(days=1)
    return None
