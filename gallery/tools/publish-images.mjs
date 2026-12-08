// Upload the Crystal Gallery's built photos and videos to the private R2 bucket
// the site serves them from (/gallery/a/t|f/OC-####.webp and
// /gallery/a/l|v/OC-####.mp4, see src/worker.js).
//
//   node gallery/tools/publish-images.mjs --remote   the live bucket (npm run deploy does this)
//   node gallery/tools/publish-images.mjs --local    wrangler dev's local copy, for previews
//
// Only new or changed photos are sent, and photos dropped from the Gallery are
// deleted. Every photo is checked for EXIF/GPS metadata first, and every video
// for sound and location/device metadata (mp4-check.mjs). On a computer
// without built photos (CI, a fresh clone) it changes nothing: the photos
// already in R2 stay as they are, so the site can be deployed from anywhere.
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { join, dirname } from "node:path";
import { mp4Problems } from "./mp4-check.mjs";

// Folder: [file type, Content-Type]. t thumbnail, f full view or video poster,
// l a video's wall loop, v its full clip.
const KINDS = { t: ["webp", "image/webp"], f: ["webp", "image/webp"], l: ["mp4", "video/mp4"], v: ["mp4", "video/mp4"] };

const repo = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const published = join(repo, "gallery", ".local", "published");
const target = process.argv.includes("--remote") ? "remote" : process.argv.includes("--local") ? "local" : null;
if (!target) {
  console.error("Say where to upload: --remote (live) or --local (wrangler dev).");
  process.exit(2);
}

const bucket = readFileSync(join(repo, "wrangler.jsonc"), "utf8").match(/"binding":\s*"GALLERY",\s*"bucket_name":\s*"([^"]+)"/)?.[1];
if (!bucket) throw new Error("no GALLERY R2 bucket in wrangler.jsonc");

if (!existsSync(published)) {
  console.log("No built gallery photos on this computer; the R2 bucket is left as it is.");
  process.exit(0);
}

// What is on disk now.
const local = {};
for (const [size, [ext]] of Object.entries(KINDS)) {
  const dir = join(published, size);
  if (!existsSync(dir)) continue;
  for (const name of readdirSync(dir).filter((n) => /^OC-\d{4,}\.(webp|mp4)$/.test(n) && n.endsWith(`.${ext}`))) {
    const path = join(dir, name);
    const bytes = readFileSync(path);
    const head = bytes.subarray(0, 64 * 1024).toString("latin1");
    if (ext === "webp" && (head.includes("EXIF") || head.includes("Exif\0\0"))) {
      console.error(`${size}/${name} carries EXIF metadata. Rebuild it with gallery/tools/build_gallery.py.`);
      process.exit(1);
    }
    const problems = ext === "mp4" ? mp4Problems(bytes) : [];
    if (problems.length) {
      console.error(`${size}/${name}: ${problems.join("; ")}. Rebuild it with gallery/tools/build_gallery.py.`);
      process.exit(1);
    }
    local[`${size}/${name}`] = { path, hash: createHash("sha256").update(bytes).digest("hex") };
  }
}

// The page must not point at a photo we don't have.
const page = readFileSync(join(repo, "site", "gallery.html"), "utf8");
const missing = [...page.matchAll(/\/gallery\/a\/([tf]\/OC-\d{4,}\.webp|[lv]\/OC-\d{4,}\.mp4)/g)].map((m) => m[1]).filter((k) => !local[k]);
if (missing.length) {
  console.error(`site/gallery.html uses photos that aren't built here: ${[...new Set(missing)].join(", ")}`);
  process.exit(1);
}

const manifestPath = join(repo, "gallery", ".local", `r2-${target}.json`);
const sent = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, "utf8")) : {};

const cli = join(repo, "node_modules", "wrangler", "bin", "wrangler.js");
if (!existsSync(cli)) {
  console.error("wrangler isn't installed here: run npm install at the repo root first.");
  process.exit(1);
}

function wrangler(...args) {
  // Brief network errors ("fetch failed") are common on a long upload: retry a few times.
  for (let attempt = 1; ; attempt++) {
    const r = spawnSync(process.execPath, [cli, "r2", "object", ...args, `--${target}`], { cwd: repo, stdio: ["ignore", "pipe", "pipe"], encoding: "utf8" });
    if (r.status === 0) return;
    if (attempt >= 5) {
      console.error(r.stdout + r.stderr);
      throw new Error(`wrangler r2 object ${args[0]} failed`);
    }
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 5000 * attempt);
  }
}

let up = 0, gone = 0;
try {
  for (const [key, { path, hash }] of Object.entries(local)) {
    if (sent[key] === hash) continue;
    wrangler("put", `${bucket}/${key}`, "--file", path, "--content-type", KINDS[key[0]][1], "--cache-control", "public,max-age=86400");
    sent[key] = hash;
    up++;
    // Save as we go, so a stopped upload resumes where it left off.
    writeFileSync(manifestPath, JSON.stringify(sent, null, 1));
    process.stdout.write(`\r${up} uploaded…`);
  }
  for (const key of Object.keys(sent)) {
    if (local[key]) continue;
    wrangler("delete", `${bucket}/${key}`);
    delete sent[key];
    gone++;
  }
} finally {
  writeFileSync(manifestPath, JSON.stringify(sent, null, 1));
}
console.log(`Gallery photos and videos (${target}): ${up} uploaded, ${gone} removed, ${Object.keys(local).length} in the bucket.`);
