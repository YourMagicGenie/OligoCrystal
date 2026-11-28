// OligoCrystal website Worker.
//
// Everything is static files from site/, except the Crystal Gallery's photos.
// Those live in a private R2 bucket (uploaded by gallery/tools/publish-images.mjs)
// and are served here at /gallery/a/t|f/OC-####.webp, on this same domain, so
// the site stays first-party. Only these photo paths run this code
// (run_worker_first in wrangler.jsonc); nothing is logged or stored.

const PHOTO = /^\/gallery\/a\/([tf])\/(OC-\d{4,})\.webp$/;

// Static files get their headers from site/_headers; Worker responses don't,
// so the photos carry the same protections here.
const HEADERS = {
  "Content-Type": "image/webp",
  "Cache-Control": "public, max-age=86400",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
  "Strict-Transport-Security": "max-age=31536000",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Cross-Origin-Resource-Policy": "same-origin",
};

export default {
  async fetch(request, env) {
    const m = new URL(request.url).pathname.match(PHOTO);
    if (m && (request.method === "GET" || request.method === "HEAD")) {
      const object = await env.GALLERY.get(`${m[1]}/${m[2]}.webp`);
      if (object) {
        const headers = new Headers(HEADERS);
        headers.set("ETag", object.httpEtag);
        if (request.headers.get("If-None-Match") === object.httpEtag) {
          return new Response(null, { status: 304, headers });
        }
        return new Response(request.method === "HEAD" ? null : object.body, { headers });
      }
    }
    // Anything else, including a missing photo, falls through to the static
    // site, which answers with its normal 404 page.
    return env.ASSETS.fetch(request);
  },
};
