# Hosting the PWA & installing it on a phone

`build_pwa.py` turns a built tracker into an installable, offline-first app bundle:

```
pwa/
  index.html              tracker + PWA head tags, embedded fonts, install UI, SW registration
  manifest.webmanifest    name/short_name/description, standalone, relative start_url/scope/id = ./
  sw.js                   precache + stale-while-revalidate worker (VERSION = content hash)
  icons/icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png
pwa.zip                   the same files at the archive root (for zip uploads)
```

Everything is static — no server code, no database, no build step on the host. Two rules decide
whether the install works and keeps its data:

1. **HTTPS** — browsers only install PWAs and run service workers from a secure origin
   (`https://…` or `http://localhost`). Every host below gives HTTPS for free.
2. **A stable URL** — the App URL is the data home. The phone's logged sets and history live in
   `localStorage` under that exact origin. A different host, path or URL is a different, empty app;
   the previously installed one keeps its old URL and old data. Pick the URL once and redeploy to
   it on every rebuild.

The manifest uses relative URLs, so the bundle works at a domain root or under any subpath (e.g. a
GitHub Pages project site `https://<user>.github.io/<repo>/`).

## Option A — GitHub Pages (recommended: free, stable, HTTPS included)

**First deploy**

1. Create a **public** repository (Pages on a free account needs a public repo), e.g.
   `https://github.com/<user>/workout-tracker`. From a terminal:

   ```bash
   gh repo create <user>/workout-tracker --public --description "Workout tracker PWA"
   ```

2. Publish the **contents of `pwa/`** at the repository root on `main`:

   ```bash
   cd pwa
   git init
   git add -A
   git commit -m "Deploy workout tracker PWA"
   git branch -M main
   git remote add origin https://github.com/<user>/workout-tracker.git
   git push -u origin main
   ```

   (Or copy the files into an existing clone of the repo, commit and push.)

3. Enable Pages for the repository: **Settings → Pages → Build and deployment → Source: Deploy from
   a branch → Branch: `main`, folder `/ (root)` → Save.** Or with the API:

   ```bash
   gh api -X POST repos/<user>/workout-tracker/pages \
     -f "source[branch]=main" -f "source[path]=/"
   ```

4. Wait for the Pages build (usually under a minute) and open
   `https://<user>.github.io/workout-tracker/`. Expected: the tracker loads with no console
   errors. Quick checks:
   `…/manifest.webmanifest` shows JSON, `…/sw.js` shows the worker source, and
   `…/icons/icon-192.png` loads.

**Updates (same URL, data kept)**

```bash
python scripts/build_pwa.py --html workout-tracker.html --out pwa   # rebuild bundle + zip
# then copy/replace the contents of pwa/ in the repo root:
cp -R pwa/. <repo>/ && cd <repo> && git add -A && git commit -m "Update tracker PWA" && git push
```

GitHub Pages redeploys at the same URL. On the phone, **launch the installed app twice**: the first
launch serves the cached build and picks up the new worker in the background; the next launch shows
the new build. Data is untouched; there is no prompt and no mid-workout reload.

## Option B — Cloudflare Pages (Direct Upload)

1. Cloudflare dashboard → **Workers & Pages → Create → Pages → Upload assets**.
2. Project name e.g. `workout-tracker` → upload the `pwa/` folder (or `pwa.zip`) → **Deploy site**.
3. The URL is `https://<project>.pages.dev/` (stable).
4. To update: open the same project → **Create new deployment** → upload the new `pwa/` folder. The
   URL stays the same.

## Option C — Netlify

1. Deploy the `pwa/` folder (or `pwa.zip`) to a site — e.g. drag it onto the site's **Deploys** page
   in the Netlify dashboard. To keep a stable URL, **deploy to the same existing site**; a brand-new
   anonymous drop creates a new random URL, which would be a new app with empty data.
2. Updates: drag the new `pwa/` folder onto the same site's Deploys page.

## Not for real data: quick tunnels

`cloudflared tunnel --url http://localhost:8000` (or similar) gives a temporary HTTPS URL that is
handy for a five-minute install test. Each tunnel run gets a new hostname → new origin → the
installed app cannot update and a reinstall starts empty. Use a stable host for real history.

## Installing on the phone

| Phone / browser | Steps |
|---|---|
| **Android — Chrome / Edge** | Open the App URL → tap the footer **Install app** button once it appears (or ⋮ menu → **Install app** / **Add to Home screen**). The icon lands in the launcher/home screen and opens standalone. |
| **iPhone / iPad — Safari** | Open the App URL → footer shows *Tap Share, then Add to Home Screen* → **Share → Add to Home Screen → Add**. (Third-party iOS browsers such as Chrome/Firefox/Edge on iOS cannot install a standalone home-screen app — use Safari.) |
| **Desktop — Chrome / Edge** | Install icon in the address bar, or the footer **Install app** button → installs as a standalone window. |

Why the footer button may not show: Chrome fires `beforeinstallprompt` only when the app is
installable (HTTPS, manifest with 192 + 512 icons, active service worker) and not already installed;
it may also wait until a reload or a little engagement. The browser menu's **Install app** always
works as a fallback. The button is permanently hidden inside the installed app and in the
single-file `file://` HTML.

## Data, backups and moving to a new URL

- Phone data (sets, history, unit) lives in the installed app's `localStorage` under the App URL;
  it is separate from any desktop `file://` copy of the tracker.
- **Backups move data**: History → **Export backup** (v2 JSON) on one device, History → **Import
  backup** on the other (desktop ↔ phone, or old URL → new URL). Import asks for confirmation.
- Moving to a different URL/host: export from the old app first. Installing the new URL is a new
  app; import the backup there.
- On iPhone each home-screen app has its own storage separate from Safari; deleting the app or
  clearing website data removes it — export a backup before clearing anything.
- On Android the installed app runs through Chrome's WebAPK; clearing Chrome's site data for the
  App URL clears the tracker's data.
- The published bundle is public static content: the tracker config, stills and embedded fonts.
  Personal history never leaves the phone and is not in the bundle.

## Offline behaviour

The service worker precaches the app shell on first install: `index.html` (which embeds the config,
all stills and the fonts), `manifest.webmanifest` and the icons. After that the app opens with no
network at all — logging, history, backups. Only tapping an **Open on YouTube** / playlist link
needs the network.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| 404 at the Pages URL | Pages build not finished, or files are not at the repo root / chosen branch-folder. Check **Actions → pages build and deployment**. |
| Install button never appears on Android | Confirm the URL is `https://`, the page reloads without console errors, and the app is not already installed. Use the ⋮ menu **Install app** as a fallback; uninstall and reinstall if the WebAPK is stale. |
| App opened from home screen is blank | The host served `index.html` under a different path/query or the bundle was modified after install. Reinstall from the App URL; check `manifest.webmanifest` and `sw.js` are reachable. |
| App still shows the old build | Launch it twice (first launch refreshes the cache in the background), or confirm the Pages deployment finished and reload online once. |
| Phone history disappeared after redeploying | The app was installed from, or is running at, a different URL (origin). Restore the JSON backup in History → Import backup; then keep one URL per app. |
| Backup export does nothing | In-app downloads need a normal HTTPS context (installed app or browser tab). Safari on iOS may show the JSON in a viewer — use its Share sheet to save it to Files. |
