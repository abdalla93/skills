#!/usr/bin/env python3
"""Remember which raster image backend the product-render-studio skill uses.

The choice is stored once per user, outside the skill folder, so skill updates
never wipe it and every OpenCode / T3 Code session on this PC shares it:

    C:\\Users\\<name>\\.config\\opencode\\skill-settings\\product-render-studio.json

Set PRS_SETTINGS_PATH to override the path (tests, portable installs).

Commands (all print JSON on stdout, exit 0 unless the arguments are invalid):

    image_backend.py get
    image_backend.py status
    image_backend.py set <opencode|local> [--by asked|switched|fallback|unanswered|migrated]
    image_backend.py reset

Default when no file exists: local (the new-skill default).
Stdlib only (Python 3.8+).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
BACKENDS = ("opencode", "local")
SET_BY_VALUES = ("asked", "switched", "fallback", "unanswered", "migrated")
DEFAULT_BACKEND = "local"

# Files that must exist under <models_dir> for each model bundle / feature.
MODEL_FILES = {
    "klein4b": [
        "diffusion_models/flux-2-klein-4b-fp8.safetensors",
        "text_encoders/qwen_3_4b.safetensors",
        "vae/flux2-vae.safetensors",
    ],
    "flux3": [
        "diffusion_models/flux3-image-klein-int8-convrot.safetensors",
        "text_encoders/qwen3vl_4b_int8_convrot.safetensors",
        "vae/flux2-vae.safetensors",
    ],
    "upscaler": [
        "upscale_models/4x-ESRGAN.pth",
    ],
    "birefnet": [
        "background_removal/birefnet.safetensors",
    ],
}


def settings_path() -> Path:
    override = os.environ.get("PRS_SETTINGS_PATH")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "opencode" / "skill-settings" / "product-render-studio.json"


def default_local() -> dict:
    return {
        "comfy_root": r"H:\AI\ComfyUI_windows_portable",
        "base_url": "http://127.0.0.1:8188",
        "start_script": r"H:\AI\start-comfy-headless.bat",
        "models_dir": r"H:\AI\comfy-data\models",
        "workflows_dir": r"H:\AI\workflows",
        "output_dir": r"H:\AI\outputs",
    }


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_raw(path: Path):
    """Return (dict, error string or None). Missing file -> (None, None)."""
    if not path.exists():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"settings file is unreadable: {exc}"
    if not isinstance(data, dict):
        return None, "settings file does not contain a JSON object"
    return data, None


def _merged_local(raw_local) -> dict:
    local = default_local()
    if isinstance(raw_local, dict):
        for key, value in raw_local.items():
            if isinstance(value, str) and value.strip():
                local[key] = value
    return local


def get_state() -> dict:
    """Current saved choice (no network access)."""
    path = settings_path()
    raw, error = _read_raw(path)
    state = {
        "schema": SCHEMA_VERSION,
        "configured": False,
        "image_backend": DEFAULT_BACKEND,
        "default": True,
        "set_by": None,
        "updated_at": None,
        "settings_path": str(path),
        "local": default_local(),
    }
    if error:
        state["error"] = error
        return state
    if raw is None:
        return state
    backend = raw.get("image_backend")
    if backend not in BACKENDS:
        state["error"] = f"invalid image_backend value in settings: {backend!r}"
        return state
    state.update(
        schema=raw.get("schema", SCHEMA_VERSION),
        configured=True,
        image_backend=backend,
        default=False,
        set_by=raw.get("set_by"),
        updated_at=raw.get("updated_at"),
        local=_merged_local(raw.get("local")),
    )
    if "migrated_from" in raw:
        state["migrated_from"] = raw["migrated_from"]
    return state


def save_state(backend: str, set_by: str) -> dict:
    if backend not in BACKENDS:
        raise ValueError(f"image_backend must be one of {BACKENDS}, got {backend!r}")
    if set_by not in SET_BY_VALUES:
        raise ValueError(f"set_by must be one of {SET_BY_VALUES}, got {set_by!r}")
    path = settings_path()
    previous, _ = _read_raw(path)
    local = _merged_local(previous.get("local") if isinstance(previous, dict) else None)
    data = {
        "schema": SCHEMA_VERSION,
        "image_backend": backend,
        "set_by": set_by,
        "updated_at": _now(),
        "local": local,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return get_state()


def reset_state() -> dict:
    path = settings_path()
    existed = path.exists()
    if existed:
        path.unlink()
    state = get_state()
    state["reset"] = existed
    return state


def _server_running(base_url: str, timeout: float = 1.5) -> bool:
    url = base_url.rstrip("/") + "/api/system_stats"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def status_state(ping_server: bool = True) -> dict:
    """Saved choice plus local stack readiness."""
    state = get_state()
    local = state["local"]
    comfy_root = Path(local["comfy_root"])
    start_script = Path(local["start_script"])
    models_dir = Path(local["models_dir"])
    installed = comfy_root.is_dir() and start_script.is_file()
    missing = []
    models = {}
    for bundle, files in MODEL_FILES.items():
        absent = [name for name in files if not (models_dir / name).is_file()]
        models[bundle] = not absent
        missing.extend(absent)
    # vae is shared by both bundles: only list it once
    missing = list(dict.fromkeys(missing))
    state["local_installed"] = installed
    state["models"] = models
    state["missing_model_files"] = missing
    state["local_ready"] = bool(installed and (models["klein4b"] or models["flux3"]))
    state["server_running"] = _server_running(local["base_url"]) if (ping_server and installed) else False
    return state


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read or change the saved raster image backend (local | opencode).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("get", help="print the saved choice (default local when no file exists)")

    p_status = sub.add_parser("status", help="saved choice plus local ComfyUI stack readiness")
    p_status.add_argument("--no-ping", action="store_true", help="skip the local server check")

    p_set = sub.add_parser("set", help="save a new choice")
    p_set.add_argument("backend", choices=BACKENDS)
    p_set.add_argument("--by", dest="set_by", choices=SET_BY_VALUES, default="switched")

    sub.add_parser("reset", help="delete the saved choice (next run asks again)")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "get":
        result = get_state()
    elif args.command == "status":
        result = status_state(ping_server=not args.no_ping)
    elif args.command == "set":
        result = save_state(args.backend, args.set_by)
    else:  # reset
        result = reset_state()
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
