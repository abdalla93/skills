# Image generation — optional editorial illustrations

Read this only if you are adding AI-generated imagery to a report. Illustrations are optional polish; the report must be complete and strong without them. If no image tool is available in the session, skip this file and use SVG/CSS visuals instead — never block delivery and never fake an image.

## When to use one — and when never

**Use for:** one cover/hero illustration that gives the report a visual identity, or (in a long report) one section-opener illustration for a conceptual idea — savings, connection, scale, a day cycle, a before/after metaphor.

**Never use for:**

- Charts, graphs, diagrams, maps or anything carrying numbers — those come from `make_chart.py` or hand-authored SVG.
- Anything that looks like evidence: photographs of real people, companies, products, places, documents, screenshots or historical scenes. A reader must never mistake an illustration for a real photo.
- Images with text, labels, logos or watermarks — image models still garble lettering, and wrong text in a shared report is a credibility hit.
- More than 2 illustrations in a standard report (1 is the better default). They compete with the figures that carry the argument.

## Honesty rules (enforced by the validator)

1. Every `<img>` figure's `<figcaption>` must contain the text "AI-generated" — add `<span class="rr-ai-note">AI-generated illustration</span>`.
2. Say what it is in the caption ("Conceptual illustration, not a photograph of a specific site").
3. The figure also needs a `.rr-fig__source` line: `Illustration: AI-generated with [tool name], [date].`
4. Alt text describes what the illustration shows and begins with "AI-generated illustration of …". No blank alt for informative images.
5. Never attach a citation to an illustration as if it were data. It is not a source.

## Prompt recipe

One consistent style across all illustrations in the report. House palette hexes to include in the prompt: burnt orange `#a33c12`, deep teal `#0b5f5a`, warm ivory background `#f6f3ec`, ink `#1a1c20`, soft amber `#e3a15a`. The report renders the image on a white card in light mode and a dark card in dark mode, so prefer light, warm backgrounds with mid-tone subjects.

```
Editorial conceptual illustration for a research report on [TOPIC].
Concept: [ONE METAPHOR — e.g. "warehouse of energy: rows of battery containers
catching midday sun and releasing light in the evening"].
Composition: [wide 16:9 / 3:1 banner], subject on the right, calm negative space
on the left, clear silhouette, simple geometric forms, subtle paper grain.
Style: flat vector-print editorial illustration, limited palette of burnt orange
#a33c12, deep teal #0b5f5a, warm ivory #f6f3ec, ink #1a1c20, soft amber #e3a15a.
No text, no letters, no numbers, no logos, no watermarks, no people's faces,
no photorealistic rendering, no UI elements.
```

- **Check the result before using it.** Reject if it contains text-like marks, is off-palette, shows a different concept than the caption claims, or could be mistaken for a real photo. Regenerate once with a tighter concept if needed; if it still fails, drop the image and move on.
- **Aspect ratios:** cover/banner `16:9` or `21:9`; section opener `3:2` or `16:9`. Request the largest available size, then downscale locally.
- **No image tool in this session?** Do not write a prompt and pretend it will render. Either leave the image out, or — if the user asked for images specifically — give them the final prompt and the exact embed step. With no tool, add visual interest with the house cover layout (strong title typography) or an abstract `.rr-diagram` motif instead.

## Embedding workflow

Images must be inline data URIs, sized and compressed so the report stays under ~2.5 MB total (validator warns above, fails above 8 MB).

```bash
# 1. generate image → cover.png (or .jpg/.webp); copy it into the working folder
# 2. resize + compress + encode + build the <img> snippet (needs Pillow)
python scripts/embed_image.py --image cover.png \
  --alt "AI-generated illustration of glowing battery containers catching midday sun and releasing light at dusk" \
  --max-width 1400 --quality 72 --loading eager \
  --out cover.img.html --image-out cover.embed.jpg
```

The script fits the image to `--max-width`, lowers quality/width until it is under `--max-kb` (default 450 KB), saves the optimised image, prints the `<img class="rr-img" src="data:image/jpeg;base64,…" width="…" height="…" …>` snippet and reports the final size. Paste that snippet into:

```html
<figure class="rr-fig rr-fig--image">
  <img class="rr-img" src="data:image/jpeg;base64,…" alt="AI-generated illustration of …" width="1400" height="788" loading="eager" decoding="async">
  <figcaption class="rr-fig__caption">
    <span class="rr-fig__label">Cover illustration</span>
    <span class="rr-fig__title">Storing midday sun for the evening peak</span>
    <span class="rr-fig__sub">Conceptual illustration, not a photograph of a specific site. <span class="rr-ai-note">AI-generated illustration</span></span>
  </figcaption>
  <p class="rr-fig__foot"><span class="rr-fig__source">Illustration: AI-generated with [tool], 21 Dec 2026.</span></p>
</figure>
```

The `width`/`height` in the snippet are the optimised image's real pixel dimensions — keep them (they prevent layout shift and the validator requires numeric values). Use `loading="eager"` only for a cover at the top; `lazy` for images lower down.

No Pillow and no image tools in this session? Then skip the illustration rather than embedding a multi-megabyte file. Most report topics gain more from one extra well-made chart than from a cover image.

## Placement and design

- The cover illustration sits directly after the hero (before "The short version"), full column width, `Cover illustration` label. It must not push the takeaways too far down: on a phone, a 16:9 image adds ~220 px — acceptable.
- Section illustrations go inside a section beside the paragraph they clarify, with a figure label like `Illustration`.
- Captions say what the viewer is looking at and what it is not. Titles are takeaways, not "AI image".
- Keep the image's colours in the house family so light/dark cards both look intentional; do not use full-bleed dark images in a light report.
- Check the rendered page: `rr-img` gives the image a rounded corner and a paper-toned backing; a thin border comes from the figure card. No extra CSS needed. If you must add CSS, scope it under `.rr-report`.

## Failure checklist

- Garbled text in the image → regenerate without text or crop/drop it.
- Looks like a real photo of real people/places → do not use it; prompt explicitly against photorealism or drop it.
- File > 2.5 MB total embedded → `--max-width 1200 --quality 65`, or drop one image.
- Validator complains `V08` → the figcaption is missing "AI-generated".
- Validator complains `V07` → `alt` empty or missing numeric `width`/`height`.
- Image prompt described data (e.g. "chart showing 40% growth") → wrong use; build a chart with real numbers instead.
