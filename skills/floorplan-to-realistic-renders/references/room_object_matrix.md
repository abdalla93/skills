# Room / object plausibility matrix & registry

Hard gate for Step 4–7. Category labels never override what an object looks like.
Extend this registry explicitly before adding a new category: add categories additively with a `registry_extensions` object in `furniture_plan.json` or `plan_spec.json` (`{category: {rooms: [room_types], reason}}`) or pass `--registry-extension ext.json` to `check_contract.py`; the contract report lists every extension used. Built-in common variants: `dining_table_4`, `dining_table_6`, `under_counter_fridge`, `extractor_hood`.

## 1. Category → allowed room types

Room `type` values come from `rooms[].type` in `plan_spec.json`: `bedroom`, `living_dining`, `kitchen`, `bathroom`, `dressing`, `entrance_lobby`, `circulation`, `terrace`, `void`.

| Category | Allowed room types | Notes |
|---|---|---|
| `bed` | `bedroom` | **Only bedrooms.** Bed-like signature applies to all other categories. |
| `nightstand`, `wardrobe_media_unit` | `bedroom` | `wardrobe` may also be allowed in `dressing` |
| `sofa_3seat`, `armchair`, `coffee_table`, `side_table`, `dining_table_8`, `dining_table_6`, `dining_table_4`, `dining_chair` | `living_dining` | Not outdoors, not in bedrooms unless explicitly approved in an opted-in programme |
| `rug` | `bedroom`, `living_dining`, `dressing`, `circulation`, `entrance_lobby` | Not in kitchen/bathroom (bath mat is separate) or outdoors |
| `doormat` | `living_dining`, `entrance_lobby` | Approved added item when not drawn |
| `media_console_tv` | `bedroom`, `living_dining` | Wall-mounted TV stays inside |
| `base_cabinets_counter`, `sink`, `hob`, `tall_unit_fridge`, `under_counter_fridge`, `upper_cabinets`, `extractor_hood` | `kitchen` | Upper cabinets/hood/backsplash are approved added items unless drawn |
| `vanity_basin`, `wc`, `shower`, `mirror` | `bathroom` (`mirror` also `dressing`, `entrance_lobby`) | |
| `table_lamp` | `living_dining`, `bedroom` | Approved added unless drawn |
| `open_wardrobe_shelving` | `dressing` | Approved added unless drawn |
| `shoe_cabinet_bench` | `entrance_lobby` | Only if lobby is opted in + approved; slim, no back, no loose-pillow grouping |
| `planter_box`, `planter_pot` | `terrace` | Outdoor registry; approved added only |
| `outdoor_side_table` | `terrace` | Low ≤0.45 m, approved added only |
| `outdoor_bistro_table` | `terrace` | Round ≤0.60 m, pedestal/open frame; approved opt-in only |
| `outdoor_bistro_chair` | `terrace` | Open metal/slat frame, non-upholstered, no cushion/throw/lounger; approved opt-in only |

Open-sky (`enclosure: open_sky`) and void spaces may contain **only** outdoor registry categories; `void` spaces get no furniture at all (planting/gravel/light only).

## 2. Forbidden matrix (summary)

| Space | Always forbidden |
|---|---|
| Living / dining, kitchen, bathrooms, dressing, circulation, hall, void | Bed, daybed, bunk, crib, mattress, headboard, bedding stack, loose pillow/throw staged like bedding, outdoor planters (except indoor pots) |
| Entrance lobby | Bed/daybed/lounger, upholstered bench-couch, cushions + throw staged on a long seat, loose pillow stack |
| Terrace / balcony / courtyard / any open-sky space | **Bed, daybed, sunbed, lounger, chaise, mattress-like slab, back/head cushion, ≥2 loose pillows, folded throw/duvet, upholstered sofa/armchair/loveseat, cushioned bench/banquette, indoor furniture, rugs, art** |
| Hall / circulation | All floor furniture, benches, rugs, planters obstructing routes |
| Lightwell / void | All furniture, rugs, paving-as-room; ceiling/roof over footprint |

## 3. Bed-like signature

Outside a `bedroom` room, reject on **any** trigger:

1. The object's `id`, `category`, builder function, 3D object-name prefix or material group contains (token-wise): `bed`, `daybed`, `bunk`, `crib`, `mattress`, `headboard`, `bedding`, `duvet`, `pillow_stack`, `throw_stack`.
2. A single seat/platform assembly combines **≥2** of:
   - soft mattress-like slab ≥0.55 m wide × ≥1.2 m long × ≥0.10 m thick at seat level;
   - upright back/head cushion/board at one end of that slab;
   - ≥2 loose pillows clustered at one end;
   - folded throw/duvet laid across the far/foot end;
   - elongated base footprint ~0.60–2.20 m wide × ~1.30–2.10 m long.

**Counterexamples (allowed, in the right room):** sofa with normal seat/back cushions and 1–3 accent pillows inside on upholstered seating; bed with mattress, headboard, two sleeping pillows, duvet and throw inside a bedroom; slim lobby shoe bench (no back, single small pad, no pillow grouping) only if approved.

**Rejected example (real project lesson):** a 0.64 × 1.35 m terrace object with 0.115 m soft seat slab, 0.39 m back cushion, two loose pillows and a two-layer folded throw triggered items 1–2; calling its category `outdoor_lounge_chair` did not make it acceptable. It was deleted, not renamed. Blind caption failure is rejection regardless of tags.

## 4. Outdoor registry & naming

Allowed outdoor categories: `planter_box`, `planter_pot`, `outdoor_side_table`, `outdoor_bistro_table`, `outdoor_bistro_chair`.

Allowed id / 3D object prefixes: `planter_*` / `OutdoorPlanter_*`, `outdoor_side_table` / `OutdoorSideTable_*`, `outdoor_bistro_*` / `OutdoorBistro_*`. Dedicated outdoor builder functions must not call soft cushion/pillow/throw helpers.

Forbidden words in outdoor programme text, ids, categories, builder names and notes as positive descriptions: `weatherproof lounge`, `terrace lounge`, `outdoor sofa`, `daybed`, `sunbed`, `lounger`. (They may appear only inside explicit prohibition rules/tests.)

## 5. Approval & provenance schema

```json
{
  "id": "terrace_planter",
  "room": "terrace",
  "category": "planter_box",
  "rect_m": [8.70, 1.02, 10.30, 1.28],
  "source": "added",
  "lock": false,
  "approval": {"status": "approved", "by": "user (approval reference/date)", "date": "YYYY-MM-DD"}
}
```

- `source: plan` — drawn fixture/furniture, locked after opening pre-check (`lock: true`; relocations need a C# conflict record).
- `source: required_by_program` — minimal furniture in an explicitly opted-in source-empty room; must conform to matrix.
- `source: added` — optional decor/addition. Only `approval.status == "approved"` records may be built/rendered/shipped. Unapproved ones go to `proposed_additions` (listed, not built).
- `decor_registry[]` — category-level families for hardcoded/scripted props (art, curtains, lamps, plants, small decor, soft furnishings on approved interior seating), each with `family`, `objects`, `rooms`, `approval`.

Source-empty default:
- Rooms with no plan furniture get `furnishing_policy: "keep_empty"` unless the user explicitly opts in (`"opt_in"`).
- Open-sky spaces (terrace/balcony) are empty by default. If the user explicitly approves "planters only", approved `planter_box`/`planter_pot` + low `outdoor_side_table` are allowed wholly outside the door apron. Bistro set only if separately approved.
- Entrance lobby stays empty unless opted in + approved (slim shoe bench, flat mirror, mat). Hall/circulation and void/lightwell stay empty of furniture.
