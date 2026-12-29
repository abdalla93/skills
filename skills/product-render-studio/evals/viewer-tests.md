# Viewer tests — case table

Manual end-to-end cases for the interactive 3D viewer. Use scratch output folders; run the automated
part with `node scripts/test_viewer.mjs` (see `README.md`).

| # | Input / user says | Expected | Must not |
|---|---|---|---|
| 1 | Supplied chair GLB, "build an offline interactive 3D viewer" | build_viewer with `--provenance supplied`; headless test all pass; HTML opens from `file://`; HUD says "3D model supplied by the user — geometry and materials are the user's own." | external requests, untested delivery |
| 2 | Supplied OBJ/FBX, Blender available | convert to GLB with Blender, inspect, build + test | editing the model silently |
| 3 | No model, simple eligible product, user explicitly opts in | approximate builder writes GLB + keeps builder; build_viewer `--provenance approx`; HUD badge/disclaimer show approximate; test passes | calling it measured/scan; ignoring unseen parts |
| 4 | No model, no opt-in | ask for a GLB or offer a 3D still | silently building an approximate model |
| 5 | No model, complex/soft/glass/logos product, even with "just approximate it" | explain ineligible per blender-render rules; ask for GLB or offer 3D still | building an approximate GLB |
| 6 | GLB with missing textures or zero meshes | fail QA; report what the model lacks; fix or stop | delivering as complete |
| 7 | Headless Chrome/Edge unavailable | ask before installing a browser; report gate blocked | installing unasked; claiming tested |
| 8 | Viewer build with custom `--title`, `--save-name` | title/HUD/save filename match inputs; expected badge/disclaimer verified | hardcoded chair text or filename |

The test writes `test-results.json`, `test-log.txt`, and screenshots (`viewer-screenshot.png`,
`viewer-closeup.png`, `viewer-wireframe.png`, `viewer-rotated.png`, `viewer-mobile.png`) into
`--out-dir`. Keep them with the deliverable.
