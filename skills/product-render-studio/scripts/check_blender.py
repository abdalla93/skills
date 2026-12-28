#!/usr/bin/env python3
"""Blender freshness check and portable-install helper for product-render-studio.

Check mode (default):
    python check_blender.py [--json] [--blender PATH] [--release-url URL] [--timeout SECONDS]

Prints the installed Blender, the newest stable and newest LTS releases from the official release
index (https://download.blender.org/release/), and a state:
    ok          installed version equals the current stable or the current LTS release
    outdated    older than both accepted releases -> ask before updating; do not render by default
    unaccepted  not the current stable or LTS (for example a pre-release) -> ask before replacing
    missing     no Blender found -> ask before installing (package manager first, portable fallback)
    unverified  Blender found but the release index could not be read -> ask the user

portable-install downloads only when invoked explicitly after the user's consent.
Never install or download Blender unasked.

Portable fallback (no admin rights needed; Windows x64 and Linux x64 only):
    python check_blender.py portable-install [--version X.Y.Z] [--dir DIR] [--force] [--dry-run]

Downloads the official archive, checks the published SHA-256, and extracts it under:
    Windows  %LOCALAPPDATA%/product-skill-tools/blender/<version>/
    Linux    ~/.local/share/product-skill-tools/blender/<version>/
macOS has no portable archive: use `brew install --cask blender`.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DEFAULT_RELEASE_URL = "https://download.blender.org/release/"
USER_AGENT = "product-render-studio-skill/1.0 (+blender-check)"
TOOLS_DIR_NAME = "product-skill-tools"

# Blender LTS lines (major, minor). A new LTS line is announced roughly every 1-2 years:
# add it here when Blender announces one (see https://www.blender.org/download/lts/).
KNOWN_LTS_SERIES = ((2, 83), (2, 93), (3, 3), (3, 6), (4, 2), (4, 5), (5, 2))

VERSION_RE = re.compile(r"\b(\d+)\.(\d+)\.(\d+)\b")


def vtuple(text):
    m = VERSION_RE.search(text or "")
    if not m:
        return None
    return tuple(int(x) for x in m.groups())


def vstr(version):
    return ".".join(str(x) for x in version) if version else None


def tools_root():
    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(base) / TOOLS_DIR_NAME / "blender"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / TOOLS_DIR_NAME / "blender"
    return home / ".local" / "share" / TOOLS_DIR_NAME / "blender"


def blender_exe_in(folder):
    """Return the Blender executable under a portable extract folder, or None."""
    if sys.platform == "win32":
        candidates = list(folder.rglob("blender.exe"))
    elif sys.platform == "darwin":
        candidates = list(folder.rglob("Blender.app/Contents/MacOS/Blender"))
    else:
        candidates = [p for p in folder.rglob("blender") if p.is_file()]
    return candidates[0] if candidates else None


def find_blender(explicit=None):
    """Locate Blender: explicit path, BLENDER env var, PATH, then the portable tools folder."""
    if explicit:
        p = Path(explicit).expanduser()
        return str(p) if p.exists() else None
    env = os.environ.get("BLENDER")
    if env and Path(env).expanduser().exists():
        return str(Path(env).expanduser())
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    root = tools_root()
    if root.is_dir():
        for folder in sorted(root.iterdir(), key=lambda p: vtuple(p.name) or (0, 0, 0), reverse=True):
            if folder.is_dir():
                exe = blender_exe_in(folder)
                if exe:
                    return str(exe)
    return None


def installed_version(blender_path, timeout=30):
    """Run `blender --version` and return (version_tuple, first_line) or (None, error)."""
    try:
        proc = subprocess.run(
            [blender_path, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except Exception as exc:  # noqa: BLE001
        return None, "could not run %s --version: %s" % (blender_path, exc)
    first = (proc.stdout or proc.stderr or "").strip().splitlines()
    line = first[0].strip() if first else ""
    version = vtuple(line)
    if version is None:
        return None, "could not parse a version from: %r" % line
    return version, line


def fetch_text(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_series(index_html):
    """Series folders on the release index, e.g. Blender5.3/ -> [(5, 3), ...] sorted."""
    found = set()
    for major, minor in re.findall(r'href="Blender(\d+)\.(\d+)/"', index_html):
        found.add((int(major), int(minor)))
    return sorted(found)


def parse_folder_versions(folder_html):
    """Release versions listed inside a Blender<major>.<minor>/ folder."""
    versions = set()
    for text in re.findall(r"blender-(\d+)\.(\d+)\.(\d+)-", folder_html):
        versions.add(tuple(int(x) for x in text))
    return versions


def fetch_release_info(release_url, timeout):
    """Return (info, error). info = {latest_stable, latest_lts, series}."""
    try:
        index = fetch_text(release_url, timeout)
        series = parse_series(index)
        if not series:
            return None, "no Blender<major>.<minor>/ folders found at %s" % release_url
        latest_series = series[-1]
        folder = "%sBlender%d.%d/" % (release_url, latest_series[0], latest_series[1])
        stable_versions = parse_folder_versions(fetch_text(folder, timeout))
        if not stable_versions:
            return None, "no releases found in %s" % folder
        latest_stable = max(stable_versions)

        latest_lts = None
        for s in sorted(KNOWN_LTS_SERIES, reverse=True):
            if s in series:
                lts_folder = "%sBlender%d.%d/" % (release_url, s[0], s[1])
                lts_versions = parse_folder_versions(fetch_text(lts_folder, timeout))
                if lts_versions:
                    latest_lts = max(lts_versions)
                    break
        return {
            "latest_stable": vstr(latest_stable),
            "latest_lts": vstr(latest_lts),
            "series": ["%d.%d" % s for s in series],
        }, None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return None, str(exc)


def run_check(args):
    blender_path = find_blender(args.blender)
    info, net_error = fetch_release_info(args.release_url, args.timeout)
    installed = None
    detail = None
    if blender_path:
        version, detail = installed_version(blender_path)
        installed = vstr(version) if version else None
    accepted = []
    if info:
        accepted = [v for v in (info["latest_stable"], info["latest_lts"]) if v]

    if not blender_path:
        state = "missing"
    elif net_error or not info:
        state = "unverified"
    elif installed is None:
        state = "unverified"
    elif installed in accepted:
        state = "ok"
    elif vtuple(installed) < max(vtuple(v) for v in accepted):
        state = "outdated"
    else:
        state = "unaccepted"

    result = {
        "state": state,
        "accepted": state == "ok",
        "installed": {"path": blender_path, "version": installed, "detail": detail},
        "latest_stable": info["latest_stable"] if info else None,
        "latest_lts": info["latest_lts"] if info else None,
        "accepted_versions": accepted,
        "release_url": args.release_url,
        "portable_dir": str(tools_root()),
        "error": net_error,
    }
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print("installed:       %s" % (("%s (%s)" % (installed, blender_path)) if blender_path else "none"))
    print("latest stable:   %s" % (info["latest_stable"] if info else "unknown"))
    print("latest LTS:      %s" % (info["latest_lts"] if info else "unknown"))
    print("state:           %s" % state)
    if net_error:
        print("release check:   failed (%s)" % net_error)
    if state == "ok":
        print("next:            current (stable or LTS) - a Blender render may run")
    elif state == "outdated":
        print("next:            update to %s (stable) or %s (LTS) before rendering" % (
            info["latest_stable"], info["latest_lts"] or info["latest_stable"]))
    elif state == "unaccepted":
        print("next:            replace with %s (stable) or %s (LTS) before rendering" % (
            info["latest_stable"], info["latest_lts"] or info["latest_stable"]))
    elif state == "missing":
        print("next:            install Blender (package manager first; portable fallback: "
              "python check_blender.py portable-install)")
    else:
        print("next:            could not verify freshness - ask the user before rendering")
    return 0


def portable_asset(version):
    """Return the official portable archive name for this OS/CPU, or raise SystemExit with advice."""
    machine = platform.machine().lower()
    if sys.platform == "win32" and machine in ("amd64", "x86_64"):
        return "blender-%s-windows-x64.zip" % version
    if sys.platform.startswith("linux") and machine in ("x86_64", "amd64"):
        return "blender-%s-linux-x64.tar.xz" % version
    if sys.platform == "darwin":
        raise SystemExit("macOS has no portable archive (the official build is a .dmg). "
                         "Install or update with: brew install --cask blender "
                         "(or download it from https://www.blender.org/download/).")
    raise SystemExit("No portable Blender archive helper for %s/%s. Install Blender with the "
                     "system package manager or from https://www.blender.org/download/." % (sys.platform, machine))


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha_for_asset(sha_text, asset_name):
    for line in sha_text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-1].lstrip("*").endswith(asset_name):
            return parts[0].lower()
        if len(parts) == 1 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
    return None


def download_to(url, dest, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as fh:
        shutil.copyfileobj(resp, fh, length=1024 * 1024)


def run_portable_install(args):
    asset = None
    version = args.version
    if version is None:
        info, error = fetch_release_info(args.release_url, args.timeout)
        if error or not info:
            print("ERROR: could not read the release index (%s)" % error, file=sys.stderr)
            return 2
        version = info["latest_stable"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        print("ERROR: --version must look like 5.3.1", file=sys.stderr)
        return 2
    asset = portable_asset(version)
    series = ".".join(version.split(".")[:2])
    folder_url = "%sBlender%s/" % (args.release_url, series)
    asset_url = folder_url + asset
    sha_url = folder_url + "blender-%s.sha256" % version

    root = Path(args.dir).expanduser() if args.dir else tools_root()
    target = root / version
    if target.exists() and not args.force:
        exe = blender_exe_in(target)
        if exe:
            result = {"state": "already-installed", "version": version, "path": str(exe), "dir": str(target)}
            print(json.dumps(result, indent=2))
            return 0
    if args.dry_run:
        result = {"state": "dry-run", "version": version, "asset_url": asset_url,
                  "sha256_url": sha_url, "target_dir": str(target)}
        print(json.dumps(result, indent=2))
        return 0

    with tempfile.TemporaryDirectory(prefix="blender-portable-") as tmp:
        tmp = Path(tmp)
        archive = tmp / asset
        print("downloading %s" % asset_url, file=sys.stderr)
        download_to(asset_url, archive, timeout=max(args.timeout, 120))
        sha_text = fetch_text(sha_url, args.timeout)
        expected = sha_for_asset(sha_text, asset)
        if not expected:
            print("ERROR: no SHA-256 entry for %s in %s" % (asset, sha_url), file=sys.stderr)
            return 2
        actual = sha256_of(archive)
        if actual.lower() != expected.lower():
            print("ERROR: SHA-256 mismatch for %s (expected %s, got %s)" % (asset, expected, actual),
                  file=sys.stderr)
            return 2

        extract = tmp / "extract"
        extract.mkdir()
        if asset.endswith(".zip"):
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(extract)
        else:
            with tarfile.open(archive, "r:xz") as tf:
                tf.extractall(extract)
        exe = blender_exe_in(extract)
        if not exe:
            print("ERROR: extracted archive has no Blender executable", file=sys.stderr)
            return 2
        # The executable sits at the root of the build folder (e.g. blender-5.3.1-windows-x64/).
        build_root = exe.parent if exe.parent != extract else extract
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(build_root), str(target))
        installed_exe = blender_exe_in(target)
        if not installed_exe:
            print("ERROR: portable install finished but no executable was found in %s" % target,
                  file=sys.stderr)
            return 2
        result = {"state": "installed", "version": version, "path": str(installed_exe), "dir": str(target)}
        print(json.dumps(result, indent=2))
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check Blender freshness against the official release list, or install the "
                    "official portable build (Windows x64 / Linux x64).")
    parser.add_argument("--json", action="store_true", help="print the check result as JSON")
    parser.add_argument("--blender", help="path to the Blender executable (default: auto-detect)")
    parser.add_argument("--release-url", default=DEFAULT_RELEASE_URL,
                        help="official release index (default: %(default)s)")
    parser.add_argument("--timeout", type=float, default=20.0, help="network timeout in seconds")

    sub = parser.add_subparsers(dest="command")
    pi = sub.add_parser("portable-install",
                        help="download, SHA-256 verify and extract the official portable build")
    pi.add_argument("--version", help="version to install, e.g. 5.3.1 (default: newest stable)")
    pi.add_argument("--dir", help="tools folder (default: the user-local tools folder)")
    pi.add_argument("--force", action="store_true", help="replace an existing folder for this version")
    pi.add_argument("--dry-run", action="store_true", help="print the URLs and target folder only")
    pi.add_argument("--release-url", default=DEFAULT_RELEASE_URL, help="official release index")
    pi.add_argument("--timeout", type=float, default=20.0, help="network timeout in seconds")

    args = parser.parse_args(argv)
    if args.command == "portable-install":
        return run_portable_install(args)
    return run_check(args)


if __name__ == "__main__":
    sys.exit(main())
