# Workout tracker (`youtube-workout-tracker-builder`)

Domain language for the single-file workout tracker built by the
`skills/youtube-workout-tracker-builder` skill. It covers that tracker only; the other skills in
this repo have their own domains.

## Language

**Day**:
A configured training routine shown as one tab of the tracker (e.g. `Upper day`), with its own
exercises, order and accent colour.
_Avoid_: split (a split is the history summary of how many sessions each day has).

**Session**:
One workout performed for a Day, from the first checkmark until `Log workout` saves it to History.
A session holds the exercise logs that are checked when it is saved.
_Avoid_: workout entry, history entry, log entry.

**Exercise**:
A catalog entry from the config: a YouTube video, its display name, tag and muscle heat map.
_Avoid_: using "exercise" for the sets logged against it.

**Exercise log**:
Everything recorded for one Exercise in the current Session: its ordered list of Sets and its
Done check.
_Avoid_: entry, row, card (those are UI).

**Set**:
One bout of an Exercise: a load (weight) and a number of reps. A Set with only reps is bodyweight
work; a Set with only a load is a loaded hold; a Set with neither is empty.
_Avoid_: round, series, rep scheme, log.

**Empty set**:
A Set with neither a load nor reps. It is discarded on close, never saved, never shown on the
card and never counted as a Set.

**Done check**:
The exercise-level checkmark that marks an Exercise as finished for the Session. It drives the
progress ring, section pills and which Exercise logs `Log workout` saves.
_Avoid_: tick, per-set completion.

**Last time**:
The Sets of an Exercise from the most recent Session in History that includes it, summarised on
the exercise card.

**History item**:
One Exercise with its saved Sets inside a Session in History.

**Volume**:
The sum of load × reps over Sets, summed across a session for the history stats. Bodyweight sets
contribute nothing.

## Mobile app (PWA)

**PWA bundle**:
The installable form of a tracker: the built tracker plus everything a browser needs to install it
and run it offline. The single-file `workout-tracker.html` remains the portable artifact.
_Avoid_: mobile export, app package, APK, native app.

**App URL**:
The stable HTTPS address a PWA bundle is served from. It is the identity of the installed app: the
phone's logged sets and history live under that address, so a different URL is a different, empty
app.
_Avoid_: install link, deploy URL, host.

**Install**:
Adding a tracker to a device's home screen or app launcher so it opens as an Installed app.
_Avoid_: save as app, download, shortcut, bookmark.

**Installed app**:
A tracker opened from the home screen or app launcher, full-screen and without browser chrome.
_Avoid_: shortcut, bookmark, native app, web view.

**Install button**:
The footer control that appears only while the browser offers installation; it opens the browser's
install prompt. Absent in the single-file HTML and inside an installed app.
_Avoid_: install banner, PWA button, get-the-app popup.

**App update**:
A newer PWA bundle deployed to the same App URL. An installed app adopts it silently on the next
launch and keeps its data.
_Avoid_: reload, sync, reinstall.
