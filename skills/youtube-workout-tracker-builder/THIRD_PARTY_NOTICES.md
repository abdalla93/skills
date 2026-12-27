# Third-party notices

## react-body-highlighter (muscle-map geometry)

The front/back muscle polygon coordinates embedded in `assets/template.html` (and documented in
`references/muscle-mapping.md`) are adapted from **react-body-highlighter**, with added `shins`
(tibialis anterior) and `soleus` regions and exercise-specific labels.

```text
MIT License

Copyright (c) 2020 GV79

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Fonts — Archivo & DM Sans (SIL Open Font License 1.1)

The generated tracker **embeds** the variable woff2 files kept in `assets/fonts/` (latin and
latin-ext subsets, fetched from the Google Fonts CSS2 API; manifest in `assets/fonts/fonts.json`):
Archivo weight 500–900 by Omnibus-Type (https://www.omnibus-type.com) and DM Sans weight 400–700 by
Colophon Foundry / The DM Sans Project Authors (https://github.com/googlefonts/dm-fonts).
`build_app.py` inlines them into every single-file build; `build_pwa.py` does the same for wrapped
older builds.

Both families are distributed under the **SIL Open Font License, Version 1.1**
(https://openfontlicense.org): they may be used, embedded and redistributed with software, may not
be sold by themselves, and modified versions may not use the reserved font names. Copyright
notices and the full licence text live in the upstream font repositories linked above.

## App icon

The PWA icons (`pwa/icons/*.png`) are rendered by `build_pwa.py` from the dumbbell mark that
`assets/template.html` already draws for the favicon and top-bar brand: white on the ink tile
`#131816`. No third-party artwork.

## Exercise stills

Every embedded still is a frame (or the public poster image, for the thumbnail-only fallback)
from the YouTube video linked on that exercise row. Stills belong to the respective video
creators; the generated footer credit states their origin.
