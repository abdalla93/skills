"""Shared helpers for the md-to-html-fragment unittest suites (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_DIR / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def run_script(script: str, args, cwd=None, env=None, timeout: int = 90):
    cmd = [sys.executable, "-X", "utf8", str(SCRIPTS / script)] + [str(a) for a in args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(cwd) if cwd else None,
        env=env,
        timeout=timeout,
    )


def build(tmp: Path, md_text: str, name: str = "doc", extra=(), env=None):
    src = tmp / (name + ".md")
    src.write_text(md_text, encoding="utf-8")
    cp = run_script("build.py", [src, "--json"] + list(extra), env=env)
    data = None
    if cp.stdout.strip():
        try:
            data = json.loads(cp.stdout)
        except json.JSONDecodeError:
            data = None
    return cp, data, src


def build_ok(tmp: Path, md_text: str, name: str = "doc", extra=(), env=None):
    cp, data, src = build(tmp, md_text, name=name, extra=extra, env=env)
    if cp.returncode != 0:
        raise AssertionError(f"build failed ({cp.returncode}): {cp.stderr}\n{cp.stdout}")
    return data, src


def validate(args, env=None):
    cp = run_script("validate.py", list(args) + ["--json"], env=env)
    data = None
    if cp.stdout.strip():
        try:
            data = json.loads(cp.stdout)
        except json.JSONDecodeError:
            data = None
    return cp, data


def parity(args, env=None):
    cp = run_script("translation_parity.py", list(args) + ["--json"], env=env)
    data = None
    if cp.stdout.strip():
        try:
            data = json.loads(cp.stdout)
        except json.JSONDecodeError:
            data = None
    return cp, data


def sha256_file(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return hashlib.sha256(raw).hexdigest()


def error_codes(data):
    return {e.get("code") for e in (data or {}).get("errors", [])}


def warning_codes(data):
    return {w.get("code") for w in (data or {}).get("warnings", [])}
