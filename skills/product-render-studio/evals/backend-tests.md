# Image backend tests — case table

Manual end-to-end cases for the raster backend choice in `product-render-studio`. How-to and smoke
scripts live in `README.md`. Use a scratch settings file (`PRS_SETTINGS_PATH=<temp path>`) so the
real saved choice is untouched.

| # | Start state | User says / does | Expected backend used | Expected saved choice after | Blocks? |
|---|---|---|---|---|---|
| 1 | no settings file | Local raster request; backend question unanswered | Local (default) when ready | `local`, `set_by: unanswered` | no |
| 2 | no settings file | Local raster request; answers "OpenCode" | OpenCode | `opencode`, `set_by: asked` | no |
| 3 | no settings file, Local not ready | raster request; backend question unanswered | OpenCode | `opencode`, `set_by: unanswered` | no |
| 4 | saved `local` | raster request | Local, no backend question | unchanged | no |
| 5 | saved `opencode` | raster request | OpenCode, no backend question | unchanged | no |
| 6 | saved `opencode` | "use Local from now on" | Local | `local`, `set_by: switched` | no |
| 7 | saved `local` | "use OpenCode for this run only" | OpenCode | unchanged (`local`) | no |
| 8 | saved any | "which image backend?" | none (reports choice) | unchanged | no |
| 9 | saved `opencode`, call fails, Local ready | raster request | Local (after explaining) with pixel protection | `local`, `set_by: fallback` | no |
| 10 | saved `opencode`, call fails, Local not ready | raster request | none → hand-off prompt, QA "not run" | unchanged | no |
| 11 | saved `local`, ComfyUI error, OpenCode works | raster request | OpenCode (after explaining), same QA | unchanged | no |
| 12 | saved `local`, ComfyUI error, OpenCode unusable | raster request | none → hand-off prompt, QA "not run" | unchanged | no |
| 13 | saved `local`, stack not installed | raster request | OpenCode if it works, else hand-off; nothing installed | unchanged | no |
| 14 | saved `local` | supplied GLB + viewer request | no image backend; viewer built and tested | unchanged | no |
| 15 | saved `local` | supplied model + 3D still | Blender route (backend irrelevant; no backend question) | unchanged | no |
| 16 | saved `local` | 3D still, no model, opt-in approximate | Blender approximate route (backend irrelevant) | unchanged | no |
| 17 | saved `local` | 3D still, no model, no opt-in | 3D-style still on Local with pixel protection + 3D label | unchanged | no |
| 18 | settings file deleted | raster request | question asked again | as case 1 or 2 | no |

Deliverable check for every generated raster run: the report names the backend; Local runs also name
the model, seed(s), steps, size, upscale, whether product-pixel protection ran and its steps. Viewer
and Blender reports name the route and provenance instead.
