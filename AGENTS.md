# AGENTS.md

This repository holds the one OligoCrystal website, https://oligocrystal.ymgconsultingservices.com/ (Worker `oligocrystal-website`). Owner's choice, 2026-11-28: one site, one domain. The old crystals.ymgconsultingservices.com site and its `oligocrystal-gallery` Worker were deleted on 2026-11-28; don't bring back a second domain.

| Path | What it is |
|---|---|
| `/` (`site/index.html`) | Jewelry coming-soon page. It opens with the top 12 Gallery crystals (starred first, then Gallery order), which `gallery/tools/build_gallery.py` writes between the `showcase` markers. |
| `/gallery` (`site/gallery.html`, `site/gallery/`) | **The Crystal Gallery**: an art-first gallery of the founder's microscope photographs of DNA crystals, used to impress investors and jewelry buyers. "The Gallery" is the first link in the top bar on every page (owner's choice, 2026-11-28). Curated locally with `gallery/Curate.cmd`; tools and tests in `gallery/`. |

Paths are lowercase; `site/_redirects` sends other spellings to `/gallery`. Gallery photos are served from the private R2 bucket `oligocrystal-gallery-images` by `src/worker.js` (only `/gallery/a/*` runs the Worker). `npm run deploy` from the root runs both test suites, uploads new photos and deploys. CI runs both test suites.

Project memory lives in Project Keeper (`YourMagicGenie/Obsidian-Project-Keeper`), project `oligocrystal-proof-of-concept`. Read its central note and Status note before substantial work. When work here changes the project durably (launch, new canonical decision, scope change), update Keeper as part of the work. Routine commits don't need a Keeper entry.

## Public brand direction — 2026-12-09

The owner now wants luxury personalized jewellery positioning. Lead with the visual collection, beauty and personal meaning. Preserve the opening gallery image grid. Keep the home page free of technical process explanations, budget-price promises, the research caveat list and FAQ. The short brand vision replaces the former "honest note". Keep availability clear, concept renders labelled and the gallery/product distinction visible. Do not invent precious materials, validated DNA retention, genetic uniqueness or product performance.

## Rules for the whole site

- **No third-party anything.** No analytics, cookies, fonts or CDNs. CSP allows first-party scripts only.
- **No data collection.** The waitlist is a mailto link. Any form, analytics, order flow or sample intake needs a new decision in Keeper and a privacy review first.
- The owner wants help with the websites and positioning here, not unrequested science advice.

## Rules for the Crystal Gallery (`/gallery`, `gallery/`)

- **Call it the Crystal Gallery, not the Archive.** Owner's choice, 2026-11-27.
- **Photos are private until built.** Source photos come from the owner's personal libraries. Their paths, the library list, the selection and the catalogue-number map live only in git-ignored `gallery/.local/`. Never commit source photos, paths or personal folder names. This repo is public until 2026-12-17.
- **Publish only through `gallery/tools/build_gallery.py`, then `gallery/tools/publish-images.mjs`.** The build re-encodes to WebP, which strips EXIF/GPS, and drops near-duplicates. Built photos stay in git-ignored `gallery/.local/published/` and go online only through the upload to R2. The tests and the upload both refuse a photo that carries EXIF. Videos are re-encoded by the same build (FFmpeg) without sound or metadata; the tests and the upload refuse a video with a sound track or location/device metadata (`gallery/tools/mp4-check.mjs`).
- **Catalogue numbers (`OC-####`) stay put between builds**; `gallery/.local/curation.json` keeps them, and new crystals get the next free number. Renumber only when the owner asks, with `build_gallery.py --renumber`, which numbers the Gallery in its current order (first done 2026-12-08, owner's choice).
- **Keep the gallery/product distinction visible.** Gallery images are historical research DNA crystals; the jewelry uses a different salt-based composite. The footer note on the gallery page says so; don't remove it or caption gallery images as products.
