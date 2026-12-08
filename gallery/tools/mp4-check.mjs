// Checks a built Gallery video before it can go online: it must have no
// sound track (sound can carry voices) and no location, device or date
// metadata, and it must start playing before it has fully downloaded (the
// index, "moov", comes before the media, "mdat"). build_gallery.py makes
// videos this way; this catches anything that slipped through.
const FORBIDDEN = [
  ["©xyz", "location"],
  ["com.apple.quicktime", "Apple camera (location, device)"],
  ["©mak", "camera make"],
  ["©mod", "camera model"],
  ["©day", "date"],
];

// Top-level boxes: [type, start, end].
function boxes(buf) {
  const out = [];
  for (let at = 0; at + 8 <= buf.length;) {
    let size = buf.readUInt32BE(at);
    const type = buf.toString("latin1", at + 4, at + 8);
    if (size === 1) size = Number(buf.readBigUInt64BE(at + 8));
    else if (size === 0) size = buf.length - at;
    if (size < 8) break;
    out.push([type, at, Math.min(at + size, buf.length)]);
    at += size;
  }
  return out;
}

export function mp4Problems(buf) {
  const top = boxes(buf);
  const moov = top.find(([t]) => t === "moov");
  const mdat = top.findIndex(([t]) => t === "mdat");
  if (!moov) return ["not an MP4 (no moov box)"];
  const problems = [];
  if (mdat >= 0 && top.indexOf(moov) > mdat) problems.push("moov after mdat: not web-optimised (+faststart)");
  const head = buf.toString("latin1", moov[1], moov[2]);
  for (let i = head.indexOf("hdlr"); i >= 0; i = head.indexOf("hdlr", i + 4)) {
    if (head.slice(i + 12, i + 16) === "soun") problems.push("has a sound track");
  }
  for (const [needle, what] of FORBIDDEN) if (head.includes(needle)) problems.push(`carries ${what} metadata`);
  return [...new Set(problems)];
}
