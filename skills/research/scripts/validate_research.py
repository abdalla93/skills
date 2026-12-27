#!/usr/bin/env python3
"""Validate a saved research output or a research run workspace.

Checks the mechanical parts of the output contract: required headings and
metadata, short-answer word limit, source list and citation resolution
(HTTP(S), file:// URIs, local paths including .db), evidence-ledger labels and
source IDs, method-note counts, unresolved template placeholders, drafting
artifacts, plan/memo structure, the skill-research prior-art note (table
URLs/licenses, draft SKILL.md frontmatter, tool-gap section), and the
structured workspace manifest (including skill_version and the max budget
record), ledgers and claim/source tag consistency. FILE --run DIR also
cross-checks the note's Method/Sources against run.json.
Qualified confidence prefixes such as "High (exclusion)" are accepted with a
warning after normalisation. It does NOT verify that a source supports a
claim. A green result is not a truth check — keep the claim-support audit and
human spot-check.

Usage:
  python validate_research.py FILE [--kind auto|note|plan|memo|research-plan|skill-research]
                                   [--run DIR] [--json] [--check-links]
  python validate_research.py --run DIR [--json]

Passing --run DIR with FILE validates the workspace and cross-checks the note's
Method line and Sources count against run.json (grilling, forks, audit, counts).
Exit codes: 0 = pass (warnings allowed), 1 = errors found, 2 = usage/read/parse error.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TIERS = ("quick", "light", "standard", "deep", "deeper", "max")
TYPES = {"verified", "inference", "unconfirmed"}
CONFIDENCES = {"High", "Medium", "Low"}
CONFIDENCE_PREFIX_RE = re.compile(r"^(High|Medium|Low)(?=$|[\s(\-,/;:])", re.I)
SOURCE_TAGS = {"official", "independent", "academic", "data", "community", "video"}
SOURCE_OUTCOMES = (
    "ok",
    "no-results",
    "partial",
    "rate-limited",
    "auth-failed",
    "unreachable",
    "timeout",
    "schema-drift",
    "skipped-unconfigured",
    "error",
)
SOURCE_OUTCOME_LIST = "/".join(SOURCE_OUTCOMES)
TAG_SPLIT = re.compile(r"\s*(?:\+|/|,|&|\band\b)\s*", re.I)
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
URL_RE = re.compile(r"https?://[^\s<>)\]]+")
FILE_URI_RE = re.compile(r"file://[^\s<>)\]]+", re.I)
CITATION_RE = re.compile(r"\[(\d+)\]")
PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]+\}\}|\b(?:TODO|TBD|FIXME)\b")
QUOTE_RE = re.compile(r"[\"“]([^\"”\n]{1,300})[\"”]")
LOCAL_PATH_EXT = r"(?:md|markdown|html?|pdf|jsonl?|csv|tsv|xlsx?|py|js|ts|txt|db|sqlite3?)"
LOCAL_REF_RE = re.compile(
    r"`[^`\n]+`"
    rf"|(?:[A-Za-z]:[\\/]|\\\\|/)[^\s`<>()\[\]]*?\.{LOCAL_PATH_EXT}\b"
    rf"|(?:[A-Za-z0-9_.-]+[\\/])+[A-Za-z0-9_.-]+\.{LOCAL_PATH_EXT}\b",
    re.I,
)
LINK_SOURCE_RE = re.compile(
    rf"https?://|file://|`[^`\n]+`|(?:[A-Za-z0-9_.-]+[\\/])+[A-Za-z0-9_.-]+\.{LOCAL_PATH_EXT}\b",
    re.I,
)
SCRATCH_SOURCE_RE = re.compile(r"(?<![A-Za-z0-9_])\.research[\\/]", re.I)
DRAFT_ARTIFACT_RES = (
    (re.compile(r"\bHmm+\b", re.I), "drafting artifact 'Hmm'"),
    (re.compile(r"\?\s+no\b"), "self-correction '? no'"),
    (re.compile(r"\bput in gaps\b", re.I), "note-to-self 'put in Gaps'"),
    (
        re.compile(
            r"\[\s*(?:self[- ]?review|review|check|verify|double[- ]?check|revisit|confirm|"
            r"draft note|maybe|unsure|note to self|needs? (?:checking|citation|work|review|verification|source)|"
            r"to check|to verify)\b[^\]\n]*\]",
            re.I,
        ),
        "self-review bracket",
    ),
    (re.compile(r"\[\s*\?+\s*\]"), "stray question bracket"),
)
AUDIT_PENDING_RE = re.compile(
    r"\b(pending|not[- ]started|to[- ]?do|tbd|todo|planned|not yet|awaiting)\b", re.I
)
AUDIT_OUTCOME_RE = re.compile(
    r"\b(audited|checked|fixed|downgraded|verified|supported|"
    r"complete[d]?|clean|pass(?:ed)?|lead-only|no (?:issues|errors|changes|fixes)|0 fixed)\b",
    re.I,
)


def words(text: str) -> int:
    return len(re.findall(r"\S+", text))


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


def norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_fences_outside(text: str) -> str:
    """Return text with fenced code blocks removed for heading/table parsing."""
    out: list[str] = []
    in_fence = False
    fence = ""
    for line in text.splitlines():
        m = re.match(r"^\s*(```+|~~~+)", line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence = marker
            elif marker.startswith(fence[:3]):
                in_fence = False
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def split_sections(text: str) -> tuple[list[str], dict[str, str]]:
    """Return (all H2 headings in order, heading-lower -> content)."""
    headings: list[str] = []
    contents: dict[str, list[str]] = {}
    current: str | None = None
    in_fence = False
    for line in text.splitlines():
        if re.match(r"^\s*(```+|~~~+)", line):
            in_fence = not in_fence
            if current is not None:
                contents[current].append(line)
            continue
        if not in_fence:
            m = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
            if m:
                current = m.group(1).strip()
                headings.append(current)
                contents.setdefault(current, [])
                continue
        if current is not None:
            contents[current].append(line)
    return headings, {k: "\n".join(v).strip() for k, v in contents.items()}


def section_ci(sections: dict[str, str], name: str) -> str | None:
    for k, v in sections.items():
        if k.lower() == name.lower():
            return v
    return None


def heading_ci(sections: dict[str, str], pattern: str) -> tuple[str, str] | None:
    rx = re.compile(pattern, re.I)
    for k, v in sections.items():
        if rx.search(k):
            return k, v
    return None


def metadata(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    patterns = {
        "question": r"\*\*Question:\*\*\s*([^\n]+)",
        "governing_question": r"\*\*Governing question:\*\*\s*([^\n]+)",
        "as_of": r"\*\*As of:\*\*\s*(\d{4}-\d{2}-\d{2})",
        "depth": r"\*\*Depth:\*\*\s*([A-Za-z]+)",
        "confidence": r"\*\*Confidence:\*\*\s*(High|Medium|Low)",
        "recommendation": r"\*\*Recommendation:\*\*\s*([^\n]+)",
        "goal": r"\*\*(?:Goal / definition of done|Goal):\*\*\s*([^\n]+)",
        "evidence_base": r"\*\*Evidence base:\*\*\s*([^\n]+)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.I if key != "confidence" else 0)
        if m:
            out[key] = m.group(1).strip()
    return out


def find_placeholder_lines(text: str) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    in_fence = False
    for i, line in enumerate(text.splitlines(), 1):
        if re.match(r"^\s*(```+|~~~+)", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = PLACEHOLDER_RE.search(line)
        if m:
            hits.append((i, m.group(0)))
    return hits


def find_draft_artifacts(text: str) -> list[tuple[int, str]]:
    """Find drafting/self-correction artifacts in deliverable prose (outside fences)."""
    hits: list[tuple[int, str]] = []
    in_fence = False
    for i, line in enumerate(text.splitlines(), 1):
        if re.match(r"^\s*(```+|~~~+)", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for rx, label in DRAFT_ARTIFACT_RES:
            if rx.search(line):
                hits.append((i, label))
    return hits


def parse_sources(text: str, sections: dict[str, str], errors: list[str], warnings: list[str]) -> dict[int, str]:
    src = section_ci(sections, "Sources")
    if src is None:
        errors.append("missing required section: ## Sources")
        return {}
    entries: list[tuple[int, list[str]]] = []
    for raw in src.splitlines():
        m = re.match(r"^\s*(\d+)\.\s+(.+)$", raw)
        if m:
            entries.append((int(m.group(1)), [m.group(2)]))
        elif entries and raw.strip() and re.match(r"^\s{2,}\S", raw):
            entries[-1][1].append(raw.strip())
        elif raw.strip() and not re.match(r"^\s*[-*]\s+", raw):
            # Non-indented stray line: ignore but warn
            warnings.append(f"source list has an unnumbered line: {raw.strip()[:80]}")
    if not entries:
        errors.append("## Sources has no numbered entries")
        return {}
    nums = [n for n, _ in entries]
    if nums != list(range(1, len(nums) + 1)):
        errors.append(f"source numbering must be sequential from 1; found {nums}")
    sources: dict[int, str] = {}
    seen_urls: dict[str, int] = {}
    for n, parts in entries:
        entry = norm_space(" ".join(parts))
        sources[n] = entry
        urls = URL_RE.findall(entry)
        file_uris = FILE_URI_RE.findall(entry)
        if not urls and not file_uris and not LOCAL_REF_RE.search(entry):
            errors.append(f"source [{n}] has no URL or local file reference")
        if SCRATCH_SOURCE_RE.search(entry):
            warnings.append(
                f"source [{n}] points into .research/ scratch; copy the evidence into the durable "
                "evidence folder and cite that path"
            )
        if not DATE_RE.search(entry):
            errors.append(f"source [{n}] has no YYYY-MM-DD date or accessed marker")
        if not re.search(r"accessed\s+\d{4}-\d{2}-\d{2}", entry, re.I):
            warnings.append(f"source [{n}] has no 'accessed YYYY-MM-DD' marker")
        plain = COPY_RE.sub("", entry).strip()
        if len(plain) < 12:
            errors.append(f"source [{n}] is missing a title/description")
        if not COPY_RE.search(entry):
            warnings.append(f"source [{n}] is missing a publisher/author/channel")
        for u in urls + file_uris:
            u_key = u.rstrip(".,;")
            if u_key in seen_urls:
                warnings.append(f"source [{n}] repeats URL from source [{seen_urls[u_key]}]")
            else:
                seen_urls[u_key] = n
    return sources


COPY_RE = re.compile(r"\s+[—–-]\s+")


def check_citations(body: str, sources: dict[int, str], errors: list[str], warnings: list[str]) -> int:
    cited = {int(x) for x in CITATION_RE.findall(body)}
    maxn = max(sources) if sources else 0
    for n in sorted(cited):
        if n < 1 or n > maxn or n not in sources:
            errors.append(f"inline citation [{n}] does not resolve to a numbered source")
    for n in sorted(sources):
        if n not in cited:
            errors.append(f"source [{n}] is listed but never cited in the body")
    if not cited and sources:
        errors.append("no inline citations [n] found in the body")
    return len(cited)


def validate_ledger(text: str, sources: dict[int, str], errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    raw = heading_ci(sections, r"^evidence ledger$")
    if raw is None:
        return {"present": False, "rows": 0}
    content = raw[1]
    table_lines = [l for l in content.splitlines() if l.strip().startswith("|")]
    if len(table_lines) < 2:
        errors.append("## Evidence ledger has no Markdown table")
        return {"present": True, "rows": 0}
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table_lines]
    header = [c.lower() for c in rows[0]]
    required = ["id", "claim", "type", "source tag", "source(s)", "support", "confidence", "caveat"]
    for req in required:
        if not any(req in h for h in header):
            errors.append(f"evidence ledger header is missing a '{req}' column")
    body_rows = []
    for r in rows[1:]:
        if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r):
            continue
        body_rows.append(r)
    if not body_rows:
        errors.append("evidence ledger table has no claim rows")
        return {"present": True, "rows": 0}

    def col(row: list[str], key: str) -> str:
        for i, h in enumerate(header):
            if key in h:
                return row[i] if i < len(row) else ""
        return ""

    seen: set[str] = set()
    for row in body_rows:
        if len(row) != len(header):
            errors.append(f"evidence ledger row has {len(row)} cells; header has {len(header)}: {row[:1]}")
            continue
        cid = col(row, "id")
        if not re.fullmatch(r"C\d+", cid):
            errors.append(f"evidence ledger row id must be C<n>; got {cid!r}")
        elif cid in seen:
            errors.append(f"duplicate evidence ledger id {cid}")
        else:
            seen.add(cid)
        claim = col(row, "claim")
        if not claim or len(claim) < 4:
            errors.append(f"{cid or 'row'}: claim cell is empty")
        ctype = col(row, "type").lower()
        if ctype not in TYPES:
            errors.append(f"{cid or 'row'}: type {ctype!r} is not one of {sorted(TYPES)}")
        tag = col(row, "source tag")
        tokens = [t for t in TAG_SPLIT.split(tag) if t]
        if not tokens:
            errors.append(f"{cid or 'row'}: source tag is empty")
        for t in tokens:
            if t.lower() not in SOURCE_TAGS:
                errors.append(f"{cid or 'row'}: source tag {t!r} is not allowed")
        refs = [int(x) for x in CITATION_RE.findall(col(row, "source(s)"))]
        if ctype == "verified" and not refs:
            errors.append(f"{cid or 'row'}: verified claim has no source reference")
        if not refs and ctype != "verified":
            warnings.append(f"{cid or 'row'}: {ctype or 'row'} claim has no source reference")
        for n in refs:
            if n not in sources:
                errors.append(f"{cid or 'row'}: source reference [{n}] does not resolve")
        support = col(row, "support")
        if not support or support in {"-", "—", "–", "N/A", "n/a"}:
            errors.append(f"{cid or 'row'}: support/locator cell is empty")
        for q in QUOTE_RE.findall(support):
            if words(q) > 25:
                errors.append(f"{cid or 'row'}: quoted support excerpt is {words(q)} words (max 25)")
        conf_raw = col(row, "confidence")
        conf = normalise_confidence(conf_raw, cid or "row", warnings)
        if conf not in CONFIDENCES:
            errors.append(f"{cid or 'row'}: confidence {conf_raw!r} is not High/Medium/Low")
        caveat = col(row, "caveat")
        if not caveat:
            errors.append(f"{cid or 'row'}: caveat cell is empty (use — if none)")
    return {"present": True, "rows": len(body_rows)}


def validate_method(text: str, depth: str | None, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sec = section_ci(split_sections(text)[1], "Method")
    required = depth in {"deeper", "max"}
    if sec is None:
        if required:
            errors.append("missing required section: ## Method (mandatory for deeper/max)")
        elif depth == "deep":
            warnings.append("deep note has no ## Method section (recommended: method/counts line)")
        return {"present": False}
    info: dict[str, Any] = {"present": True}
    if not re.search(r"Depth:\s*(quick|light|standard|deep|deeper|max)\b", sec, re.I):
        (errors if required else warnings).append("method note missing 'Depth: <tier>'")
    else:
        m = re.search(r"Depth:\s*(quick|light|standard|deep|deeper|max)\b", sec, re.I)
        if m and depth and m.group(1).lower() != depth:
            errors.append(f"method note depth {m.group(1)!r} does not match header depth {depth!r}")
    if required:
        checks = {
            "subagents": r"\b(?:\d+|no|zero)\s+subagents?\b|subagents\s*:\s*\d+",
            "waves": r"\b(?:\d+|no|zero)\s+waves?\b|waves\s*:\s*\d+",
            "searches": r"\b\d[\d,]*\s+searches?\b|searches\s*:\s*\d",
            "sources opened": r"\b\d[\d,]*\s+sources?\s+opened\b|sources\s+opened\s*:\s*\d",
        }
        for label, pat in checks.items():
            if not re.search(pat, sec, re.I):
                errors.append(f"method note is missing {label} count")
        if not re.search(r"\bcited\b", sec, re.I):
            warnings.append("method note has no 'sources cited' count")
        if not re.search(r"Lanes?\s*:", sec, re.I):
            errors.append("method note is missing 'Lanes:' line (covered/skipped lanes)")
        if not re.search(r"Source outcomes?\s*:", sec, re.I):
            errors.append("method note is missing 'Source outcomes:' line (per-source outcomes)")
        if not re.search(r"Audit\s*:", sec, re.I):
            errors.append("method note is missing 'Audit:' line")
        if not re.search(r"Sufficiency\s*:", sec, re.I):
            errors.append("method note is missing 'Sufficiency:' line")
        else:
            suf = sec[re.search(r"Sufficiency\s*:", sec, re.I).start():]  # type: ignore[union-attr]
            for part in ("searches:", "sources opened:", "full reads:", "gaps:"):
                if part not in suf.lower():
                    errors.append(f"sufficiency line is missing '{part}'")
        m = re.search(r"(?:^|\n)\s*[-*]?\s*Depth:[^·\n]*·\s*(\d+)\s+subagents?", sec, re.I)
        if m:
            info["subagents"] = int(m.group(1))
    return info


def detect_kind(text: str) -> str:
    clean = strip_fences_outside(text)
    first = next((l.strip() for l in clean.splitlines() if l.strip()), "")
    if re.match(r"^#\s+Decision\s*:", first, re.I):
        return "memo"
    if re.match(r"^#\s+Research plan\s*:", first, re.I):
        return "research-plan"
    if re.match(r"^#\s+Plan\s*:", first, re.I):
        return "plan"
    if re.match(r"^#\s+Prior art for\b", first, re.I):
        return "skill-research"
    if re.search(r"^##\s+Sub-questions and areas\s*$", clean, re.M | re.I):
        return "research-plan"
    if re.search(r"^##\s+Similar skills \(prior art\)\s*$", clean, re.M | re.I):
        return "skill-research"
    return "note"


def validate_note(text: str, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    meta = metadata(text)
    stats: dict[str, Any] = {}
    for key, msg in (
        ("question", "metadata missing **Question:**"),
        ("as_of", "metadata missing **As of:** YYYY-MM-DD"),
        ("depth", "metadata missing **Depth:** <tier>"),
        ("confidence", "metadata missing **Confidence:** High/Medium/Low"),
    ):
        if key not in meta:
            errors.append(msg)
    depth = meta.get("depth", "").lower()
    if depth and depth not in TIERS:
        errors.append(f"depth {depth!r} is not one of {', '.join(TIERS)}")
    for required in ("Short answer", "Findings", "Conflicts and uncertainties", "Gaps and access limits", "Sources"):
        if section_ci(sections, required) is None:
            errors.append(f"missing required section: ## {required}")
    if section_ci(sections, "What it means") is None:
        warnings.append("note has no ## What it means section (omit only for purely factual notes)")
    short = section_ci(sections, "Short answer")
    if short is not None:
        short_words = words(short)
        stats["short_answer_words"] = short_words
        if short_words > 150:
            errors.append(f"## Short answer is {short_words} words; limit is 150")
        if short_words < 8:
            errors.append("## Short answer is too short to stand alone")
        if re.search(r"see (below|above)|details below", short, re.I):
            errors.append("## Short answer refers to other sections instead of standing alone")
    if section_ci(sections, "Sources") is not None:
        source_chunk = section_ci(sections, "Sources") or ""
        body = text[: text.find("## Sources")] if "## Sources" in text else text
        sources = parse_sources(text, sections, errors, warnings)
        stats["sources"] = len(sources)
        check_citations(body, sources, errors, warnings)
        led = validate_ledger(text, sources, errors, warnings)
        stats.update({"ledger_present": led["present"], "ledger_rows": led.get("rows", 0)})
        if depth in {"deep", "deeper", "max"} and not led["present"]:
            errors.append("evidence ledger (## Evidence ledger) is required for deep/deeper/max notes")
        if depth in {"deep", "deeper", "max"} and led.get("rows", 0) == 0:
            errors.append("deep/deeper/max notes need at least one evidence-ledger row")
        stats["method"] = validate_method(text, depth, errors, warnings)
    return stats


def validate_plan(text: str, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    meta = metadata(text)
    if "goal" not in meta:
        errors.append("plan metadata missing **Goal / definition of done:**")
    if "as_of" not in meta:
        errors.append("plan metadata missing **As of:** YYYY-MM-DD")
    if "evidence_base" not in meta:
        errors.append("plan metadata missing **Evidence base:**")
    for required in ("Assumptions", "Prerequisites", "Steps", "Risks and mitigations", "Open decisions", "Sources"):
        if section_ci(sections, required) is None:
            errors.append(f"plan is missing required section: ## {required}")
    if section_ci(sections, "Sources") is not None:
        # Plans may cite fewer sources; validate list and citations.
        source_chunk = section_ci(sections, "Sources") or ""
        if re.search(r"^\s*\d+\.\s+", source_chunk, re.M):
            sources = parse_sources(text, sections, errors, warnings)
            body = text[: text.find("## Sources")] if "## Sources" in text else text
            check_citations(body, sources, errors, warnings)
        elif not re.search(r"https?://|`", source_chunk):
            errors.append("## Sources has no numbered sources or links")
    steps = section_ci(sections, "Steps")
    if steps is not None:
        starts = list(re.finditer(r"(?m)^\s*(\d+)\.\s+", steps))
        if not starts:
            errors.append("## Steps has no numbered steps")
        for i, m in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(steps)
            block = steps[m.start():end]
            label = f"step {m.group(1)}"
            for part in ("Why", "Inputs", "Output", "Done when"):
                if not re.search(rf"\b{part}\s*:", block, re.I):
                    errors.append(f"{label} is missing '{part}:'")
        warnings.append("plan checked for step fields; confirm each 'Done when' is observable")
    return {"steps": len(re.findall(r"(?m)^\s*\d+\.\s+", steps or ""))}


def validate_memo(text: str, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    meta = metadata(text)
    if "recommendation" not in meta:
        errors.append("decision memo missing **Recommendation:**")
    if "as_of" not in meta:
        errors.append("decision memo missing **As of:** YYYY-MM-DD")
    if "recommendation" in meta and not re.search(r"Confidence[:,]?\s*(High|Medium|Low)", meta["recommendation"], re.I):
        m = re.search(r"\*\*Confidence:\*\*\s*(High|Medium|Low)", text)
        if not m:
            warnings.append("decision memo has no confidence labelling on the recommendation")
    for required in ("Criteria", "Why", "Considered and rejected", "Open questions", "Sources"):
        if section_ci(sections, required) is None:
            errors.append(f"decision memo is missing required section: ## {required}")
    choose = heading_ci(sections, r"^Choose\b.*\binstead if\b")
    if choose is None:
        errors.append("decision memo is missing a '## Choose <other option> instead if' section")
    change = heading_ci(sections, r"^What would change (this|the) recommendation\b")
    if change is None:
        errors.append("decision memo is missing a '## What would change this recommendation' section")
    crit = section_ci(sections, "Criteria")
    if crit is not None:
        table = [l for l in crit.splitlines() if l.strip().startswith("|")]
        data = [l for l in table if not re.fullmatch(r"[\s|:-]+", l)]
        if len(data) < 4:  # header + 3 criteria rows
            errors.append("criteria table needs at least 3 criteria rows plus its header")
    if section_ci(sections, "Sources") is not None:
        source_chunk = section_ci(sections, "Sources") or ""
        if re.search(r"^\s*\d+\.\s+", source_chunk, re.M):
            sources = parse_sources(text, sections, errors, warnings)
            body = text[: text.find("## Sources")] if "## Sources" in text else text
            check_citations(body, sources, errors, warnings)
        else:
            errors.append("## Sources has no numbered entries")
    return {}


def validate_research_plan(text: str, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    meta = metadata(text)
    if "governing_question" not in meta:
        errors.append("research plan missing **Governing question:**")
    if "as_of" not in meta:
        errors.append("research plan missing **As of:** YYYY-MM-DD")
    for required in ("Sub-questions and areas", "Sources and tools", "Method", "Deliverable", "Stop conditions", "Risks to the plan"):
        if section_ci(sections, required) is None:
            errors.append(f"research plan is missing required section: ## {required}")
    return {}


def validate_skill_research(text: str, errors: list[str], warnings: list[str]) -> dict[str, Any]:
    sections = split_sections(text)[1]
    stats: dict[str, Any] = {}
    if not re.search(r"\*\*(?:Research date / access date|As of):\*\*\s*\d{4}-\d{2}-\d{2}", text, re.I):
        errors.append("skill research note missing **Research date / access date:** YYYY-MM-DD")
    for label in ("Scope", "Method", "Limits"):
        if not re.search(rf"\*\*{label}[.:]?\*\*", text, re.I):
            errors.append(f"skill research note missing **{label}.** header line")
    required = (
        ("Summary", r"^(?:\d+\.\s*)?Summary\b"),
        ("Research setup", r"^(?:\d+\.\s*)?Research setup\b"),
        ("Findings by sub-question", r"^(?:\d+\.\s*)?Findings by sub-question\b"),
        ("Similar skills (prior art)", r"^(?:\d+\.\s*)?Similar skills\b"),
        ("Conflicts and uncertainties", r"^(?:\d+\.\s*)?Conflicts and uncertainties\b"),
        ("Gaps", r"^(?:\d+\.\s*)?Gaps\b"),
        ("Tool gaps and MCP suggestions", r"^(?:\d+\.\s*)?Tool gaps\b"),
        ("Draft skill", r"^(?:\d+\.\s*)?Draft skill\b"),
        ("Next steps", r"^(?:\d+\.\s*)?Next steps\b"),
    )
    for name, pattern in required:
        hit = heading_ci(sections, pattern)
        if hit is None:
            errors.append(f"skill research note missing required section: ## {name}")
        elif not hit[1].strip():
            errors.append(f"skill research note section ## {name} is empty")

    prior = heading_ci(sections, r"^(?:\d+\.\s*)?Similar skills\b")
    if prior is not None:
        table_lines = [l for l in prior[1].splitlines() if l.strip().startswith("|")]
        if len(table_lines) < 3:
            errors.append("## Similar skills (prior art) needs a Markdown table with a header and at least one candidate row")
        else:
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table_lines]
            header = [c.lower() for c in rows[0]]
            for req in ("name", "url", "license"):
                if not any(req in h for h in header):
                    errors.append(f"prior-art table header is missing a '{req}' column")
            if not any("verdict" in h for h in header):
                warnings.append("prior-art table has no 'verdict' column (adopt as-is / borrow parts / skip)")
            body_rows = []
            for r in rows[1:]:
                if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r):
                    continue
                body_rows.append(r)
            if not body_rows:
                errors.append("prior-art table has no candidate rows")
            stats["prior_art_rows"] = len(body_rows)

            def col(row: list[str], key: str) -> str:
                for i, h in enumerate(header):
                    if key in h:
                        return row[i] if i < len(row) else ""
                return ""

            for i, row in enumerate(body_rows, 1):
                label = f"prior-art row {i}"
                if len(row) != len(header):
                    errors.append(f"{label} has {len(row)} cells; header has {len(header)}")
                    continue
                if not col(row, "name"):
                    errors.append(f"{label}: name cell is empty")
                url_cell = col(row, "url")
                if not url_cell or not LINK_SOURCE_RE.search(url_cell):
                    errors.append(f"{label}: URL cell must hold the opened SKILL.md URL or local path")
                lic = col(row, "license").strip()
                if not lic or lic in {"-", "—", "–", "?", "TBD", "TODO"}:
                    errors.append(f"{label}: license cell is empty (use 'none stated' when unknown)")
                if any("verdict" in h for h in header) and not col(row, "verdict"):
                    errors.append(f"{label}: verdict cell is empty")

    draft = heading_ci(sections, r"^(?:\d+\.\s*)?Draft skill\b")
    if draft is not None:
        blocks = re.findall(r"```(?:markdown|md)?[ \t]*\n(.*?)```", draft[1], re.S | re.I)
        if not blocks:
            errors.append("## Draft skill must contain the draft SKILL.md in a fenced markdown block")
        else:
            block = max(blocks, key=len).strip()
            stats["draft_skill_lines"] = len(block.splitlines())
            fm = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", block, re.S)
            if not fm:
                errors.append("draft SKILL.md is missing YAML frontmatter (--- name/description ---)")
            else:
                front = fm.group(1)
                for field in ("name", "description"):
                    if not re.search(rf"^{field}\s*:\s*\S", front, re.M):
                        errors.append(f"draft SKILL.md frontmatter is missing '{field}:'")
            if stats["draft_skill_lines"] > 520:
                warnings.append(f"draft SKILL.md is {stats['draft_skill_lines']} lines (target under ~500)")
    return stats


def check_links(sources: dict[int, str], errors: list[str], warnings: list[str]) -> None:
    seen: set[str] = set()
    for n, entry in sorted(sources.items()):
        for url in URL_RE.findall(entry):
            url = url.rstrip(".,;")
            if url in seen:
                continue
            seen.add(url)
            try:
                req = urllib.request.Request(
                    url,
                    method="GET",
                    headers={"User-Agent": "research-skill-validator/1.8 (link status only)"},
                )
                with urllib.request.urlopen(req, timeout=12) as resp:
                    status = getattr(resp, "status", None) or resp.getcode()
                    final = resp.geturl()
                if status and status >= 400:
                    errors.append(f"source [{n}] URL returned HTTP {status}: {url}")
                elif final and final.rstrip("/") != url.rstrip("/"):
                    warnings.append(f"source [{n}] redirects: {url} -> {final}")
            except urllib.error.HTTPError as exc:
                errors.append(f"source [{n}] URL returned HTTP {exc.code}: {url}")
            except Exception as exc:  # network failures are warnings for the caller to judge
                warnings.append(f"source [{n}] link check failed ({type(exc).__name__}): {url}")


def validate_file(path: Path, kind: str, do_links: bool) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        text = path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        raise SystemExit(f"could not read {path}: {exc}")
    if not text.strip():
        return ["file is empty"], [], {}
    if kind == "auto":
        kind = detect_kind(text)
    placeholders = find_placeholder_lines(text)
    for line_no, tok in placeholders:
        errors.append(f"line {line_no}: unresolved template placeholder {tok!r}")
    for line_no, label in find_draft_artifacts(text):
        errors.append(f"line {line_no}: {label} in deliverable (remove drafting/self-review note)")
    if kind == "note":
        stats = validate_note(text, errors, warnings)
    elif kind == "plan":
        stats = validate_plan(text, errors, warnings)
    elif kind == "memo":
        stats = validate_memo(text, errors, warnings)
    elif kind == "research-plan":
        stats = validate_research_plan(text, errors, warnings)
    elif kind == "skill-research":
        stats = validate_skill_research(text, errors, warnings)
    else:
        errors.append(f"unknown kind: {kind}")
        stats = {}
    if do_links:
        sections = split_sections(text)[1]
        if section_ci(sections, "Sources") is not None and kind in {"note", "plan", "memo"}:
            src_tmp: list[str] = []
            src_warn: list[str] = []
            sources = parse_sources(text, sections, src_tmp, src_warn)
            if sources:
                check_links(sources, errors, warnings)
    stats["kind"] = kind
    stats["lines"] = len(text.splitlines())
    stats["words"] = words(text)
    return errors, warnings, stats


def parse_jsonl(path: Path, errors: list[str], label: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except Exception as exc:
        errors.append(f"could not read {label}: {exc}")
        return rows
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{label}:{i}: invalid JSON: {exc}")
            continue
        if not isinstance(obj, dict):
            errors.append(f"{label}:{i}: each line must be a JSON object")
            continue
        rows.append(obj)
    return rows


def tag_tokens(value: Any) -> list[str]:
    if isinstance(value, list):
        raw = [str(v) for v in value]
    else:
        raw = TAG_SPLIT.split(str(value or ""))
    return [t.lower() for t in raw if t]


def validate_tags(value: Any, label: str, errors: list[str]) -> None:
    tokens = tag_tokens(value)
    if not tokens:
        errors.append(f"{label}: source_tag is empty")
    for t in tokens:
        if t not in SOURCE_TAGS:
            errors.append(f"{label}: source_tag {t!r} is not allowed")


def validate_run(run_dir: Path) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {"kind": "run"}
    if not run_dir.is_dir():
        return [f"run directory not found: {run_dir}"], [], stats
    manifest_path = run_dir / "run.json"
    if not manifest_path.exists():
        return ["run workspace is missing run.json"], [], stats
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return [f"run.json is not valid JSON: {exc}"], [], stats
    if not isinstance(manifest, dict):
        return ["run.json must be a JSON object"], [], stats
    for key in ("contract", "status", "waves", "counts", "audit"):
        if key not in manifest:
            errors.append(f"run.json missing required key: {key}")
    skill_version = manifest.get("skill_version")
    if not isinstance(skill_version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", skill_version):
        errors.append("run.json skill_version must be a semantic version such as '1.10.0'")
    status = manifest.get("status")
    if status not in {"in-progress", "paused", "complete", "blocked"}:
        errors.append(f"run.json status {status!r} must be in-progress/paused/complete/blocked")
    contract = manifest.get("contract") or {}
    if isinstance(contract, dict):
        for key in ("delivery", "shape", "depth", "layering", "as_of"):
            if not contract.get(key):
                errors.append(f"run.json contract missing {key}")
        if contract.get("depth") and contract.get("depth") not in TIERS:
            errors.append(f"run.json contract depth {contract.get('depth')!r} is not a valid tier")
        if contract.get("as_of") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(contract.get("as_of"))):
            errors.append("run.json contract as_of must be YYYY-MM-DD")
    else:
        errors.append("run.json contract must be an object")
    waves = manifest.get("waves")
    if isinstance(waves, list):
        nums = []
        for w in waves:
            if not isinstance(w, dict):
                errors.append("each run.json wave must be an object")
                continue
            if not isinstance(w.get("wave"), int):
                errors.append("each wave needs an integer 'wave'")
            else:
                nums.append(w["wave"])
            if w.get("status") not in {"pending", "running", "done", "skipped"}:
                errors.append(f"wave {w.get('wave')}: invalid status {w.get('status')!r}")
            lanes = w.get("lanes")
            if lanes is not None and not isinstance(lanes, list):
                errors.append(f"wave {w.get('wave')}: lanes must be a list")
            if w.get("status") == "done" and not w.get("lanes"):
                warnings.append(f"wave {w.get('wave')}: marked done with no lanes listed")
        if nums and sorted(nums) != list(range(1, len(nums) + 1)):
            warnings.append(f"wave numbers are not a clean 1..N run: {nums}")
    elif waves is not None:
        errors.append("run.json waves must be a list")
    grilling = manifest.get("grilling")
    if grilling is not None:
        if not isinstance(grilling, dict):
            errors.append("run.json grilling must be an object")
        else:
            if grilling.get("status") not in {"confirmed", "waived", "skipped", "unavailable"}:
                errors.append("run.json grilling.status must be confirmed/waived/skipped/unavailable")
            for key in ("rounds", "questions"):
                val = grilling.get(key, 0)
                if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                    errors.append(f"run.json grilling.{key} must be a non-negative integer")
    budget = manifest.get("budget")
    is_max = isinstance(contract, dict) and contract.get("depth") == "max"
    if budget is not None and not isinstance(budget, dict):
        errors.append("run.json budget must be an object")
    elif isinstance(budget, dict):
        if "subagents_requested" in budget:
            val = budget.get("subagents_requested")
            if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                errors.append("run.json budget.subagents_requested must be a non-negative integer")
            elif val > 30:
                warnings.append(
                    f"run.json budget.subagents_requested is {val}, above the max wave-1 ceiling of 30 "
                    "(record explicit user approval)"
                )
        elif is_max:
            warnings.append(
                "run.json budget.subagents_requested is missing for a max run "
                "(record the user-confirmed subagent count)"
            )
        notes = budget.get("notes")
        if notes is not None and not isinstance(notes, str):
            errors.append("run.json budget.notes must be a string")
    elif is_max:
        warnings.append(
            "run.json budget.subagents_requested is missing for a max run "
            "(record the user-confirmed subagent count)"
        )
    forks = manifest.get("forks")
    if forks is not None:
        if not isinstance(forks, list):
            errors.append("run.json forks must be a list")
        else:
            for i, fork in enumerate(forks, 1):
                if not isinstance(fork, dict):
                    errors.append(f"run.json forks[{i}] must be an object")
                    continue
                if fork.get("decision") not in {"both", "a", "b", "other", "unavailable", "waived"}:
                    errors.append(f"run.json forks[{i}].decision must be both/a/b/other/unavailable/waived")
                for key in ("road_a", "road_b"):
                    val = fork.get(key)
                    if not isinstance(val, str) or not val.strip():
                        errors.append(f"run.json forks[{i}].{key} must be a non-empty string")
    source_outcomes = manifest.get("source_outcomes")
    if source_outcomes is not None:
        if not isinstance(source_outcomes, list):
            errors.append("run.json source_outcomes must be a list")
        else:
            for i, row in enumerate(source_outcomes, 1):
                if not isinstance(row, dict):
                    errors.append(f"run.json source_outcomes[{i}] must be an object")
                    continue
                src = row.get("source")
                if not isinstance(src, str) or not src.strip():
                    errors.append(f"run.json source_outcomes[{i}].source must be a non-empty string")
                if row.get("outcome") not in SOURCE_OUTCOMES:
                    errors.append(f"run.json source_outcomes[{i}].outcome must be one of {SOURCE_OUTCOME_LIST}")
                notes = row.get("notes")
                if notes is not None and not isinstance(notes, str):
                    errors.append(f"run.json source_outcomes[{i}].notes must be a string")
    counts = manifest.get("counts")
    if isinstance(counts, dict):
        for key in ("subagents", "searches", "sources_opened", "sources_cited"):
            if key not in counts:
                errors.append(f"run.json counts missing {key}")
            elif not isinstance(counts[key], int) or counts[key] < 0:
                errors.append(f"run.json counts.{key} must be a non-negative integer")
    elif counts is not None:
        errors.append("run.json counts must be an object")
    audit = manifest.get("audit")
    if isinstance(audit, dict):
        if audit.get("mode") not in {"not-started", "lead-only", "independent"}:
            errors.append("run.json audit.mode must be not-started/lead-only/independent")
        if not isinstance(audit.get("auditors", 0), int):
            errors.append("run.json audit.auditors must be an integer")
        if "verdicts" not in audit or not isinstance(audit.get("verdicts"), list):
            errors.append("run.json audit.verdicts must be a list")
        if status == "complete" and audit.get("mode") == "not-started":
            errors.append("complete run must record audit.mode lead-only or independent")
    elif audit is not None:
        errors.append("run.json audit must be an object")
    if not (run_dir / "plan.md").exists():
        errors.append("run workspace is missing plan.md")
    src_path = run_dir / "sources.jsonl"
    claim_path = run_dir / "claims.jsonl"
    sources: dict[str, dict[str, Any]] = {}
    if src_path.exists():
        rows = parse_jsonl(src_path, errors, "sources.jsonl")
        for i, row in enumerate(rows, 1):
            label = f"sources.jsonl:{i}"
            sid = row.get("id")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{label}: id must be a non-empty string")
            elif sid in sources:
                errors.append(f"{label}: duplicate source id {sid!r}")
            elif isinstance(sid, str):
                sources[sid] = row
            for key in ("title", "url", "date", "accessed", "source_tag"):
                if not row.get(key):
                    errors.append(f"{label}: missing {key}")
            if row.get("url") and not re.search(r"https?://|[/\\]", str(row["url"])):
                errors.append(f"{label}: url must be a URL or file path")
            if row.get("date"):
                raw_date = str(row["date"]).strip()
                low_date = raw_date.lower()
                if not (
                    DATE_RE.search(raw_date)
                    or low_date.startswith("undated")
                    or low_date.startswith("n.d.")
                ):
                    errors.append(
                        f"{label}: date must include YYYY-MM-DD or start with 'undated'/'n.d.'"
                    )
            if row.get("accessed") and not DATE_RE.fullmatch(str(row["accessed"])):
                errors.append(f"{label}: accessed must be YYYY-MM-DD")
            validate_tags(row.get("source_tag"), label, errors)
        stats["sources"] = len(sources)
    claims: list[dict[str, Any]] = []
    if claim_path.exists():
        claims = parse_jsonl(claim_path, errors, "claims.jsonl")
        seen_ids: set[str] = set()
        for i, row in enumerate(claims, 1):
            label = f"claims.jsonl:{i}"
            cid = row.get("id")
            if not isinstance(cid, str) or not re.fullmatch(r"C\d+", cid):
                errors.append(f"{label}: id must be C<n>")
            elif cid in seen_ids:
                errors.append(f"{label}: duplicate claim id {cid!r}")
            else:
                seen_ids.add(cid)
            for key in ("claim", "type", "source_tag", "source_ids", "locator", "support_excerpt", "confidence", "caveat"):
                if key not in row:
                    errors.append(f"{label}: missing {key}")
            if row.get("type") not in TYPES:
                errors.append(f"{label}: type {row.get('type')!r} is not allowed")
            validate_tags(row.get("source_tag"), label, errors)
            sids = row.get("source_ids")
            if not isinstance(sids, list) or not sids:
                errors.append(f"{label}: source_ids must be a non-empty list")
            else:
                if row.get("type") == "verified" and not sids:
                    errors.append(f"{label}: verified claim needs at least one source id")
                for sid in sids:
                    if sid not in sources:
                        errors.append(f"{label}: source id {sid!r} not found in sources.jsonl")
            if not str(row.get("locator", "")).strip():
                errors.append(f"{label}: locator is empty")
            excerpt = str(row.get("support_excerpt", ""))
            if row.get("type") == "verified" and not excerpt.strip():
                errors.append(f"{label}: verified claim needs a short support_excerpt")
            if excerpt and words(excerpt) > 25:
                errors.append(f"{label}: support_excerpt is {words(excerpt)} words (max 25)")
            conf_raw = row.get("confidence")
            conf = normalise_confidence(conf_raw, label, warnings)
            if conf not in CONFIDENCES:
                errors.append(f"{label}: confidence {conf_raw!r} is not High/Medium/Low")
            if not isinstance(row.get("caveat"), str):
                errors.append(f"{label}: caveat must be a string (use '' if none)")
            sids = row.get("source_ids") if isinstance(row.get("source_ids"), list) else []
            source_tags: set[str] = set()
            for sid in sids:
                source_row = sources.get(sid)
                if isinstance(source_row, dict):
                    source_tags.update(tag_tokens(source_row.get("source_tag")))
            missing_tags = sorted(source_tags - set(tag_tokens(row.get("source_tag"))))
            if missing_tags:
                warnings.append(
                    f"{label}: source_tag {row.get('source_tag')!r} omits tag(s) "
                    f"{', '.join(missing_tags)} present in its sources"
                )
        stats["claims"] = len(claims)
    if status == "complete":
        if not src_path.exists():
            errors.append("complete run is missing sources.jsonl")
        if not claim_path.exists():
            errors.append("complete run is missing claims.jsonl")
        audit_dir = run_dir / "audit"
        if audit_dir.exists() and not any(audit_dir.iterdir()):
            warnings.append("audit/ directory is empty")
    elif not claim_path.exists() or not src_path.exists():
        warnings.append("workspace ledgers not created yet (fine while in progress; create before synthesis)")
    for w in manifest.get("waves", []) if isinstance(manifest.get("waves"), list) else []:
        if isinstance(w, dict) and w.get("status") == "done":
            wdir = run_dir / f"wave-{w.get('wave')}"
            if not wdir.is_dir() or not list(wdir.glob("*.md")):
                warnings.append(f"wave {w.get('wave')} is marked done but {wdir.name}/ has no lane markdown files")
    stats["status"] = status
    stats["depth"] = contract.get("depth") if isinstance(contract, dict) else None
    return errors, warnings, stats


def method_line(method: str, label_pattern: str) -> str | None:
    match = re.search(
        rf"(?im)^\s*(?:[-*]\s+)?(?:\*\*)?{label_pattern}(?:\*\*)?\s*:\s*(.*)$", method
    )
    return match.group(1).strip() if match else None


def parse_method_cited(method: str) -> int | None:
    match = re.search(r"(\d[\d,]*)\s+cited\b", method, re.I) or re.search(
        r"\bcited\s*[:=]\s*(\d[\d,]*)", method, re.I
    )
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


def cross_check_note_run(
    text: str, kind: str, manifest: dict[str, Any], errors: list[str], warnings: list[str]
) -> None:
    """Cross-check a note's Method/Sources against its run.json manifest."""
    if kind != "note":
        return
    sections = split_sections(text)[1]
    method = section_ci(sections, "Method")
    sources_text = section_ci(sections, "Sources") or ""
    source_count = len(re.findall(r"(?m)^\s*\d+\.\s+", sources_text))
    counts = manifest.get("counts") if isinstance(manifest.get("counts"), dict) else {}
    manifest_cited = counts.get("sources_cited") if isinstance(counts, dict) else None
    if isinstance(manifest_cited, bool) or not isinstance(manifest_cited, int):
        manifest_cited = None
    elif manifest_cited != source_count:
        errors.append(
            f"run.json counts.sources_cited ({manifest_cited}) does not match note Sources count ({source_count})"
        )
    grilling = manifest.get("grilling")
    if isinstance(grilling, dict) and grilling.get("status") == "confirmed":
        line = method_line(method or "", "grilling")
        if line is None or not line:
            errors.append("run.json grilling.status is 'confirmed' but ## Method has no 'Grilling:' line")
    forks = manifest.get("forks")
    if isinstance(forks, list) and forks:
        line = method_line(method or "", r"forks?")
        if line is None or not line:
            errors.append("run.json records forks but ## Method has no 'Forks:' line")
    audit = manifest.get("audit")
    if isinstance(audit, dict) and audit.get("mode") in {"lead-only", "independent"}:
        mode = str(audit.get("mode"))
        line = method_line(method or "", "audit")
        if line is None:
            errors.append(f"run.json audit.mode is {mode!r} but ## Method has no 'Audit:' line")
        else:
            if AUDIT_PENDING_RE.search(line):
                errors.append(
                    f"Audit line still says pending/unfinished while run.json audit.mode is {mode!r}: {line[:80]!r}"
                )
            if mode == "independent" and not re.search(r"independent|auditor", line, re.I):
                errors.append("Audit line does not reflect run.json audit.mode 'independent'")
            if mode == "lead-only" and not re.search(r"\blead\b", line, re.I):
                errors.append("Audit line does not reflect run.json audit.mode 'lead-only'")
            if not AUDIT_OUTCOME_RE.search(line):
                errors.append("Audit line does not record an audit outcome (audited/checked/fixed/downgraded)")
    if method is not None:
        cited = parse_method_cited(method)
        if cited is None:
            errors.append("## Method has no 'cited' count to match run.json counts.sources_cited")
        else:
            if manifest_cited is not None and cited != manifest_cited:
                errors.append(
                    f"method note cited count ({cited}) does not match run.json counts.sources_cited ({manifest_cited})"
                )
            if cited != source_count:
                errors.append(f"method note cited count ({cited}) does not match note Sources count ({source_count})")
    elif manifest_cited is not None:
        warnings.append("cannot cross-check Method cited count: note has no ## Method section")


