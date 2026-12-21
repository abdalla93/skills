# Muscle heat-map mapping guide

Each exercise carries a three-level heat map rendered on a front + back body silhouette and
explained in the heat-map dialog. **Levels are general estimates**, not measurements — the dialog
and `references/design-system.md` keep that disclaimer visible.

## Attribution & geometry

- SVG polygon geometry is adapted from **`react-body-highlighter`** (MIT, Copyright © 2020 GV79),
  including the Plexa fork's front/back data, with two additions: a separate **`shins`** region
  (tibialis anterior, front lower leg) and a **`soleus`** region (deep calf, back lower leg).
- One inline SVG, `viewBox="0 0 206 202"`: front figure at x 0–100, back figure translated
  `(106, 0)`. Front/back view labels sit under the figure in the dialog.
- Keep the MIT attribution in the template comment, the footer `credit` line and this file.
- `knees`, `head` and `neck` exist in the geometry and are selectable keys, but are structural and
  normally left at level 0 (never map "knees" as a mover; "neck" only if a drill genuinely loads it).

## The 22 muscle regions

| Key | View | Default label (`MUSCLE_LABELS`) | Notes |
|---|---|---|---|
| `chest` | front | Chest (pectorals) | upper (clavicular) vs mid/lower (sternal) heads via label |
| `front-deltoids` | front | Front shoulders (anterior delts) | used for lateral delts too (label e.g. "Lateral & front delts") |
| `back-deltoids` | back | Rear shoulders (posterior delts) | rear delts + rotator cuff (infraspinatus, teres minor) |
| `biceps` | front | Biceps & brachialis | |
| `triceps` | front + back | Triceps | three heads; two shapes (front & back polygons) |
| `forearm` | front + back | Forearms & grip | wrist work, grip, brachioradialis |
| `trapezius` | back | Trapezius & rhomboids | upper / mid / lower traps, rhomboids |
| `upper-back` | back | Lats & upper back | lats, teres major, scapular stabilizers |
| `lower-back` | back | Lower back (erectors) | erector spinae, isometric stabilization |
| `abs` | front | Core (abdominals) | |
| `obliques` | front | Obliques | |
| `abductors` | front | Hip abductors | |
| `adductor` | back | Adductors (inner thigh) | |
| `quadriceps` | front | Quadriceps | hip flexors (rectus femoris) via label for leg swings |
| `hamstring` | back | Hamstrings | |
| `gluteal` | back | Glutes | |
| `calves` | front + back | Calves (gastrocnemius) | |
| `soleus` | back | Soleus (deep calf) | added region; calf raises & dorsiflexion work |
| `shins` | front | Tibialis anterior (shins) | added region; tibialis raises |
| `neck` | front | Neck | rarely used |
| `head` | front + back | Head | do not use |
| `knees` | front + back | Knees | do not use |

Every key heated in an exercise **must** have a contextual `heatLabels[key]` string
(`build_app.py --strict` enforces this; fallback labels are only a safety net).

## Levels and colours

| Level | Meaning | Dialog group | Fill |
|---|---|---|---|
| `3` | Primary mover — the target of the exercise | Primary movers (High) | `--heat-3 #DC371C` |
| `2` | Secondary mover — strong synergist | Secondary movers (Medium) | `--heat-2 #FF8D3F` |
| `1` | Also worked — stabilizer, grip, core, mild stretch | Also worked (Low) | `--heat-1 #FFD166` |
| 0 | not mapped | — | `--heat-0 #DDE2DA` |

Rules of thumb:
- 3–6 heated regions per exercise; 1–3 primaries. If everything is level 3 the map stops teaching.
- Keep warm-up/mobility drills honest: mobility drills get reciprocal muscle groups at level 3 or
  2 (e.g. arm circles: front + rear delts 3, traps/upper back 1) — not inflated into a full workout.
- Grip and core are level-1 entries only when genuinely involved (rows, RDL, carries).
- Unilateral exercises: the silhouette is bilateral; describe both sides equally.

## Label style

- Start with the common name, add anatomy in parentheses: `Hamstring`, `Lower back (erector
  spinae)`, `Chest — upper pecs (clavicular head)`, `Tibialis anterior (front of shin)`.
- Make the label exercise-specific rather than generic when it helps: leg swings use
  `Hip flexors (rectus femoris)` for `quadriceps`; external rotation uses
  `Rear shoulder & rotator cuff (infraspinatus, teres minor)` for `back-deltoids`.
- 2–6 words ideal, up to ~10; sentence case, no trailing period. Labels render as chips in the
  dialog and inside the button's `aria-label` summary.

## Mapping a new exercise — pattern playbook

