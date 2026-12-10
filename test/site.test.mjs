// Static checks for the OligoCrystal coming-soon site. Node built-ins only.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, existsSync, statSync } from "node:fs";
import { join, dirname, extname } from "node:path";
import { fileURLToPath } from "node:url";
import worker, { FILM, parseRange } from "../src/worker.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "site");

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

// The Crystal Gallery (site/gallery.html, site/gallery/) has its own checks in gallery/test/.
const files = walk(root).filter((f) => !f.startsWith(join(root, "gallery")));
const html = files.filter((f) => extname(f) === ".html");
const svg = files.filter((f) => extname(f) === ".svg");
const read = (f) => readFileSync(f, "utf8");
const visibleText = (s) => s.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

test("no inline styles, style blocks, inline scripts or event handlers (strict CSP)", () => {
  for (const f of [...html, ...svg]) {
    const s = read(f);
    assert.doesNotMatch(s, /\sstyle\s*=/i, `${f} has a style attribute`);
    assert.doesNotMatch(s, /<style[\s>]/i, `${f} has a <style> block`);
    // Only first-party script files are allowed, never inline code.
    for (const [tag] of s.matchAll(/<script\b[^>]*>[\s\S]*?<\/script>/gi)) {
      assert.match(tag, /^<script src="\/[a-z-]+\.js" defer><\/script>$/, `${f}: ${tag}`);
    }
    if (extname(f) === ".svg") assert.doesNotMatch(s, /<script[\s>]/i, `${f} has a <script>`);
    assert.doesNotMatch(s, /\son[a-z]+\s*=/i, `${f} has an inline event handler`);
  }
});

test("no forms: the site collects no personal data", () => {
  for (const f of html) assert.doesNotMatch(read(f), /<(form|input|textarea)[\s>]/i, f);
});

test("CSP and security headers are set for every path", () => {
  const h = read(join(root, "_headers"));
  assert.match(h, /^\/\*$/m);
  const csp = h.match(/Content-Security-Policy: (.+)/)?.[1] ?? "";
  assert.match(csp, /default-src 'none'/);
  assert.match(csp, /frame-ancestors 'none'/);
  assert.doesNotMatch(csp, /unsafe-inline|unsafe-eval/);
  for (const name of ["Strict-Transport-Security", "X-Content-Type-Options", "Referrer-Policy"]) {
    assert.match(h, new RegExp(`^\\s+${name}:`, "m"), name);
  }
});

