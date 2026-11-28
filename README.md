# OligoCrystal

Websites for OligoCrystal, a YMG Consulting Services proof of concept: crystal and glass jewelry with a crystalline insert formed from the customer's purified DNA. It is one website: the jewelry coming-soon page at `/` and the Crystal Gallery at `/gallery`, curated with the tools in [`gallery/`](gallery/README.md).

Live at <https://oligocrystal.ymgconsultingservices.com/>, gallery at <https://oligocrystal.ymgconsultingservices.com/gallery>.

## What this site is (and is not)

- A static, single-page announcement plus a privacy page. No JavaScript, no cookies, no analytics, no forms.
- The waitlist is an email link to `hello@ymgconsultingservices.com`. The site itself collects and stores nothing.
- It does not take orders or DNA samples. The product is a proof of concept.

## Layout

| Path | Purpose |
| --- | --- |
| `site/` | Everything that is served: HTML, CSS, SVG art, the gallery page (`gallery.html`, `gallery/`), `_headers` (CSP and security headers), `_redirects`, `robots.txt`, `sitemap.xml` |
| `wrangler.jsonc`, `src/worker.js` | Cloudflare Worker config with the custom domain. Static files, plus a small script that serves the gallery photos from the private R2 bucket `oligocrystal-gallery-images` |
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

The Content-Security-Policy is `default-src 'none'` with only same-origin styles, images and fonts. Inline styles and scripts will be blocked; put CSS in `site/styles.css`.
