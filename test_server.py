"""Local application contract. Every test uses an isolated, disposable rehearsal."""

from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
import json

from demo_server import Server, validate_json, FILES


@contextmanager
def running(root, **options):
    with Server(root, **options) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(timeout=5)


def request(s, path="/demo", payload=None, *, origin=True, expected=200):
    c = HTTPConnection("127.0.0.1", s.server_port, timeout=8)
    headers = {"Content-Type": "application/json"}
    if origin:
        headers["Origin"] = s.origin
    try:
        body = json.dumps(payload).encode() if payload is not None else None
        c.request("POST" if body else "GET", path, body, headers)
        response = c.getresponse()
        data = response.read()
        if response.status != expected:
            raise AssertionError((path, response.status, expected))
        if response.getheader("Content-Type").startswith("application/json"):
            return json.loads(data)
        return data, response.headers
    finally:
        c.close()


class HttpReview(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.root = Path(tmp.name)
        self.addCleanup(tmp.cleanup)

    def test_assets_settings_and_offline_default(self):
        with running(self.root) as s:
            cfg = request(s, "/settings")
            self.assertEqual(
                cfg, dict(cloud=False, locked="", persistent=False, trial=False, start=2, mode="local")
            )
            for path in FILES:
                content, headers = request(s, path)
                self.assertTrue(content)
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
            self.assertIn("error", request(s, "/trial", {}, expected=403))
            self.assertIn("error", request(s, payload=dict(mode="cloud"), expected=400))

    def test_revision_reopen_reset_and_consistency(self):
        with running(self.root) as s:
            old = request(s, payload={})
            version = old["version"]
            self.assertEqual(request(s, "/revision")["version"], version)
            self.assertEqual(request(s, payload=dict(action="reload", version=version))["version"], version)
            save = dict(track=2, action="remember", value="我喜欢先画图", version=version)
            request(s, payload=save, origin=False, expected=403)
            self.assertEqual(request(s, "/revision")["version"], version)
            request(s, payload=dict(save, version=""), expected=400)
            updated = request(s, payload=save)
            self.assertNotEqual(updated["version"], version)
            self.assertIn("先画图", updated["answer"])
            request(s, payload=save, expected=400)
            self.assertEqual(request(s, "/revision")["version"], updated["version"])
            initial = request(s, payload=dict(action="reset", version=updated["version"]))
            self.assertEqual(initial["answer"], old["answer"])
            self.assertNotIn("先画图", str(initial))
        self.assertFalse(list(self.root.iterdir()))

    def test_clear_only_current_profile_and_reopen_saved(self):
        saved = self.root / "演示存档"
        with running(self.root, save=saved) as s:
            v = request(s, "/revision")["version"]
            request(s, payload=dict(action="reset", version=v), expected=403)
            v = request(s, payload=dict(track=5, action="fresh", version=v))["version"]
            request(s, payload=dict(action="remember", value="我的目标是微积分复习", version=v))
        with running(self.root, save=saved) as s:
            d = request(s, payload={})
            self.assertIn("微积分复习", d["answer"])
            self.assertNotIn("小满", d["answer"])
            self.assertTrue(request(s, "/settings")["persistent"])
            self.assertIn("定积分", d["snapshots"][1]["answer"])

    def test_lock_applies_to_reads_writes_and_trials(self):
        with running(self.root, lock_role="访客", allow_trial=True) as s:
            cfg = request(s, "/settings")
            self.assertEqual((cfg["locked"], cfg["start"], cfg["trial"]), ("访客", 4, False))
            report = request(s, payload=dict(track=4))
            self.assertEqual(report["state"], "public")
            self.assertNotIn("阿岚", str(report))
            for op in [
                dict(track=4, role="林舟"),
                dict(track=5),
                dict(action="reset"),
                dict(track=4, action="resolve", choice="S-indoors"),
            ]:
                self.assertIn(
                    "error", request(s, payload=op | {"version": report["version"]}, expected=403)
                )
            self.assertEqual(request(s, "/revision")["version"], report["version"])

    def test_graceful_end_requires_current_page(self):
        with running(self.root) as s:
            request(s, "/close", {"action": "close", "version": "old"}, expected=400)
            v = request(s, "/revision")["version"]
            reply = request(s, "/close", {"action": "close", "version": v})
            self.assertTrue(reply["stopping"])
        self.assertFalse(list(self.root.iterdir()))

    def test_bad_input_is_rejected_before_a_write(self):
        for raw in (
            b"{}{}",
            b'{"track":true}',
            b'{"track":2,"track":4}',
            b"null",
            b'{"question":[]}',
            b'{"consent":"yes"}',
        ):
            with self.assertRaises(ValueError):
                validate_json(raw)
        with running(self.root) as s:
            v = request(s, "/revision")["version"]
            for data in (
                dict(track=5, action="save", slot="目标"),
                dict(track=2, action="grade", value="0"),
                dict(track=1, action="失约", mode="empty"),
                dict(track=3, action="import", items=[None]),
            ):
                self.assertIn("error", request(s, payload=data | {"version": v}, expected=400))
            self.assertEqual(v, request(s, "/revision")["version"])
