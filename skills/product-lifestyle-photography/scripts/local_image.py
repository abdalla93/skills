#!/usr/bin/env python3
"""Drive the local ComfyUI stack (zero-extra-cost image backend) from the CLI.

Works against ComfyUI Portable v0.50.0 on http://127.0.0.1:8188 (see
references/local-comfyui.md). Stdlib only (Python 3.8+); image file sizes are
read from PNG/JPEG headers so Pillow is not required.

Commands (JSON on stdout; exit 0 on success, non-zero on failure):

    local_image.py status [--start]
    local_image.py run --refs REF [REF ...] --prompt-file FILE --out-dir DIR
        [--model klein4b|flux3] [--candidates 3] [--size 1024|1536]
        [--aspect 1:1] [--width N --height N] [--seed N] [--steps N] [--cfg F]
        [--upscale 2048|4096] [--name RUN] [--no-start] [--timeout S]
    local_image.py upscale --image PATH --out PATH [--size 2048|4096]
    local_image.py protect --generated PATH --reference PATH [--mask PATH]
        --out PATH [--grow 0] [--feather 0] [--snapback] [--threshold 15]
        [--blur 8] [--snap-feather 60] [--snap-mask PATH] [--no-shade-match]
    local_image.py mask --image PATH --out PATH [--invert] [--resolution 1024]
    local_image.py export-template --model klein4b|flux3 --refs N --out PATH
    local_image.py free

Settings (paths, base URL) come from scripts/image_backend.py's saved choice,
with PLS_SETTINGS_PATH honoured for tests.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import image_backend  # noqa: E402  (same folder)

# ---------------------------------------------------------------------------
# Model definitions (must match the validated templates in assets/comfy/)
# ---------------------------------------------------------------------------

MODELS = {
    "klein4b": {
        "label": "FLUX.2 klein 4B FP8 (primary, Apache-2.0)",
        "unet": "flux-2-klein-4b-fp8.safetensors",
        "clip": "qwen_3_4b.safetensors",
        "clip_type": "flux2",
        "vae": "flux2-vae.safetensors",
        "max_refs": 4,
        "steps": 4,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "flux2",
        "precision": "fp8",
    },
    "flux3": {
        "label": "FLUX 3 Image Klein distilled INT8 (second opinion)",
        "unet": "flux3-image-klein-int8-convrot.safetensors",
        "clip": "qwen3vl_4b_int8_convrot.safetensors",
        "clip_type": "flux3",
        "vae": "flux2-vae.safetensors",
        "max_refs": 4,
        "steps": 16,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "simple",
        "precision": "int8",
    },
}

UPSCALER_FILE = "4x-ESRGAN.pth"
BIREFNET_FILE = "birefnet.safetensors"

# Target canvases: multiples of 32 close to 1 MP ("1024") / 2.3 MP ("1536").
ASPECTS = {
    "1:1": {"1024": (1024, 1024), "1536": (1536, 1536)},
    "4:5": {"1024": (896, 1120), "1536": (1408, 1760)},
    "5:4": {"1024": (1120, 896), "1536": (1760, 1408)},
    "3:2": {"1024": (1248, 832), "1536": (1824, 1216)},
    "2:3": {"1024": (832, 1248), "1536": (1216, 1824)},
    "3:4": {"1024": (864, 1152), "1536": (1248, 1664)},
    "4:3": {"1024": (1152, 864), "1536": (1664, 1248)},
    "16:9": {"1024": (1536, 864), "1536": (2048, 1152)},
    "9:16": {"1024": (864, 1536), "1536": (1152, 2048)},
}


class LocalError(RuntimeError):
    def __init__(self, code: str, message: str, exit_code: int = 1, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.details = details

    def as_dict(self) -> dict:
        out = {"ok": False, "error": self.code, "message": self.message}
        if self.details is not None:
            out["details"] = self.details
        return out


# ---------------------------------------------------------------------------
# Graph builders (API format)
# ---------------------------------------------------------------------------

def _ref_latent_chain(graph: dict, start_cond, enc_ids, prefix: str):
    """Chain ReferenceLatent nodes, one per reference latent; return last cond."""
    cur = start_cond
    for index, enc_id in enumerate(enc_ids):
        node_id = f"{prefix}{index}"
        graph[node_id] = {
            "class_type": "ReferenceLatent",
            "inputs": {"conditioning": cur, "latent": [enc_id, 0]},
        }
        cur = [node_id, 0]
    return cur


def build_klein4b_graph(ref_names, caption, width, height, seed, steps=None, cfg=None, prefix="pls/klein4b"):
    model = MODELS["klein4b"]
    steps = model["steps"] if steps is None else steps
    cfg = model["cfg"] if cfg is None else cfg
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": model["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": model["clip"], "type": model["clip_type"], "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": model["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": caption, "clip": ["2", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
    }
    enc_ids = []
    for i, ref in enumerate(ref_names):
        load_id, scale_id, enc_id = f"10{i}", f"11{i}", f"12{i}"
        g[load_id] = {"class_type": "LoadImage", "inputs": {"image": ref}}
        g[scale_id] = {
            "class_type": "ImageScaleToTotalPixels",
            "inputs": {"image": [load_id, 0], "upscale_method": "nearest-exact", "megapixels": 1.0, "resolution_steps": 1},
        }
        g[enc_id] = {"class_type": "VAEEncode", "inputs": {"pixels": [scale_id, 0], "vae": ["3", 0]}}
        enc_ids.append(enc_id)
    positive = _ref_latent_chain(g, ["4", 0], enc_ids, "20")
    negative = _ref_latent_chain(g, ["5", 0], enc_ids, "30")
    g["40"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
    g["41"] = {"class_type": "Flux2Scheduler", "inputs": {"steps": steps, "width": width, "height": height}}
    g["42"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": model["sampler"]}}
    g["43"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
    g["44"] = {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": positive, "negative": negative, "cfg": cfg}}
    g["45"] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["43", 0], "guider": ["44", 0], "sampler": ["42", 0], "sigmas": ["41", 0], "latent_image": ["40", 0]}}
    g["46"] = {"class_type": "VAEDecode", "inputs": {"samples": ["45", 0], "vae": ["3", 0]}}
    g["47"] = {"class_type": "SaveImage", "inputs": {"images": ["46", 0], "filename_prefix": prefix}}
    return g


def build_flux3_graph(ref_names, caption, width, height, seed, steps=None, cfg=None, prefix="pls/flux3"):
    model = MODELS["flux3"]
    steps = model["steps"] if steps is None else steps
    cfg = model["cfg"] if cfg is None else cfg
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": model["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": model["clip"], "type": model["clip_type"], "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": model["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": caption, "clip": ["2", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
    }
    ref_inputs = {}
    for i, ref in enumerate(ref_names):
        load_id = f"10{i}"
        g[load_id] = {"class_type": "LoadImage", "inputs": {"image": ref}}
        ref_inputs[f"images.image{i}"] = [load_id, 0]
    # ReferenceMultiLatent: reference latents + conditioning; outputs positive, negative, empty_latent.
    g["17"] = {
        "class_type": "ReferenceMultiLatent",
        "inputs": {
            "positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0],
            "resolution": "resize", "resolution.megapixels": 1.0, **ref_inputs,
        },
    }
    g["40"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
    g["7"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["1", 0], "positive": ["17", 0], "negative": ["17", 1], "latent_image": ["40", 0],
            "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": model["sampler"], "scheduler": model["scheduler"], "denoise": 1.0,
        },
    }
    g["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}}
    g["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": prefix}}
    return g


def build_graph(model: str, ref_names, caption, width, height, seed, steps=None, cfg=None, prefix=None):
    if model == "klein4b":
        return build_klein4b_graph(ref_names, caption, width, height, seed, steps, cfg, prefix or "pls/klein4b")
    if model == "flux3":
        return build_flux3_graph(ref_names, caption, width, height, seed, steps, cfg, prefix or "pls/flux3")
    raise ValueError(f"unknown model {model!r}")


def build_upscale_graph(image_name: str, width: int, height: int, prefix="pls/upscale", upscale_model=UPSCALER_FILE):
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": upscale_model}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
        "4": {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "disabled"}},
        "5": {"class_type": "SaveImage", "inputs": {"images": ["4", 0], "filename_prefix": prefix}},
    }


def build_mask_graph(image_name: str, invert=False, resolution=1024, prefix="pls/mask", bg_model=BIREFNET_FILE):
    """Foreground (product) mask via ComfyUI's core RemoveBackground node (BiRefNet)."""
    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": bg_model}},
        "3": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["2", 0], "image": ["1", 0], "resolution": int(resolution)}},
    }
    mask_ref = ["3", 0]
    if invert:
        g["4"] = {"class_type": "InvertMask", "inputs": {"mask": mask_ref}}
        mask_ref = ["4", 0]
    g["5"] = {"class_type": "MaskToImage", "inputs": {"mask": mask_ref}}
    g["6"] = {"class_type": "SaveImage", "inputs": {"images": ["5", 0], "filename_prefix": prefix}}
    return g


