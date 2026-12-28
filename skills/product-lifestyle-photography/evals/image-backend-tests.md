# Image backend tests — case table

Manual end-to-end cases for the two image backends. The how-to lives in `README.md` → **Image
backend smoke tests**. Use a scratch settings file (`PLS_SETTINGS_PATH=<temp path>`) so the real
saved choice is untouched.

| # | Start state | User says / does | Expected backend used | Expected saved choice after | Blocks? |
|---|---|---|---|---|---|
| 1 | no settings file | photo + "put this in a calm living-room scene" | OpenCode | `opencode`, `set_by: unanswered` (silent) | no |
| 2 | no settings file | same, answers "Local" | Local | `local`, `set_by: asked` | no |
| 3 | saved `local` | photo + scene request | Local, no backend question | unchanged | no |
| 4 | saved `opencode` | photo + scene request | OpenCode, no backend question | unchanged | no |
| 5 | saved `opencode` | "use local from now on" | Local | `local`, `set_by: switched` | no |
| 6 | saved `local` | "switch image backend to opencode" | OpenCode | `opencode`, `set_by: switched` | no |
| 7 | saved `opencode` | "use local for this shot only" | Local | unchanged (`opencode`) | no |
| 8 | saved any | "which image backend?" | none (reports choice) | unchanged | no |
| 9 | saved `opencode`, balance empty, local ready | photo + scene request | Local (after explaining) | `local`, `set_by: fallback` | no |
| 10 | saved `opencode`, balance empty, local not ready | photo + scene request | none → prompt hand-off, QA "not run" | unchanged | no |
| 11 | saved `local`, ComfyUI error, OpenCode works | photo + scene request | OpenCode (after explaining) | unchanged | no |
| 12 | saved `local`, ComfyUI error, OpenCode unusable | photo + scene request | none → prompt hand-off, QA "not run" | unchanged | no |
| 13 | saved `local`, stack not installed | photo + scene request | OpenCode if it works, else hand-off; nothing installed | unchanged | no |
| 14 | saved `local`, 3D-render ask answered yes, no 3D model | 3D-style render + scene | Local for both; label "3D render / CGI visualization — not a photograph" | unchanged | no |
| 15 | saved `local`, supplied GLB, 3D-render ask answered yes | 3D render | Blender route (backend irrelevant) | unchanged | no |
| 16 | settings file deleted | photo + scene request | question asked again | as case 1 or 2 | no |

Deliverable check for every generated run: the Settings / QA block names the backend; Local runs also
name the model, seed(s), steps, size, upscale and whether product-pixel protection ran.
