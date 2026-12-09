import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker from "../../src/worker.js";

test("published gallery and showcase media bypass old cached URLs", () => {
  for (const page of ["gallery.html", "index.html"]) {
    const html = readFileSync(new URL("../../site/" + page, import.meta.url), "utf8");
    const urls = [...html.matchAll(/\/gallery\/a\/[tflv]\/OC-\d+\.(?:webp|mp4)[^"]*/g)];
    assert.ok(urls.length);
    for (const [url] of urls) assert.match(url, /\?v=(?:curation-20261208|[a-f0-9]{20})$/);
    if (page === "gallery.html") {
      for (const [tile] of html.matchAll(/<li data-colour=.*?<\/li>/g)) {
        const id = tile.match(/data-id="(OC-\d+)"/)?.[1];
        assert.ok(id);
        for (const [, assetId] of tile.matchAll(/\/gallery\/a\/[tflv]\/(OC-\d+)\./g)) assert.equal(assetId, id);
      }
    }
  }
});

test("versioned URLs still resolve to the original R2 keys", async () => {
  for (const kind of ["t", "f"]) {
    const key = kind + "/OC-0006.webp";
    const env = { GALLERY: { get: async actual => {
      assert.equal(actual, key);
      return { httpEtag: '"example"', body: "current image" };
    } } };
    const response = await worker.fetch(new Request("https://example.com/gallery/a/" + key + "?v=curation-20261208"), env);
    assert.equal(response.status, 200);
    assert.equal(await response.text(), "current image");
  }
});