def build_protect_graph(generated, reference, mask, grow=0, feather=0, snapback=False,
                        threshold=15.0, blur=8.0, snap_feather=60.0, shade_match=True,
                        snap_mask=None, prefix="pls/protect"):
    """Composite real reference pixels over the generated image, then optional Snapback.

    mask: white/1 = product region to restore from the reference (aligned to both images).
    grow > 0 dilates the restore region; feather > 0 softens its edge.
    Snapback (core Ideogram46Snapback) then restores any remaining sub-threshold drift
    between the composite and the reference.
    """
    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": generated}},
        "2": {"class_type": "LoadImage", "inputs": {"image": reference}},
    }
    comp = ["1", 0]
    if mask:
        g["3"] = {"class_type": "LoadImage", "inputs": {"image": mask}}
        g["4"] = {"class_type": "ImageToMask", "inputs": {"image": ["3", 0], "channel": "red"}}
        mask_ref = ["4", 0]
        if grow:
            g["5"] = {"class_type": "GrowMask", "inputs": {"mask": mask_ref, "expand": int(grow), "tapered_corners": True}}
            mask_ref = ["5", 0]
        if feather:
            g["6"] = {"class_type": "FeatherMask", "inputs": {"mask": mask_ref, "left": int(feather), "top": int(feather), "right": int(feather), "bottom": int(feather)}}
            mask_ref = ["6", 0]
        g["7"] = {
            "class_type": "ImageCompositeMasked",
            "inputs": {"destination": ["1", 0], "source": ["2", 0], "x": 0, "y": 0, "resize_source": False, "mask": mask_ref},
        }
        comp = ["7", 0]
    if snapback:
        snap_inputs = {
            "image": comp, "reference": ["2", 0],
            "change_threshold": float(threshold), "blur": float(blur), "feather": float(snap_feather), "shade_match": bool(shade_match),
        }
        if snap_mask:
            g["9"] = {"class_type": "LoadImage", "inputs": {"image": snap_mask}}
            g["10"] = {"class_type": "ImageToMask", "inputs": {"image": ["9", 0], "channel": "red"}}
            snap_inputs["mask"] = ["10", 0]
        g["8"] = {"class_type": "Ideogram46Snapback", "inputs": snap_inputs}
        comp = ["8", 0]
    g["11"] = {"class_type": "SaveImage", "inputs": {"images": comp, "filename_prefix": prefix}}
    return g