def print_text(result: dict[str, Any]) -> None:
    print(f"Validating: {result['target']}")
    if result.get("kind"):
        print(f"Kind: {result['kind']}")
    for e in result["errors"]:
        print(f"ERROR: {e}")
    for w in result["warnings"]:
        print(f"WARN:  {w}")
    if result["errors"]:
        print(f"RESULT: FAIL — {len(result['errors'])} error(s), {len(result['warnings'])} warning(s)")
    else:
        print(f"RESULT: PASS — 0 errors, {len(result['warnings'])} warning(s)")
    print("Note: mechanical check only — it does not verify claim support or source authority.")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Validate the mechanical contract of a saved research note, plan, decision memo, research plan, skill-research prior-art note, or run workspace. Does not verify claim support.",
        epilog="Exit codes: 0 pass (warnings allowed), 1 errors found, 2 usage/read/parse error.",
    )
    parser.add_argument("file", nargs="?", help="Markdown output file to validate")
    parser.add_argument("--kind", choices=["auto", "note", "plan", "memo", "research-plan", "skill-research"], default="auto", help="Output kind (default: auto-detect)")
    parser.add_argument("--run", metavar="DIR", help="Validate a run workspace directory (run.json + ledgers), or with FILE cross-check the note against it")
    parser.add_argument("--json", action="store_true", help="Emit JSON result")
    parser.add_argument("--check-links", action="store_true", help="Also HTTP-check source URLs (status/redirect only; never proves claim support)")
    args = parser.parse_args(argv)
    if not args.run and not args.file:
        parser.error("pass FILE or --run DIR")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    result: dict[str, Any]
    try:
        if args.run and not args.file:
            target = Path(args.run)
            errors, warnings, stats = validate_run(target)
            result = {"ok": not errors, "mode": "run", "target": str(target), "errors": errors, "warnings": warnings, "stats": stats}
        else:
            target = Path(args.file)
            if not target.is_file():
                print(f"ERROR: file not found: {target}", file=sys.stderr)
                return 2
            errors, warnings, stats = validate_file(target, args.kind, args.check_links)
            if args.run:
                run_dir = Path(args.run)
                run_errors, run_warnings, run_stats = validate_run(run_dir)
                errors.extend(run_errors)
                warnings.extend(run_warnings)
                stats["run"] = run_stats
                manifest: Any = None
                try:
                    manifest = json.loads((run_dir / "run.json").read_text(encoding="utf-8-sig"))
                except Exception:
                    manifest = None
                if isinstance(manifest, dict):
                    try:
                        note_text = target.read_text(encoding="utf-8-sig")
                    except Exception:
                        note_text = ""
                    cross_check_note_run(
                        note_text, str(stats.get("kind") or args.kind), manifest, errors, warnings
                    )
            mode = "file+run" if args.run else "file"
            result = {"ok": not errors, "mode": mode, "target": str(target), "kind": stats.get("kind"), "errors": errors, "warnings": warnings, "stats": stats}
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_text(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
