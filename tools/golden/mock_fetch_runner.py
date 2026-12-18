#!/usr/bin/env python3
"""Run a skill script with urllib.request.urlopen mocked to serve local fixture files.

Usage:
  python mock_fetch_runner.py <url_to_fixture_json> <target_script.py> [script args...]
"""
from __future__ import annotations

import json
import runpy
import sys
import urllib.error
import urllib.request
from pathlib import Path


class _Response:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args) -> bool:
        return False


def main() -> None:
    mapping_path = Path(sys.argv[1])
    target = Path(sys.argv[2])
    script_args = sys.argv[3:]
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))

    def fake_urlopen(url, *args, **kwargs):
        requested = getattr(url, "full_url", str(url))
        rel = mapping.get(requested)
        if not rel:
            raise urllib.error.URLError(f"mock_fetch_runner: unmapped URL {requested}")
        p = Path(rel)
        if not p.is_absolute():
            p = Path.cwd() / p
        return _Response(p.read_bytes())

    urllib.request.urlopen = fake_urlopen
    sys.argv = [str(target)] + script_args
    runpy.run_path(str(target), run_name="__main__")


if __name__ == "__main__":
    main()