# ---------------------------------------------------------------------------
# Small stdlib helpers
# ---------------------------------------------------------------------------

def _dimensions_from_header(data: bytes):
    """Return (width, height) for PNG or JPEG bytes, else None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return width, height
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + seg_len
    return None


def image_size(path: Path):
    data = Path(path).read_bytes()
    dims = _dimensions_from_header(data)
    if not dims:
        raise LocalError("bad_image", f"could not read image dimensions from {path}")
    return dims


def _request(req_or_url, timeout=30, method=None, data=None, headers=None):
    if isinstance(req_or_url, str):
        req = urllib.request.Request(req_or_url, data=data, headers=headers or {}, method=method)
    else:
        req = req_or_url
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.status, response.read()


def _json_request(url, payload=None, timeout=30, method=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    status, body = _request(url, timeout=timeout, method=method or ("POST" if payload is not None else "GET"), data=data, headers=headers)
    try:
        return status, json.loads(body.decode("utf-8"))
    except ValueError:
        return status, {"raw": body.decode("utf-8", "replace")[:2000]}


def server_ping(base_url: str, timeout: float = 1.5):
    try:
        status, data = _json_request(base_url.rstrip("/") + "/api/system_stats", timeout=timeout)
        return status == 200, data
    except (urllib.error.URLError, OSError, ValueError):
        return False, None


def _server_summary(stats: dict) -> dict:
    system = stats.get("system", {}) if isinstance(stats, dict) else {}
    devices = stats.get("devices", []) if isinstance(stats, dict) else []
    device = devices[0] if devices else {}
    return {
        "comfyui_version": system.get("comfyui_version"),
        "pytorch_version": system.get("pytorch_version"),
        "device_name": device.get("name"),
        "vram_total_mb": round(device.get("vram_total", 0) / (1024 * 1024)) if device.get("vram_total") else None,
        "vram_free_mb": round(device.get("vram_free", 0) / (1024 * 1024)) if device.get("vram_free") is not None else None,
    }


def _local_paths() -> dict:
    return image_backend.get_state()["local"]


def _check_installed(local: dict, model: str | None = None) -> dict:
    comfy_root = Path(local["comfy_root"])
    start_script = Path(local["start_script"])
    models_dir = Path(local["models_dir"])
    installed = comfy_root.is_dir() and start_script.is_file()
    if not installed:
        raise LocalError(
            "local_not_installed",
            "Local backend is not installed on this PC (ComfyUI Portable or the launcher is missing). "
            "See references/local-comfyui.md; installing is the user's decision (go) - do not auto-install.",
            exit_code=2,
        )
    status = {"models": {}, "missing_model_files": []}
    for name, spec in MODELS.items():
        files = [
            f"diffusion_models/{spec['unet']}",
            f"text_encoders/{spec['clip']}",
            f"vae/{spec['vae']}",
        ]
        absent = [f for f in files if not (models_dir / f).is_file()]
        status["models"][name] = not absent
        status["missing_model_files"].extend(absent)
    absent_up = [f for f in [f"upscale_models/{UPSCALER_FILE}"] if not (models_dir / f).is_file()]
    status["models"]["upscaler"] = not absent_up
    status["missing_model_files"].extend(absent_up)
    absent_bg = [f for f in [f"background_removal/{BIREFNET_FILE}"] if not (models_dir / f).is_file()]
    status["models"]["birefnet"] = not absent_bg
    status["missing_model_files"].extend(absent_bg)
    status["missing_model_files"] = list(dict.fromkeys(status["missing_model_files"]))
    if model and not status["models"].get(model):
        files = {
            "klein4b": [MODELS["klein4b"]["unet"], MODELS["klein4b"]["clip"], MODELS["klein4b"]["vae"]],
            "flux3": [MODELS["flux3"]["unet"], MODELS["flux3"]["clip"], MODELS["flux3"]["vae"]],
        }[model]
        missing = [f for f in files if not any((models_dir / d / f).is_file() for d in ("diffusion_models", "text_encoders", "vae"))]
        raise LocalError(
            "model_not_downloaded",
            f"Local model '{model}' is not fully downloaded (missing: {', '.join(missing) or 'files'}). "
            "The local stack is installed but incomplete; do not auto-download. Use the other model or the OpenCode backend.",
            exit_code=2,
        )
    return status


def _start_server(local: dict, wait_seconds: float = 180.0) -> tuple[bool, str]:
    """Launch the already-installed headless ComfyUI server and wait for it."""
    base_url = local["base_url"]
    ok, _ = server_ping(base_url)
    if ok:
        return True, "already running"
    script = Path(local["start_script"])
    if not script.is_file():
        return False, f"launcher not found: {script}"
    kwargs = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        cmd = ["cmd.exe", "/c", str(script)]
    else:
        cmd = ["/bin/sh", str(script)]
    try:
        subprocess.Popen(cmd, cwd=str(script.parent), **kwargs)
    except OSError as exc:
        return False, f"could not launch {script}: {exc}"
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        time.sleep(1.0)
        ok, _ = server_ping(base_url, timeout=2.0)
        if ok:
            return True, "started"
    return False, f"ComfyUI did not answer at {base_url} within {int(wait_seconds)} s (see the log configured in {script.name})"


def _ensure_server(local: dict, allow_start: bool = True):
    ok, stats = server_ping(local["base_url"])
    if ok:
        return stats, "already running"
    if not allow_start:
        raise LocalError("server_down", f"ComfyUI is not running at {local['base_url']} and --no-start was given.", exit_code=3)
    ok, message = _start_server(local)
    if not ok:
        raise LocalError("server_start_failed", message, exit_code=3)
    ok, stats = server_ping(local["base_url"], timeout=5.0)
    return stats, message


def _upload_image(base_url: str, path: Path, subfolder: str = "", field: str = "image") -> str:
    """Upload an image via /api/upload/image and return the LoadImage name."""
    path = Path(path)
    if not path.is_file():
        raise LocalError("file_not_found", f"file not found: {path}")
    boundary = "----pls" + uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    parts = []
    for name, value in (("type", "input"), ("overwrite", "true"), ("subfolder", subfolder)):
        if value == "":
            continue
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8"))
    file_bytes = path.read_bytes()
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{path.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode("utf-8")
        + file_bytes + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    url = base_url.rstrip("/") + "/api/upload/image"
    status, data = _request(url, timeout=120, method="POST", data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    result = json.loads(data.decode("utf-8"))
    name = result.get("name")
    sub = result.get("subfolder") or ""
    if not name:
        raise LocalError("upload_failed", f"ComfyUI upload returned no name: {result}")
    return f"{subfolder}/{name}" if subfolder else name


def _submit_prompt(base_url: str, graph: dict) -> str:
    url = base_url.rstrip("/") + "/api/prompt"
    payload = {"prompt": graph, "client_id": "pls-local-image"}
    try:
        status, data = _json_request(url, payload=payload, timeout=60)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:4000]
        raise LocalError("prompt_rejected", f"ComfyUI rejected the workflow (HTTP {exc.code})", details=detail)
    if status != 200 or "prompt_id" not in data:
        raise LocalError("prompt_rejected", "ComfyUI did not accept the workflow", details=data)
    if data.get("node_errors"):
        raise LocalError("prompt_rejected", "ComfyUI reported node errors", details=data.get("node_errors"))
    return data["prompt_id"]


def _wait_history(base_url: str, prompt_id: str, timeout: float = 900.0, poll: float = 1.5) -> tuple[dict, float]:
    started = time.time()
    url = base_url.rstrip("/") + f"/api/history/{prompt_id}"
    while True:
        elapsed = time.time() - started
        try:
            status, data = _json_request(url, timeout=30)
        except (urllib.error.URLError, OSError, ValueError):
            status, data = 0, {}
        entry = data.get(prompt_id) if isinstance(data, dict) else None
        if entry:
            state = entry.get("status", {})
            if state.get("status_str") == "error" or state.get("completed") is False and state.get("status_str") == "error":
                raise LocalError("generation_failed", "ComfyUI reported an error while running the workflow", details=_error_messages(entry))
            if entry.get("outputs") and (state.get("completed", True) or state.get("status_str") == "success"):
                return entry, elapsed
            if state.get("status_str") == "error":
                raise LocalError("generation_failed", "ComfyUI reported an error while running the workflow", details=_error_messages(entry))
        if elapsed > timeout:
            try:
                _json_request(base_url.rstrip("/") + "/api/interrupt", payload={}, timeout=10)
            except Exception:
                pass
            raise LocalError("timeout", f"generation did not finish within {int(timeout)} s", details={"prompt_id": prompt_id})
        time.sleep(poll)


def _error_messages(entry: dict) -> list:
    out = []
    for item in entry.get("status", {}).get("messages", []) or []:
        if isinstance(item, (list, tuple)) and len(item) == 2 and item[0] in ("execution_error", "execution_interrupted"):
            info = item[1] if isinstance(item[1], dict) else {}
            out.append({
                "type": item[0],
                "node_id": info.get("node_id"),
                "node_type": info.get("node_type"),
                "exception_type": info.get("exception_type"),
                "exception_message": info.get("exception_message"),
            })
    return out


def _fetch_outputs(base_url: str, entry: dict, out_paths: list, stem: str, subdir: str | None = None) -> list:
    """Download every output image, naming them stem / stem-2 / ...; return list of paths."""
    images = []
    for node_id in sorted(entry.get("outputs", {}), key=lambda x: (len(str(x)), str(x))):
        for image in entry["outputs"][node_id].get("images", []) or []:
            if image.get("type", "output") == "output":
                images.append(image)
    saved = []
    for index, image in enumerate(images):
        query = urllib.parse.urlencode({"filename": image["filename"], "subfolder": image.get("subfolder", ""), "type": image.get("type", "output")})
        try:
            status, blob = _request(base_url.rstrip("/") + "/api/view?" + query, timeout=120)
        except urllib.error.HTTPError as exc:
            raise LocalError("fetch_failed", f"could not fetch output {image.get('filename')} (HTTP {exc.code})")
        name = stem if index == 0 and len(images) == 1 else f"{stem}-{index + 1}"
        target = Path(out_paths[0]) / f"{name}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
        saved.append(str(target))
    if not saved:
        raise LocalError("no_output", "ComfyUI finished but returned no output images")
    return saved


def _free(base_url: str):
    try:
        _json_request(base_url.rstrip("/") + "/api/free", payload={"unload_models": True, "free_memory": True}, timeout=30)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_status(args) -> dict:
    state = image_backend.get_state()
    local = state["local"]
    out = {"ok": True, "installed": False, "ready": False, "server_running": False, "server": None, "models": {}, "missing_model_files": []}
    try:
        model_status = _check_installed(local)
        out["installed"] = True
        out["models"] = model_status["models"]
        out["missing_model_files"] = model_status["missing_model_files"]
        out["ready"] = any(model_status["models"].get(m) for m in MODELS)
    except LocalError as exc:
        out["message"] = exc.message
        return out
    if getattr(args, "start", False) and not server_ping(local["base_url"])[0]:
        ok, message = _start_server(local)
        out["start_message"] = message
    ok, stats = server_ping(local["base_url"])
    out["server_running"] = ok
    if ok:
        out["server"] = _server_summary(stats)
    if not out.get("message"):
        if not out["ready"]:
            out["message"] = "Local stack installed but no model bundle is complete; download the models (references/local-comfyui.md)."
        elif not ok:
            out["message"] = "Local stack ready; ComfyUI server is not running (local_image.py starts it on the next run)."
        else:
            out["message"] = "Local stack ready and ComfyUI server is running."
    return out


def cmd_run(args) -> dict:
    state = image_backend.get_state()
    local = state["local"]
    _check_installed(local, args.model)
    refs = [Path(r) for r in args.refs]
    for ref in refs:
        if not ref.is_file():
            raise LocalError("file_not_found", f"reference image not found: {ref}")
    max_refs = MODELS[args.model]["max_refs"]
    if not 1 <= len(refs) <= max_refs:
        raise LocalError("bad_args", f"--refs needs 1 to {max_refs} images for {args.model}")
    prompt_path = Path(args.prompt_file)
    if not prompt_path.is_file():
        raise LocalError("file_not_found", f"prompt file not found: {prompt_path}")
    caption = prompt_path.read_text(encoding="utf-8").strip()
    if not caption:
        raise LocalError("bad_args", "prompt file is empty")
    if args.width and args.height:
        width, height = args.width, args.height
    else:
        size_key = str(args.size)
        if args.aspect not in ASPECTS:
            raise LocalError("bad_args", f"--aspect must be one of {', '.join(ASPECTS)}")
        width, height = ASPECTS[args.aspect][size_key]
    if width % 16 or height % 16:
        raise LocalError("bad_args", "width and height must be multiples of 16")
    candidates = max(1, int(args.candidates))
    timeout = float(args.timeout) if args.timeout else 900.0

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_name = args.name or "run"
    seed_base = args.seed if args.seed is not None else random.SystemRandom().randint(1, 2**31 - 1)
    seeds = [seed_base + i for i in range(candidates)]

    stats, start_message = _ensure_server(local, allow_start=not args.no_start)
    base_url = local["base_url"]
    subfolder = f"pls-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    uploaded = [_upload_image(base_url, ref, subfolder=subfolder) for ref in refs]

    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = []
    for index, seed in enumerate(seeds):
        stem = f"candidate-{index + 1:02d}" if candidates > 1 else "candidate-01"
        prefix = f"pls/{run_name}/{stem}"
        graph = build_graph(args.model, uploaded, caption, width, height, seed, steps=args.steps, cfg=args.cfg, prefix=prefix)
        prompt_id = _submit_prompt(base_url, graph)
        entry, seconds = _wait_history(base_url, prompt_id, timeout=timeout)
        saved = _fetch_outputs(base_url, entry, [str(out_dir)], stem)
        item = {"index": index + 1, "seed": seed, "prompt_id": prompt_id, "seconds": round(seconds, 2), "file": saved[0]}
        results.append(item)

    # Upscale after every candidate is generated: an interleaved upscale evicts the
    # diffusion model and forces a slow text-encoder reload for the next candidate.
    if args.upscale:
        for item in results:
            stem = Path(item["file"]).stem
            try:
                up_path = out_dir / f"{stem}-up{args.upscale}.png"
                item["upscaled_file"] = _upscale_file(local, base_url, Path(item["file"]), up_path, int(args.upscale))
            except LocalError as exc:
                item["upscale_error"] = exc.message

    run_meta = {
        "ok": True,
        "backend": "local",
        "model": args.model,
        "model_label": MODELS[args.model]["label"],
        "precision": MODELS[args.model]["precision"],
        "caption": caption,
        "caption_file": str(prompt_path),
        "refs": [str(r) for r in refs],
        "width": width,
        "height": height,
        "aspect": args.aspect,
        "steps": args.steps if args.steps is not None else MODELS[args.model]["steps"],
        "cfg": args.cfg if args.cfg is not None else MODELS[args.model]["cfg"],
        "sampler": MODELS[args.model]["sampler"],
        "scheduler": MODELS[args.model]["scheduler"],
        "seed_base": seed_base,
        "candidates": results,
        "upscale": args.upscale,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "server": _server_summary(stats),
        "server_start": start_message,
        "out_dir": str(out_dir),
    }
    (out_dir / "run.json").write_text(json.dumps(run_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return run_meta


def _upscale_file(local: dict, base_url: str, src: Path, dst: Path, size: int) -> str:
    models_dir = Path(local["models_dir"])
    if not (models_dir / "upscale_models" / UPSCALER_FILE).is_file():
        raise LocalError("upscaler_missing", f"{UPSCALER_FILE} is not downloaded in {models_dir / 'upscale_models'}")
    w, h = image_size(src)
    if w >= h:
        tw, th = size, max(16, int(round(size * h / w / 16)) * 16)
    else:
        tw, th = max(16, int(round(size * w / h / 16)) * 16), size
    src_for_api = _upload_image(base_url, src, subfolder="pls-upscale")
    graph = build_upscale_graph(src_for_api, tw, th, prefix="pls/upscale/up")
    prompt_id = _submit_prompt(base_url, graph)
    entry, _ = _wait_history(base_url, prompt_id, timeout=600)
    dst.parent.mkdir(parents=True, exist_ok=True)
    saved = _fetch_outputs(base_url, entry, [str(dst.parent)], dst.stem)
    if Path(saved[0]).resolve() != dst.resolve():
        shutil.move(saved[0], dst)
    return str(dst)


def cmd_upscale(args) -> dict:
    local = _local_paths()
    _check_installed(local, None)
    src = Path(args.image)
    if not src.is_file():
        raise LocalError("file_not_found", f"image not found: {src}")
    _ensure_server(local, allow_start=not args.no_start)
    dst = Path(args.out)
    saved = _upscale_file(local, local["base_url"], src, dst, int(args.size))
    return {"ok": True, "backend": "local", "upscaler": UPSCALER_FILE, "size": int(args.size), "source": str(src), "file": saved}


def cmd_protect(args) -> dict:
    local = _local_paths()
    _check_installed(local, None)
    if not args.mask and not args.snapback:
        raise LocalError("bad_args", "give --mask (composite real product pixels back) and/or --snapback (restore unchanged pixels)")
    for label in ("generated", "reference", "mask", "snap_mask"):
        value = getattr(args, label)
        if value and not Path(value).is_file():
            raise LocalError("file_not_found", f"{label} image not found: {value}")
    _ensure_server(local, allow_start=not args.no_start)
    base_url = local["base_url"]
    gen = _upload_image(base_url, Path(args.generated), subfolder="pls-protect")
    ref = _upload_image(base_url, Path(args.reference), subfolder="pls-protect")
    msk = _upload_image(base_url, Path(args.mask), subfolder="pls-protect") if args.mask else None
    snap_mask = _upload_image(base_url, Path(args.snap_mask), subfolder="pls-protect") if args.snap_mask else None
    graph = build_protect_graph(
        gen, ref, msk, grow=args.grow, feather=args.feather, snapback=args.snapback,
        threshold=args.threshold, blur=args.blur, snap_feather=args.snap_feather,
        shade_match=not args.no_shade_match, snap_mask=snap_mask,
    )
    prompt_id = _submit_prompt(base_url, graph)
    entry, seconds = _wait_history(base_url, prompt_id, timeout=float(args.timeout or 600))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    saved = _fetch_outputs(base_url, entry, [str(out.parent)], out.stem)
    if Path(saved[0]).resolve() != out.resolve():
        shutil.move(saved[0], out)
    return {"ok": True, "backend": "local", "file": str(out), "seconds": round(seconds, 2),
            "snapback": bool(args.snapback), "grow": args.grow, "feather": args.feather}


def cmd_mask(args) -> dict:
    local = _local_paths()
    _check_installed(local, None)
    src = Path(args.image)
    if not src.is_file():
        raise LocalError("file_not_found", f"image not found: {src}")
    models_dir = Path(local["models_dir"])
    if not (models_dir / "background_removal" / BIREFNET_FILE).is_file():
        raise LocalError("birefnet_missing", f"{BIREFNET_FILE} is not downloaded in {models_dir / 'background_removal'}")
    _ensure_server(local, allow_start=not args.no_start)
    base_url = local["base_url"]
    name = _upload_image(base_url, src, subfolder="pls-mask")
    graph = build_mask_graph(name, invert=args.invert, resolution=args.resolution)
    prompt_id = _submit_prompt(base_url, graph)
    entry, seconds = _wait_history(base_url, prompt_id, timeout=float(args.timeout or 300))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    saved = _fetch_outputs(base_url, entry, [str(out.parent)], out.stem)
    if Path(saved[0]).resolve() != out.resolve():
        shutil.move(saved[0], out)
    return {"ok": True, "backend": "local", "file": str(out), "seconds": round(seconds, 2),
            "source": str(src), "invert": bool(args.invert), "resolution": args.resolution, "model": BIREFNET_FILE}


def cmd_export_template(args) -> dict:
    width, height = ASPECTS[args.aspect][str(args.size)]
    if args.width and args.height:
        width, height = args.width, args.height
    caption = args.caption or "PLACEHOLDER CAPTION: replace with the full agent-written scene caption."
    refs = [f"REF_{i + 1}.png" for i in range(args.refs)]
    graph = build_graph(args.model, refs, caption, width, height, args.seed, prefix=f"pls/{args.model}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "file": str(out), "model": args.model, "refs": args.refs, "nodes": len(graph), "width": width, "height": height}


def cmd_free(args) -> dict:
    local = _local_paths()
    ok, stats = server_ping(local["base_url"])
    if not ok:
        return {"ok": True, "server_running": False, "freed": False}
    _free(local["base_url"])
    return {"ok": True, "server_running": True, "freed": True}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local ComfyUI backend for product-lifestyle-photography.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="check install, models and server (optionally start the server)")
    p_status.add_argument("--start", action="store_true")

    p_run = sub.add_parser("run", help="generate candidates with the local FLUX model")
    p_run.add_argument("--refs", nargs="+", required=True)
    p_run.add_argument("--prompt-file", required=True)
    p_run.add_argument("--out-dir", required=True)
    p_run.add_argument("--model", choices=list(MODELS), default="klein4b")
    p_run.add_argument("--candidates", type=int, default=3)
    p_run.add_argument("--size", type=int, choices=[1024, 1536], default=1024)
    p_run.add_argument("--aspect", default="1:1")
    p_run.add_argument("--width", type=int)
    p_run.add_argument("--height", type=int)
    p_run.add_argument("--seed", type=int)
    p_run.add_argument("--steps", type=int)
    p_run.add_argument("--cfg", type=float)
    p_run.add_argument("--upscale", type=int, choices=[2048, 4096])
    p_run.add_argument("--name", default=None)
    p_run.add_argument("--no-start", action="store_true")
    p_run.add_argument("--timeout", type=float)

    p_up = sub.add_parser("upscale", help="upscale one image with 4x-ESRGAN")
    p_up.add_argument("--image", required=True)
    p_up.add_argument("--out", required=True)
    p_up.add_argument("--size", type=int, choices=[2048, 4096], default=2048)
    p_up.add_argument("--no-start", action="store_true")

    p_protect = sub.add_parser("protect", help="composite reference product pixels onto a generated image (+ Snapback)")
    p_protect.add_argument("--generated", required=True)
    p_protect.add_argument("--reference", required=True)
    p_protect.add_argument("--mask", help="white = product region (same layout as both images); omit for a Snapback-only pass")
    p_protect.add_argument("--out", required=True)
    p_protect.add_argument("--grow", type=int, default=0)
    p_protect.add_argument("--feather", type=int, default=0)
    p_protect.add_argument("--snapback", action="store_true")
    p_protect.add_argument("--threshold", type=float, default=15.0)
    p_protect.add_argument("--blur", type=float, default=8.0)
    p_protect.add_argument("--snap-feather", type=float, default=60.0)
    p_protect.add_argument("--snap-mask", help="white = pixels that always keep the edited result")
    p_protect.add_argument("--no-shade-match", action="store_true")
    p_protect.add_argument("--no-start", action="store_true")
    p_protect.add_argument("--timeout", type=float)

    p_mask = sub.add_parser("mask", help="product/foreground mask with BiRefNet (white = foreground)")
    p_mask.add_argument("--image", required=True)
    p_mask.add_argument("--out", required=True)
    p_mask.add_argument("--invert", action="store_true", help="white = background instead")
    p_mask.add_argument("--resolution", type=int, default=1024)
    p_mask.add_argument("--no-start", action="store_true")
    p_mask.add_argument("--timeout", type=float)

    p_export = sub.add_parser("export-template", help="write the API-format workflow JSON for inspection")
    p_export.add_argument("--model", choices=list(MODELS), required=True)
    p_export.add_argument("--refs", type=int, default=2)
    p_export.add_argument("--out", required=True)
    p_export.add_argument("--caption")
    p_export.add_argument("--seed", type=int, default=123456789)
    p_export.add_argument("--size", type=int, choices=[1024, 1536], default=1024)
    p_export.add_argument("--aspect", default="1:1")
    p_export.add_argument("--width", type=int)
    p_export.add_argument("--height", type=int)

    sub.add_parser("free", help="unload models and free VRAM")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {
        "status": cmd_status,
        "run": cmd_run,
        "upscale": cmd_upscale,
        "protect": cmd_protect,
        "mask": cmd_mask,
        "export-template": cmd_export_template,
        "free": cmd_free,
    }
    try:
        result = handlers[args.command](args)
    except LocalError as exc:
        print(json.dumps(exc.as_dict(), indent=2, ensure_ascii=False))
        return exc.exit_code
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
