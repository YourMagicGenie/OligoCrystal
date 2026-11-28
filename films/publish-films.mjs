// Upload the built concept films to the private R2 bucket the site serves them
// from (/films/<name>.mp4|webm|webp, see src/worker.js).
//
//   node films/publish-films.mjs --remote   the live bucket (npm run deploy does this)
//   node films/publish-films.mjs --local    wrangler dev's local copy, for previews
//
// Only new or changed files are sent. Every file must be under 8 MB, so the
// whole set stays under about 72 MB, far inside R2's free 10 GB. On a computer
// without built films (CI, a fresh clone, a render still running) it changes
// nothing: the films already in R2 stay as they are.
import { readFileSync, writeFileSync, existsSync, mkdirSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { join, dirname } from "node:path";

const NAMES = ["formation", "necklace", "earrings"];
const TYPES = { mp4: "video/mp4", webm: "video/webm", webp: "image/webp" };
const MAX = 8 * 1024 * 1024;

const repo = join(dirname(fileURLToPath(import.meta.url)), "..");
const built = join(repo, "site", "films");
const target = process.argv.includes("--remote") ? "remote" : process.argv.includes("--local") ? "local" : null;
if (!target) {
  console.error("Say where to upload: --remote (live) or --local (wrangler dev).");
  process.exit(2);
}

const bucket = readFileSync(join(repo, "wrangler.jsonc"), "utf8")
  .match(/"binding":\s*"FILMS",\s*"bucket_name":\s*"([^"]+)"/)?.[1];
if (!bucket) throw new Error("no FILMS R2 bucket in wrangler.jsonc");

// Upload a film only once all three of its files are built, so the page never
// points at a half-uploaded film.
const local = {};
let total = 0;
for (const name of NAMES) {
  const paths = Object.keys(TYPES).map((ext) => [`${name}.${ext}`, join(built, `${name}.${ext}`)]);
  if (!paths.every(([, p]) => existsSync(p))) continue;
  for (const [key, path] of paths) {
    const size = statSync(path).size;
    if (size >= MAX) {
      console.error(`site/films/${key} is ${(size / 1048576).toFixed(1)} MB; films must stay under 8 MB. Re-encode it smaller.`);
      process.exit(1);
    }
    total += size;
    local[key] = { path, hash: createHash("sha256").update(readFileSync(path)).digest("hex") };
  }
}
if (!Object.keys(local).length) {
  console.log("No built films on this computer; the R2 bucket is left as it is.");
  process.exit(0);
}

const manifestDir = join(repo, ".local");
mkdirSync(manifestDir, { recursive: true });
const manifestPath = join(manifestDir, `films-r2-${target}.json`);
const sent = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, "utf8")) : {};

const cli = join(repo, "node_modules", "wrangler", "bin", "wrangler.js");
if (!existsSync(cli)) {
  console.error("wrangler isn't installed here: run npm install at the repo root first.");
  process.exit(1);
}

let up = 0;
try {
  for (const [key, { path, hash }] of Object.entries(local)) {
    if (sent[key] === hash) continue;
    const ext = key.split(".").pop();
    const r = spawnSync(process.execPath, [cli, "r2", "object", "put", `${bucket}/${key}`, "--file", path,
      "--content-type", TYPES[ext], "--cache-control", "public,max-age=86400", `--${target}`],
      { cwd: repo, stdio: ["ignore", "pipe", "pipe"], encoding: "utf8" });
    if (r.status !== 0) {
      console.error(r.stdout + r.stderr);
      throw new Error(`uploading ${key} failed`);
    }
    sent[key] = hash;
    up++;
    // Save as we go, so a stopped upload resumes where it left off.
    writeFileSync(manifestPath, JSON.stringify(sent, null, 1));
  }
} finally {
  writeFileSync(manifestPath, JSON.stringify(sent, null, 1));
}
const films = new Set(Object.keys(local).map((k) => k.split(".")[0]));
console.log(`Films (${target}): ${up} files uploaded; ${[...films].join(", ")} ready (${(total / 1048576).toFixed(1)} MB).`);
