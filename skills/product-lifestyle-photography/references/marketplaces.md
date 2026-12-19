# Marketplace image rules, AI disclosure and metadata

Checked December 2026. Rules change — verify on the platform's seller help before uploading.
Every platform shares one rule: the image must accurately show the item the buyer will receive
(real colour, materials, scale, condition, included parts).

## Quick table

| Platform | Main image | AI-generated images | Disclosure / metadata |
|---|---|---|---|
| **Amazon** | Pure white RGB 255,255,255; whole product shown once, one unit, filling ~85% of frame; no added text, logos, watermarks, borders, props, or packaging (unless packaging is the product); 500–10,000 px longest side, 1,000+ px for zoom, ≥72 dpi; JPEG preferred, PNG/TIFF/still GIF accepted; RGB | Allowed if accurate: all images must show the real scale, quantity and colour | Images showing photorealistic AI-generated people: add keyword `contains-synthetic-performer` in the XMP `dc:subject` field. AI edits of real photos, and images without people, need no tag |
| **Etsy** | Most listings need at least one **unedited real photo** of the actual item against a real background — no AI or editing on that photo | Allowed on the other listing images if the final result still accurately represents the physical product | Disclose in the listing description when the *item* was made with AI; Etsy recommends noting when listing photos were AI-edited |
| **Google Shopping / Merchant Center** | Clear, accurate product representation; no promotional text or watermarks | Allowed, including main, additional and lifestyle images | Every AI-generated image must carry the IPTC `DigitalSourceType` = `TrainedAlgorithmicMedia` metadata tag |
| **eBay** | At least 500 px longest side; no added borders, text, artwork or watermarks; no stock photos for used/damaged items | Picture policy does not mention AI; every photo must accurately represent the item | No AI metadata rule in the picture policy |
| **Walmart Marketplace** | Follow the category image guide | AI content allowed if truthful, accurate, rights-compliant and within marketplace policy | No separate AI label found; check current seller help |
| **TikTok Shop** | Listing images: no digital renderings (check current policy) | Dedicated AI policy; fully or significantly AI content must be disclosed | Disclose significantly AI content |
| **Shopify (own store)** | No required background; up to 5000 × 5000 px, ~2048 × 2048 recommended for square product images | No platform AI image rule | No platform tag; channel rules (e.g. Google Shopping) and consumer law still apply |

Sources: Amazon Seller Central product image guide (G1881) and Amazon's AI-people guidance; Etsy Listing
Image Requirements (updated 22 October 2026) and Etsy Seller Handbook; Google Merchant Center AI content
policy; eBay picture policy; Walmart Marketplace content policy; TikTok Shop AI policy; Shopify Help.

## What this means for the workflow

- **Always keep and deliver one unedited, real photo of the product.** Etsy requires it for most
  listings, and it is good practice everywhere. AI images sit beside it, never instead of it.
- **Studio shot = marketplace main image.** Use the "Studio on plain background" option in SKILL.md:
  pure white, product whole and once, ~85% fill, no props, no added text or borders. Lifestyle scenes
  belong in secondary images (Amazon allows lifestyle main images only for limited categories — check
  the category style guide).
- **No added overlays anywhere:** no text, prices, badges, discount stickers, watermarks, borders, shop
  names or contact details. Markings physically printed on the product stay.
- **Stay accurate in every scene:** do not change colour, material, pattern, counts, included parts,
  or hide defects/damage. A "nicer" finish or colour that the customer will not receive is a returns and
  policy problem, not a styling choice.
- **Variants:** show a colour or material variant only if it is actually sold, and keep the scene, angle
  and light identical across the set. A mock-up made for a concept (for example chrome armrests on a
  black-arm chair) must be labelled as custom/concept, not published as the stock item.
- **People:** default to no people. If the user asks for a shot with people and the image is going to
  Amazon, remind them of the `contains-synthetic-performer` tag; check other platforms' synthetic-media
  labels where relevant.
- **Google Shopping:** add the `DigitalSourceType` tag to AI-generated files with a metadata tool before
  upload (the platform or its feed app may also add it — verify).
- **Check the platform's own guide for the category:** apparel, shoes, jewellery, grocery and others add
  rules on top of the general ones.
