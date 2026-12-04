"""Reusable 3D/game asset pipeline: validate, register, report.

No fabricated 3D generation: Cloudflare produces 2D art/textures only. GLB/GLTF
inspection runs on real bytes; skeleton/animation status is reported honestly.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import threading
import time
import uuid
from pathlib import Path

from core import config, paths

_STORE = config.PROJECT_ROOT / "data" / "game_assets.json"
_LOCK = threading.RLock()
EVIDENCE = config.PROJECT_ROOT / "WORKDIR" / "game-assets"
SUPPORTED = (".glb", ".gltf", ".png", ".jpg", ".jpeg", ".webp")


def _load() -> dict:
    try:
        d = json.loads(_STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"assets": {}}
    except (OSError, ValueError):
        return {"assets": {}}


def _save(data: dict) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STORE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(_STORE)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_glb(path: Path) -> dict:
    raw = path.read_bytes()
    out = {"ok": False, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "meshes": 0, "materials": 0, "textures": 0, "animations": 0,
           "skins": 0, "nodes": 0, "skeleton": False, "animation_clips": [],
           "problems": []}
    if len(raw) < 20 or raw[:4] != b"glTF":
        out["problems"].append("bad-glb-magic")
        return out
    version, total = struct.unpack_from("<II", raw, 4)
    if version != 2 or total != len(raw):
        out["problems"].append("bad-glb-header")
        return out
    off = 12
    doc = None
    while off + 8 <= len(raw):
        length, ctype = struct.unpack_from("<I4s", raw, off)
        chunk = raw[off + 8:off + 8 + length]
        if ctype == b"JSON":
            try:
                doc = json.loads(chunk.decode("utf-8"))
            except ValueError:
                out["problems"].append("invalid-json-chunk")
        off += 8 + length
    if not isinstance(doc, dict):
        out["problems"].append("missing-json-chunk")
        return out
    for key in ("meshes", "materials", "textures", "animations", "skins", "nodes"):
        out[key] = len(doc.get(key) or [])
    out["animation_clips"] = [str((a or {}).get("name") or "clip-%d" % i)
                              for i, a in enumerate(doc.get("animations") or [])]
    out["skeleton"] = out["skins"] > 0
    out["ok"] = bool(out["meshes"]) and not out["problems"]
    if not out["skeleton"]:
        out["problems"].append("no-skeleton-not-animation-ready")
    if not out["animations"]:
        out["problems"].append("no-animation-clips")
    return out


def inspect_image(path: Path) -> dict:
    from PIL import Image
    info = {"ok": False, "bytes": path.stat().st_size,
            "sha256": sha256(path), "format": "", "width": 0, "height": 0,
            "mode": "", "problems": []}
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            info.update({"ok": True, "format": im.format, "width": im.width,
                         "height": im.height, "mode": im.mode})
    except Exception as exc:  # noqa: BLE001
        info["problems"].append(type(exc).__name__)
    return info


def inspect(path: Path) -> dict:
    if path.suffix.lower() in (".glb", ".gltf"):
        return inspect_glb(path)
    return inspect_image(path)


def register(project: str, rel: str, source: str, license_note: str,
             kind: str = "") -> dict:
    src = paths.project_path(project, rel)
    if not src.is_file():
        raise FileNotFoundError(rel)
    if src.suffix.lower() not in SUPPORTED:
        raise ValueError("unsupported-asset:" + src.suffix)
    info = inspect(src)
    aid = "asset-" + uuid.uuid4().hex[:10]
    rec = {"id": aid, "project": project, "path": rel,
           "kind": kind or ("model" if src.suffix.lower() in (".glb", ".gltf")
                            else "image"),
           "source": source[:200], "license": license_note[:200],
           "registered": time.time(), **info}
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / (aid + ".json")).write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    with _LOCK:
        data = _load(); data["assets"][aid] = rec; _save(data)
    return rec


def report(project: str) -> dict:
    with _LOCK:
        items = [x for x in _load()["assets"].values() if x["project"] == project]
    return {"project": project, "assets": items, "count": len(items),
            "models": sum(1 for x in items if x["kind"] == "model"),
            "animated": sum(1 for x in items if x.get("animations")),
            "rigged": sum(1 for x in items if x.get("skeleton"))}


def make_animated_glb(out: Path) -> Path:
    """Create a small REAL GLB with a mesh and a rotation animation clip."""
    positions = [-0.5, 0, -0.5, 0.5, 0, -0.5, 0.5, 1, -0.5, -0.5, 1, -0.5,
                 -0.5, 0, 0.5, 0.5, 0, 0.5, 0.5, 1, 0.5, -0.5, 1, 0.5]
    indices = [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6]
    times = [0.0, 0.33, 0.66, 1.0]
    rotations = [0.0, 0.0, 0.0, 1.0,
                 0.0, 0.3826834, 0.0, 0.9238795,
                 0.0, 0.7071068, 0.0, 0.7071068,
                 0.0, 0.9238795, 0.0, 0.3826834]
    def pack(floats):
        return struct.pack("<%df" % len(floats), *floats)
    pos = pack(positions); idx = struct.pack("<%dH" % len(indices), *indices)
    tdata = pack(times); rdata = pack(rotations)
    blob = pos + idx + tdata + rdata
    doc = {
        "asset": {"version": "2.0", "generator": "AI-Factory asset pipeline"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "HeroVoxel", "mesh": 0, "rotation": [0, 0, 0, 1]}],
        "meshes": [{"name": "HeroBody", "primitives": [{
            "attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [{"name": "HeroMat", "pbrMetallicRoughness": {
            "baseColorFactor": [1.0, 0.45, 0.1, 1.0],
            "metallicFactor": 0.0, "roughnessFactor": 0.7}}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos), "byteLength": len(idx), "target": 34963},
            {"buffer": 0, "byteOffset": len(pos) + len(idx), "byteLength": len(tdata)},
            {"buffer": 0, "byteOffset": len(pos) + len(idx) + len(tdata),
             "byteLength": len(rdata)}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
             "min": [-0.5, 0, -0.5], "max": [0.5, 1, 0.5]},
            {"bufferView": 1, "componentType": 5123, "count": 12, "type": "SCALAR"},
            {"bufferView": 2, "componentType": 5126, "count": 4, "type": "SCALAR",
             "min": [0.0], "max": [1.0]},
            {"bufferView": 3, "componentType": 5126, "count": 4, "type": "VEC4"}],
        "animations": [{"name": "IdleSpin", "samplers": [{
            "input": 2, "output": 3, "interpolation": "LINEAR"}],
            "channels": [{"sampler": 0, "target": {"node": 0, "path": "rotation"}}]}],
    }
    j = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    j += b" " * ((4 - len(j) % 4) % 4)
    b = blob + b"\x00" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(b"glTF" + struct.pack("<II", 2, total) +
                    struct.pack("<I4s", len(j), b"JSON") + j +
                    struct.pack("<I4s", len(b), b"BIN\x00") + b)
    return out


def generate_concept_art(project: str, prompt: str, slug: str = "concept") -> dict:
    """Real Cloudflare 2D art saved into the project (NOT a 3D model)."""
    import re as _re
    import base64 as _b64
    from core import cloudflare, image_assets
    if not cloudflare.status()["configured"]:
        return {"ok": False, "status": "BLOCKED", "error": "cloudflare-not-configured"}
    prompt = str(prompt or "")[:2000]
    if not prompt:
        return {"ok": False, "status": "FAIL", "error": "empty-prompt"}
    try:
        result = cloudflare.generate_image(prompt, save=False)
    except cloudflare.CloudflareError as exc:
        return {"ok": False, "status": "FAIL", "reason": exc.reason,
                "error": exc.message[:200]}
    png = _b64.b64decode(result["image_base64"], validate=True)
    clean = _re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")[:32] or "concept"
    rec = image_assets.save(project, "assets/concept/%s.png" % clean, png, {
        "provider": "cloudflare-workers-ai", "model": result["model"],
        "prompt": prompt, "note": "2D concept/texture only, not a 3D model"})
    asset = register(project, rec["path"], "Cloudflare Workers AI",
                     "generated-by-owner-account", "concept")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / (asset["id"] + "-generation.json")).write_text(json.dumps({
        "model": result["model"], "elapsed_ms": result["elapsed_ms"],
        "sha256": rec["sha256"], "dimensions": rec["dimensions"]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "status": "PASS", "asset": asset,
            "dimensions": rec["dimensions"], "sha256": rec["sha256"],
            "model": result["model"], "note": "2D art only"}
