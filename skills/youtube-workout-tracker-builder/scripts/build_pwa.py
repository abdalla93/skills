#!/usr/bin/env python3
"""Wrap a built single-file tracker into an installable, offline-first PWA bundle.

  python build_pwa.py --html workout-tracker.html --out pwa [--zip pwa.zip] [--no-zip]

The app identity (launcher name, description, theme colour) is read from the built HTML itself —
its embedded BOOT JSON and meta tags — so the step wraps fresh builds and older tracker HTML
files alike, with no config.json required. It emits:

  <out>/index.html                 tracker + PWA head tags, embedded fonts, install UI, SW registration
  <out>/manifest.webmanifest       relative-URL manifest (works from any subfolder)
  <out>/sw.js                      precache + stale-while-revalidate service worker (VERSION = content hash)
  <out>/icons/icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png
  <out>.zip                        the bundle zipped at the archive root (unless --no-zip)

The single-file HTML is never modified: PWA-only markup lives between `pwa:*` comment markers in
the wrapped copy. Older builds that still link Google Fonts get those links replaced by the
embedded Archivo + DM Sans faces from assets/fonts/ (shared with build_app.py).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import zipfile

from PIL import Image, ImageDraw

from build_app import fonts_css

CACHE_PREFIX = "tracker-shell-"
DEFAULT_THEME = "#F3F4F0"
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
INK = (19, 24, 22, 255)       # #131816 — same ink tile as the favicon and brand mark
WHITE = (255, 255, 255, 255)

ICON_SPECS = {
    "icon-192.png": {"size": 192, "rounded": True, "mark_scale": 1.0},
    "icon-512.png": {"size": 512, "rounded": True, "mark_scale": 1.0},
    "icon-maskable-512.png": {"size": 512, "rounded": False, "mark_scale": 0.72},
    "apple-touch-icon.png": {"size": 180, "rounded": False, "mark_scale": 0.82},
}

PRECACHE = [
    "./index.html",
    "./manifest.webmanifest",
    "./icons/icon-192.png",
    "./icons/icon-512.png",
    "./icons/icon-maskable-512.png",
    "./icons/apple-touch-icon.png",
]

PWA_CSS = """  /* PWA install UI (injected by build_pwa.py; never present in the single-file tracker) */
  .foot .install-app-btn {
    display: inline-flex; align-items: center; gap: 7px;
    min-height: 44px; padding: 8px 16px 8px 12px;
    border: 1px solid var(--line-strong, #CBD0C9); border-radius: 999px;
    background: var(--surface, #fff); color: var(--ink-2, #3F4943);
    font: inherit; font-size: 13px; font-weight: 600; line-height: 1.2;
    cursor: pointer; -webkit-tap-highlight-color: transparent;
    transition: border-color .16s ease, background .16s ease, color .16s ease, transform .1s ease;
  }
  .foot .install-app-btn svg { width: 15px; height: 15px; display: block; }
  .foot .install-app-btn:hover { border-color: var(--accent, #2547F5); background: var(--accent-soft, #E8ECFF); color: var(--accent-deep, #1B37CE); }
  .foot .install-app-btn:active { transform: translateY(1px); }
  .foot .install-app-hint { flex: 1 0 100%; margin: 0; font-size: 12.5px; color: var(--ink-2, #3F4943); }
  .foot .install-app-btn[hidden], .foot .install-app-hint[hidden] { display: none !important; }
  /* Installed (standalone) app: clear the status bar / notch and the home indicator */
  @media (display-mode: standalone) {
    .topbar { padding-top: env(safe-area-inset-top, 0px); }
    body { padding-bottom: env(safe-area-inset-bottom, 0px); }
  }"""

PWA_FOOTER = """<!-- pwa:footer:start -->
<button type="button" class="install-app-btn" id="installAppBtn" hidden>
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5v11M7.5 10.5 12 15l4.5-4.5M4.5 19.5h15"/></svg>
  <span>Install app</span>
</button>
<p class="install-app-hint" id="installAppHint" hidden>Tap Share, then Add to Home Screen.</p>
<!-- pwa:footer:end -->
"""

PWA_SCRIPT = """<!-- pwa:script:start -->
<script id="pwa-install-script">
(function () {
  'use strict';
  var btn = document.getElementById('installAppBtn');
  var hint = document.getElementById('installAppHint');
  var deferred = null;
  var standalone = false;
  try {
    standalone = (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true;
  } catch (e) { standalone = false; }
  function hideInstallUi() { if (btn) btn.hidden = true; if (hint) hint.hidden = true; }

  if (btn) {
    btn.addEventListener('click', function () {
      if (!deferred) { btn.hidden = true; return; }
      var promptEvent = deferred;
      deferred = null;
      btn.hidden = true;
      try {
        promptEvent.prompt();
        if (promptEvent.userChoice && typeof promptEvent.userChoice.then === 'function') {
          promptEvent.userChoice.then(function (choice) {
            if (choice && choice.outcome === 'accepted') hideInstallUi();
          }, function () {});
        }
      } catch (e) { /* ignore */ }
    });
  }

  /* Chrome / Edge: show the quiet footer button only while installation is on offer. */
  window.addEventListener('beforeinstallprompt', function (event) {
    event.preventDefault();
    deferred = event;
    if (standalone) { hideInstallUi(); return; }
    if (hint) hint.hidden = true;
    if (btn) btn.hidden = false;
  });
  window.addEventListener('appinstalled', function () { deferred = null; hideInstallUi(); });

  /* iOS Safari has no install prompt: show the one-line Add to Home Screen hint instead. */
  var ua = navigator.userAgent || '';
  var isIOS = /iphone|ipad|ipod/i.test(ua);
  var isOtherIOSBrowser = /CriOS|FxiOS|EdgiOS|OPiOS/i.test(ua);
  if (hint && isIOS && !isOtherIOSBrowser && !standalone) hint.hidden = false;
  if (standalone) hideInstallUi();

  function registerWorker() {
    if (!('serviceWorker' in navigator)) return;
    if (!/^https?:$/.test(location.protocol)) return;
    navigator.serviceWorker.register('sw.js', { scope: './' }).catch(function () { /* unsupported context */ });
    if (navigator.storage && navigator.storage.persist) {
      try { navigator.storage.persist().catch(function () {}); } catch (e) { /* ignore */ }
    }
  }
  if (document.readyState === 'complete') registerWorker();
  else window.addEventListener('load', registerWorker);
})();
</script>
<!-- pwa:script:end -->
"""

SW_TEMPLATE = """/* Service worker generated by build_pwa.py — precache + stale-while-revalidate.
   VERSION hashes index.html + manifest + icons, so any new build deploys a new worker and the
   installed app takes it over silently on the next launch (data in localStorage is untouched). */
const VERSION = '__VERSION__';
const CACHE = '__CACHE_PREFIX__' + VERSION;
const PRECACHE = __PRECACHE__;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
});

async function cleanOldCaches() {
  try {
    const keys = await caches.keys();
    const stale = keys.filter((k) => k.startsWith('__CACHE_PREFIX__') && k !== CACHE);
    await Promise.all(stale.map((k) => caches.delete(k)));
  } catch (e) { /* ignore */ }
}

self.addEventListener('activate', (event) => {
  /* Delete older shells and take control of open pages. The second cleanup pass catches a cache
     that a superseded worker recreated from an in-flight background refresh just after deletion. */
  event.waitUntil((async () => {
    await cleanOldCaches();
    await self.clients.claim();
    await new Promise((resolve) => setTimeout(resolve, 350));
    await cleanOldCaches();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  /* Navigations: serve the cached shell at once, refresh it in the background for the next launch. */
  if (req.mode === 'navigate') {
    const cacheP = caches.open(CACHE);
    const networkP = fetch(req).then(async (res) => {
      if (res && res.ok) {
        try {
          /* A superseded worker must not write its retiring shell back after the new one activated. */
          if (self.registration.active === self.serviceWorker) {
            const cache = await cacheP;
            await cache.put('./index.html', res.clone());
          }
        } catch (e) { /* ignore */ }
      }
      return res;
    });
    event.waitUntil(networkP.then(() => undefined).catch(() => undefined));
    event.respondWith((async () => {
      try {
        const cache = await cacheP;
        const cached = await cache.match('./index.html');
        if (cached) return cached;
      } catch (e) { /* fall through to network */ }
      try {
        const fresh = await networkP;
        if (fresh) return fresh;
      } catch (e) { /* offline */ }
      return new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    })());
    return;
  }

  /* Everything else same-origin: cache first, network fallback. */
  event.respondWith((async () => {
    try {
      const cache = await caches.open(CACHE);
      const hit = await cache.match(req, { ignoreSearch: true });
      if (hit) return hit;
      return await fetch(req);
    } catch (e) {
      return new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    }
  })());
});
"""


def render_icon(size: int, rounded: bool, mark_scale: float, ss: int = 4) -> Image.Image:
    """Render the dumbbell mark (same 64-unit geometry as the favicon / top-bar brand mark)."""
    n = size * ss
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, n - 1, n - 1], radius=int(round(n * 16 / 64)), fill=INK)
    else:
        d.rectangle([0, 0, n, n], fill=INK)
    u = (n / 64.0) * mark_scale
    off = (n - 64.0 * u) / 2.0

    def px(v: float) -> float:
        return off + v * u

    # handle bar with round caps: M8 32h48, stroke-width 5
    bar_w = 5 * u
    bar_r = bar_w / 2.0
    x0, x1, y0 = px(8), px(56), px(32)
    d.rectangle([x0, y0 - bar_r, x1, y0 + bar_r], fill=WHITE)
    d.ellipse([x0 - bar_r, y0 - bar_r, x0 + bar_r, y0 + bar_r], fill=WHITE)
    d.ellipse([x1 - bar_r, y0 - bar_r, x1 + bar_r, y0 + bar_r], fill=WHITE)
    # plates: outer (14/45, 21, 5x22) and inner (22/35.5, 14, 6.5x36)
    for (x, y, w, h, r) in [(14, 21, 5, 22, 2.5), (45, 21, 5, 22, 2.5), (22, 14, 6.5, 36, 3), (35.5, 14, 6.5, 36, 3)]:
        d.rounded_rectangle([px(x), px(y), px(x + w) - 1, px(y + h) - 1], radius=max(1, int(round(r * u))), fill=WHITE)
    return img.resize((size, size), Image.LANCZOS)


def extract_boot(html_text: str) -> dict:
    marker = "const BOOT = "
    i = html_text.find(marker)
    if i < 0:
        return {}
    try:
        obj, _ = json.JSONDecoder().raw_decode(html_text, i + len(marker))
    except Exception:  # noqa: BLE001
        return {}
    return obj if isinstance(obj, dict) else {}


def meta_content(html_text: str, name: str) -> str:
    m = re.search(r'<meta\s+name="' + re.escape(name) + r'"\s+content="([^"]*)"', html_text)
    return html.unescape(m.group(1)).strip() if m else ""


def html_title(html_text: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html_text, re.S | re.I)
    return html.unescape(m.group(1)).strip() if m else ""


def short_name(name: str) -> str:
    if len(name) <= 12:
        return name
    cut = name[:12]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip() or name[:12]


def resolve_identity(html_text: str) -> dict:
    boot = extract_boot(html_text)
    title = html_title(html_text)
    name = str(boot.get("appName") or "").strip()
    if not name:
        name = re.split(r"\s+[—–-]\s+", title, maxsplit=1)[0].strip() if title else ""
    name = name or "Workout Log"
    description = meta_content(html_text, "description") or f"{name} — workout tracker"
    theme = meta_content(html_text, "theme-color")
    if not HEX_COLOR_RE.match(theme):
        theme = DEFAULT_THEME
    return {"name": name, "shortName": short_name(name), "description": description, "themeColor": theme}


def build_manifest(identity: dict) -> dict:
    return {
        "id": "./",
        "name": identity["name"],
        "short_name": identity["shortName"],
        "description": identity["description"],
        "lang": "en",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": identity["themeColor"],
        "theme_color": identity["themeColor"],
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }


def strip_pwa_blocks(html_text: str) -> str:
    for tag in ("head", "footer", "script"):
        html_text = re.sub(r"<!-- pwa:%s:start -->.*?<!-- pwa:%s:end -->\n?" % (tag, tag), "", html_text, flags=re.S)
    return html_text


def inject_before(html_text: str, needle: str, payload: str, what: str) -> str:
    idx = html_text.rfind(needle)
    if idx < 0:
        raise ValueError(f"cannot inject {what}: {needle!r} not found in the tracker HTML")
    return html_text[:idx] + payload + html_text[idx:]


def wrap_html(html_text: str, identity: dict) -> str:
    html_text = strip_pwa_blocks(html_text)
    if "embedded-fonts" not in html_text and "data:font/woff2" not in html_text:
        # Older builds link Google Fonts: drop those links and embed the same faces as fresh builds.
        html_text = re.sub(r'[ \t]*<link[^>]+(?:fonts\.googleapis\.com|fonts\.gstatic\.com)[^>]*>\s*', "", html_text, flags=re.I)
        font_style = '<style id="embedded-fonts">\n' + fonts_css() + "\n</style>\n"
        html_text = inject_before(html_text, "</head>", font_style, "embedded fonts")
    name_esc = html.escape(identity["name"], quote=True)
    theme = identity["themeColor"]
    head = ["<!-- pwa:head:start -->", '<link rel="manifest" href="manifest.webmanifest">',
            '<meta name="mobile-web-app-capable" content="yes">',
            '<meta name="apple-mobile-web-app-capable" content="yes">',
            '<meta name="apple-mobile-web-app-status-bar-style" content="default">',
            f'<meta name="apple-mobile-web-app-title" content="{name_esc}">']
    if not meta_content(html_text, "theme-color"):
        head.append(f'<meta name="theme-color" content="{theme}">')
    head += ['<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">',
             '<style id="pwa-style">\n' + PWA_CSS + "\n</style>",
             "<!-- pwa:head:end -->\n"]
    html_text = inject_before(html_text, "</head>", "\n".join(head), "PWA head")
    if "</footer>" in html_text:
        html_text = inject_before(html_text, "</footer>", PWA_FOOTER, "install button")
    else:
        html_text = inject_before(html_text, "</body>", PWA_FOOTER, "install button")
    html_text = inject_before(html_text, "</body>", PWA_SCRIPT, "install script")
    return html_text


def build_icons(icons_dir: str) -> dict[str, bytes]:
    os.makedirs(icons_dir, exist_ok=True)
    out: dict[str, bytes] = {}
    for fname, spec in ICON_SPECS.items():
        img = render_icon(spec["size"], spec["rounded"], spec["mark_scale"])
        path = os.path.join(icons_dir, fname)
        img.save(path, "PNG", optimize=True)
        with open(path, "rb") as fh:
            out[fname] = fh.read()
    return out


def build_sw(version: str) -> str:
    return (SW_TEMPLATE
            .replace("__VERSION__", version)
            .replace("__CACHE_PREFIX__", CACHE_PREFIX)
            .replace("__PRECACHE__", json.dumps(PRECACHE)))


def write_zip(zip_path: str, files: dict[str, bytes]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(zip_path)), exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, data in files.items():
            zi = zipfile.ZipInfo(arc, date_time=(2020, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", required=True, help="Built single-file tracker HTML (from build_app.py)")
    ap.add_argument("--out", required=True, help="Output folder for the PWA bundle (e.g. pwa)")
    ap.add_argument("--zip", default="", help="Zip path (default: <out>.zip next to the folder)")
    ap.add_argument("--no-zip", action="store_true", help="Do not write the zip archive")
    args = ap.parse_args()

    html_path = os.path.abspath(args.html)
    out_dir = os.path.abspath(args.out)
    if not os.path.exists(html_path):
        print(f"ERROR: HTML not found: {html_path}", file=sys.stderr)
        return 1
    with open(html_path, encoding="utf-8") as fh:
        src_html = fh.read()
    if "<!-- pwa:head:start -->" in src_html:
        print("ERROR: input HTML is already a wrapped PWA copy; pass the raw tracker build instead.", file=sys.stderr)
        return 1

    identity = resolve_identity(src_html)
    wrapped = wrap_html(src_html, identity)
    manifest = build_manifest(identity)
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    index_bytes = wrapped.encode("utf-8")

    os.makedirs(os.path.join(out_dir, "icons"), exist_ok=True)
    icons = build_icons(os.path.join(out_dir, "icons"))
    with open(os.path.join(out_dir, "index.html"), "wb") as fh:
        fh.write(index_bytes)
    with open(os.path.join(out_dir, "manifest.webmanifest"), "wb") as fh:
        fh.write(manifest_bytes)

    h = hashlib.sha256()
    for label, data in ([("index.html", index_bytes), ("manifest.webmanifest", manifest_bytes)]
                        + [(f"icons/{k}", v) for k, v in sorted(icons.items())]):
        h.update(label.encode("ascii") + b"\0" + data + b"\0")
    version = h.hexdigest()[:12]
    sw_bytes = build_sw(version).encode("utf-8")
    with open(os.path.join(out_dir, "sw.js"), "wb") as fh:
        fh.write(sw_bytes)

    files: dict[str, bytes] = {
        "index.html": index_bytes,
        "manifest.webmanifest": manifest_bytes,
        "sw.js": sw_bytes,
    }
    for fname in ICON_SPECS:
        files[f"icons/{fname}"] = icons[fname]

    zip_path = ""
    if not args.no_zip:
        zip_path = os.path.abspath(args.zip) if args.zip else out_dir.rstrip("\\/") + ".zip"
        write_zip(zip_path, files)

    total = sum(len(v) for v in files.values())
    print(f"Wrapped {html_path}")
    print(f"  launcher: {identity['name']!r} (short: {identity['shortName']!r})  theme: {identity['themeColor']}")
    print(f"  PWA bundle: {out_dir}")
    print(f"    index.html ({len(index_bytes)/1024:.1f} KB)  manifest.webmanifest  sw.js ({len(sw_bytes)} B)  icons x{len(ICON_SPECS)}")
    print(f"    version: {version}  files: {len(files)}  total: {total/1024:.1f} KB")
    if zip_path:
        print(f"  zip: {zip_path} ({os.path.getsize(zip_path)/1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
