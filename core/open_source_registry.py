"""Open Source Arsenal Registry — evaluate, never auto-install."""
from __future__ import annotations

from pathlib import Path

import shutil

ENTRIES = {
    "threejs": {"title": "Three.js", "license": "MIT", "commercial": True,
                "installed": True, "overlap": "already vendored as primary 3D renderer"},
    "aider": {"title": "Aider", "license": "Apache-2.0", "commercial": True,
              "installed": False, "overlap": "local-patch engine covers governed edits"},
    "litellm": {"title": "LiteLLM", "license": "MIT", "commercial": True,
                "installed": False, "overlap": "ModelGateway already provides one seam"},
    "playwright": {"title": "Playwright", "license": "Apache-2.0", "commercial": True,
                   "installed": False, "overlap": "Chromium CLI QA already runs"},
    "godot": {"title": "Godot", "license": "MIT", "commercial": True,
              "installed": False, "overlap": "Three.js engine already active"},
    "comfyui": {"title": "ComfyUI", "license": "GPL-3.0", "commercial": "conditional",
                "installed": False, "overlap": "Cloudflare provides 2D images"},
    "langgraph": {"title": "LangGraph", "license": "MIT", "commercial": True,
                  "installed": False, "overlap": "specialist_team DAG already active"},
    "piper": {"title": "Piper TTS", "license": "MIT (model varies)", "commercial": "model-dependent",
              "installed": False, "overlap": "audio studio SFX/music only"},
}


def profiles() -> list[dict]:
    tools = {"aider": "aider", "litellm": "litellm", "playwright": "playwright",
             "godot": "godot", "comfyui": "comfyui", "langgraph": "langgraph",
             "piper": "piper"}
    out = []
    for key, spec in ENTRIES.items():
        binary = tools.get(key)
        installed = spec["installed"] or bool(binary and shutil.which(binary))
        if key == "threejs":
            installed = Path("core/assets/games/3d/vendor/three/three.module.js").is_file()
        out.append({"id": key, **spec, "installed": installed,
                    "decision": "KEEP" if installed else "EVALUATE-ONLY",
                    "reason": spec["overlap"]})
    return out


def summary() -> dict:
    rows = profiles()
    return {"total": len(rows), "installed": sum(1 for r in rows if r["installed"]),
            "evaluate_only": sum(1 for r in rows if not r["installed"]),
            "note": "No install performed; overlap with Factory is explicit"}
