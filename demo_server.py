"""Loopback-only interactive demo. Offline by default. No arbitrary filesystem or API routes."""

import argparse
import os
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock, Thread
from uuid import uuid4
import webbrowser

from showcase import Showcase, ROLE_CHOICES
from cloud_samples import SampleService, default_receipts
from live_lesson import LiveLesson
from t2_memory import MemoraX
from seats import Meeting, HOST
from protected_save import ProtectedSave

ASSETS = Path(__file__).resolve().parent / "demo"
FILES = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/whale.svg": ("whale.svg", "image/svg+xml"),
    "/scenes.js": ("scenes.js", "text/javascript"),
    "/views.js": ("views.js", "text/javascript"),
    "/study.js": ("study.js", "text/javascript"),
}


def validate_json(body):
    def pairs(items):
        row = {}
        for key, value in items:
            if key in row:
                raise ValueError("请求中包含重复字段。")
            row[key] = value
        return row

    try:
        params = json.loads(body.decode("utf-8"), object_pairs_hook=pairs)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ValueError("无法读取请求，请检查格式。") from None
    if not isinstance(params, dict) or len(params) > 20:
        raise ValueError("请求格式无效。")
    for key, val in params.items():
        if key == "track" and type(val) is int:
            continue
        if key in ("empty", "consent") and type(val) is bool:
            continue
        if key == "items" and isinstance(val, list):
            continue
        if key in ("track", "empty", "consent", "items") or not isinstance(val, str):
            raise ValueError("请检查输入格式。")
    return params


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 18
    allow_reuse_address = False

    def __init__(self, root, port=0, *, cloud=None, lock_role=None, save=None, allow_trial=False,meeting=False,vault=None):
        self.root = Path(root)
        self.cloud = cloud
        self.lock_role = lock_role
        self.save = Path(save) if save else None
        self.protected=None
        self.dirty=False
        if vault and save:raise ValueError("明文和保护存档不能同时启用。")
        self.guard = RLock()
        if meeting and (allow_trial or lock_role):
            raise ValueError("交接会与单条试验或手动锁定身份需分别使用。")
        self.meeting = Meeting() if meeting else None
        self.child = self.meeting_thread = None
        self.working = None
        self.lesson = None
        self.allow_trial = bool(cloud and allow_trial and not lock_role)
        if self.lock_role and self.lock_role not in ROLE_CHOICES[4]:
            raise ValueError("未知团队角色。")
        super().__init__(("127.0.0.1", port), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.origin = "http://" + self.host
        try:
            if vault:
                self.protected=ProtectedSave(self.root,vault)
                self.save=self.protected.folder
            if self.save:
                self.demo = Showcase(self.save, cloud=cloud, lock_role=lock_role, reopen=True)
                self.primary, self.first = self.demo, None
                if (self.save/"first"/"rehearsal.json").is_file() and not (self.lock_role or self.meeting):
                    self.first=Showcase(self.save/"first",reopen=True,novice=True)
                if self.protected:self.checkpoint()
            else:
                self.reset()
            self.demo.before_add=self.checkpoint
            if self.allow_trial:
                self.lesson = LiveLesson(self.root, cloud.api)
        except BaseException:
            self.server_close()
            raise

    def reset(self):
        if self.save or self.lock_role and self.working:
            raise PermissionError("此入口不会覆盖持久存档或重置锁定的身份。")
        new = TemporaryDirectory(prefix="session-", dir=self.root)
        try:
            demo = Showcase(new.name, cloud=self.cloud, lock_role=self.lock_role)
        except BaseException:
            new.cleanup()
            raise
        old = self.working
        self.working, self.demo = new, demo
        self.primary, self.first = demo, None
        demo.before_add=self.checkpoint
        if old:
            old.cleanup()

    def server_close(self):
        super().server_close()
        with self.guard:
            if self.meeting_thread and self.meeting_thread.is_alive():
                self.child.shutdown()
                self.meeting_thread.join(timeout=5)
            if self.working:
                self.working.cleanup()
                self.working = None
            if self.protected:
                self.protected.close()
                self.protected=None

    def checkpoint(self):
        if self.protected:
            self.dirty=True
            self.protected.checkpoint()
            self.dirty=False

    def expire(self):
        changed=self.primary.expire()
        if self.first:changed=self.first.expire() or changed
        if changed or self.dirty:self.checkpoint()

    def open_meeting(self,params):
        if (self.lock_role or self.meeting or self.demo.novice or params.get("version")!=self.demo.version
                or params.get("action")!="open"):
            raise PermissionError("请从当前演示档案重新发起。")
        if self.meeting_thread and self.meeting_thread.is_alive():
            raise ValueError("一场交接会正在进行，结束后再开新场次。")
        child=Server(self.root,meeting=True,cloud=self.cloud if params.get("mode")=="cloud" else None)
        def run():
            with child:child.serve_forever(poll_interval=.1)
        self.child=child
        self.meeting_thread=Thread(target=run,daemon=True)
        self.meeting_thread.start()
        return dict(origin=child.origin,ticket=child.meeting.host_ticket)

    def settings(self,token=""):
        self.expire()
        if self.meeting:
            role=self.meeting.role(token)
            return dict(cloud=bool(self.cloud),locked=role,persistent=bool(self.save),trial=False,
                        mode="cloud" if self.cloud else "local",start=4,meeting=True,host=role==HOST,protected=bool(self.protected))
        if self.demo.novice:
            return dict(cloud=False,locked="",persistent=bool(self.save),trial=False,start=2,
                        mode="local",novice=True,protected=bool(self.protected))
        return {
            "cloud": self.cloud is not None,
            "locked": self.lock_role or "",
            "persistent": bool(self.save),
            "trial": self.allow_trial,
            "start": 4 if self.lock_role else 2,
            "mode": "cloud" if self.cloud else "local",
            **({"hasFirst":True} if self.first else {}),
            **({"protected":True} if self.protected else {}),
        }

    def execute(self, path, params,token=""):
        with self.guard:
            self.expire()
            version=self.demo.version
            try:
                return self._authorized(path,params,token)
            finally:
                if version!=self.demo.version:
                    self.checkpoint()

    def _authorized(self,path,params,token):
        with self.guard:
            if getattr(self,"closing",False):
                raise RuntimeError("本机演示正在关闭。")
            if path=="/seat":
                if self.meeting:
                    data=self.meeting.request(token,params)
                    if ((params.get("action")=="join" and self.meeting.role(data["token"])=="新成员")
                            or (params.get("action")=="revoke" and params.get("person")=="新成员")):
                        self.demo.bridge.clear()
                    return data
                return self.open_meeting(params)
            if not self.meeting:
                return self._execute(path,params)
            role=self.meeting.role(token)
            if path=="/close" and role==HOST:
                return self._execute(path,params)
            if (path!="/demo" or params.get("track")!=4 or params.get("role") not in (None,"",role)
                or params.get("action") in ("switch_book","reset","checklist")):
                raise PermissionError("此席位仅能以本人身份参与迎新日交接。")
            expected="cloud" if self.cloud else "local"
            if params.get("mode",expected) not in ("empty",expected):
                raise PermissionError("交接会的来源由主持人启动时确定。")
            params=dict(params,role=role,mode=params.get("mode",expected))
            # Identity is set on the server and held for the entire recursive comparison.
            self.demo.lock_role=role
            try:
                self.demo.inspections.clear()
                return self._execute(path,params)
            finally:
                self.demo.lock_role=None
                self.demo.inspections.clear()

    def _execute(self, path, params):
        with self.guard:
            if path == "/close":
                if self.lock_role or params.get("action") != "close":
                    raise PermissionError("该入口不能关闭演示。")
                if params.get("version") != self.demo.version:
                    raise ValueError("其他页面已更新数据。请重新读取后再退出。")
                self.closing = True
                return {"stopping": True}
            if getattr(self, "closing", False):
                raise RuntimeError("本机演示正在关闭。")
            if path == "/trial":
                if not self.lesson or self.demo.novice:
                    raise PermissionError("当前入口没有开启单条联网试验。")
                return self.lesson.run(params)
            if path=="/moment":
                if not self.allow_trial or self.lock_role or self.demo.novice:
                    raise PermissionError("当前入口未启用现场记忆。")
                return self.demo.moment(params)
            action = params.get("action", "show")
            if action != "show" and params.get("version") != self.demo.version:
                raise ValueError("页面已过时。请刷新后重新操作，原数据未被修改。")
            if action=="switch_book":
                which=params.get("value")
                if self.lock_role or which not in ("first","sample"):
                    raise PermissionError("当前窗口不可切换档案。")
                if which=="first" and self.first is None:
                    self.first=Showcase(self.primary.folder/"first",reopen=True,novice=True)
                self.demo=self.first if which=="first" else self.primary
                self.demo.version=uuid4().hex
                self.demo.inspections.clear()
                return self.demo.run({"track":2,"mode":"local"})
            if action == "reset":
                if self.lock_role or self.save or self.demo.novice or self.first:
                    raise PermissionError("该入口不允许重置。")
                self.reset()
                params = {"track": 2, "mode": "local"}
            return self.demo.run(params)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        pass

    def send(self, body, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=200):
        self.send(json.dumps(data, ensure_ascii=True, allow_nan=False).encode("ascii"), status=status)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            self.send_error(403)
        elif self.path in ("/settings","/revision"):
            with self.server.guard:
                try:
                    config=self.server.settings(self.headers.get("X-Seat",""))
                except PermissionError as exc:
                    self.json({"error":str(exc)},403)
                    return
                except (ValueError,RuntimeError,OSError):
                    self.json({"error":"暂时无法核对本机记录，未返回旧资料。"},503)
                    return
                self.json(config if self.path=="/settings" else {"version":self.server.demo.version})
        elif self.path in FILES:
            name, mime = FILES[self.path]
            self.send((ASSETS / name).read_bytes(), mime)
        else:
            self.send_error(404)

    def do_POST(self):
        if (
            self.headers.get("Host") != self.server.host
            or self.path not in ("/demo", "/trial", "/close","/seat","/moment")
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("Transfer-Encoding")
            or len(self.headers.get_all("Content-Length") or []) != 1
        ):
            self.json({"error": "仅接受来自本机演示页的请求。"}, 403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                raise ValueError("请求过大，请分次导入。")
            params = validate_json(self.rfile.read(size))
            output = self.server.execute(self.path, params,self.headers.get("X-Seat",""))
        except PermissionError as exc:
            self.json({"error": str(exc)}, 403)
        except ValueError as exc:
            self.json({"error": str(exc)}, 400)
        except (KeyError, TypeError, AttributeError, IndexError):
            self.json({"error": "请求字段不完整，请检查输入。"}, 400)
        except (TimeoutError, RuntimeError) as exc:
            self.json({"error": str(exc)}, 503)
        except Exception:
            self.json({"error": "未完成本次操作。请刷新页面核对当前记录。"}, 500)
        else:
            self.json(output)
            if self.path == "/close":
                self.server.shutdown()


def main():
    parser = argparse.ArgumentParser(description="洄声 · 本地运行，只监听 127.0.0.1。")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--cloud", action="store_true", help="默认在线检索已准备的虚构样本，可能消耗额度")
    parser.add_argument(
        "--configured-key", action="store_true", help="使用本机已配置的 MemoraX 官方平台密钥"
    )
    parser.add_argument(
        "--allow-trial", action="store_true", help="允许经页面确认的独立核验或向主场景写入受限虚构样本"
    )
    parser.add_argument("--role", choices=ROLE_CHOICES[4], help="锁定为特定的团队角色，仅开放 T4")
    parser.add_argument("--meeting",action="store_true",help="创建仅凭一次性链接入场的本机交接会。")
    parser.add_argument("--save", type=Path, help="可选独立目录。明文持久保存本地演示，请勿填私人资料。")
    parser.add_argument("--vault",nargs="?",const=Path(os.getenv("LOCALAPPDATA") or Path.home())/"HuiSheng"/"study-v40.hsv",
                        type=Path,help="Windows 当前账户保护的 .hsv 文件。打开时使用临时工作副本。")
    parser.add_argument("--receipts", type=Path, default=default_receipts())
    args = parser.parse_args()
    if args.vault and args.save:parser.error("只能选择一种本机存档方式。")
    if args.meeting and (args.no_browser or args.allow_trial or args.role):
        parser.error("独立交接会需打开浏览器，不能混用单条核验或固定角色。")
    if args.allow_trial and not args.cloud:
        parser.error("单条试验需显式开启 --cloud。")
    cloud = None
    if args.cloud:
        cloud = SampleService(MemoraX(configured=args.configured_key), args.receipts)
        if any(status != "ready" for status in cloud.status().values()):
            print("尚有云端样本未准备。请先查看 README 中的预置步骤，本服务不会自动上传。")
    with ExitStack() as scope:
        root = scope.enter_context(TemporaryDirectory(prefix="huisheng-"))
        server = scope.enter_context(
            Server(
                root,
                args.port,
                cloud=cloud,
                lock_role=args.role,
                save=args.save,
                allow_trial=args.allow_trial,
                meeting=args.meeting,
                vault=args.vault,
            )
        )
        print(
            "洄声 · " + ("MemoraX 联网演示" if cloud else "本地演示"),
            server.origin,
            "\n按 Ctrl+C 退出。" + ("本机保护存档保留。请正常退出以清理工作副本。" if args.vault else
                "本机存档保留。" if args.save else "本次本机演示记录将清理。"),
            flush=True,
        )
        if not args.no_browser:
            webbrowser.open(server.origin+("/#seat="+server.meeting.host_ticket if server.meeting else ""))
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    import sys
    if sys.argv[1:2]==["--relay-worker"]:
        from relay_worker import main as work
        raise SystemExit(work())
    main()
