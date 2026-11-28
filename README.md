# OligoCrystal

Websites for OligoCrystal, a YMG Consulting Services proof of concept: crystal and glass jewelry with a crystalline insert formed from the customer's purified DNA. The repo root is the coming-soon site; [`gallery/`](gallery/README.md) is the Crystal Gallery.

Live at <https://oligocrystal.ymgconsultingservices.com/>.

## What this site is (and is not)

- A static, single-page announcement plus a privacy page. No cookies, no analytics, no forms. The only script is `site/films.js`, first-party, which adds pause buttons to the concept films and respects reduced-motion settings.
- The waitlist is an email link to `hello@ymgconsultingservices.com`. The site itself collects and stores nothing.
- It does not take orders or DNA samples. The product is a proof of concept.

## Layout

| Path | Purpose |
| --- | --- |
| `site/` | Everything that is served: HTML, CSS, SVG art, the concept films in `site/films/`, `_headers` (CSP and security headers), `robots.txt` |
| `films/` | Blender scripts that render the 3D concept films (crystal formation, necklace, earrings); see below |
| `wrangler.jsonc` | Cloudflare Workers static-assets config with the custom domain; no Worker script, no bindings |
| `test/` | Node built-in tests for links, headers and content rules |
| `gallery/` | The OligoCrystal Crystal Gallery, a separate site at <https://crystals.ymgconsultingservices.com/> with its own curator and Worker; see [`gallery/README.md`](gallery/README.md) |
| `.github/workflows/checks.yml` | Runs both sites' tests on every pull request and on `main` |

## Work on it

Requires Node 22 or later.

```sh
npm test                          # node --test, no install needed
npx wrangler@4.160.0 dev          # local preview on http://localhost:8787
npx wrangler@4.160.0 deploy       # publish (needs a logged-in Cloudflare account)
```

The Content-Security-Policy is `default-src 'none'` with only same-origin scripts, styles, images, media and fonts. Inline styles and scripts will be blocked; put CSS in `site/styles.css`.

## Concept films

The three looping films on the home page are rendered from procedural Blender scripts in `films/`. There are no downloaded models, textures or HDRIs, so the films can be rebuilt exactly.

- `formation.py`: a DNA strand sinks into a droplet of salt solution, the droplet dries and spherulite crystal fans grow inward from the coffee ring. They are shaded with Michel-Levy interference colours and polarizer extinction. Rendered in Eevee.
- `jewelry.py --piece necklace|earrings`: double-walled glass pendant and drop earrings with crystals that bloom inside the glass and melt back so the clip loops. Rendered in Cycles on the CPU.
- `oc_common.py`, `oc_crystals.py`: shared scene helpers, the crystal generator (growth with impingement) and the crystal shader.

```powershell
winget install BlenderFoundation.Blender Gyan.FFmpeg   # once
py -3.12 films/build_films.py                          # render + encode all (about 3 h on a laptop CPU)
py -3.12 films/build_films.py --only necklace --encode-only
```

Frames go to the git-ignored `.local/films/`. `build_films.py` adds a soft bloom and writes H.264 MP4, VP9 WebM and a WebP poster for each film to `site/films/`. These are concept renders: keep them captioned as such on the site.
