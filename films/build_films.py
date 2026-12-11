"""Render the OligoCrystal concept films with Blender and encode them for the site.

    py -3.12 films/build_films.py                # render + encode the films shown on the site
    py -3.12 films/build_films.py --only necklace
    py -3.12 films/build_films.py --encode-only  # re-encode existing frames

Frames go to the git-ignored .local/films/<name>/; web files go to site/films/.
Needs Blender 5.3 and FFmpeg (winget: BlenderFoundation.Blender, Gyan.FFmpeg).
Run one film at a time: the laptop has little free RAM.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILMS = {
    # name: (script, extra args, engine, samples)
    "formation": ("formation.py", [], "eevee", "64"),
    "necklace": ("jewelry.py", ["--piece", "necklace"], "cycles", "40"),
    "earrings": ("jewelry.py", ["--piece", "earrings"], "cycles", "40"),
}
# The formation film is kept for reference but is no longer on the site; render it with --only formation.
ON_SITE = ["necklace", "earrings"]
POSTER_FRAME = {"formation": 300, "necklace": 100, "earrings": 100}
# Soft bloom: lift highlights, blur them and screen them back over the frame.
BLOOM = ("split[a][b];[b]curves=all='0/0 0.55/0 1/1',gblur=sigma=14[g];"
         "[a][g]blend=all_mode=screen:all_opacity=0.55")


def find_tool(name, candidates):
    found = shutil.which(name)
    if found:
        return found
    for pattern in candidates:
        hits = sorted(glob.glob(os.path.expandvars(pattern)))
        if hits:
            return hits[-1]
    sys.exit(f"{name} not found")


BLENDER = find_tool("blender", [r"C:\Program Files\Blender Foundation\Blender *\blender.exe"])
FFMPEG = find_tool("ffmpeg", [r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe"])


def run(cmd):
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)


def render(name):
    script, extra, engine, samples = FILMS[name]
    out = os.path.join(ROOT, ".local", "films", name)
    os.makedirs(out, exist_ok=True)
    run([BLENDER, "-b", "--factory-startup", "-P", os.path.join(ROOT, "films", script), "--",
         "--out", out, "--engine", engine, "--samples", samples, *extra])


def encode(name):
    src = os.path.join(ROOT, ".local", "films", name, "f_%04d.png")
    dst = os.path.join(ROOT, "site", "films")
    os.makedirs(dst, exist_ok=True)
    fade = "" if name != "formation" else ",fade=t=in:st=0:d=0.5,fade=t=out:st=13.4:d=0.6"
    # Eevee's dithered transparency leaves fine grain; a light temporal denoise hides it.
    denoise = "hqdn3d=2:2:6:6," if name == "formation" else ""
    vf = denoise + BLOOM + fade + ",format=yuv420p"
    common = [FFMPEG, "-v", "error", "-y", "-framerate", "24", "-i", src, "-vf", vf, "-an"]
    run(common + ["-c:v", "libx264", "-preset", "slow", "-crf", "23", "-profile:v", "high",
                  "-movflags", "+faststart", os.path.join(dst, f"{name}.mp4")])
    run(common + ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1",
                  "-deadline", "good", "-cpu-used", "2", os.path.join(dst, f"{name}.webm")])
    frame = os.path.join(ROOT, ".local", "films", name, f"f_{POSTER_FRAME[name]:04d}.png")
    run([FFMPEG, "-v", "error", "-y", "-i", frame, "-vf", BLOOM, "-frames:v", "1",
         "-quality", "82", os.path.join(dst, f"{name}.webp")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(FILMS))
    ap.add_argument("--encode-only", action="store_true")
    a = ap.parse_args()
    for name in [a.only] if a.only else ON_SITE:
        if not a.encode_only:
            render(name)
        encode(name)


if __name__ == "__main__":
    main()
