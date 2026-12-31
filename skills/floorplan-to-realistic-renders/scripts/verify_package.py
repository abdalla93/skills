#!/usr/bin/env python3
"""Verify a delivered floorplan package: README member list, manifest, zip and hashes.

Usage:
  python -X utf8 verify_package.py PACKAGE_DIR --json ../qa/verify_package.json

Assumes the packaging convention used by floorplan-to-realistic-renders:
  * one delivery zip at the package root (or pass --zip)
  * package_sha256.txt  -> "<sha256>  <zip filename>"
  * package_hashes.sha256 -> "<sha256>  <relative/path>" for every member incl. README
  * README.md contains a "Package members" section whose tables/bullets list every
    member path in backticks and state "**N members**"

Checks:
  FILES          no temp/backup/cache patterns in the package folder (*.blend1, *.pyc, __pycache__, etc.)
  STRAY_DRIVE    path-bug guard: if the package is under <D>:\\SkillsOutput on a non-C drive,
                 the same tail under C:\\SkillsOutput must NOT exist
  ZIP            zip integrity (testzip) and sha256 vs package_sha256.txt
  MANIFEST       every manifest hash matches the file on disk; every package file is listed
  README_MEMBERS README member list == actual files; declared member count matches
  ZIP_MEMBERS    zip member set == package files (excluding zip + hash files); extracted hashes match
  IMAGES         every extracted image opens and is non-empty

Exit 0 = PASS, 1 = FAIL, 2 = usage error. Write the JSON report OUTSIDE the zip/package folder
(or accept that it is not part of the delivered manifest -- never rebuild the zip afterwards).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

try:
    from PIL import Image
except Exception:
    Image = None

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
STRAY_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
STRAY_SUFFIXES = {".pyc", ".pyo", ".blend1", ".blend2", ".tmp", ".bak"}
MEMBER_HEADING_RE = re.compile(r"^(#{1,6})\s+(?:\d+(?:\.\d+)*[\.\)]?\s*)?Package members\b.*$", re.I | re.M)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Report:
    def __init__(self):
        self.checks = {}
        self.order = []

    def add(self, name, ok, details):
        self.checks[name] = {"pass": bool(ok), "details": details}
        if name not in self.order:
            self.order.append(name)

    def result(self):
        failures = [{"check": k, **self.checks[k]} for k in self.order if not self.checks[k]["pass"]]
        return {"pass": not failures, "failures": failures, "checks": self.checks}


def parse_manifest(path: Path):
    entries, errors = {}, []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            errors.append(f"line {lineno}: expected '<sha256>  <path>'")
            continue
        digest, rel = parts[0].lower(), parts[1].strip().lstrip("*").replace("\\", "/")
        if rel.startswith("/") or ".." in Path(rel).parts or re.match(r"^[A-Za-z]:", rel):
            errors.append(f"line {lineno}: unsafe/absolute path {rel!r}")
            continue
        entries[rel] = digest
    return entries, errors


def readme_members(readme_text: str):
    """Parse declared member count and backticked member paths from the Package members section."""
    m = MEMBER_HEADING_RE.search(readme_text)
    if not m:
        return None, None, "no 'Package members' heading found in README"
    level = len(m.group(1))
    start = m.end()
    tail = readme_text[start:]
    end_match = re.search(r"^#{1,%d}\s+" % level, tail, re.M)
    section = tail[:end_match.start()] if end_match else tail
    declared = None
    cm = re.search(r"\*\*(\d+)\s+members\*\*", section) or re.search(r"(\d+)\s+members\b", section)
    if cm:
        declared = int(cm.group(1))
    tokens = []
    for line in section.splitlines():
        stripped = line.strip()
        # only table rows and bullet list lines carry the member inventory
        if not (stripped.startswith("|") or stripped.startswith("- ") or stripped.startswith("* ")):
            continue
        for tok in re.findall(r"`([^`]+)`", line):
            t = tok.strip().replace("\\", "/")
            if not t or " " in t or any(c in t for c in "*?<>|") or "://" in t:
                continue
            if t.endswith("/") or t.endswith(".zip"):
                continue
            if Path(t).name in ("package_sha256.txt", "package_hashes.sha256"):
                continue
            if "." not in Path(t).name:
                continue
            tokens.append(t)
    return declared, tokens, None


def main():
    ap = argparse.ArgumentParser(description="Verify floorplan delivery package (README members, manifest, zip)")
    ap.add_argument("package_dir", help="delivered package folder")
    ap.add_argument("--zip", default=None, help="zip path (default: the single *.zip at package root)")
    ap.add_argument("--sha-file", default="package_sha256.txt")
    ap.add_argument("--manifest", default="package_hashes.sha256")
    ap.add_argument("--readme", default="README.md")
    ap.add_argument("--json", default=None, help="write machine-readable JSON report to this path (use OUTSIDE the package)")
    ap.add_argument("--skip-readme-members", action="store_true", help="do not enforce the README member list")
    args = ap.parse_args()
    pkg = Path(args.package_dir).resolve()
    if not pkg.is_dir():
        print("VERIFY ERROR: package_dir not found:", pkg)
        return 2
    rep = Report()

    # ---------------- FILES: stray/temp patterns ----------------
    all_files = sorted([p for p in pkg.rglob("*") if p.is_file()], key=lambda p: p.relative_to(pkg).as_posix())
    stray = []
    for p in all_files:
        rel = p.relative_to(pkg)
        name = p.name
        if (name in STRAY_NAMES or name.startswith("~$") or name.endswith("~") or p.suffix.lower() in STRAY_SUFFIXES
                or "__pycache__" in rel.parts):
            stray.append(rel.as_posix())
    rep.add("FILES", not stray, {"stray_or_backup_files": stray, "total_files_on_disk_incl_zip_hashes": len(all_files)}
            if stray else f"clean ({len(all_files)} files incl. zip + hash files)")
    print(f"{'PASS' if not stray else 'FAIL'}  FILES: {len(stray)} stray/backup files" + (f" {stray[:6]}" if stray else ""))

    # ---------------- STRAY_DRIVE: C:\SkillsOutput path-bug guard ----------------
    drive = pkg.drive.rstrip(":\\/").upper()
    parts = list(pkg.parts)
    # parts[0] is 'H:\\', parts[1] is 'SkillsOutput' for H:\SkillsOutput\...
    if drive and drive != "C" and len(parts) >= 3 and parts[1].lower() == "skillsoutput":
        tail = Path(*parts[2:])
        mirror = Path("C:/SkillsOutput") / tail
        exists = mirror.exists()
        rep.add("STRAY_DRIVE", not exists,
                (f"stray mirror exists at {mirror} -- files may have been written to the wrong drive" if exists
                 else f"no mirror under C:\\SkillsOutput for {pkg}"))
        print(f"{'PASS' if not exists else 'FAIL'}  STRAY_DRIVE: {'mirror exists at ' + str(mirror) if exists else 'no C-drive mirror'}")
    else:
        rep.add("STRAY_DRIVE", True, "not applicable (package not under a non-C SkillsOutput drive)")
        print("PASS  STRAY_DRIVE: not applicable")

    # ---------------- zip selection ----------------
    if args.zip:
        zip_path = Path(args.zip)
        if not zip_path.is_absolute():
            zip_path = (pkg / zip_path).resolve()
    else:
        zips = sorted(p for p in pkg.iterdir() if p.is_file() and p.suffix.lower() == ".zip")
        if len(zips) != 1:
            rep.add("ZIP", False, {"error": f"expected exactly one *.zip at package root, found {[z.name for z in zips]}"})
            out = rep.result()
            print("FAIL ZIP:", out["failures"][-1]["details"])
            return finish(out, args.json)
        zip_path = zips[0]
    sha_path = (pkg / args.sha_file) if not Path(args.sha_file).is_absolute() else Path(args.sha_file)
    manifest_path = (pkg / args.manifest) if not Path(args.manifest).is_absolute() else Path(args.manifest)
    readme_path = (pkg / args.readme) if not Path(args.readme).is_absolute() else Path(args.readme)
    hash_files = {zip_path.name, sha_path.name, manifest_path.name}

    # files that are package members (zip + companion hash files excluded)
    member_files = {p.relative_to(pkg).as_posix(): p for p in all_files if p.relative_to(pkg).as_posix() not in hash_files
                    and p.resolve() != zip_path}

    # ---------------- ZIP integrity + zip sha ----------------
    try:
        zip_sha = sha256(zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            names = [n for n in zf.namelist() if not n.endswith("/")]
    except Exception as exc:
        rep.add("ZIP", False, {"error": f"cannot read zip {zip_path.name}: {exc}"})
        out = rep.result()
        print("FAIL ZIP:", exc)
        return finish(out, args.json)
    sha_expected = None
    if sha_path.exists():
        txt = sha_path.read_text(encoding="utf-8-sig").strip().split()
        sha_expected = txt[0].lower() if txt else None
        sha_ok = sha_expected == zip_sha and (len(txt) < 2 or txt[1].strip() == zip_path.name)
    else:
        sha_ok = False
    rep.add("ZIP", bad is None and sha_ok, {
        "zip": zip_path.name, "bytes": zip_path.stat().st_size, "sha256": zip_sha,
        "sha_file_expected": sha_expected, "sha_file_exists": sha_path.exists(),
        "testzip_bad_member": bad, "zip_entries": len(names)})
    print(f"{'PASS' if (bad is None and sha_ok) else 'FAIL'}  ZIP: {zip_path.name} | {zip_path.stat().st_size:,} bytes | sha256 {zip_sha[:16]}...")

    # ---------------- MANIFEST ----------------
    if manifest_path.exists():
        manifest, m_errors = parse_manifest(manifest_path)
        disk_bad = [rel for rel, h in manifest.items() if not (pkg / rel).is_file() or sha256(pkg / rel) != h]
        unlisted = sorted(set(member_files) - set(manifest))
        missing_in_disk = sorted(set(manifest) - set(member_files))
        m_ok = not m_errors and not disk_bad and not unlisted and not missing_in_disk
        rep.add("MANIFEST", m_ok, {"entries": len(manifest), "parse_errors": m_errors[:8], "hash_mismatch_or_missing": disk_bad[:8],
                                   "package_files_not_in_manifest": unlisted[:8], "manifest_entries_not_in_package": missing_in_disk[:8]})
        print(f"{'PASS' if m_ok else 'FAIL'}  MANIFEST: {len(manifest)} entries | mismatches={len(disk_bad)} unlisted={len(unlisted)} missing={len(missing_in_disk)}")
    else:
        manifest, m_errors = {}, ["manifest file not found"]
        rep.add("MANIFEST", False, {"error": f"manifest not found: {manifest_path}"})
        print("FAIL  MANIFEST: file not found")

    # ---------------- README members ----------------
    if not readme_path.exists():
        rep.add("README_MEMBERS", False, {"error": f"README not found: {readme_path}"})
        print("FAIL  README_MEMBERS: README not found")
    elif args.skip_readme_members:
        rep.add("README_MEMBERS", True, "skipped by --skip-readme-members")
    else:
        declared, tokens, rerr = readme_members(readme_path.read_text(encoding="utf-8-sig"))
        if rerr:
            rep.add("README_MEMBERS", False, {"error": rerr})
            print("FAIL  README_MEMBERS:", rerr)
        else:
            token_set = set(tokens)
            actual_set = set(member_files)
            missing = sorted(actual_set - token_set)       # on disk, not listed in README
            extra = sorted(token_set - actual_set)         # listed in README, not on disk
            dupes = sorted({t for t in tokens if tokens.count(t) > 1})
            count_ok = declared is None or declared == len(actual_set)
            r_ok = not missing and not extra and count_ok
            rep.add("README_MEMBERS", r_ok, {"declared_count": declared, "actual_member_count": len(actual_set),
                                             "tokens_listed": len(tokens), "missing_from_readme": missing[:12],
                                             "listed_but_absent": extra[:12], "duplicate_tokens": dupes[:12]})
            print(f"{'PASS' if r_ok else 'FAIL'}  README_MEMBERS: declared={declared} actual={len(actual_set)} listed={len(token_set)} | "
                  f"missing={len(missing)} absent={len(extra)}")

    # ---------------- ZIP members extracted and compared ----------------
    tmp = Path(tempfile.mkdtemp(prefix="fp_verify_"))
    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        extracted = sorted([p for p in tmp.rglob("*") if p.is_file()])
        # strip a common top-level folder inside the zip, if present
        rels = [p.relative_to(tmp).as_posix() for p in extracted]
        zip_root = tmp
        if rels:
            first = rels[0].split("/")[0]
            prefix = first + "/"
            if "/" in rels[0] and all(r.startswith(prefix) for r in rels) and len({r.split("/")[0] for r in rels}) == 1:
                # only strip if no member lives at the root
                if all("/" in r for r in rels):
                    zip_root = tmp / first
                    rels = [r[len(prefix):] for r in rels]
        zip_members = set(rels)
        actual_set = set(member_files)
        only_zip = sorted(zip_members - actual_set)
        only_disk = sorted(actual_set - zip_members)
        mismatch = []
        for p in extracted:
            rel = p.relative_to(zip_root).as_posix()
            if rel not in member_files:
                continue
            src = member_files[rel]
            if sha256(p) != sha256(src):
                mismatch.append(rel)
            if manifest.get(rel) and sha256(p) != manifest[rel]:
                if rel not in mismatch:
                    mismatch.append(rel)
        z_ok = not only_zip and not only_disk and not mismatch
        rep.add("ZIP_MEMBERS", z_ok, {"extracted": len(extracted), "zip_only": only_zip[:10], "disk_only": only_disk[:10],
                                      "extracted_hash_mismatch": mismatch[:10], "stripped_top_folder": zip_root != tmp})
        print(f"{'PASS' if z_ok else 'FAIL'}  ZIP_MEMBERS: extracted={len(extracted)} | zip_only={len(only_zip)} disk_only={len(only_disk)} hash_mismatch={len(mismatch)}")

        # ---------------- IMAGES ----------------
        img_files = [p for p in extracted if p.suffix.lower() in IMAGE_SUFFIXES]
        if Image is None:
            rep.add("IMAGES", False, {"error": "Pillow not installed; cannot verify images"})
            print("FAIL  IMAGES: Pillow not installed")
        else:
            img_bad = []
            for p in img_files:
                try:
                    with Image.open(p) as im:
                        im.verify()
                    with Image.open(p) as im2:
                        im2.load()
                        if im2.size[0] <= 0 or im2.size[1] <= 0:
                            img_bad.append((p.relative_to(zip_root).as_posix(), "zero size"))
                except Exception as exc:
                    img_bad.append((p.relative_to(zip_root).as_posix(), str(exc)[:120]))
            rep.add("IMAGES", not img_bad, {"images_checked": len(img_files), "bad": img_bad[:10]})
            print(f"{'PASS' if not img_bad else 'FAIL'}  IMAGES: {len(img_files)} images checked | bad={len(img_bad)}")
    finally:
        # best-effort cleanup of the temp extraction
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    out = rep.result()
    for k in rep.order:
        c = rep.checks[k]
        if not c["pass"]:
            print(f"  FAILED {k}: {json.dumps(c['details'], ensure_ascii=False)[:500]}")
    return finish(out, args.json)


def finish(out, json_path):
    if json_path:
        jp = Path(json_path)
        if not jp.is_absolute():
            jp = Path.cwd() / jp
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
        print("report:", jp)
    print("VERIFY:", "PASS" if out["pass"] else "FAIL")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
