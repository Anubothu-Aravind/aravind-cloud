import base64
import contextlib
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install as ac


class SetupTests(unittest.TestCase):
    def test_build(self):
        subprocess.run([sys.executable, "tools/build.py"], cwd=ROOT, check=True)
        package = next((ROOT / "dist").glob("Aravind-Cloud-Installer-*.py"))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-I", str(package), "--verify"], cwd=tmp, check=True)

    def test_serve(self):
        host = "demo.example.ts.net"
        routes = ac.check_routes({}, host)
        self.assertEqual(len(routes), 2)
        cfg = dict(TCP={}, Web={})
        for port, url in routes:
            cfg["TCP"][port] = {"HTTPS": True}
            cfg["Web"][host+":"+port] = {"Handlers": {"/": {"Proxy": url}}}
        self.assertEqual(ac.check_routes(cfg, host), [])
        with self.assertRaises(RuntimeError):
            ac.check_routes({**cfg, "AllowFunnel": {host+":443": True}}, host)
        cfg["Web"][host+":443"]["Handlers"]["/"]["Proxy"] = "http://127.0.0.1:9000"
        with self.assertRaises(RuntimeError):
            ac.check_routes(cfg, host)

    def test_pair(self):
        def reply(uid, kind, challenge):
            return {"update_id": uid, "message": {"from": {"id": uid}, "chat": {"type": kind, "id": uid},
                                                    "text": "/start " + challenge}}
        with patch.object(sys.stdin, "isatty", return_value=True), patch.object(ac, "ask", return_value=True), \
                patch.object(ac.getpass, "getpass", return_value="123456:"+"x"*35), \
                patch.object(ac.secrets, "token_urlsafe", return_value="example"), \
                patch.object(ac, "telegram") as api:
            bot = {"username": "ExampleBot", "is_bot": True}
            api.side_effect = [bot, {"url": "already bound"}]
            with self.assertRaises(RuntimeError):
                ac.pair()
            api.side_effect = [bot, {}, [reply(1, "group", "example"), reply(2, "private", "wrong"),
                                         reply(3, "private", "example")]]
            pairing = ac.pair()
            self.assertEqual((pairing["owner"], pairing["offset"]), ("3", 4))

    def test_deploy_and_recovery(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp)
            for name, path in {"HOME": root, "LIVE": root / "current", "ETC": root, "CONF": root / "cloud.json",
                               "UNIT": root / ac.UNIT.name}.items():
                stack.enter_context(patch.object(ac, name, path))
            stack.enter_context(patch.object(ac, "run"))
            check = stack.enter_context(patch.object(ac, "health"))
            ac.deploy(ac.resources(), dict(password="original"))
            previous = ac.LIVE.resolve()
            check.side_effect = RuntimeError("unhealthy")
            with self.assertRaises(RuntimeError):
                ac.deploy(ac.resources(), dict(password="new"))
            self.assertEqual(ac.LIVE.resolve(), previous)
            self.assertEqual(json.loads(ac.CONF.read_text())["password"], "original")
            self.assertEqual(ac.CONF.stat().st_mode & 0o777, 0o600)

    def test_live(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            folder = Path(tmp)
            pwd = secrets.token_urlsafe(24)
            (folder/"cloud.json").write_text(json.dumps({"password": pwd}))
            auth = {"Authorization": "Basic " + base64.b64encode(("cloud:"+pwd).encode()).decode()}

            def request(url, code=200, body=None, extra=None, port=8765):
                with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=4)) as c:
                    c.request("GET" if body is None else "POST", url, body, headers={**auth, **(extra or {})})
                    response = c.getresponse()
                    result = response.read()
                    self.assertEqual(response.status, code, (url, result[:120]))
                    return result, response

            for attempt in range(2):
                proc = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT/"app/app.py")],
                    env=dict(os.environ, CREDENTIALS_DIRECTORY=tmp, PLANNER_TEST="1"), cwd=tmp)
                try:
                    ac.health(pwd)
                    self.assertIsNone(proc.poll())
                    self.assertEqual(request("/", 302)[1].getheader("Location"), "/desk/#files")
                    request("/?view=overview")
                    request("/desk/state")
                    request("/desk/sw.js")
                    request("/ops/files", 401, extra={"Authorization": "Basic wrong"})
                    request("/ops/files", 403, extra={"Tailscale-Funnel-Request": "true"})
                    request("/ops/files", 403, extra={"Host": "external.example"})
                    request("/share", 403, extra={"Tailscale-Funnel-Request": "true"}, port=8766)
                    request("/ops/hello", extra={"Host": "my.host.ts.net"})
                    self.assertFalse(json.loads((folder / "planner.json").read_text())["events"])
                    info = json.loads(request("/ops/hello")[0])
                    headers = {"X-Server":quote(info["host"],safe=""), "X-CSRF":info["csrf"]}
                    if attempt == 0:
                        path = "/ops/chunk?" + urlencode(dict(name="demo.txt", uid=secrets.token_hex(16),
                                                             folder="", size=5, offset=0))
                        request(path, 403, b"hello")
                        request(path, 403, b"hello", {**headers, "Origin":"https://unrelated.example"})
                        request(path, 200, b"hello", headers)
                    item = json.loads(request("/ops/files?folder=")[0])["files"][0]
                    self.assertEqual(request("/ops/get?" + urlencode(dict(item,folder="",offset=0)))[0], b"hello")
                finally:
                    proc.terminate()
                    proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