| Pattern | Typical mapping (level → keys) | Example labels / notes |
|---|---|---|
| Incline / upper-chest press | 3 chest, 3 front-delts, 2 triceps | chest "upper pecs (clavicular head)" |
| Flat press / push-up | 3 chest, 2 front-delts, 2–3 triceps, 1 abs | |
| Chest fly (machine/cable/pec deck) | 3 chest, 2 front-delts | no triceps; label "mid & lower pecs (sternal head)" |
| Overhead press | 3 front-delts, 2 triceps, 1–2 trapezius, 1 chest | |
| Lateral raise | 3 front-delts, 3 back-delts (lateral delts), 1 trapezius | "Lateral & front delts" / "Lateral & rear delts" |
| Cable row / machine row | 3 upper-back, 2 trapezius, 2 back-delts, 2 biceps, 1 forearm, 1 lower-back | mid-back traps & rhomboids at 2 |
| Lat pulldown / pull-up | 3 upper-back, 2 biceps, 2 trapezius, 1 back-delts, 1 forearm | |
| Chest-supported I-Y-T / face pull / rear fly | 3 trapezius, 3 upper-back, 2 back-delts, 1 lower-back | |
| Scapular retraction / shrug | 3 trapezius, 3 upper-back, 2 back-delts, 1 lower-back | |
| External rotation (band/cable) | 3 back-delts, 2 upper-back, 1 trapezius, 1 forearm | "rotator cuff (infraspinatus, teres minor)" |
| Internal rotation | 3 chest, 3 front-delts, 2 upper-back | subscapularis / lats via labels |
| Arm circles / arm swings | 3 or 2 front-delts, 3 or 2 back-delts, 1 trapezius, 1 upper-back (chest 1 for swings) | mobility level |
| Wrist circles / wrist curls | 3 forearm | |
| Shoulder pendulum | 2 front-delts, 2 back-delts, 1 trapezius | "kept relaxed" |
| Curl / hammer curl | 3 biceps, 3 forearm, 1 front-delts | "Brachialis & biceps", "Brachioradialis & grip" |
| Triceps pushdown / kickback / overhead ext. | 3 triceps, 2 back-delts (kickback), 1 upper-back | |
| Squat / goblet squat / lunge / leg press | 3 quadriceps, 3 gluteal, 2 adductor, 1–2 hamstring, 1 abs, 1 lower-back (calves/soleus 1 for lunges) | |
| Romanian deadlift / deadlift / hip hinge | 3 hamstring, 3 gluteal, 2 lower-back, 1 adductor, 1 forearm | |
| Hip thrust / glute bridge | 3 gluteal, 2 hamstring, 1 quadriceps, 1 abs | |
| Leg extension | 3 quadriceps | "Quadriceps — all four heads" |
| Leg curl | 3 hamstring, 1 calves, 1 gluteal | |
| Standing / seated calf raise | 3 calves, 3 soleus | "Calves — gastrocnemius", "Soleus (deep calf)" |
| Tibialis raise | 3 shins | "Tibialis anterior (front of shin)" |
| Ankle dorsiflexion mobility | 2 calves, 2 soleus, 2 shins | |
| Leg swings | 2 quadriceps, 2 gluteal, 2 hamstring, 1 adductor, 1 lower-back (+ calves 1 optional) | hip flexor label on quadriceps |
| Cycling / cardio machine | 3 quadriceps, 2 gluteal, 2 hamstring, 2 calves, 1 soleus, 1 abs | |
| Carries / grip work | 3 forearm, 2 abs, 1 obliques, 1 trapezius, 1 upper-back | |

## Reference mapping — 26-exercise Dud Upper / Dud lower run

Levels in parentheses, then the contextual label used in the heat-map dialog.

### Dud Upper — Warm-up

- **Arm circles** (`UVMEnIaY8aU`): `front-deltoids` (3) Shoulders — front & side delts; `back-deltoids` (3) Rear delts; `trapezius` (1) Upper traps (stabilize); `upper-back` (1) Upper-back stabilizers
- **Dynamic arm circles** (`35h5gdlm46w`): `front-deltoids` (3) Shoulders — front & side delts; `back-deltoids` (3) Rear delts; `trapezius` (1) Upper traps (stabilize); `upper-back` (1) Upper-back stabilizers
- **Scapular retraction** (`PE_G9qoTAjw`): `trapezius` (3) Middle & lower trapezius; `upper-back` (3) Rhomboids & upper back; `back-deltoids` (2) Rear delts; `lower-back` (1) Lower-back stabilizers
- **Wrist circles** (`kGHD1rhBvS4`): `forearm` (3) Forearms & wrists (flexors and extensors)
- **Band external rotation** (`dS9ORQCnWsE`): `back-deltoids` (3) Rear shoulder & rotator cuff (infraspinatus, teres minor); `upper-back` (2) Scapular stabilizers (teres major, rhomboids); `trapezius` (1) Trapezius; `forearm` (1) Grip
- **Band internal rotation** (`w8R0nUp347M`): `chest` (3) Chest (pectoralis major); `front-deltoids` (3) Anterior shoulder & subscapularis; `upper-back` (2) Lats & teres major
- **Shoulder pendulum** (`iG3XORwCMdc`): `front-deltoids` (2) Shoulders — front delts & rotator cuff; `back-deltoids` (2) Rear delts & rotator cuff; `trapezius` (1) Trapezius (kept relaxed)

### Dud Upper — Main workout

