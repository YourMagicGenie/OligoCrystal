"""Film 1, "Formation": a DNA-salt droplet dries into a crystalline layer.

Concept animation, not a simulation. Run:
  blender -b -P films/formation.py -- --out .local/films/formation [--engine eevee]
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oc_common as oc  # noqa: E402

A = oc.parse_args({"out": ".local/films/formation", "engine": "eevee", "samples": 48,
                   "scale": 1.0, "still": "", "frames": 336, "exposure": 0.0, "seed": 7})
FRAMES = A["frames"]
T = FRAMES / 336.0          # timeline scale so test renders can be shortened
F = lambda f: max(1, round(f * T))  # noqa: E731

scene = oc.reset_scene()
oc.configure_render(scene, A, 1280, 720, 24, FRAMES)
oc.world((0.003, 0.003, 0.007))
rng = oc.seeded(A["seed"])

# ------------------------------------------------------------------ slide
slide = oc.mesh_obj("Slide", [
    (-1.7, -1.15, -0.06), (1.7, -1.15, -0.06), (1.7, 1.15, -0.06), (-1.7, 1.15, -0.06),
    (-1.7, -1.15, 0.0), (1.7, -1.15, 0.0), (1.7, 1.15, 0.0), (-1.7, 1.15, 0.0)],
    [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
bev = slide.modifiers.new("Bevel", "BEVEL")
bev.width = 0.012
bev.segments = 3
slide.data.materials.append(oc.clear_coat_material("SlideGlass", 1.52, (0.9, 0.95, 1.0), 0.04)[0])

# faint violet glow under the slide (light leaking through crossed polarizers)
under, em = oc.emission_material("UnderGlow", (0.35, 0.22, 0.75), 0.0)
nt = under.node_tree
tex = nt.nodes.new("ShaderNodeTexGradient")
tex.gradient_type = "SPHERICAL"
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
co = nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs[0], tex.inputs["Vector"])
mul = nt.nodes.new("ShaderNodeMath")
mul.operation = "MULTIPLY"
mul.inputs[1].default_value = 0.12
nt.links.new(tex.outputs["Fac"], mul.inputs[0])
nt.links.new(mul.outputs[0], em.inputs["Strength"])
glow = oc.mesh_obj("Under", [(-4, -4, -0.7), (4, -4, -0.7), (4, 4, -0.7), (-4, 4, -0.7)], [(0, 1, 2, 3)])
glow.data.materials.append(under)

# ---------------------------------------------------------------- droplet
cap = [(math.sin(t) * 1.0, math.cos(t) * 1.0) for t in
       [i / 40 * math.pi / 2 for i in range(41)]]
cap = [(0.0, 1.0)] + cap[1:] + [(0.66, 0.0), (0.33, 0.0), (0.0, 0.0)]
drop = oc.revolve("Droplet", cap, segments=128)
drop.location = (0, 0, 0.0005)
dmat, emis = oc.clear_coat_material("Water", 1.333, (0.93, 0.98, 1.0), 0.01,
                                   glow=(0.31, 0.82, 0.77))
oc.key(emis, "default_value", 1, 0.0)
oc.key(emis, "default_value", F(80), 0.0)
oc.key(emis, "default_value", F(112), 0.25)
oc.key(emis, "default_value", F(170), 0.0)
drop.data.materials.append(dmat)
for f, rd, h in ((1, 1.0, 0.42), (F(100), 1.0, 0.39), (F(165), 0.98, 0.17),
                 (F(225), 0.5, 0.045), (F(248), 0.05, 0.004)):
    oc.key(drop, "scale", f, (rd, rd, h))
oc.key(drop, "scale", F(250), (0.0, 0.0, 0.0))

# ------------------------------------------------------------------ helix
helix = oc.link_obj(bpy.data.objects.new("Helix", None))
LEN, RAD, TURNS, BP = 1.25, 0.15, 2.4, 26
strand_mats = []
for k, (offset, col) in enumerate(((0.0, (0.31, 0.82, 0.77)), (0.78 * math.pi, (0.71, 0.55, 1.0)))):
    pts = []
    for i in range(161):
        s = i / 160
        a = 2 * math.pi * TURNS * s + offset
        pts.append((RAD * math.cos(a), RAD * math.sin(a), (s - 0.5) * LEN))
    tube = oc.tube_curve(f"Strand{k}", pts, 0.018)
    m, e = oc.emission_material(f"Strand{k}Mat", col, 6.0)
    strand_mats.append(e)
    tube.data.materials.append(m)
    tube.parent = helix
verts, faces = [], []
for i in range(BP):
    s = (i + 0.5) / BP
    a = 2 * math.pi * TURNS * s
    z = (s - 0.5) * LEN
    p0 = oc.Vector((RAD * math.cos(a), RAD * math.sin(a), z))
    p1 = oc.Vector((RAD * math.cos(a + 0.78 * math.pi), RAD * math.sin(a + 0.78 * math.pi), z))
    d = (p1 - p0)
    oc.needle(verts, faces, p0, d.normalized(), oc.Vector((0, 0, 1)), d.length, 0.008, flat=1.0)
rungs = oc.mesh_obj("Rungs", [tuple(v) for v in verts], faces)
rm, re_ = oc.emission_material("RungMat", (1.0, 0.71, 0.33), 3.0)
strand_mats.append(re_)
rungs.data.materials.append(rm)
rungs.parent = helix
for e in strand_mats:
    s = e.inputs["Strength"]
    base = s.default_value
    oc.key(s, "default_value", 1, base)
    oc.key(s, "default_value", F(78), base)
    oc.key(s, "default_value", F(122), 0.0)
oc.key(helix, "location", 1, (0, 0, 1.5))
oc.key(helix, "location", F(105), (0, 0, 0.22))
oc.key(helix, "scale", 1, (1, 1, 1))
oc.key(helix, "scale", F(60), (1, 1, 1))
oc.key(helix, "scale", F(118), (0.5, 0.5, 0.15))
oc.key(helix, "scale", F(124), (0, 0, 0))
oc.key(helix, "rotation_euler", 1, (0, 0, 0), "LINEAR")
oc.key(helix, "rotation_euler", F(124), (0, 0, 2 * math.pi * 1.1), "LINEAR")

# --------------------------------------------------------------- crystals
R = 0.98
nuclei = []
SPEED = 0.0085 / T
for i in range(30):
    a = 2 * math.pi * (i + rng.random() * 0.6) / 30
    r = rng.uniform(0.93, 0.97)
    nuclei.append({"pos": (r * math.cos(a), r * math.sin(a)),
                   "birth": F(122) + rng.uniform(0, F(26)),
                   "fan": (a + math.pi, rng.uniform(0.9, 1.25)),
                   "ret": rng.uniform(0.08, 0.62)})
while len(nuclei) < 30 + 26:
    r = rng.random() ** 0.8 * 0.8
    a = rng.uniform(0, 2 * math.pi)
    x, y = r * math.cos(a), r * math.sin(a)
    if any(math.hypot(x - n["pos"][0], y - n["pos"][1]) < 0.16 for n in nuclei):
        continue
    nuclei.append({"pos": (x, y),
                   "birth": F(165) + (0.8 - r) / 0.8 * F(55) + rng.uniform(0, F(10)),
                   "fan": None, "ret": rng.uniform(0.08, 0.62)})
crystals = oc.build_crystals(
    "Crystals", nuclei, lambda x, y: x * x + y * y < R * R,
    (0, 0, 0.004), (1, 0, 0), (0, 1, 0), (0, 0, 1), rng,
    speed=SPEED, width=(0.0018, 0.0042), max_len=1.0, needles_per=(80, 120), tilt=0.03)


def polarizer(nt):
    v = nt.nodes.new("ShaderNodeValue")
    s = v.outputs[0]
    oc.key(s, "default_value", 1, 0.2, "LINEAR")
    oc.key(s, "default_value", F(230), 0.55)
    oc.key(s, "default_value", F(336), 0.55 + math.pi / 2)
    return s


crystals.data.materials.append(oc.crystal_material(
    "Birefringent", FRAMES, SPEED, polarizer, emission=1.4, glass=0.15, front_glow=3.5,
    front_width=0.05, band=0.45))

# ----------------------------------------------------------- dust (bokeh)
for i in range(70):
    d = oc.uv_sphere(f"Mote{i}", rng.uniform(0.004, 0.012), 8, 6,
                     (rng.uniform(-2.5, 2.5), rng.uniform(-2.0, 2.5), rng.uniform(0.1, 1.8)))
    m, _ = oc.emission_material(f"MoteMat{i}", rng.choice(
        [(0.31, 0.82, 0.77), (0.71, 0.55, 1.0), (1.0, 0.71, 0.33)]), rng.uniform(1, 4))
    d.data.materials.append(m)

# ----------------------------------------------------------------- lights
oc.area_light("Key", (-1.6, -1.2, 2.6), (0, 0, 0), 1.0, 220, (1, 0.97, 0.94), size_y=0.06)
oc.aim(bpy.data.objects["Key"], (0, 0, 0))
oc.area_light("RimTeal", (2.4, 1.6, 0.7), (0, 0, 0), 1.2, 180, (0.31, 0.82, 0.77))
oc.aim(bpy.data.objects["RimTeal"], (0, 0, 0.1))
oc.area_light("RimViolet", (-2.4, 1.9, 0.6), (0, 0, 0), 1.2, 200, (0.71, 0.55, 1.0))
oc.aim(bpy.data.objects["RimViolet"], (0, 0, 0.1))
oc.area_light("Strip", (0.0, 2.6, 1.6), (0, 0, 0), 2.0, 60, (1, 1, 1), size_y=0.04)
oc.aim(bpy.data.objects["Strip"], (0, 0, 0))

# ----------------------------------------------------------------- camera
cam, tgt = oc.camera("Cam", (0, -3.4, 1.6), (0, 0, 0.75), lens=50, fstop=2.8)
for f, loc, t in ((1, (-0.3, -3.5, 1.55), (0, 0, 0.8)),
                  (F(110), (0.45, -2.9, 1.15), (0, 0, 0.12)),
                  (F(230), (0.25, -1.75, 2.1), (0, 0, 0.0)),
                  (F(336), (0.0, -0.35, 2.75), (0, 0, 0.0))):
    oc.key(cam, "location", f, loc)
    oc.key(tgt, "location", f, t)

os.makedirs(A["out"], exist_ok=True)
oc.render(scene, os.path.abspath(A["out"]), still=A["still"])
