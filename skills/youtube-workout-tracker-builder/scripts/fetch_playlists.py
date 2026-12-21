#!/usr/bin/env python3
"""Extract ordered metadata for one or more YouTube playlists.

Reads the public playlist page, parses ytInitialData (current lockupViewModel
layout and the legacy playlistVideoRenderer layout) and follows continuation
tokens through youtubei/v1/browse until every video is collected.

Usage (any session ids — push/pull/legs, full-a/full-b, upper/lower, session-1/session-2 …):
  python fetch_playlists.py --playlist push=https://www.youtube.com/playlist?list=PL... \
                            --playlist pull=https://www.youtube.com/playlist?list=PL... \
                            --out playlist-meta.json
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
BASE_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
DURATION_RE = re.compile(r"^\d{1,2}(?::\d{2}){1,2}$")


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #

def http_get(url: str, retries: int = 3, timeout: int = 30) -> str:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=BASE_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", "replace")
        except Exception as err:  # noqa: BLE001 - retried, then reported
            last_err = err
            time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"GET failed for {url}: {last_err}")


def http_post_json(url: str, payload: dict, timeout: int = 30) -> dict:
    data = json.dumps(payload).encode("utf-8")
    headers = dict(BASE_HEADERS)
    headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


# --------------------------------------------------------------------------- #
# Page parsing
# --------------------------------------------------------------------------- #

def extract_json_var(html: str, name: str):
    """Return the JSON object assigned to `var <name> = {...};` in html."""
    marker = re.search(r"(?:var\s+|window\[['\"])" + re.escape(name), html)
    if not marker:
        return None
    i = html.find("{", marker.end())
    if i < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    quote = ""
    for j in range(i, len(html)):
        ch = html[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                in_str = False
            continue
        if ch in "\"'":
            in_str = True
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[i : j + 1])
                except json.JSONDecodeError:
                    return None
    return None


def find_config_value(html: str, key: str):
    m = re.search(r'"' + re.escape(key) + r'":"([^"]+)"', html)
    return m.group(1) if m else None


def walk_dicts(node):
    """Yield every dict in document order (iterative, order-preserving)."""
    stack = [node]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            children = list(cur.values())
            for child in reversed(children):
                stack.append(child)
        elif isinstance(cur, list):
            for child in reversed(cur):
                stack.append(child)


def _text_of(value) -> str:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    if "content" in value and isinstance(value["content"], str):
        return value["content"]
    if "simpleText" in value and isinstance(value["simpleText"], str):
        return value["simpleText"]
    if "runs" in value and isinstance(value["runs"], list):
        return "".join(r.get("text", "") for r in value["runs"] if isinstance(r, dict))
    return ""


def _parse_lockup(lv: dict) -> dict | None:
    vid = lv.get("contentId")
    ctype = lv.get("contentType", "")
    if not vid or "VIDEO" not in str(ctype):
        return None
    meta = (lv.get("metadata") or {}).get("lockupMetadataViewModel") or {}
    title = _text_of(meta.get("title"))
    channel = ""
    rows = (((meta.get("metadata") or {}).get("contentMetadataViewModel") or {}).get("metadataRows") or [])
    if rows:
        parts = rows[0].get("metadataParts") or []
        if parts:
            channel = _text_of(parts[0].get("text"))
    duration = ""
    thumb = ""
    tv = ((lv.get("contentImage") or {}).get("thumbnailViewModel")) or {}
    sources = ((tv.get("image") or {}).get("sources")) or []
    if sources:
        best = max(sources, key=lambda s: (s.get("width") or 0) * (s.get("height") or 0))
        thumb = best.get("url", "")
    for ov in tv.get("overlays") or []:
        for badge in ((ov.get("thumbnailBottomOverlayViewModel") or {}).get("badges") or []):
            t = ((badge.get("thumbnailBadgeViewModel") or {}).get("text")) or ""
            if DURATION_RE.match(t.strip()):
                duration = t.strip()
                break
        if duration:
            break
    # Sometimes the duration badge lives in a different overlay key.
    if not duration:
        for d in walk_dicts(tv.get("overlays") or []):
            t = (d.get("thumbnailBadgeViewModel") or {}).get("text")
            if isinstance(t, str) and DURATION_RE.match(t.strip()):
                duration = t.strip()
                break
    return {
        "id": vid,
        "title": title.strip(),
        "channel": channel.strip(),
        "duration": duration,
        "thumbnail": thumb,
    }


def _parse_legacy_video(renderer: dict) -> dict | None:
    vid = renderer.get("videoId")
    if not vid:
        return None
    title = _text_of(renderer.get("title"))
    channel = _text_of(renderer.get("shortBylineText"))
    if not channel and isinstance(renderer.get("longBylineText"), dict):
        channel = _text_of(renderer.get("longBylineText"))
    duration = _text_of(renderer.get("lengthText"))
    thumbs = ((renderer.get("thumbnail") or {}).get("thumbnails")) or []
    thumb = thumbs[-1].get("url", "") if thumbs else ""
    return {
        "id": vid,
        "title": title.strip(),
        "channel": channel.strip(),
        "duration": duration.strip(),
        "thumbnail": thumb,
    }


def extract_videos(data) -> list[dict]:
    videos: list[dict] = []
    seen: set[str] = set()
    for d in walk_dicts(data):
        entry = None
        if "lockupViewModel" in d and isinstance(d["lockupViewModel"], dict):
            entry = _parse_lockup(d["lockupViewModel"])
        elif "playlistVideoRenderer" in d and isinstance(d["playlistVideoRenderer"], dict):
            entry = _parse_legacy_video(d["playlistVideoRenderer"])
        if entry and entry["id"] not in seen:
            seen.add(entry["id"])
            videos.append(entry)
    return videos


def extract_continuations(data) -> list[str]:
    tokens: list[str] = []
    for d in walk_dicts(data):
        if "continuationItemViewModel" in d and isinstance(d["continuationItemViewModel"], dict):
            cmd = (((d["continuationItemViewModel"].get("continuationCommand") or {})
                    .get("innertubeCommand")) or {})
            tok = ((cmd.get("continuationCommand") or {}).get("token"))
            if tok and tok not in tokens:
                tokens.append(tok)
        if "continuationItemRenderer" in d and isinstance(d["continuationItemRenderer"], dict):
            cmd = ((d["continuationItemRenderer"].get("continuationEndpoint") or {})
                   .get("continuationCommand") or {})
            tok = cmd.get("token")
            if tok and tok not in tokens:
                tokens.append(tok)
    return tokens


def extract_playlist_name(data, html: str) -> str:
    header = data.get("header") if isinstance(data, dict) else None
    if isinstance(header, dict):
        ph = header.get("pageHeaderRenderer") or {}
        if isinstance(ph.get("pageTitle"), str) and ph["pageTitle"].strip():
            return ph["pageTitle"].strip()
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    if m:
        return re.sub(r"\s*-\s*YouTube\s*$", "", m.group(1)).strip()
    return ""


def playlist_id_from_url(url: str) -> str:
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    return (q.get("list") or [""])[0]


# --------------------------------------------------------------------------- #
# Playlist fetch
# --------------------------------------------------------------------------- #

def fetch_playlist(day: str, url: str, max_pages: int = 50) -> dict:
    html = http_get(url)
    data = extract_json_var(html, "ytInitialData")
    if not isinstance(data, dict):
        raise RuntimeError(f"ytInitialData not found for {url}")
    api_key = find_config_value(html, "INNERTUBE_API_KEY") or "AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"
    client_version = find_config_value(html, "INNERTUBE_CLIENT_VERSION") or "2.20240101.00.00"
    playlist_name = extract_playlist_name(data, html)

    videos = extract_videos(data)
    tokens = extract_continuations(data)
    tried: set[str] = set()
    pages = 1
    while tokens and pages < max_pages:
        token = tokens.pop(0)
        if token in tried:
            continue
        tried.add(token)
        body = {
            "context": {
                "client": {
                    "clientName": "WEB",
                    "clientVersion": client_version,
                    "hl": "en",
                    "gl": "US",
                }
            },
            "continuation": token,
        }
        try:
            resp = http_post_json(
                f"https://www.youtube.com/youtubei/v1/browse?key={urllib.parse.quote(api_key)}&prettyPrint=false",
                body,
            )
        except Exception as err:  # noqa: BLE001
            print(f"  ! continuation request failed ({err}); stopping with {len(videos)} videos", file=sys.stderr)
            break
        pages += 1
        new = extract_videos(resp)
        known = {v["id"] for v in videos}
        added = [v for v in new if v["id"] not in known]
        videos.extend(added)
        for tok in extract_continuations(resp):
            if tok not in tried and tok not in tokens:
                tokens.append(tok)
        if not added and not tokens:
            break
        if not added:
            # A continuation that yields nothing new is the playlist end.
            break

    for i, v in enumerate(videos, 1):
        v["index"] = i
    return {
        "day": day,
        "url": url,
        "playlistId": playlist_id_from_url(url),
        "playlistName": playlist_name,
        "total": len(videos),
        "pagesFetched": pages,
        "entries": videos,
    }


def parse_playlist_args(values: list[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for value in values:
        for chunk in value.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if "=" not in chunk:
                raise SystemExit(f"--playlist expects DAY=URL, got: {chunk}")
            day, url = chunk.split("=", 1)
            pairs.append((day.strip().lower(), url.strip()))
    return pairs


def _utf8_stdio() -> None:
    """Windows consoles default to cp1252; never crash on emoji in video titles."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - non-reconfigurable stream
            pass