- **Hammer Strength incline press** (`hkU6fSHcslw`): `chest` (3) Chest — upper pecs (clavicular head); `front-deltoids` (3) Front shoulders (anterior delts); `triceps` (2) Triceps
- **Chest-supported I-Y-T** (`p6qJlRFmiNA`): `trapezius` (3) Middle & lower traps; `upper-back` (3) Rhomboids & upper back; `back-deltoids` (2) Rear delts; `lower-back` (1) Lower-back stabilizers
- **Machine chest fly** (`tNxJ9oMvAAI`): `chest` (3) Chest — mid & lower pecs (sternal head); `front-deltoids` (2) Front shoulders
- **Single-arm lat pulldown** (`8zA8DjHRaq0`): `upper-back` (3) Lats & teres major; `trapezius` (2) Mid-back (traps & rhomboids); `biceps` (2) Biceps & brachialis; `back-deltoids` (1) Rear shoulder; `forearm` (1) Grip & forearms
- **Cable row** (`vqPY3fDessY`): `upper-back` (3) Lats & teres major; `trapezius` (2) Mid-back — traps & rhomboids; `back-deltoids` (2) Rear delts; `biceps` (2) Biceps & brachialis; `forearm` (1) Grip & forearms; `lower-back` (1) Lower-back stabilizers
- **Lateral raise** (`lMYs7FY8os4`): `front-deltoids` (3) Lateral & front delts; `back-deltoids` (3) Lateral & rear delts; `trapezius` (1) Upper traps (stabilize)
- **Dumbbell hammer curl** (`VqoFbCmRyyk`): `biceps` (3) Brachialis & biceps; `forearm` (3) Brachioradialis & grip; `front-deltoids` (1) Front shoulder stabilizers
- **Cable triceps kickback** (`cCnp_QLSuBA`): `triceps` (3) Triceps — long, lateral & medial heads; `back-deltoids` (2) Rear shoulder (stabilizer); `upper-back` (1) Lats (shoulder extension)

### Dud lower — Warm-up

- **Tabata cycling warm-up** (`CSJm2ThlAOc`): `quadriceps` (3) Quadriceps; `gluteal` (2) Glutes; `hamstring` (2) Hamstrings; `calves` (2) Calves (gastrocnemius); `soleus` (1) Soleus; `abs` (1) Core (stabilizers)
- **Leg swings** (`3l31E2cMGMk`): `quadriceps` (2) Hip flexors (rectus femoris); `gluteal` (2) Glutes (hip extensors); `hamstring` (2) Hamstrings; `adductor` (1) Adductors (inner thigh); `lower-back` (1) Core & lower-back stabilizers
- **Front/back leg swings** (`_OlET9OuTBc`): `quadriceps` (2) Hip flexors (rectus femoris); `gluteal` (2) Glutes (hip extensors); `hamstring` (2) Hamstrings; `calves` (1) Calves; `lower-back` (1) Core & lower-back stabilizers
- **Arm swings** (`Qmg1Cyl4ums`): `front-deltoids` (2) Front shoulders; `back-deltoids` (2) Rear shoulders; `chest` (1) Chest (mild stretch); `trapezius` (1) Trapezius
- **Seated tibialis raise** (`jI2ahvUAGqs`): `shins` (3) Tibialis anterior (front of shin)
- **Ankle dorsiflexion** (`7jOwuwNk8OM`): `calves` (2) Calves (gastrocnemius); `soleus` (2) Soleus; `shins` (2) Tibialis anterior & ankle dorsiflexors

### Dud lower — Main workout

- **Goblet squat to bench** (`6B04mSVq4qc`): `quadriceps` (3) Quadriceps; `gluteal` (3) Glutes; `adductor` (2) Adductors (inner thigh); `hamstring` (1) Hamstrings; `abs` (1) Core (abdominals); `lower-back` (1) Lower-back stabilizers
- **Dumbbell Romanian deadlift** (`hu3jRvTc_po`): `hamstring` (3) Hamstrings; `gluteal` (3) Glutes; `lower-back` (2) Lower back (erector spinae); `adductor` (1) Adductors (inner thigh); `forearm` (1) Grip & forearms
- **Lunges** (`ezAWSmFSsxM`): `quadriceps` (3) Quadriceps; `gluteal` (3) Glutes; `hamstring` (2) Hamstrings; `adductor` (2) Adductors (inner thigh); `calves` (1) Calves (gastrocnemius); `soleus` (1) Soleus
- **Leg extension** (`uM86QE59Tgc`): `quadriceps` (3) Quadriceps — all four heads
- **Standing calf raise** (`lyDp3tbx3qU`): `calves` (3) Calves — gastrocnemius; `soleus` (3) Soleus (deep calf)

## When mapping changes

- Heat changes are config edits only (`heat` / `heatLabels`) — rebuild and QA revalidates every
  dialog (labels, groups, order, link) automatically. No template change is needed for new
  exercises or mappings.
- Adding a *new* region means editing the SVG arrays and `MUSCLE_LABELS` in `assets/template.html`
  and the `MUSCLE_KEYS` set in `scripts/build_app.py` together; keep white polygon strokes and the
  206×202 coordinate space.
