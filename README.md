# OligoCrystal

Websites for OligoCrystal, a YMG Consulting Services proof of concept: crystal and glass jewelry with a crystalline insert formed from the customer's purified DNA. It is one website: the jewelry coming-soon page at `/` and the Crystal Gallery at `/gallery`, curated with the tools in [`gallery/`](gallery/README.md).

Live at <https://oligocrystal.ymgconsultingservices.com/>, gallery at <https://oligocrystal.ymgconsultingservices.com/gallery>.

## Brand direction

The home page positions OligoCrystal as personal jewellery in crystal and glass, led by beauty, individuality and emotional meaning. Preserve the opening Crystal Gallery showcase. Below it, use a restrained collection presentation, a short brand vision and an email launch invitation. Avoid budget-price promises, process diagrams and a research FAQ. Keep concept renders labelled and availability explicit; the product remains in development. This direction supersedes the earlier affordable/science-first public positioning (owner request, 9 December 2026).

## What this site is (and is not)

- A static, single-page announcement plus a privacy page. No cookies, no analytics, no forms. The only script is `site/films.js`, first-party, which adds pause buttons to the concept films and respects reduced-motion settings.
- The waitlist is an email link to `hello@ymgconsultingservices.com`. The site itself collects and stores nothing.
- It does not take orders or DNA samples. The product is a proof of concept.

## Layout

| Path | Purpose |
| --- | --- |
| `site/` | Everything that is served: HTML, CSS, SVG art, the gallery page (`gallery.html`, `gallery/`), `_headers` (CSP and security headers), `_redirects`, `robots.txt`, `sitemap.xml` |
| `films/` | Blender scripts that render the 3D concept films (crystal formation, necklace, earrings) and the script that uploads them to R2; see below |
| `wrangler.jsonc`, `src/worker.js` | Cloudflare Worker config with the custom domain. Static files, plus a small script that serves the gallery photos from the private R2 bucket `oligocrystal-gallery-images` and the films from `oligocrystal-films` |
| `test/` | Node built-in tests for links, headers and content rules |
| `gallery/` | The Crystal Gallery's curator, photo build and R2 upload tools, and its tests; see [`gallery/README.md`](gallery/README.md) |
| `.github/workflows/checks.yml` | Runs the site and gallery tests on every pull request and on `main` |

## Work on it

Requires Node 22 or later.

```sh
npm install                       # once
npm test                          # site and gallery checks
npm run dev                       # local preview on http://localhost:8787 (loads built photos into a local R2 copy)
npm run deploy                    # tests, upload new gallery photos to R2, publish (needs a logged-in Cloudflare account)
```

The Content-Security-Policy is `default-src 'none'` with only same-origin scripts, styles, images, media and fonts. Inline styles and scripts will be blocked; put CSS in `site/styles.css`.

## Concept films

The two jewellery films on the home page and the retained formation animation are rendered from procedural Blender scripts in `films/`. There are no downloaded models, textures or HDRIs, so the films can be rebuilt exactly.

- `formation.py`: a DNA strand sinks into a droplet of salt solution, the droplet dries and spherulite crystal fans grow inward from the coffee ring. They are shaded with Michel-Levy interference colours and polarizer extinction. Rendered in Eevee.
- `jewelry.py --piece necklace|earrings`: double-walled glass pendant and drop earrings with crystals that bloom inside the glass and melt back so the clip loops. Rendered in Cycles on the CPU.
- `oc_common.py`, `oc_crystals.py`: shared scene helpers, the crystal generator (growth with impingement) and the crystal shader.

```powershell
winget install BlenderFoundation.Blender Gyan.FFmpeg   # once
py -3.12 films/build_films.py                          # render + encode all (about 3 h on a laptop CPU)
py -3.12 films/build_films.py --only necklace --encode-only
```

Frames go to the git-ignored `.local/films/`. `build_films.py` adds a soft bloom and writes H.264 MP4, VP9 WebM and a WebP poster for each film to the git-ignored `site/films/`, which is not deployed as static files (`site/.assetsignore`). `node films/publish-films.mjs --remote` uploads new or changed films to the R2 bucket `oligocrystal-films` (`npm run deploy` does this too), and `src/worker.js` streams them at `/films/<name>.<mp4|webm|webp>` on the same domain, with byte-range support for video players. Each file must stay under 8 MB. These are concept renders: keep them captioned as such on the site.