test("every local link and image resolves", () => {
  for (const f of html) {
    for (const [, ref] of read(f).matchAll(/(?:href|src|poster)="([^"]+)"/g)) {
      if (/^(https?:|mailto:|#)/.test(ref)) continue;
      const path = ref.split(/[?#]/)[0];
      if (!path) continue;
      // Films are served from R2 by src/worker.js, not from site/.
      // Crystal Gallery photos are served from R2 too (checked in gallery/test/).
      if (path.startsWith("/gallery/a/")) {
        assert.match(path, /^\/gallery\/a\/([tf]\/OC-\d{4,}\.webp|[lv]\/OC-\d{4,}\.mp4)$/, `${f} -> ${ref}`);
        continue;
      }
      if (path.startsWith("/films/")) {
        assert.match(path, FILM, `${f} -> ${ref} is not a path the Worker serves`);
        continue;
      }
      assert.ok(existsSync(join(root, path.replace(/^\//, ""))), `${f} -> ${ref}`);
    }
  }
});

test("external links go only to YMG", () => {
  for (const f of html) {
    for (const [, url] of read(f).matchAll(/href="(https?:[^"]+)"/g)) {
      assert.match(url, /^https:\/\/(oligocrystal\.)?ymgconsultingservices\.com\//, `${f} -> ${url}`);
    }
  }
});

test("every image has an alt attribute", () => {
  for (const f of html) {
    for (const [tag] of read(f).matchAll(/<img\b[^>]*>/g)) assert.match(tag, /\balt="/, `${f}: ${tag}`);
  }
});

test("home page presents the collection and vision with clear availability", () => {
  const s = read(join(root, "index.html"));
  for (const id of ["pieces", "story", "waitlist"]) {
    assert.match(s, new RegExp(`id="${id}"`), id);
  }
  const t = visibleText(s);
  assert.match(t, /collection is in development/i);
  assert.match(t, /not taking orders or accepting DNA samples/i);
  assert.match(t, /3D concept renders, not finished jewelry/i);
  assert.doesNotMatch(s, /id="(?:honest|how|faq)"|<details\b/);
  // Hand-written copy only: the showcase block is rebuilt by gallery/tools/build_gallery.py.
  const copy = visibleText(s.replace(/<!-- showcase:start -->[\s\S]*?<!-- showcase:end -->/, ""));
  assert.doesNotMatch(copy, /affordable|honest note|purification|magnesium|ammonium|not yet shown/i);
  assert.match(t, /privacy/i);
});

// Gallery links back to home-page sections (/#id), so check those across pages too.
test("every in-page and home-page anchor link has a target", () => {
  const home = read(join(root, "index.html"));
  for (const f of [...html, join(root, "gallery.html")]) {
    const s = read(f);
    for (const [, page, id] of s.matchAll(/href="(\/)?#([^"]+)"/g)) {
      const target = page ? home : s;
      assert.ok(target.includes(`id="${id}"`), `${f} -> ${page ?? ""}#${id} has no target`);
    }
  }
});

// The research has not validated DNA retention, lattice identity or durability.
// Keep claims that would need that evidence off the site (Keeper DEC-20261126-01).
test("no unvalidated claims", () => {
  const banned = [
    /\bguarantee/i,
    /\bforever\b/i,
    /\bpermanent(ly)?\b/i,
    /\blifetime\b/i,
    /\bproven\b/i,
    /\bscientifically (shown|validated)/i,
    /\bDNA crystals?\b/i,
    /\bcrystalli[sz]ed DNA\b/i,
    /\bpreserv(e|es|ed|ing) your DNA\b/i,
    /\bunique (to you|genetic)/i,
    /\bone of a kind\b/i,
    /\bwaterproof\b/i,
    /\bHIPAA\b/i,
    /\bfully (secure|anonymous)\b/i,
  ];
  for (const f of html) {
    const t = visibleText(read(f)) + " " + (read(f).match(/<title>(.*?)<\/title>/)?.[1] ?? "");
    for (const re of banned) assert.doesNotMatch(t, re, `${f} matches ${re}`);
  }
});

test("scripts are first-party and make no network, storage or cookie calls", () => {
  for (const f of files.filter((x) => extname(x) === ".js")) {
    const s = read(f);
    for (const re of [/fetch\s*\(/, /XMLHttpRequest/, /sendBeacon/, /document\.cookie/,
      /localStorage/, /sessionStorage/, /indexedDB/, /WebSocket/, /https?:\/\//]) {
      assert.doesNotMatch(s, re, `${f} matches ${re}`);
    }
  }
});

test("concept films are muted, inline, have posters and stay small", () => {
  const s = read(join(root, "index.html"));
  const videos = [...s.matchAll(/<video\b[^>]*>/g)].map((m) => m[0]);
  assert.equal(videos.length, 2);
  for (const v of videos) {
    for (const attr of ["muted", "playsinline", "loop", "poster=", "aria-label="]) {
      assert.ok(v.includes(attr), `${attr} missing: ${v}`);
    }
  }
  // Built films live in the git-ignored site/films/ and go to R2; check them when present.
  for (const name of ["necklace", "earrings"]) {
    for (const ext of ["mp4", "webm", "webp"]) {
      assert.match(s, new RegExp(`"/films/${name}\\.${ext}"`), `${name}.${ext} not used`);
      const f = join(root, "films", `${name}.${ext}`);
      if (existsSync(f)) assert.ok(statSync(f).size < 8 * 1024 * 1024, `${f} is over 8 MB`);
    }
  }
  assert.match(read(join(root, "_headers")), /media-src 'self'/);
  assert.match(read(join(root, ".assetsignore")), /^films\/$/m);
});

// A stand-in R2 bucket: enough of get/head (with ranges) for the Worker.
function fakeBucket(objects) {
  const meta = (key) => ({ size: objects[key].length, httpEtag: `"${key}"` });
  return {
    async head(key) { return objects[key] ? meta(key) : null; },
    async get(key, opts = {}) {
      if (!objects[key]) return null;
      const r = opts.range;
      const bytes = r ? objects[key].subarray(r.offset, r.offset + r.length) : objects[key];
      return { ...meta(key), body: bytes };
    },
  };
}
const env = {
  FILMS: fakeBucket({ "necklace.mp4": new Uint8Array(100).map((_, i) => i) }),
  GALLERY: fakeBucket({ "v/OC-0007.mp4": new Uint8Array(50).map((_, i) => i) }),
  ASSETS: { fetch: async () => new Response("static", { status: 404 }) },
};
const get = (path, headers = {}, method = "GET") =>
  worker.fetch(new Request(`https://example.test${path}`, { method, headers }), env);

test("Worker streams films from R2 with byte ranges", async () => {
  let r = await get("/films/necklace.mp4");
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Content-Type"), "video/mp4");
  assert.equal(r.headers.get("Accept-Ranges"), "bytes");
  assert.equal(r.headers.get("X-Content-Type-Options"), "nosniff");
  assert.equal((await r.arrayBuffer()).byteLength, 100);

  r = await get("/films/necklace.mp4", { Range: "bytes=10-19" });
  assert.equal(r.status, 206);
  assert.equal(r.headers.get("Content-Range"), "bytes 10-19/100");
  assert.deepEqual([...new Uint8Array(await r.arrayBuffer())], [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]);

  r = await get("/films/necklace.mp4", { Range: "bytes=-5" });
  assert.equal(r.headers.get("Content-Range"), "bytes 95-99/100");
  r = await get("/films/necklace.mp4", { Range: "bytes=90-" });
  assert.equal(r.headers.get("Content-Length"), "10");
  r = await get("/films/necklace.mp4", { Range: "bytes=200-" });
  assert.equal(r.status, 416);
  r = await get("/films/necklace.mp4", { "If-None-Match": '"necklace.mp4"' });
  assert.equal(r.status, 304);
  r = await get("/films/necklace.mp4", {}, "HEAD");
  assert.equal(r.headers.get("Content-Length"), "100");
});

test("Worker streams Gallery videos from R2 with byte ranges", async () => {
  let r = await get("/gallery/a/v/OC-0007.mp4");
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Content-Type"), "video/mp4");
  assert.equal(r.headers.get("Accept-Ranges"), "bytes");
  assert.equal(r.headers.get("Cross-Origin-Resource-Policy"), "same-origin");
  r = await get("/gallery/a/v/OC-0007.mp4", { Range: "bytes=40-" });
  assert.equal(r.status, 206);
  assert.equal(r.headers.get("Content-Range"), "bytes 40-49/50");
});

test("Worker falls through to the static site for anything else", async () => {
  for (const path of ["/films/earrings.mp4", "/films/other.mp4", "/films/necklace.mov", "/films/../index.html",
    "/gallery/a/l/OC-0007.mp4", "/gallery/a/v/OC-0007.mov", "/gallery/a/x/OC-0007.mp4", "/gallery/a/v/../t/OC-0007.webp"]) {
    assert.equal(await (await get(path)).text(), "static", path);
  }
  assert.deepEqual(parseRange("bytes=0-0", 5), { offset: 0, length: 1 });
  assert.equal(parseRange("bytes=1-2,4-5", 5), null);
  assert.equal(parseRange("items=0-1", 5), null);
});
