# Mobile app export: installable PWA, offline-first, one stable origin

## Context

The tracker was a single-file `workout-tracker.html` opened from `file://`. A local HTML file
cannot be installed on a phone: browsers allow no service worker or PWA install from `file://`,
and Chrome Android offers no Add to Home screen for local files. The request was for output that
can be saved as a mobile app. The two real routes were an installable PWA bundle (Android and
iPhone from one URL, pure files, needs HTTPS hosting) and an Android-only WebView APK wrapper
(real sideload, needs the Android SDK and native export/import hooks). Phone data lives under the
URL the app was installed from, so the host URL is part of the app's identity, not a deployment
detail.

## Decision

- **Format: installable PWA, no APK, no native rewrite.** A new step, `build_pwa.py`, wraps any
  built tracker HTML into a `pwa/` bundle (`index.html`, `manifest.webmanifest`, `sw.js`,
  `icons/`) plus `pwa.zip`. It reads launcher identity (name, description) from the built HTML's
  embedded boot data and meta tags, so it also wraps older builds that have no `config.json`.
  The single-file HTML stays the portable artifact and its QA contract stays intact.
- **Fully offline, fonts included.** Archivo and DM Sans (latin variable woff2, SIL OFL) are
  embedded in every artifact instead of linking Google Fonts; only YouTube links leave the app.
  In a wrapped older build the Google Fonts link is replaced by the same embedded faces.
- **Identity.** Launcher name and short name come from config `app.name`; the icon is the existing
  dumbbell mark, white on ink `#131816` (`192`, `512`, maskable `512`, apple-touch `180`); splash
  and status bar are paper `#F3F4F0`. Manifest URLs are relative (`./`) so the bundle works from
  any subfolder.
- **Install affordance.** A quiet footer `Install app` button appears only while the browser fires
  `beforeinstallprompt`; iPhone Safari gets a one-line "Add to Home Screen from the Share menu"
  hint. Both are absent in the single-file HTML and inside an installed app.
- **Updates.** The service worker precaches the app shell and serves navigations
  stale-while-revalidate: launches are instant online and offline, and a new build takes over on
  the next launch, silently, with no mid-session reload; `localStorage` is untouched.
- **Hosting.** The skill emits the bundle, a zip and `references/pwa-hosting.md` (GitHub Pages and
  drag-drop hosts); it hard-codes no deploy provider. The demo — the existing `Dud Log` HTML, the
  current v2 single-session tracker (14 exercises) — is deployed at
  `https://abdalla93.github.io/workout-tracker/` from the public repo `abdalla93/workout-tracker`.
  Future rebuilds push to the same repo, so the URL, the installed app and its data stay the same.

## Considered options

- **Android WebView APK wrapper** — a real sideloadable app with no hosting, but Android-only and
  it needs the Android SDK/Gradle at build time plus native hooks for export/import. Rejected
  once the PWA route covered both phone platforms with pure files.
- **React Native / Expo rewrite** — abandons the single-file HTML product contract. Rejected.
- **Quick tunnel or ad-hoc host** — zero setup, but the URL (origin) changes every run, which
  makes a new app with empty data and breaks updates. Rejected for real use.
- **"Update available — Reload" toast or network-first launch** — a prompt interrupts a workout;
  network-first slows launches on weak gym signal. Silent stale-while-revalidate was chosen.
- **New custom icon art** — rejected; the dumbbell mark already exists (`brandIcon: "dumbbell"`).

## Consequences

- `assets/template.html` embeds fonts and drops the Google Fonts link; `build_app.py` output grows
  by the embedded faces. QA's "only Google Fonts externally" becomes "no external requests, zero
  console errors"; `THIRD_PARTY_NOTICES.md` gains the font licences.
- New `scripts/build_pwa.py`, `scripts/qa_pwa.mjs` and `references/pwa-hosting.md`;
  `selftest_generic.py --qa` also builds and QAs a PWA. SKILL.md, README, design-system,
  config-schema and qa-checklist describe the second artifact and the Install button.
- The App URL is the data home. Moving the tracker to another URL or host requires Export →
  Import JSON backup on every phone.
- The wrapped `Dud Log` HTML keeps its embedded one-session, 14-exercise config; editing its
  exercises or copy still needs the original `config.json` and curated stills, which are no
  longer on disk.
