// OligoCrystal website Worker.
//
// Everything is static files from site/, except two kinds of media kept in
// private R2 buckets and served here on this same domain, so the site stays
// first-party:
//   - the Crystal Gallery's photos, /gallery/a/t|f/OC-####.webp, and its
//     videos, /gallery/a/l|v/OC-####.mp4 (wall loop | full clip)
//     (bucket GALLERY, uploaded by gallery/tools/publish-images.mjs)
//   - the concept films and their posters, /films/<name>.mp4|webm|webp
//     (bucket FILMS, uploaded by films/publish-films.mjs)
// Only these paths run this code (run_worker_first in wrangler.jsonc);
// nothing is logged or stored.

const PHOTO = /^\/gallery\/a\/([tf])\/(OC-\d{4,})\.webp$/;
export const CLIP = /^\/gallery\/a\/([lv])\/(OC-\d{4,})\.mp4$/;
export const FILM = /^\/films\/(formation|necklace|earrings)\.(mp4|webm|webp)$/;
const FILM_TYPES = { mp4: "video/mp4", webm: "video/webm", webp: "image/webp" };

// Static files get their headers from site/_headers; Worker responses don't,
// so the media carry the same protections here.
const BASE = {
  "Cache-Control": "public, max-age=86400",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
  "Strict-Transport-Security": "max-age=31536000",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Cross-Origin-Resource-Policy": "same-origin",
};

function baseHeaders(type, object) {
  const headers = new Headers(BASE);
  headers.set("Content-Type", type);
  headers.set("ETag", object.httpEtag);
  return headers;
}

async function photo(request, env, key) {
  const object = await env.GALLERY.get(key);
  if (!object) return null;
  const headers = baseHeaders("image/webp", object);
  if (request.headers.get("If-None-Match") === object.httpEtag) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(request.method === "HEAD" ? null : object.body, { headers });
}

// Video players (Safari above all) fetch films in byte ranges, so this answers
// Range requests with 206 Partial Content.
async function film(request, bucket, key, type) {
  const meta = await bucket.head(key);
  if (!meta) return null;
  const headers = baseHeaders(type, meta);
  headers.set("Accept-Ranges", "bytes");
  if (request.headers.get("If-None-Match") === meta.httpEtag) {
    return new Response(null, { status: 304, headers });
  }
  const size = meta.size;
  const range = parseRange(request.headers.get("Range"), size);
  if (range === "invalid") {
    headers.set("Content-Range", `bytes */${size}`);
    return new Response(null, { status: 416, headers });
  }
  if (request.method === "HEAD") {
    headers.set("Content-Length", String(size));
    return new Response(null, { headers });
  }
  if (!range) {
    const object = await bucket.get(key);
    if (!object) return null;
    headers.set("Content-Length", String(size));
    return new Response(object.body, { headers });
  }
  const object = await bucket.get(key, { range });
  if (!object) return null;
  headers.set("Content-Range", `bytes ${range.offset}-${range.offset + range.length - 1}/${size}`);
  headers.set("Content-Length", String(range.length));
  return new Response(object.body, { status: 206, headers });
}

// One "bytes=a-b", "bytes=a-" or "bytes=-n" range; anything else is ignored
// (whole file), and a range that starts past the end is "invalid" (416).
export function parseRange(header, size) {
  const m = header && header.trim().match(/^bytes=(\d*)-(\d*)$/);
  if (!m || (m[1] === "" && m[2] === "")) return null;
  let start, end;
  if (m[1] === "") {
    const n = Number(m[2]);
    if (n === 0) return "invalid";
    start = Math.max(0, size - n);
    end = size - 1;
  } else {
    start = Number(m[1]);
    end = m[2] === "" ? size - 1 : Math.min(Number(m[2]), size - 1);
  }
  if (start >= size || end < start) return "invalid";
  return { offset: start, length: end - start + 1 };
}

export default {
  async fetch(request, env) {
    if (request.method === "GET" || request.method === "HEAD") {
      const path = new URL(request.url).pathname;
      let response = null;
      const p = path.match(PHOTO);
      if (p) response = await photo(request, env, `${p[1]}/${p[2]}.webp`);
      const f = path.match(FILM);
      if (f) response = await film(request, env.FILMS, `${f[1]}.${f[2]}`, FILM_TYPES[f[2]]);
      const c = path.match(CLIP);
      if (c) response = await film(request, env.GALLERY, `${c[1]}/${c[2]}.mp4`, "video/mp4");
      if (response) return response;
    }
    // Anything else, including missing media, falls through to the static
    // site, which answers with its normal 404 page.
    return env.ASSETS.fetch(request);
  },
};