def main() -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--playlist", action="append", required=True,
                    help="DAY=PLAYLIST_URL (repeatable, or comma-separated)")
    ap.add_argument("--out", required=True, help="Output JSON path (playlist-meta.json)")
    ap.add_argument("--max-pages", type=int, default=50)
    args = ap.parse_args()

    pairs = parse_playlist_args(args.playlist)
    if not pairs:
        raise SystemExit("No --playlist given")

    result = {"fetchedAt": datetime.now(timezone.utc).isoformat(), "playlists": {}}
    failed = False
    for day, url in pairs:
        print(f"-> {day}: {url}")
        try:
            pl = fetch_playlist(day, url, args.max_pages)
        except Exception as err:  # noqa: BLE001
            print(f"  ERROR: {err}", file=sys.stderr)
            failed = True
            continue
        result["playlists"][day] = pl
        print(f"  playlist: {pl['playlistName']!r}  id={pl['playlistId']}  videos={pl['total']}  pages={pl['pagesFetched']}")
        for v in pl["entries"]:
            print(f"   {v['index']:>2}. {v['id']}  {v['duration']:>6}  {v['channel'][:34]:<34}  {v['title'][:70]}")
        if pl["total"] == 0:
            failed = True

    out_dir = __import__("os").path.dirname(__import__("os").path.abspath(args.out))
    __import__("os").makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(f"\nSaved {sum(p['total'] for p in result['playlists'].values())} entries -> {args.out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
