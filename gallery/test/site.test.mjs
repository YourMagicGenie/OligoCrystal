// Checks for the Crystal Gallery page (site/gallery.html) on the OligoCrystal
// website. Node built-ins only (no npm install in CI).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, existsSync } from "node:fs";

const site = new URL("../../site/", import.meta.url);
const published = new URL("../.local/published/", import.meta.url);
const read = (p) => readFileSync(new URL(p, site), "utf8");
const page = read("gallery.html");
const css = read("gallery/gallery.css");
const js = read("gallery/gallery.js");

test("the page has a title, viewport, its own stylesheet and canonical address", () => {
  assert.match(page, /<title>[^<]+<\/title>/);
  assert.match(page, /name="viewport"/);
  assert.match(page, /<link rel="stylesheet" href="\/gallery\/gallery.css">/);
  assert.match(page, /rel="canonical" href="https:\/\/oligocrystal\.ymgconsultingservices\.com\/gallery"/);
  assert.doesNotMatch(page, /crystals\.ymgconsultingservices\.com/);
});

test("no inline styles, inline scripts or event handlers (strict CSP)", () => {
  assert.doesNotMatch(page, /\sstyle\s*=|<style[\s>]/i);
  assert.doesNotMatch(page, /\son[a-z]+\s*=/i);
  for (const [tag] of page.matchAll(/<script\b[^>]*>[\s\S]*?<\/script>/gi)) {
    assert.equal(tag, '<script src="/gallery/gallery.js" defer></script>');
  }
});

test("no forms, and no third-party scripts, styles, fonts or images", () => {
  assert.doesNotMatch(page, /<(form|input|textarea)[\s>]/i);
  for (const [, url] of page.matchAll(/<(?:script|link(?! rel="canonical")|img)[^>]+(?:src|href)="([^"]+)"/g)) {
    assert.doesNotMatch(url, /^(https?:)?\/\//, url);
  }
  for (const [, url] of page.matchAll(/href="(https?:[^"]+)"/g)) {
    assert.match(url, /^https:\/\/(oligocrystal\.)?ymgconsultingservices\.com\//, url);
  }
  assert.doesNotMatch(css, /@import|url\(\s*["']?(https?:)?\/\//);
  for (const re of [/fetch\s*\(/, /XMLHttpRequest/, /sendBeacon/, /document\.cookie/, /localStorage/, /sessionStorage/, /indexedDB/, /WebSocket/, /https?:\/\//]) {
    assert.doesNotMatch(js, re);
  }
});

test("every local link resolves (photos are served from R2, checked below)", () => {
  for (const [, ref] of page.matchAll(/(?:href|src)="([^"]+)"/g)) {
    if (/^(https?:|mailto:|#)/.test(ref) || ref.startsWith("/gallery/a/")) continue;
    const path = ref.split("#")[0];
    if (path === "/" || path === "/gallery") continue;
    assert.ok(existsSync(new URL("." + path, site)), ref);
  }
});

test("photo addresses are only catalogue-numbered WebP files", () => {
  for (const [, ref] of page.matchAll(/(?:href|src)="(\/gallery\/a\/[^"]+)"/g)) {
    assert.match(ref, /^\/gallery\/a\/[tf]\/OC-\d{4,}\.webp$/, ref);
  }
});

test("The Gallery is the first link in both top bars", () => {
  for (const [name, html, href] of [["index.html", read("index.html"), "/gallery"], ["gallery.html", page, "/gallery"]]) {
    const nav = html.match(/<nav aria-label="Sections">([\s\S]*?)<\/nav>/)[1];
    const first = nav.match(/<a [^>]*>[^<]*<\/a>/)[0];
    assert.match(first, new RegExp(`href="${href}"[^>]*>The Gallery<`), name);
  }
  assert.match(page, /href="\/gallery" aria-current="page">The Gallery</);
});

test("the wall pages 25 crystals at a time, five per row", () => {
  assert.match(js, /const PAGE = 25;/);
  assert.match(js, /IntersectionObserver/);
  assert.match(css, /\.wall \{[^}]*grid-template-columns: repeat\(5, 1fr\)/);
  assert.match(page, /<p class="more" id="more" hidden>/);
  assert.doesNotMatch(page, /class="plate"/);
});

test("other spellings redirect to /gallery", () => {
  const r = read("_redirects");
  for (const p of ["/TheGallery", "/thegallery", "/the-gallery", "/Gallery"]) {
    assert.match(r, new RegExp(`^${p} /gallery 301$`, "m"), p);
  }
});

test("the footer keeps gallery crystals distinct from the jewelry", () => {
  const foot = page.match(/<footer[\s\S]*?<\/footer>/)[0];
  assert.match(foot, /DNA crystals from the founder's research/);
  assert.match(foot, /different, salt-based crystalline material/);
  assert.doesNotMatch(page, /alt="[^"]*\b(necklace|earring|pendant|jewelry)\b/i);
});

test("gallery counts match the wall", () => {
  const tiles = (page.match(/<li data-colour=/g) || []).length;
  const counts = [...page.matchAll(/<span class="count">([\d,]+)<\/span>/g)].map((m) => Number(m[1].replace(/,/g, "")));
  assert.ok(counts.length >= 2);
  for (const c of counts) assert.equal(c, tiles);
});

test("the home page shows the top 5–20 crystals first, kept distinct from the jewelry", () => {
  const home = read("index.html");
  const show = home.match(/<!-- showcase:start -->([\s\S]*?)<!-- showcase:end -->/)[1];
  const tiles = [...show.matchAll(/<img src="(\/gallery\/a\/t\/OC-\d{4,}\.webp)"/g)].map((m) => m[1]);
  assert.ok(tiles.length >= 5 && tiles.length <= 20, `${tiles.length} crystals`);
  for (const t of tiles) assert.ok(page.includes(`src="${t}"`), `${t} is not on the gallery wall`);
  assert.ok(home.indexOf("showcase:start") < home.indexOf('id="pieces"'), "showcase comes before the jewelry");
  const wall = (page.match(/<li data-colour=/g) || []).length;
  assert.match(home, new RegExp(`<span class="count">${wall.toLocaleString("en-US")}</span>`));
  const fig = home.match(/<figure class="showcase">[\s\S]*?<\/figure>/)[0];
  assert.match(fig, /different, salt-based crystalline material/);
});

// Built photos live only on the curating laptop (git-ignored), so these run
// there before every upload and are skipped in CI.
const built = existsSync(published) || "photos not built on this computer";

test("every photo the page uses is built here", { skip: built !== true && built }, () => {
  for (const [, key] of page.matchAll(/\/gallery\/a\/([tf]\/OC-\d{4,}\.webp)/g)) {
    assert.ok(existsSync(new URL(key, published)), key);
  }
});

test("built photos carry no EXIF/GPS metadata", { skip: built !== true && built }, () => {
  for (const d of ["t/", "f/"]) {
    const dir = new URL(d, published);
    if (!existsSync(dir)) continue;
    for (const f of readdirSync(dir)) {
      const head = readFileSync(new URL(f, dir)).subarray(0, 64 * 1024).toString("latin1");
      assert.ok(!head.includes("EXIF") && !head.includes("Exif\0\0"), `${d}${f} has EXIF`);
    }
  }
});
