"""Backend/API Engine — builds and really runs a stdlib JSON CRUD service."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from core.engines import common
from core.engines.registry import register

SERVER = '''"""Generated API product — stdlib only, localhost, no shell."""
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ITEMS = {}
NEXT = {"id": 1}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n < 1 or n > 65536:
            return None
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            return self._send(200, {"ok": True})
        if path == "/api/items":
            return self._send(200, list(ITEMS.values()))
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "items":
            rec = ITEMS.get(parts[2])
            return self._send(200, rec) if rec else self._send(404, {"error": "not-found"})
        return self._send(404, {"error": "not-found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/items":
            return self._send(404, {"error": "not-found"})
        body = self._body()
        if not isinstance(body, dict) or not str(body.get("name") or "").strip():
            return self._send(400, {"error": "name-required"})
        i = NEXT["id"]; NEXT["id"] += 1
        rec = {"id": i, "name": str(body["name"]).strip()[:120]}
        ITEMS[str(i)] = rec
        return self._send(201, rec)

    def do_PUT(self):
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 3 or parts[1] != "items" or parts[2] not in ITEMS:
            return self._send(404, {"error": "not-found"})
        body = self._body()
        if not isinstance(body, dict) or not str(body.get("name") or "").strip():
            return self._send(400, {"error": "name-required"})
        ITEMS[parts[2]]["name"] = str(body["name"]).strip()[:120]
        return self._send(200, ITEMS[parts[2]])

    def do_DELETE(self):
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 3 or parts[1] != "items" or parts[2] not in ITEMS:
            return self._send(404, {"error": "not-found"})
        del ITEMS[parts[2]]
        return self._send(204, {})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT") or 8765)), H).serve_forever()
'''

TEST = '''"""Contract test for the generated API product."""
import http.client, json, os, subprocess, sys, threading, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _request(port, method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else None
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Content-Type": "application/json"} if raw else {}
    c.request(method, path, body=raw, headers=h)
    r = c.getresponse(); data = r.read(); c.close()
    return r.status, json.loads(data) if data else {}


class ApiContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); cls.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(cls.port), PYTHONDONTWRITEBYTECODE="1")
        cls.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")],
                                    cwd=str(ROOT), env=env,
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        for _ in range(40):
            try:
                if _request(cls.port, "GET", "/api/health")[0] == 200: break
            except Exception: time.sleep(.15)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try: cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired: cls.proc.kill()

    def test_contract(self):
        p = self.port
        self.assertEqual(_request(p, "GET", "/api/health")[1]["ok"], True)
        self.assertEqual(_request(p, "GET", "/api/items")[1], [])
        code, rec = _request(p, "POST", "/api/items", {"name": "آیتم"})
        self.assertIn(code, (200, 201)); i = rec["id"]
        self.assertEqual(_request(p, "GET", "/api/items/" + str(i))[1]["name"], "آیتم")
        self.assertEqual(_request(p, "PUT", "/api/items/" + str(i),
                                  {"name": "جدید"})[0], 200)
        self.assertEqual(_request(p, "DELETE", "/api/items/" + str(i))[0], 204)
        self.assertEqual(_request(p, "GET", "/api/items/" + str(i))[0], 404)
        self.assertEqual(_request(p, "POST", "/api/items", {})[0], 400)


if __name__ == "__main__":
    unittest.main()
'''


@register
class ApiEngine:
    id = "api-stdlib"
    type_id = "api"
    label = "API و بکاند — stdlib JSON CRUD"
    supported_modes = ("rest", "json", "localhost", "isolated")

    def available(self) -> dict:
        tools = {"python3": common.tool("python3")}
        return {"ok": bool(tools["python3"]), "tools": tools,
                "notes": [] if tools["python3"] else ["Python موجود نیست"]}

    def detect(self, project_dir: Path) -> dict:
        has = (project_dir / "server.py").is_file()
        return {"supported": has, "mode": "stdlib-http" if has else None,
                "reason": "server.py detected" if has else "server.py missing"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        for rel in ("server.py", "tests/test_api.py"):
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        src = (project_dir / "server.py").read_text(encoding="utf-8") \
            if (project_dir / "server.py").is_file() else ""
        for needle in ("/api/health", "/api/items", "do_POST", "do_DELETE",
                       "127.0.0.1", "PORT"):
            if needle not in src:
                problems.append("missing-contract:" + needle)
        try:
            compile(src, "server.py", "exec")
        except SyntaxError as exc:
            problems.append("syntax:" + str(exc))
        return {"ok": not problems, "problems": problems,
                "info": {"endpoints": 4, "stdlib_only": True}}

    def build(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        rep = common.context()
        rep.update({"project": project, "engine": self.id, "ok": True,
                    "artifacts": {}, "steps": []})
        try:
            for rel, text in (("server.py", SERVER),
                              ("tests/test_api.py", TEST),
                              ("README.md", "# API样本\\n\\nstdlib JSON CRUD on localhost.\\n")):
                p = common.write(project, rel, text, bool(opts.get("replace")))
                rep["artifacts"][rel] = common.artifact(p, rel)
                log("write", "created " + rel)
        except FileExistsError as exc:
            rep["ok"] = False; rep["error"] = str(exc)
            return rep
        rep["output_dir"] = str(d.relative_to(common.config.PROJECTS_DIR))
        return rep

    def verify_artifacts(self, out_dir: Path, log, report: dict | None = None) -> dict:
        problems = []
        for rel, meta in ((report or {}).get("artifacts") or {}).items():
            p = out_dir / rel
            if not p.is_file() or common.sha256(p) != meta.get("sha256"):
                problems.append("hash-mismatch:" + rel)
        v = self.validate(out_dir)
        problems.extend(v["problems"])
        return {"ok": not problems, "problems": problems, "info": v["info"]}

    def run(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        env = {"PORT": str(port)}
        proc = subprocess.Popen(["python3", "server.py"], cwd=str(d),
                                env=dict(os.environ, **env),
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        checks = {}
        try:
            def req(method, path, body=None):
                raw = json.dumps(body).encode() if body is not None else None
                rq = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path),
                                            data=raw, method=method,
                                            headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(rq, timeout=5) as r:
                        return r.status, json.loads(r.read() or b"{}")
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read() or b"{}")
            for _ in range(40):
                try:
                    if req("GET", "/api/health")[0] == 200: break
                except Exception: time.sleep(.15)
            checks["health"] = req("GET", "/api/health") == (200, {"ok": True})
            checks["empty"] = req("GET", "/api/items") == (200, [])
            code, rec = req("POST", "/api/items", {"name": "روباه"})
            checks["create"] = code in (200, 201) and bool(rec.get("id"))
            i = str(rec.get("id", ""))
            checks["read"] = req("GET", "/api/items/" + i)[1].get("name") == "روباه"
            checks["update"] = req("PUT", "/api/items/" + i,
                                   {"name": "جديد"})[0] == 200
            checks["delete"] = req("DELETE", "/api/items/" + i)[0] == 204
            checks["gone"] = req("GET", "/api/items/" + i)[0] == 404
            checks["invalid"] = req("POST", "/api/items", {})[0] == 400
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill()
        ok = all(checks.values())
        log("run", "api sample exercised", "ok" if ok else "fail")
        return {"ok": ok, "port": port, "checks": checks}
