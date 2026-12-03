"""Python Engine — builds and really runs a small stdlib CLI tool."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from core.engines import common
from core.engines.registry import register

TOOL = '''"""Generated Python tool — deterministic JSON transform, stdlib only."""
import hashlib, json, sys


def transform(text):
    data = text.encode("utf-8")
    return {"chars": len(text), "sha256": hashlib.sha256(data).hexdigest(),
            "upper": text.upper()}


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except ValueError:
        print(json.dumps({"ok": False, "error": "invalid-json"}, ensure_ascii=False))
        return 2
    text = str(payload.get("text") or "")
    if not text:
        print(json.dumps({"ok": False, "error": "text-required"}, ensure_ascii=False))
        return 2
    out = transform(text); out["ok"] = True
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

TEST = '''"""Contract test for the generated Python tool."""
import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(payload):
    p = subprocess.run([sys.executable, str(ROOT / "tool.py")],
                       input=json.dumps(payload), capture_output=True,
                       text=True, timeout=20)
    return p.returncode, json.loads(p.stdout) if p.stdout else {}


class ToolContract(unittest.TestCase):
    def test_transform(self):
        code, out = run({"text": "روباه"})
        self.assertEqual(code, 0)
        self.assertTrue(out["ok"])
        self.assertEqual(out["chars"], 5)
        self.assertEqual(len(out["sha256"]), 64)
        self.assertEqual(out["upper"], "روباه".upper())

    def test_invalid(self):
        code, out = run({"text": ""})
        self.assertEqual(code, 2)
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()
'''


@register
class PythonEngine:
    id = "python-cli"
    type_id = "python"
    label = "ابزار Python — CLI(concrete)با تست و Artifact"
    supported_modes = ("cli", "json", "unittest", "isolated")

    def available(self) -> dict:
        tools = {"python3": common.tool("python3")}
        return {"ok": bool(tools["python3"]), "tools": tools,
                "notes": [] if tools["python3"] else ["Python موجود نیست"]}

    def detect(self, project_dir: Path) -> dict:
        has = (project_dir / "tool.py").is_file()
        return {"supported": has, "mode": "cli" if has else None,
                "reason": "tool.py detected" if has else "tool.py missing"}

    def validate(self, project_dir: Path) -> dict:
        problems = []
        for rel in ("tool.py", "tests/test_tool.py"):
            if not (project_dir / rel).is_file():
                problems.append("missing:" + rel)
        src = (project_dir / "tool.py").read_text(encoding="utf-8") \
            if (project_dir / "tool.py").is_file() else ""
        for needle in ("def main(", "sha256", "json.dumps", "__main__"):
            if needle not in src:
                problems.append("missing-contract:" + needle)
        try:
            compile(src, "tool.py", "exec")
        except SyntaxError as exc:
            problems.append("syntax:" + str(exc))
        return {"ok": not problems, "problems": problems,
                "info": {"stdlib_only": True, "entry": "tool.py"}}

    def build(self, project: str, opts: dict, log) -> dict:
        d = common.project_dir(project)
        rep = common.context()
        rep.update({"project": project, "engine": self.id, "ok": True,
                    "artifacts": {}, "steps": []})
        try:
            for rel, text in (("tool.py", TOOL), ("tests/test_tool.py", TEST),
                              ("README.md", "# Python tool\\n\\nStdlib JSON CLI.\\n")):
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
        r = common.run(["python3", "tool.py"], cwd=d, timeout=30,
                       stdin=json.dumps({"text": "روباه"}))
        checks = {"exit_zero": r["ok"], "valid_json": False,
                  "hash_64": False, "unittest": False}
        try:
            out = json.loads(r["stdout"])
            checks["valid_json"] = out.get("ok") is True
            checks["hash_64"] = len(str(out.get("sha256") or "")) == 64
        except ValueError:
            pass
        t = common.run(["python3", "-m", "unittest", "discover", "-s", "tests"],
                       cwd=d, timeout=60)
        checks["unittest"] = t["ok"]
        ok = all(checks.values())
        log("run", "python sample executed", "ok" if ok else "fail")
        return {"ok": ok, "checks": checks, "stdout": r["stdout"][:300]}
