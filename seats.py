"""In-memory, loopback-only capability seats for a single handover meeting."""
import secrets
import time

GUESTS=("阿岚","新成员","访客")
HOST="林舟"


class Meeting:
    """The HTTP server serializes join, revoke and all writes under the same RLock."""
    def __init__(self,clock=time.monotonic):
        self.clock=clock
        self.host_ticket=secrets.token_urlsafe(32)
        self.tickets={self.host_ticket:(HOST,clock()+120)}
        self.sessions={}

    def join(self,ticket):
        result=self.tickets.pop(ticket,None)
        if not result or result[1]<=self.clock():
            raise PermissionError("入场链接已经使用或超过两分钟。请重新邀请。")
        role=result[0]
        self._drop(role)
        token=secrets.token_urlsafe(32)
        self.sessions[token]=(role,self.clock()+7200)
        return token

    def role(self,token):
        entry=self.sessions.get(token)
        if not entry or entry[1]<=self.clock():
            raise PermissionError("席位不可用或已过期。请从主持人的新邀请进入。")
        return entry[0]

    def _admin(self,token,role):
        if self.role(token)!=HOST or role not in GUESTS:
            raise PermissionError("仅主持人可管理其他席位。")

    def _drop(self,role):
        for table in (self.sessions,self.tickets):
            for key in [k for k,(who,_) in table.items() if who==role]:
                del table[key]

    def invite(self,token,role):
        self._admin(token,role)
        # Old access remains until replacement is accepted or explicitly revoked.
        for key in [k for k,(who,_) in self.tickets.items() if who==role]:
            del self.tickets[key]
        ticket=secrets.token_urlsafe(32)
        self.tickets[ticket]=(role,self.clock()+120)
        return ticket

    def revoke(self,token,role):
        self._admin(token,role)
        self._drop(role)

    def request(self,token,params):
        action=params.get("action")
        if action=="join":
            return {"token":self.join(params.get("ticket"))}
        if self.role(token)!=HOST:
            raise PermissionError("仅主持人可管理席位。")
        if action=="invite":
            return {"ticket":self.invite(token,params.get("person"))}
        if action=="revoke":
            self.revoke(token,params.get("person"))
        elif action!="status":
            raise ValueError("未知的席位操作。")
        return {"members":[dict(person=p,active=any(r==p and t>self.clock() for r,t in self.sessions.values()))
                           for p in GUESTS]}
