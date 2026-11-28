"""Films 2 and 3: concept renders of the double-walled glass necklace and earrings.

Crystals bloom inside the glass, shimmer, then melt back so the clip loops.
Run:
  blender -b -P films/jewelry.py -- --piece necklace --out .local/films/necklace
  blender -b -P films/jewelry.py -- --piece earrings --out .local/films/earrings
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oc_common as oc  # noqa: E402
from oc_common import Vector  # noqa: E402

A = oc.parse_args({"piece": "necklace", "out": "", "engine": "cycles", "samples": 40,
                   "scale": 1.0, "still": "", "frames": 168, "exposure": 0.0, "seed": 11})
FRAMES = A["frames"]
T = FRAMES / 168.0
F = lambda f: max(1, round(f * T))  # noqa: E731
OUT = A["out"] or f".local/films/{A['piece']}"

scene = oc.reset_scene()
oc.configure_render(scene, A, 720, 720, 24, FRAMES)
oc.world((0.035, 0.03, 0.06))
rng = oc.seeded(A["seed"])

GOLD = (1.0, 0.80, 0.52)
if A["engine"] == "cycles":
    glass_out = oc.glass_material("GlassOuter", ior=1.5, tint=(0.97, 0.98, 1.0))
    glass_in = oc.glass_material("GlassInner", ior=1.5, tint=(0.95, 0.97, 1.0))
else:
    glass_out = oc.clear_coat_material("GlassOuter", 1.5, (0.97, 0.98, 1.0), 0.0)[0]
    glass_in = oc.clear_coat_material("GlassInner", 1.5, (0.95, 0.97, 1.0), 0.0)[0]
gold = oc.metal_material("Gold", GOLD, 0.16)


def polarizer(nt):
    v = nt.nodes.new("ShaderNodeValue")
    s = v.outputs[0]
    oc.key(s, "default_value", 0, 0.0, "LINEAR")
    oc.key(s, "default_value", FRAMES, math.pi, "LINEAR")
    return s


SPEED = 0.0026 / T
crystal_mat = oc.crystal_material("Birefringent", FRAMES, SPEED, polarizer, emission=1.6,
                                  glass=0.2, front_glow=3.0, front_width=0.02,
                                  extinction=0.7, band=1.4)
GROW0, GROW1, MELT0, MELT_LEN = F(6), F(70), F(136), F(30)


def teardrop_profile(R, H, z0=0.0, n=72):
    pts = []
    for i in range(n + 1):
        t = math.pi * i / n
        pts.append((R * math.sin(t) * math.sin(t / 2), z0 + H * math.cos(t)))
    return pts


def teardrop_inside(R, H, z0):
    def inside(x, z):
        c = (z - z0) / H
        if c <= -1 or c >= 1:
            return False
        t = math.acos(c)
        return abs(x) < R * math.sin(t) * math.sin(t / 2)
    return inside


def crystals_in(name, inside, origin, ex, ey, n, count, extent, parent):
    nuclei = []
    tries = 0
    while len(nuclei) < count and tries < 5000:
        tries += 1
        x, y = rng.uniform(-extent[0], extent[0]), rng.uniform(-extent[1], extent[1])
        if inside(x, y):
            nuclei.append({"pos": (x, y), "birth": rng.uniform(GROW0, GROW1),
                           "fan": None, "ret": rng.uniform(0.08, 0.62)})
    ob = oc.build_crystals(name, nuclei, inside, origin, ex, ey, n, rng,
                           speed=SPEED, width=(0.0011, 0.0024), max_len=0.36,
                           needles_per=(45, 70), tilt=0.08,
                           growth_kw={"reverse_from": MELT0, "reverse_len": MELT_LEN})
    ob.data.materials.append(crystal_mat)
    ob.parent = parent
    return ob


def double_wall(name, profile, inner_scale, squash, parent):
    outer = oc.revolve(name + "Outer", profile, 128, squash)
    oc.solidify(outer, 0.02)
    outer.data.materials.append(glass_out)
    inner = oc.revolve(name + "Inner", [(r * inner_scale, z * inner_scale) for r, z in profile],
                       128, squash)
    oc.solidify(inner, 0.014)
    inner.data.materials.append(glass_in)
    outer.parent = inner.parent = parent
    return outer, inner


def jump_ring(name, center, radius, wire, normal, parent):
    v, f = [], []
    oc.torus_link(v, f, center, (0, 0, 1), normal, radius, wire, 24, 8)
    ob = oc.mesh_obj(name, [tuple(x) for x in v], f, smooth=True)
    ob.data.materials.append(gold)
    ob.parent = parent
    return ob


def chain(name, start, end, sag, link_len, wire, parent):
    """Cable chain hanging between two points (parabolic sag)."""
    v, f = [], []
    start, end = Vector(start), Vector(end)
    pts = []
    for i in range(400):
        s = i / 399
        p = start.lerp(end, s)
        p.z -= sag * 4 * s * (1 - s)
        pts.append(p)
    # walk the curve at link spacing
    acc, prev, links_ = 0.0, pts[0], [pts[0]]
    for p in pts[1:]:
        acc += (p - prev).length
        prev = p
        if acc >= link_len * 0.78:
            links_.append(p)
            acc = 0.0
    for i in range(len(links_) - 1):
        a, b = links_[i], links_[i + 1]
        d = (b - a).normalized()
        side = d.cross(Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))).normalized()
        nrm = side if i % 2 else d.cross(side).normalized()
        oc.torus_link(v, f, (a + b) / 2, d, nrm, link_len * 0.36, wire, 14, 6, stretch=1.45)
    ob = oc.mesh_obj(name, [tuple(x) for x in v], f, smooth=True)
    ob.data.materials.append(gold)
    ob.parent = parent
    return ob


def backdrop(z_center=0.0):
    mat, em = oc.emission_material("Backdrop", (1, 1, 1), 1.0)
    nt = mat.node_tree
    co = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.22, 0.22, 0.22)
    mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], grad.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color = (0.004, 0.004, 0.01, 1)
    e[1].position, e[1].color = 0.85, (0.11, 0.06, 0.22, 1)
    mid = e.new(0.55)
    mid.color = (0.035, 0.03, 0.08, 1)
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    bd = oc.mesh_obj("Backdrop", [(-9, 3.5, -9 + z_center), (9, 3.5, -9 + z_center),
                                  (9, 3.5, 9 + z_center), (-9, 3.5, 9 + z_center)], [(0, 3, 2, 1)])
    bd.location = (0.8, 0, 0.6)
    bd.data.materials.append(mat)
    for i in range(30):
        m = oc.uv_sphere(f"Bokeh{i}", rng.uniform(0.02, 0.06), 12, 8,
                         (rng.uniform(-3, 3), rng.uniform(3.0, 6.0), rng.uniform(-2.8, 3.0)))
        mm, _ = oc.emission_material(f"BokehMat{i}", rng.choice(
            [(0.31, 0.82, 0.77), (0.71, 0.55, 1.0), (1.0, 0.71, 0.33), (1, 1, 1)]),
            rng.uniform(1.5, 5))
        m.data.materials.append(mm)


def studio():
    oc.area_light("Key", (-1.6, -2.4, 2.0), (0, 0, 0), 1.6, 220, (1, 0.97, 0.93))
    oc.aim(bpy.data.objects["Key"], (0, 0, 0))
    oc.area_light("StripL", (-2.0, 0.6, 0.2), (0, 0, 0), 0.25, 160, (1, 1, 1), size_y=3.0)
    oc.aim(bpy.data.objects["StripL"], (0, 0, 0.2))
    oc.area_light("StripR", (2.0, 0.4, 0.2), (0, 0, 0), 0.25, 160, (1, 1, 1), size_y=3.0)
    oc.aim(bpy.data.objects["StripR"], (0, 0, 0.2))
    oc.area_light("RimTeal", (1.6, 1.8, 1.2), (0, 0, 0), 1.0, 150, (0.31, 0.82, 0.77))
    oc.aim(bpy.data.objects["RimTeal"], (0, 0, 0))
    oc.area_light("RimViolet", (-1.5, 1.8, -0.8), (0, 0, 0), 1.0, 170, (0.71, 0.55, 1.0))
    oc.aim(bpy.data.objects["RimViolet"], (0, 0, 0))
    oc.area_light("Top", (0, 0, 2.6), (0, 0, 0), 1.2, 90, (1, 0.95, 0.9))
    oc.aim(bpy.data.objects["Top"], (0, 0, 0))


def necklace():
    rig = oc.link_obj(bpy.data.objects.new("Turntable", None))
    R, H, Z0, SQ = 0.40, 0.46, -0.08, 0.52
    prof = teardrop_profile(R, H, Z0)
    double_wall("Pendant", prof, 0.84, SQ, rig)
    inside = teardrop_inside(R * 0.70, H * 0.70, Z0 * 0.70)
    crystals_in("Crystals", inside, (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0),
                34, (R, H), rig)
    top = Z0 + H
    cap = oc.revolve("Bail", [(0.0, top + 0.06), (0.03, top + 0.055), (0.045, top + 0.02),
                              (0.03, top - 0.02), (0.0, top - 0.025)], 48, 1.0)
    cap.data.materials.append(gold)
    cap.parent = rig
    ring_c = (0, 0, top + 0.115)
    jump_ring("JumpRing", ring_c, 0.05, 0.008, (0, 1, 0), rig)
    chain("ChainL", (0, 0, top + 0.17), (-1.1, 0.25, 2.4), 0.05, 0.05, 0.006, rig)
    chain("ChainR", (0, 0, top + 0.17), (1.1, 0.25, 2.4), 0.05, 0.05, 0.006, rig)
    oc.key(rig, "rotation_euler", 1, (0, 0, 0), "LINEAR")
    oc.key(rig, "rotation_euler", FRAMES + 1, (0, 0, 2 * math.pi), "LINEAR")
    oc.camera("Cam", (0, -3.3, 0.18), (0, 0, 0.06), lens=85, fstop=1.6)


def earrings():
    pieces = []
    for side, (x, z, phase) in enumerate(((-0.33, 0.04, 0.0), (0.33, -0.04, 1.9))):
        rig = oc.link_obj(bpy.data.objects.new(f"Earring{side}", None))
        rig.location = (x, 0, z)
        Rr, SQ = 0.24, 0.55
        prof = [(Rr * math.sin(math.pi * i / 64), Rr * math.cos(math.pi * i / 64))
                for i in range(65)]
        double_wall(f"Drop{side}", prof, 0.84, SQ, rig)
        rin = Rr * 0.66
        crystals_in(f"Crystals{side}", lambda a, b, r=rin: a * a + b * b < r * r,
                    (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), 16, (rin, rin), rig)
        cap = oc.revolve(f"Cap{side}", [(0.0, Rr + 0.045), (0.028, Rr + 0.04), (0.04, Rr + 0.012),
                                        (0.028, Rr - 0.018), (0.0, Rr - 0.02)], 48, 1.0)
        cap.data.materials.append(gold)
        cap.parent = rig
        jump_ring(f"Ring{side}", (0, 0, Rr + 0.085), 0.036, 0.006, (0, 1, 0), rig)
        # french hook: up from the ring, over the top and down the back
        base, top, rad = Rr + 0.115, Rr + 0.42, 0.1
        pts = [(0.0, 0.0, base + (top - base) * i / 20) for i in range(21)]
        pts += [(0.0, rad - rad * math.cos(math.pi * i / 30), top + rad * math.sin(math.pi * i / 30))
                for i in range(1, 31)]
        pts += [(0.0, 2 * rad + 0.01 * i / 12, top - 0.14 * i / 12) for i in range(1, 13)]
        hook = oc.tube_curve(f"Hook{side}", pts, 0.007)
        hook.data.materials.append(gold)
        hook.parent = rig
        # gentle sway that loops over the clip
        step = 4
        for f in range(1, FRAMES + 2, step):
            ang = 0.55 * math.sin(2 * math.pi * (f - 1) / FRAMES + phase)
            oc.key(rig, "rotation_euler", f, (0, 0, ang), "LINEAR")
        pieces.append(rig)
    oc.camera("Cam", (0, -3.6, 0.3), (0, 0, 0.2), lens=85, fstop=1.6)


backdrop()
studio()
necklace() if A["piece"] == "necklace" else earrings()
os.makedirs(OUT, exist_ok=True)
oc.render(scene, os.path.abspath(OUT), still=A["still"])
