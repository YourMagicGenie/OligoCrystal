"""Build the public Crystal Gallery from the curator's decisions.

Input  .local/curation.json   made by tools/curate.py (Gallery order, stars)
Output .local/published/t/OC-####.webp  square thumbnail, 360 px (private until uploaded)
       .local/published/f/OC-####.webp  square full view, 1600 px (a video's poster frame)
       .local/published/l/OC-####.mp4   a video's silent wall loop, 360 px, a few seconds
       .local/published/v/OC-####.mp4   a video's full clip, silent, square, under 8 MB
       ../site/gallery.html  regenerated between markers
       ../site/index.html    the home page's showcase of top crystals, between markers

The photos go online only when tools/publish-images.mjs uploads them to R2
(npm run deploy at the repo root does that); the site serves them at /gallery/a/.

The wall follows the Gallery order exactly; the first starred crystal is the
hero image at the top of the page. The home page shows the top SHOWCASE
crystals: starred ones first, then the rest in Gallery order. Re-encoding to WebP drops all EXIF/GPS
metadata, so no location or device data is published. Videos are re-encoded
with FFmpeg without their sound or metadata (no location, device or dates). Catalogue numbers stay
put between builds: once a photo has one it keeps it, and new crystals get the
next free number.

--renumber renumbers the whole Gallery OC-0001, OC-0002, ... in its current
order (owner's choice, 2026-12-08), renaming the built photos instead of
re-encoding them. Hidden crystals lose their numbers; one brought back later
gets the next free number. Run it only when the owner asks: numbers that were
online before point at different crystals afterwards.

Usage: python -I tools/build_gallery.py [--renumber]
"""
import hashlib, html, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gallery_lib as lib  # noqa: E402

OUT = lib.PUBLISHED
THUMB, FULL = 360, 1600
LOOP_SECONDS, CLIP_SECONDS, CLIP_MAX = 6, 60, 8 * 1024 * 1024
KINDS = {"t": ".webp", "f": ".webp", "l": ".mp4", "v": ".mp4"}  # built file per folder
SHOWCASE = 12  # crystals on the home page
HOME = lib.SITE / "index.html"
COLOURS = [  # (name, hue centre in degrees)
    ("red", 0), ("amber", 35), ("gold", 55), ("green", 120), ("teal", 175),
    ("blue", 220), ("violet", 270), ("magenta", 315),
]


def colour_of(im):
    a = np.asarray(im.convert("RGB").resize((64, 64)), dtype=np.float32) / 255
    mx, mn = a.max(2), a.min(2)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    m = (s > 0.45) & (mx > 0.3)
    if m.mean() < 0.02:
        return "white"
    r, g, b = a[..., 0][m], a[..., 1][m], a[..., 2][m]
    hue = (np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) + 360) % 360
    w = s[m] * mx[m]
    return max(COLOURS, key=lambda c: (w * np.cos(np.radians(hue - c[1]))).clip(0).sum())[0]


def square(im):
    # Eyepiece shots are portrait frames around a round field; a centred
    # square keeps the whole field and gives an even gallery wall.
    w, h = im.size
    s = min(w, h)
    return im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))


