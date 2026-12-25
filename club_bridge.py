"""Manual offline handover. One invitation per instance. No network listener beyond the app.
Possession of the separate one-time code is the only proof. It does not certify identity.
"""
import base64
import json
import re
import secrets
from time import time as now
try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet=None

TTL=600
RECEIVE={"pair_start","pair_open","pair_ack","pair_cancel","pair_request","pair_receive"}
SEND={"pair_preview","pair_seal","pair_verify","pair_void","pair_reserve","pair_release"}
ACTIONS=RECEIVE|SEND


def projection(d):
    if d.get("state")!="resolved":
        raise ValueError("当前场地尚未确定，请先核对裁决。")
    chosen=next(x for x in d["evidence"] if x["kind"]=="裁决")
    return {"decision":chosen["content"],"reason":chosen["extra"]["reason"],
            "date":chosen["day"],"reference":chosen["ref"],
            "tasks":[{"name":t["title"],"due":t["due"],"status":t["state"],"ref":t["head"]}
                for t in d.get("assignments",[]) if t["person"]=="新成员" and t["state"]!="已验收"],
            "notes":[{"text":r["content"],"kind":r["extra"]["reason"],"ref":r["ref"]}
                for r in d["evidence"] if r["kind"]=="已核摘录"]}


def validate(obj):
    def strings(d,keys):
        if type(d)!=dict or set(d)!=set(keys) or any(type(v)!=str or not 1<=len(v)<=200 for v in d.values()):
            raise ValueError()
    if type(obj)!=dict or set(obj)!={"tasks","notes","decision","reason","date","reference"}:raise ValueError()
    for key,names in (("tasks",("name","due","status","ref")),("notes",("text","kind","ref"))):
        if type(obj[key])!=list or len(obj[key])>8:raise ValueError()
        for item in obj[key]:strings(item,names)
    strings({k:v for k,v in obj.items() if k not in ("tasks","notes")},("decision","reason","date","reference"))
    return obj


def send(key,payload):
    return Fernet(key).encrypt(json.dumps(payload,ensure_ascii=False).encode()).decode()


def read(key,value,badge):
    try:
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,26000}={0,2}",value):raise ValueError()
        if base64.urlsafe_b64encode(base64.urlsafe_b64decode(value)).decode()!=value:raise ValueError()
        data=json.loads(Fernet(key).decrypt(value.encode(),ttl=TTL))
        if (not isinstance(data,dict) or data["type"]!=badge or type(data["until"])!=int
                or not now()<data["until"]<=now()+TTL+2 or type(data["ref"])!=str
                or not re.fullmatch("[a-f0-9]{32}",data["ref"])):raise ValueError()
        fields={"type","ref","until"}
        if badge in ("HS1","HS2-card"):
            validate(data["card"])
            fields.add("card")
        if set(data)!=fields:raise ValueError()
        return data
    except (InvalidToken,ValueError,TypeError,KeyError,RecursionError):
        raise ValueError("文件无效、与当前接收码不符或已过期。") from None


