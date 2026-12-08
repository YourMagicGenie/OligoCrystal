# OligoCrystal Crystal Gallery

Art-first gallery of the founder's microscope photographs of DNA crystals, part of the OligoCrystal website: https://oligocrystal.ymgconsultingservices.com/gallery

- The page itself is `../site/gallery.html` with `../site/gallery/` (its stylesheet and script). It deploys with the rest of the site.
- The photos are served from the private R2 bucket `oligocrystal-gallery-images` by `../src/worker.js`, at `/gallery/a/t/OC-####.webp` (thumbnail) and `/gallery/a/f/OC-####.webp` (full view).
- `tools/` holds the local curator, the photo scanner, the page build and the R2 upload. The curator and build run only on the curating laptop.

## Curating

Double-click **`Curate.cmd`** (the first run sets up Python packages). The curator opens at http://127.0.0.1:8761/ and keeps running in the background, with no window, until you restart or sign out; double-click again to reopen the page. Its log is `.local/curator.log`. If the photo drive is unplugged, it shows the saved thumbnails and says so.

| Tab | What it is |
|---|---|
| **Gallery** | What the site shows, in this order. Drag to rearrange, or select and press `T` (top), `B` (bottom), `S` (★ hero image: the first starred crystal is the big image at the top of the page), `H` (hide). Red `×N` badges mark similar shots next to each other; **Hide repeats in a row** clears them. |
| **Inbox** | New candidates, best first, with similar shots grouped (coloured underline). `A` adds to the Gallery (at the top), `H` hides. **Keep best of each similar group** hides the rest of each burst. |
| **Hidden** | Never shown on the site. Bring anything back. |

Selecting: click, `Shift`-click for a range, `Ctrl`-click to add one, `Ctrl+A` for all. `Space` or double-click opens a large view; `←`/`→` browse, `A`/`H`/`S` decide.

**Scan for new photos** looks through the photo libraries for new microscope shots; photos already scanned are skipped, so it's quick after the first time. Anything you put in `.local/incoming/` goes straight to the Inbox. So does every photo tagged **Lab Life** or **Crystals** in the Social Media Content Bank Library (`library_csv` and `library_tags` in the config): those skip the microscope test and are marked ● Lab Life or ◆ Crystals; **Show:** in the Inbox switches between all, Library tags and scanner finds. Videos are left out, since the gallery shows photos only. HEIC photos work throughout (`pillow-heif`). Libraries, folders to skip, incoming folders, the Library list and the Inbox threshold are in `.local/config.json`.

**Build site (local)** rebuilds the gallery page from the Gallery order, writes any new photos to `.local/published/`, and runs the gallery checks. **Preview site** shows the result at http://127.0.0.1:8762/gallery . Nothing is online until you deploy.

Catalogue numbers (`OC-####`) stay the same when you rearrange; new crystals get the next free number. To renumber the whole Gallery OC-0001, OC-0002, ... in its current order, run `.venv\Scripts\python.exe -I tools\build_gallery.py --renumber` from this folder, then deploy. Hidden crystals lose their numbers and get a new one if they come back.

## Deploying

From the repo root: `npm install` once, then `npm run deploy`. It runs the tests, then `tools/publish-images.mjs --remote` uploads only new or changed photos to R2 and deletes photos dropped from the Gallery, then `wrangler deploy` publishes the pages.

The site can be deployed from any computer. Where there are no built photos (CI, a fresh clone), the upload step changes nothing and the photos already in R2 stay online.

## Privacy

Source photo paths, library locations, decisions and thumbnails stay in git-ignored `.local/`. Built photos (`.local/published/`) are re-encoded to WebP, which removes EXIF/GPS data. They are checked for metadata by the tests and again before every upload. The R2 bucket is private: photos are reachable only through the site's own address.