def save(im, edge, dest):
    c = square(im)
    c.thumbnail((edge, edge), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    c.save(dest, "WEBP", quality=80, method=6)  # no exif= argument: metadata dropped
    return list(c.size)


# No sound (it can carry voices), no metadata (location, device, dates) and no chapters.
CLEAN = ["-an", "-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact",
         "-flags:v", "+bitexact", "-movflags", "+faststart", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "high"]


def encode(src, dest, edge, crf, start=0.0, seconds=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.stem + ".tmp.mp4")
    cmd = [lib.tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{start:.2f}", "-i", str(src)]
    if seconds:
        cmd += ["-t", f"{seconds:.2f}"]
    # Centred square, like the photos: eyepiece footage is a round field in a portrait frame.
    vf = f"crop='min(iw,ih)':'min(iw,ih)',scale='min({edge},iw)':-2:flags=lanczos"
    cmd += ["-vf", vf, "-r", "30", *CLEAN, "-preset", "medium", "-crf", str(crf), str(tmp)]
    subprocess.run(cmd, check=True, timeout=1800, creationflags=lib.NO_WINDOW)
    tmp.replace(dest)


def build_video(src, it, cid):
    """The wall loop and the full clip; the full clip shrinks until it is under CLIP_MAX.
    A video trimmed in the curator keeps only its in..out seconds."""
    dur = it.get("dur") or lib.probe(src)[2]
    a, b = video_span(it, dur)
    span = b - a
    t = it.get("t")
    if t is None or not a <= t <= b:
        t = a + span / 3
    start = max(a, min(t - LOOP_SECONDS / 2, b - LOOP_SECONDS))
    encode(src, OUT / "l" / f"{cid}.mp4", THUMB, 30, start, min(LOOP_SECONDS, span))
    clip = OUT / "v" / f"{cid}.mp4"
    for edge, crf in ((1080, 26), (900, 28), (720, 30), (540, 32)):
        encode(src, clip, edge, crf, start=a, seconds=min(CLIP_SECONDS, span))
        if clip.stat().st_size <= CLIP_MAX:
            break
    else:
        clip.unlink()
        raise RuntimeError(f"{cid}: the clip stays over {CLIP_MAX // 2**20} MB")
    return round(min(CLIP_SECONDS, span), 1)


def video_span(it, dur):
    """The part of a video that goes on the site: its curator trim, or all of it."""
    a = max(0.0, float(it.get("in") or 0))
    b = min(float(it.get("out") or dur), dur) if dur else float(it.get("out") or 0)
    return (a, b) if b - a >= 1 else (0.0, dur)


def built(it, cid):
    kinds = ("t", "f", "l", "v") if it.get("kind") == "video" else ("t", "f")
    return all((OUT / k / f"{cid}{KINDS[k]}").exists() for k in kinds)


def media_url(kind, cid):
    """Version public URLs by actual encoded bytes, not reusable catalogue IDs."""
    name = f"{cid}{KINDS[kind]}"
    digest = hashlib.sha256((OUT / kind / name).read_bytes()).hexdigest()[:20]
    return f"/gallery/a/{kind}/{name}?v={digest}"


def inject(marker, content, inline=False, p=None):
    p = p or lib.PAGE
    s = p.read_text(encoding="utf-8")
    pat = re.compile(rf"(<!-- {marker}:start -->).*?(<!-- {marker}:end -->)", re.S)
    if not pat.search(s):
        sys.exit(f"marker {marker} missing in {p.name}")
    nl = "" if inline else "\n"
    p.write_text(pat.sub(lambda m: m.group(1) + nl + content + nl + m.group(2), s), encoding="utf-8")


def year_of(it, src):
    d = it.get("date")
    if d:
        return int(d[:4])
    return datetime.fromtimestamp(os.path.getmtime(src)).year


def renumber(cur, shown):
    """Number the Gallery OC-0001... in its order; move built photos to their new names."""
    new = {s: f"OC-{i:04d}" for i, s in enumerate(shown, 1)}
    stationary = set()
    moves = []  # (old id, new id) for built photos that change name
    for s, it in cur["items"].items():
        old = it.get("id")
        if s in new:
            if old and old != new[s]:
                moves.append((old, new[s]))
            if old == new[s]:
                stationary.add(old)
            if not old:
                it.pop("pub", None)
            it["id"] = new[s]
        elif old:
            it["id"] = None  # hidden: renumbered if it comes back
    # Two steps, through temporary names, so no rename overwrites a photo still to move.
    # Clear abandoned destinations before restoring staged assets. Otherwise a
    # newly numbered item can inherit a hidden item’s old files.
    destinations = set(new.values())
    for d, ext in KINDS.items():
        staged = []
        for old, nid in moves:
            src = OUT / d / f"{old}{ext}"
            if src.exists():
                tmp = src.with_name(f"renumber-{nid}{ext}")
                src.replace(tmp)
                staged.append((tmp, OUT / d / f"{nid}{ext}"))
        for cid in destinations - stationary:
            (OUT / d / f"{cid}{ext}").unlink(missing_ok=True)
        for tmp, dest in staged:
            tmp.replace(dest)
    lib.save_curation(cur)
    print(f"renumbered {len(shown)} crystals OC-0001 to OC-{len(shown):04d} in Gallery order ({len(moves)} changed)")


def main():
    old = lib.ROOT / "site" / "a"  # where photos were built before the sites were combined
    if old.is_dir() and not OUT.exists():
        OUT.parent.mkdir(parents=True, exist_ok=True)
        old.rename(OUT)
        print(f"moved previously built photos into {OUT}")
    cur = lib.load_curation()
    shown = [s for s in cur["order"] if cur["items"].get(s, {}).get("state") == "shown"]
    if not shown:
        sys.exit("The Gallery is empty: add crystals in the curator first.")

    if "--renumber" in sys.argv:
        renumber(cur, shown)

    # New catalogue numbers, oldest photo first, after the highest one ever issued.
    issued = [int(it["id"][3:]) for it in cur["items"].values() if it.get("id")]
    nxt = max(issued, default=0) + 1
    for s in sorted((s for s in shown if not cur["items"][s].get("id")), key=lambda s: cur["items"][s].get("date") or ""):
        cur["items"][s]["id"] = f"OC-{nxt:04d}"
        nxt += 1

    data, made = [], 0
    for s in shown:
        it = cur["items"][s]
        cid = it["id"]
        t, f = OUT / "t" / f"{cid}.webp", OUT / "f" / f"{cid}.webp"
        if not (built(it, cid) and it.get("pub")):
            if not os.path.exists(s):
                print(f"missing source, skipped: {cid}")
                continue
            try:
                im = lib.open_image(s, t=it.get("t"))
                pub = {"t": save(im, THUMB, t), "f": save(im, FULL, f), "colour": colour_of(im), "year": year_of(it, s)}
                if it.get("kind") == "video":
                    print(f"encoding video {cid}...", flush=True)
                    pub["video"] = build_video(s, it, cid)
            except Exception as e:
                print(f"could not build {cid}, skipped: {e}")
                continue
            it["pub"] = pub
            made += 1
            if made % 10 == 0:
                lib.save_curation(cur)  # a long video build can resume
        data.append({"id": cid, "star": bool(it.get("star")), **it["pub"]})
    lib.save_curation(cur)

    keep = {d["id"] for d in data}
    for d, ext in KINDS.items():
        for old in (OUT / d).glob(f"OC-*{ext}"):
            if old.stem not in keep:
                old.unlink()

    years = sorted({d["year"] for d in data})
    span = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
    # The hero image at the top of the page: the first starred crystal, else the first one.
    first = next((d for d in data if d["star"]), data[0])

    def alt(d, prefix="Crystal"):
        tone = "colourless" if d["colour"] == "white" else d["colour"]
        kind = " video" if d.get("video") else ""
        return f'{prefix}{kind} {d["id"]}, {d["year"]}, {tone} tones'

    def tile(d):
        i = d["id"]
        if d.get("video"):
            # Without the script, the link plays the clip itself.
            link = (f'<li data-colour="{d["colour"]}" class="video"><a href="{media_url("v", i)}" data-poster="{media_url("f", i)}" '
                    f'data-loop="{media_url("l", i)}" data-seconds="{round(d["video"])}" ')
        else:
            link = f'<li data-colour="{d["colour"]}"><a href="{media_url("f", i)}" '
        return (link + f'data-id="{i}" data-year="{d["year"]}" data-w="{d["f"][0]}" data-h="{d["f"][1]}">'
                f'<img src="{media_url("t", i)}" width="{d["t"][0]}" height="{d["t"][1]}" '
                f'alt="{alt(d)}" loading="lazy" decoding="async"></a></li>')

    wall = "\n".join(tile(d) for d in data)
    names = [c for c, _ in COLOURS] + ["white"]
    present = [c for c in names if any(d["colour"] == c for d in data)]
    films = '\n<button type="button" data-colour="video" aria-pressed="false"><span class="sw sw-video"></span>Videos</button>' \
        if any(d.get("video") for d in data) else ""
    filters = '<button type="button" data-colour="all" aria-pressed="true">All</button>' + films + "\n" + "\n".join(
        f'<button type="button" data-colour="{c}" aria-pressed="false"><span class="sw sw-{c}"></span>'
        f'{"Colourless" if c == "white" else c.capitalize()}</button>' for c in present)

    inject("count", f'<span class="count">{len(data):,}</span>', inline=True)
    inject("span", html.escape(span), inline=True)
    inject("opening",
           f'<img class="glow" src="{media_url("f", first["id"])}" width="{first["f"][0]}" height="{first["f"][1]}" alt="" fetchpriority="high">')
    inject("wall", wall)
    inject("filters", filters)

    top = ([d for d in data if d["star"]] + [d for d in data if not d["star"]])[:SHOWCASE]
    showcase = "\n".join(
        f'<li><a href="/gallery"><img src="{media_url("t", d["id"])}" width="{d["t"][0]}" height="{d["t"][1]}" '
        f'alt="{alt(d)}"{lazy} decoding="async"></a></li>'
        for i, d in enumerate(top) for lazy in ["" if i < 6 else ' loading="lazy"'])
    inject("showcase", showcase, p=HOME)
    inject("count", f'<span class="count">{len(data):,}</span>', inline=True, p=HOME)
    videos = sum(1 for d in data if d.get("video"))
    print(f"{len(data)} crystals in the Gallery, {videos} of them videos ({made} newly encoded), hero image {first['id']}")


if __name__ == "__main__":
    main()