class Bridge:
    def __init__(self):
        self.inbox=self.outbox=self.signed=None

    def clear(self):
        self.inbox=self.outbox=self.signed=None

    def prune(self):
        for key in ("inbox","outbox","signed"):
            p=getattr(self,key)
            if p and p["until"]<=now():setattr(self,key,None)

    def display(self,role,version,d):
        self.prune()
        if role in ("林舟","新成员"):
            d["bridge_ready"]=Fernet is not None
        if role=="新成员" and self.inbox and self.inbox["phase"]=="requested":d["waiting_for_release"]=True
        if role=="林舟" and self.outbox and self.outbox.get("phase")=="reserved":
            if self.outbox["version"]!=version:self.outbox=None
            else:d["awaiting_request"]=True
        if not self.signed or role!="林舟":return
        if self.signed["version"]==version and d.get("state")=="resolved" and self.signed["card"]==projection(d):
            d["signoff"]=True

    def exchange(self,action,params,role,version,d):
        if not Fernet:raise ValueError("请使用含 cryptography 依赖的版本或独立程序。")
        if role!=("新成员" if action in RECEIVE else "林舟"):
            raise PermissionError("该席位无法进行此项交接。")
        self.prune()
        value=params.get("value","").strip()
        if action=="pair_cancel":
            self.inbox=None
            return dict(cancelled=True)
        if action=="pair_void":
            self.outbox=self.signed=None
            return dict(cancelled=True)
        if action=="pair_start":
            key=Fernet.generate_key()
            self.inbox=dict(key=key,until=int(now())+TTL,phase="new")
            return dict(code=key.decode(),seconds=TTL)
        if action in ("pair_request","pair_receive"):
            box=self.inbox
            if not box or box["phase"]!=("new" if action=="pair_request" else "requested"):
                raise ValueError("本次邀请未生效、已用或已过期。")
            if action=="pair_request":
                data=read(box["key"],value,"HS2-offer")
                box.update(phase="requested",ref=data["ref"],until=min(box["until"],data["until"]))
                reply=dict(type="HS2-request",ref=box["ref"],until=box["until"])
                return dict(request=send(box["key"],reply))
            data=read(box["key"],value,"HS2-card")
            if data["ref"]!=box["ref"] or data["until"]>box["until"]:
                raise ValueError("这不是刚才申请的交接件。请重新核对。")
            box.update(phase="read",staged=True,until=data["until"])
            return dict(card=data["card"])
        if action in ("pair_open","pair_ack"):
            box=self.inbox
            if not box or box["phase"]!=("new" if action=="pair_open" else "read"):
                raise ValueError("接收码失效或已用，请重新申请。")
            if action=="pair_open":
                data=read(box["key"],value,"HS1")
                box.update(phase="read",ref=data["ref"],until=min(box["until"],data["until"]))
                return dict(card=data["card"])
            if params.get("consent") is not True:raise PermissionError("请确认已核对接收内容。")
            out=send(box["key"],dict(type="HS2-read" if box.get("staged") else "HS1-read",ref=box["ref"],until=box["until"]))
            self.inbox=None
            return dict(ack=out)
        card=projection(d)
        if action=="pair_preview":return dict(card=card)
        if action in ("pair_seal","pair_reserve"):
            if params.get("consent") is not True:raise PermissionError("请先核对范围及接收人。")
            try:
                key=value.encode("ascii")
                if not re.fullmatch(rb"[\w-]{43}=",key) or base64.urlsafe_b64encode(base64.urlsafe_b64decode(key))!=key:
                    raise ValueError()
                Fernet(key)
            except (ValueError,TypeError):
                raise ValueError("请输入新成员私下提供的完整接收码。") from None
            item=dict(type="HS1",ref=secrets.token_hex(16),card=card,until=int(now())+TTL)
            self.outbox=dict(**item,version=version,key=key)
            self.signed=None
            if action=="pair_reserve":
                self.outbox["phase"]="reserved"
                ticket=dict(type="HS2-offer",ref=item["ref"],until=item["until"])
                return dict(invite=send(key,ticket))
            return dict(sealed=send(key,item))
        if action not in ("pair_verify","pair_release"):raise ValueError("未知动作。")
        item=self.outbox
        if not item or item["card"]!=card or item["version"]!=version:
            self.outbox=None
            raise ValueError("资料已变更、回执已用或已过期。请重新交接。")
        if action=="pair_release":
            if item.get("phase")!="reserved":raise ValueError("请先准备一份未放行的邀请。")
            if params.get("consent") is not True:raise PermissionError("需要负责人再次确认放行。")
            req=read(item["key"],value,"HS2-request")
            if req["ref"]!=item["ref"]:raise ValueError("这份取件申请与当前邀请不符。")
            until=min(item["until"],req["until"],int(now())+120)
            if until<=now():raise ValueError("邀请已过期。")
            payload=dict(type="HS2-card",ref=item["ref"],card=card,until=until)
            token=send(item["key"],payload)
            item.update(until=until,phase="released")
            return dict(sealed=token,seconds=int(until-now()))
        if item.get("phase")=="reserved":raise ValueError("这份邀请尚未放行。")
        incoming=read(item["key"],value,"HS2-read" if item.get("phase")=="released" else "HS1-read")
        if incoming["ref"]!=item["ref"]:raise ValueError("回执与本次交接不匹配。")
        self.outbox=None
        self.signed=dict(card=card,version=version,until=item["until"])
        return dict(verified=True)
