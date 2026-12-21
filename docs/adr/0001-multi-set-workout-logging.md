# Multi-set logging: set chips on the card, one dialog editor, v2 storage

## Context

The workout tracker template in `skills/youtube-workout-tracker-builder/assets/template.html`
stored one weight + reps pair per exercise in the live log and per history item. Follow-along
routines prescribe several sets per exercise, so the log had to become an ordered list of sets
without turning each card into a tall stack of inputs. The card's log cell is only ~226 px wide on
desktop (weight field, reps field, check button), shares a row with the still, title, meta and
muscle map, and must not overflow at 320 px.

## Decision

- **Model.** An exercise log and each history item hold an ordered list of **sets**, each a load
  and reps (both optional; a set with neither is discarded). Single-set exercises are lists of one.
  There are no per-set ticks, set types, RPE or notes, and config gains no prescribed set counts or
  targets. The exercise-level Done check is unchanged and still drives progress, pills and
  `Log workout`. Cap: 20 sets per exercise.
- **Card (variant B).** The log cell shows a **set strip**: one compact chip per set
  (`60×10`; reps-only `20 reps`; load-only `60 kg`; unit implied by the top-bar toggle), never
  collapsed, followed by a `+` chip that appends a cloned set. Zero sets shows one dashed
  `+ Add set` chip. The Done check stays to the right. Tapping any chip opens the set dialog at
  that set.
- **Dialog.** A native `<dialog>` in the existing modal family edits the whole set list with live
  autosave into `localStorage` (Done, X, Esc and backdrop all keep edits). New rows clone the
  previous set, blank rows are dropped on close, removal is immediate with an Undo toast inside the
  dialog, Enter walks weight → reps → next cloned row, and a live footer shows `N sets · volume`.
- **Formats.** `Last time:` and the History value share one grouped training-log formatter:
  consecutive sets sharing a load share the load (`60 kg × 10, 10 · 62.5 kg × 8`); single-set
  output is byte-identical to the old format. Volume is summed over every set.
- **Storage.** Schema version 2 (`sets` arrays). v1 local data migrates on load and v1 backups
  still import; exports write version 2; the storage key is unchanged.

## Considered options

The design interview mocked four card variants before choosing B:

- **A — summary line + dialog.** One summary button per row (`3 sets · 60×10, 60×10, 62.5×8`); most
  compact, but hides individual sets behind ellipsis and makes single-set logging cost a modal too.
- **B — chips + dialog (chosen).** Sets stay visible as real numbers and are the edit targets; the
  card keeps its height until chips wrap (4 sets on desktop, 3 at 390 px, 2 at 320 px).
- **C — inline fields for 0–1 set, chips for 2+.** Zero regression for single-set exercises, but two
  visual states for the same data and a jarring morph when a second set is added.
- **E — summary that expands in place.** No dialog, but the open card grows by a row of inputs per
  set (114 px → 243 px for three sets), which is the bloat we set out to avoid.
- **D — inline set rows (Hevy/Strong style).** Rejected early: roughly 40 px of card height per set.

## Consequences

- Old trackers and backups keep working; downgrading a v2 backup into an older tracker is not
  supported and would drop set data.
- `Last time`, History rows and the dialog footer all depend on the single grouped formatter;
  changing its grammar changes all three surfaces and their QA assertions.
- The skill's product contract, design-system reference, QA script and self-test must describe
  sets, not a single weight/reps pair.
