#!/usr/bin/env python3
"""Compile a draft research note written with [[source-key]] citation markers.

Reads a draft whose citations are `[[source-key]]` markers, a JSON source
registry keyed by those source keys (see assets/sources-registry.example.json),
and an Evidence ledger table whose Source(s) column uses the same markers.
Writes the final note with sequential `[n]` citations and the numbered Sources
list (replacing `<!-- SOURCES_LIST -->`), plus sources.jsonl and claims.jsonl
in the workspace directory when `--workspace` is given.

It pre-checks labels, source tags, dates, confidence values, 25-word limits and
citation markers before validate_research.py. On any error it prints the
errors and exits 1 without writing anything.

Usage:
  python build_ledgers.py DRAFT OUT --registry REGISTRY [--workspace DIR]
                           [--accessed YYYY-MM-DD]

Registry formats: a JSON object keyed by source key; a JSON list of objects
with a "key" field; or JSONL objects with a "key" field. Each entry needs
title, publisher, url, date and source_tag; optional fields: accessed,
language, original_checked, translation_chain, notes.

Exit codes: 0 = built (warnings allowed), 1 = content errors (nothing written),
2 = usage/read error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

TYPES = {"verified", "inference", "unconfirmed"}
CONFIDENCES = {"High", "Medium", "Low"}
CONFIDENCE_PREFIX_RE = re.compile(r"^(High|Medium|Low)(?=$|[\s(\-,/;:])", re.I)
SOURCE_TAGS = {"official", "independent", "academic", "data", "community", "video"}
TAG_SPLIT = re.compile(r"\s*(?:\+|/|,|&|\band\b)\s*", re.I)
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
FULL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MARKER_RE = re.compile(r"\[\[([A-Za-z0-9][A-Za-z0-9_.\-]*)\]\]")
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")
QUOTE_RE = re.compile(r"[\"“]([^\"”\n]{1,300})[\"”]")
SOURCES_PLACEHOLDER = "<!-- SOURCES_LIST -->"
SOURCES_HEADING_RE = re.compile(r"^##\s+Sources\s*$", re.M | re.I)
LEDGER_HEADING_RE = re.compile(r"^##\s+Evidence ledger\s*$", re.M | re.I)
TABLE_SEPARATOR_RE = re.compile(r":?-{2,}:?")
LEDGER_COLUMNS = ("id", "claim", "type", "source tag", "source(s)", "support", "confidence", "caveat")


def words(text: str) -> int:
    return len(re.findall(r"\S+", text))


def clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalise_confidence(value: Any, label: str, warnings: list[str]) -> str:
    """Return a canonical confidence level; accept a qualified prefix with a warning."""
    raw = str(value or "").strip()
    if raw in CONFIDENCES:
        return raw
    m = CONFIDENCE_PREFIX_RE.match(raw)
    if m:
        canon = m.group(1).capitalize()
        warnings.append(f"{label}: confidence {raw!r} normalised to {canon!r}")
        return canon
    return raw


def validate_tag(value: str, label: str, errors: list[str]) -> None:
    tokens = [t for t in TAG_SPLIT.split(value or "") if t]
    if not tokens:
        errors.append(f"{label}: source tag is empty")
    for token in tokens:
        if token.lower() not in SOURCE_TAGS:
            errors.append(f"{label}: source tag {token!r} is not allowed")


def load_registry(path: Path, errors: list[str]) -> dict[str, dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        errors.append(f"could not read registry {path}: {exc}")
        return {}
    entries: list[tuple[Any, dict[str, Any]]] = []
    try:
        if path.suffix.lower() == ".jsonl":
            for i, line in enumerate(text.splitlines(), 1):
                if not line.strip():
                    continue
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    errors.append(f"registry line {i} is not a JSON object")
                    continue
                entries.append((obj.get("key"), obj))
        else:
            data = json.loads(text)
            if isinstance(data, dict):
                for key, value in data.items():
                    if not isinstance(value, dict):
                        errors.append(f"registry entry {key!r} must be a JSON object")
                        continue
                    entries.append((str(key), value))
            elif isinstance(data, list):
                for i, obj in enumerate(data, 1):
                    if not isinstance(obj, dict):
                        errors.append(f"registry item {i} must be a JSON object")
                        continue
                    entries.append((obj.get("key"), obj))
            else:
                errors.append("registry JSON must be an object keyed by source key, a list, or JSONL")
                return {}
    except json.JSONDecodeError as exc:
        errors.append(f"registry is not valid JSON: {exc}")
        return {}
    registry: dict[str, dict[str, Any]] = {}
    for key, obj in entries:
        if not isinstance(key, str) or not KEY_RE.match(key):
            errors.append(f"registry entry has an invalid or missing key: {key!r}")
            continue
        if key in registry:
            errors.append(f"registry has duplicate key {key!r}")
            continue
        registry[key] = {k: v for k, v in obj.items() if k != "key"}
    return registry


def resolve_accessed(src: dict[str, Any], default: str) -> str:
    value = src.get("accessed")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return default


def validate_registry(
    registry: dict[str, dict[str, Any]], accessed_default: str, errors: list[str]
) -> None:
    for key, src in registry.items():
        label = f"registry[{key!r}]"
        for field in ("title", "publisher", "url", "date", "source_tag"):
            value = src.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{label}: missing or empty {field}")
        url = src.get("url")
        if isinstance(url, str) and url.strip() and not re.search(r"https?://|[/\\]", url):
            errors.append(f"{label}: url must be a URL or file path")
        date = src.get("date")
        if isinstance(date, str) and date.strip():
            low = date.strip().lower()
            if not (DATE_RE.search(date) or low.startswith("undated") or low.startswith("n.d.")):
                errors.append(
                    f"{label}: date must include YYYY-MM-DD or start with 'undated'/'n.d.'"
                )
        tag = src.get("source_tag")
        if isinstance(tag, str) and tag.strip():
            validate_tag(tag, label, errors)
        accessed = resolve_accessed(src, accessed_default)
        if not FULL_DATE_RE.fullmatch(accessed):
            errors.append(f"{label}: accessed must be YYYY-MM-DD; got {accessed!r}")


def document_section(text: str, heading_re: re.Pattern[str]) -> str | None:
    match = heading_re.search(text)
    if not match:
        return None
    rest = text[match.end():]
    nxt = re.search(r"^##\s+", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def collect_keys(draft: str, registry: dict[str, dict[str, Any]], errors: list[str]) -> list[str]:
    key_order: list[str] = []
    unknown: list[str] = []
    for match in MARKER_RE.finditer(draft):
        key = match.group(1)
        if key not in registry:
            if key not in unknown:
                unknown.append(key)
                errors.append(f"draft cites [[{key}]] but that key is not in the registry")
            continue
        if key not in key_order:
            key_order.append(key)
    return key_order


def build_sources_block(
    key_order: list[str],
    registry: dict[str, dict[str, Any]],
    accessed_default: str,
) -> str:
    lines: list[str] = []
    for n, key in enumerate(key_order, 1):
        src = registry[key]
        title = clean_ws(str(src.get("title", "")))
        publisher = clean_ws(str(src.get("publisher", "")))
        url = str(src.get("url", "")).strip()
        date = clean_ws(str(src.get("date", "")))
        accessed = resolve_accessed(src, accessed_default)
        tag = clean_ws(str(src.get("source_tag", "")))
        notes = clean_ws(str(src.get("notes", "") or ""))
        lines.append(f"{n}. {title} — {publisher} — {url} — {date} — accessed {accessed}")
        detail = f"   - {tag} ({key})"
        if notes:
            detail += f"; {notes}"
        lines.append(detail)
    return "\n".join(lines)


def build_source_rows(
    key_order: list[str],
    registry: dict[str, dict[str, Any]],
    accessed_default: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for n, key in enumerate(key_order, 1):
        src = registry[key]
        row: dict[str, Any] = {
            "id": f"S{n}",
            "title": clean_ws(str(src.get("title", ""))),
            "url": str(src.get("url", "")).strip(),
            "publisher": clean_ws(str(src.get("publisher", ""))),
            "date": clean_ws(str(src.get("date", ""))),
            "accessed": resolve_accessed(src, accessed_default),
            "source_tag": clean_ws(str(src.get("source_tag", ""))),
        }
        for optional in ("language", "original_checked", "translation_chain", "notes"):
            value = src.get(optional)
            if value is None or value == "":
                continue
            row[optional] = value if optional == "original_checked" else clean_ws(str(value))
        rows.append(row)
    return rows


def parse_ledger(
    draft: str,
    keymap: dict[str, int],
    errors: list[str],
    warnings: list[str],
) -> list[dict[str, Any]]:
    section = document_section(draft, LEDGER_HEADING_RE)
    if section is None:
        errors.append("draft is missing '## Evidence ledger' section")
        return []
    table_lines = [line for line in section.splitlines() if line.strip().startswith("|")]
    if len(table_lines) < 2:
        errors.append("Evidence ledger has no Markdown table")
        return []
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in table_lines]
    header = [c.lower() for c in rows[0]]
    for required in LEDGER_COLUMNS:
        if not any(required in h for h in header):
            errors.append(f"evidence ledger header is missing a '{required}' column")
            return []

    def col(row: list[str], key: str) -> str:
        for i, h in enumerate(header):
            if key in h:
                return row[i] if i < len(row) else ""
        return ""

    claims: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in rows[1:]:
        if all(TABLE_SEPARATOR_RE.fullmatch(c or "-") for c in row):
            continue
        if len(row) != len(header):
            errors.append(
                f"evidence ledger row has {len(row)} cells; header has {len(header)}: {row[:1]}"
            )
            continue
        cid = col(row, "id")
        label = cid if re.fullmatch(r"C\d+", cid) else "ledger row"
        if not re.fullmatch(r"C\d+", cid):
            errors.append(f"evidence ledger row id must be C<n>; got {cid!r}")
        elif cid in seen:
            errors.append(f"duplicate evidence ledger id {cid}")
        else:
            seen.add(cid)
        claim = col(row, "claim")
        if not claim or len(claim) < 4:
            errors.append(f"{label}: claim cell is empty")
        ctype = col(row, "type").lower()
        if ctype not in TYPES:
            errors.append(f"{label}: type {ctype!r} is not one of {sorted(TYPES)}")
        tag = col(row, "source tag")
        validate_tag(tag, label, errors)
        keys = MARKER_RE.findall(col(row, "source(s)"))
        if not keys:
            errors.append(f"{label}: Source(s) column needs [[source-key]] markers")
        source_ids: list[str] = []
        for key in keys:
            if key not in keymap:
                errors.append(f"{label}: source key [[{key}]] is not in the registry")
                continue
            sid = f"S{keymap[key]}"
            if sid not in source_ids:
                source_ids.append(sid)
        if ctype == "verified" and not source_ids:
            errors.append(f"{label}: verified claim has no resolved source reference")
        support = col(row, "support")
        if not support or support in {"-", "—", "–", "N/A", "n/a"}:
            errors.append(f"{label}: support/locator cell is empty")
            support = ""
        quotes = QUOTE_RE.findall(support)
        for quote in quotes:
            if words(quote) > 25:
                errors.append(f"{label}: quoted support excerpt is {words(quote)} words (max 25)")
        valid_quotes = [q.strip() for q in quotes if words(q) <= 25 and q.strip()]
        excerpt = ""
        if valid_quotes:
            joined = " / ".join(valid_quotes)
            excerpt = joined if words(joined) <= 25 else max(valid_quotes, key=words)
        if not excerpt and support:
            locator_text = clean_ws(MARKER_RE.sub("", support))
            excerpt = "locator: " + " ".join(locator_text.split()[:22])
        confidence_raw = col(row, "confidence")
        confidence = normalise_confidence(confidence_raw, label, warnings)
        if confidence not in CONFIDENCES:
            errors.append(f"{label}: confidence {confidence_raw!r} is not High/Medium/Low")
        caveat_cell = col(row, "caveat")
        if not caveat_cell:
            errors.append(f"{label}: caveat cell is empty (use — if none)")
        caveat = "" if caveat_cell in {"—", "-", "–", "none", "None"} else caveat_cell
        claims.append(
            {
                "id": cid,
                "claim": claim,
                "type": ctype,
                "source_tag": tag,
                "source_ids": source_ids,
                "locator": support,
                "support_excerpt": excerpt,
                "confidence": confidence,
                "caveat": caveat,
            }
        )
    if not claims:
        errors.append("evidence ledger table has no claim rows")
    return claims


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    parser = argparse.ArgumentParser(
        description=(
            "Compile a [[source-key]] research draft into the final note with numbered [n] "
            "citations and workspace sources.jsonl/claims.jsonl ledgers."
        ),
        epilog="Exit codes: 0 built (warnings allowed), 1 content errors (nothing written), 2 usage/read error.",
    )
    parser.add_argument("draft", help="Draft Markdown file with [[source-key]] markers")
    parser.add_argument("out", help="Final note path to write")
    parser.add_argument("--registry", required=True, help="Source registry JSON/JSONL file")
    parser.add_argument("--workspace", help="Run workspace directory for sources.jsonl and claims.jsonl")
    parser.add_argument(
        "--accessed",
        help="Default accessed date YYYY-MM-DD for entries without one (default: today)",
    )
    args = parser.parse_args(argv)
    draft_path = Path(args.draft)
    registry_path = Path(args.registry)
    if not draft_path.is_file():
        print(f"ERROR: draft not found: {draft_path}", file=sys.stderr)
        return 2
    if not registry_path.is_file():
        print(f"ERROR: registry not found: {registry_path}", file=sys.stderr)
        return 2
    if args.accessed and not FULL_DATE_RE.fullmatch(args.accessed):
        parser.error("--accessed must be YYYY-MM-DD")
    accessed_default = args.accessed or dt.date.today().isoformat()

    errors: list[str] = []
    warnings: list[str] = []
    registry = load_registry(registry_path, errors)
    validate_registry(registry, accessed_default, errors)
    try:
        draft = draft_path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        print(f"ERROR: could not read draft {draft_path}: {exc}", file=sys.stderr)
        return 2

    key_order = collect_keys(draft, registry, errors)
    if not key_order:
        errors.append("draft has no [[source-key]] citation markers")
    unused = [key for key in registry if key not in key_order]
    if unused:
        warnings.append("registry entries never cited: " + ", ".join(unused))
    if not SOURCES_HEADING_RE.search(draft):
        errors.append("draft is missing '## Sources' heading")
    if SOURCES_PLACEHOLDER not in draft:
        errors.append(f"draft is missing the {SOURCES_PLACEHOLDER} placeholder")
    keymap = {key: n for n, key in enumerate(key_order, 1)}
    compiled = MARKER_RE.sub(
        lambda m: f"[{keymap[m.group(1)]}]" if m.group(1) in keymap else m.group(0), draft
    )
    leftover = MARKER_RE.search(compiled)
    if leftover:
        errors.append(f"unresolved citation marker {leftover.group(0)}")
    if SOURCES_PLACEHOLDER in compiled:
        compiled = compiled.replace(
            SOURCES_PLACEHOLDER,
            build_sources_block(key_order, registry, accessed_default),
        )
    claims = parse_ledger(draft, keymap, errors, warnings)
    source_rows = build_source_rows(key_order, registry, accessed_default)

    for warning in warnings:
        print(f"WARN: {warning}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"RESULT: FAIL — {len(errors)} error(s); nothing written", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(compiled, encoding="utf-8", newline="\n")
    if args.workspace:
        workspace = Path(args.workspace)
        write_jsonl(workspace / "sources.jsonl", source_rows)
        write_jsonl(workspace / "claims.jsonl", claims)
    print(
        f"wrote {out_path} | sources: {len(source_rows)} | claims: {len(claims)}"
        + (f" | ledgers: {Path(args.workspace)}" if args.workspace else "")
    )
    print(
        "next: python scripts/validate_research.py "
        f"{out_path}"
        + (f" && python scripts/validate_research.py --run {args.workspace}" if args.workspace else "")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
