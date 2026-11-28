"""Procedural crystal films: spherulite generator and birefringence-style shader.

Look reference: salt films dried on glass and viewed between crossed polarizers.
Each nucleus grows a fan or disc of thin needles at a constant speed. Neighbouring
spherulites stop where their growth fronts meet (impingement), which gives the
polygonal mosaic seen in real dried films. The shader colours each point by an
interference-colour ramp and dims needles that lie parallel to the polarizer axes,
which draws the dark "Maltese cross" on every spherulite.
"""
import math

from mathutils import Vector

import oc_common as oc

# Approximate Michel-Levy interference colours, first to third order.
MICHEL_LEVY = [
    (0.00, (0.12, 0.12, 0.14)),
    (0.07, (0.55, 0.56, 0.62)),
    (0.13, (0.92, 0.92, 0.96)),
    (0.20, (1.00, 0.85, 0.30)),
    (0.27, (1.00, 0.48, 0.08)),
    (0.33, (0.88, 0.06, 0.22)),
    (0.38, (0.55, 0.08, 0.70)),
    (0.44, (0.15, 0.20, 0.95)),
    (0.51, (0.10, 0.60, 1.00)),
    (0.58, (0.10, 0.88, 0.50)),
    (0.66, (0.82, 0.95, 0.20)),
    (0.73, (1.00, 0.50, 0.40)),
    (0.80, (0.88, 0.20, 0.68)),
    (0.87, (0.30, 0.40, 0.95)),
    (0.93, (0.20, 0.85, 0.78)),
    (1.00, (0.66, 0.50, 1.00)),
]


def crystal_material(name, last_frame, speed, polarizer_node_cb=None, emission=1.0,
                     glass=0.2, front_glow=3.0, front_width=0.06, extinction=0.85,
                     band=0.6, master_cb=None):
    """Point attributes used: center, nbirth, ang, ret (see build_crystals)."""
    mat = oc.new_material(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    p = oc.principled(mat)

    def attr(n, out="Fac"):
        a = nodes.new("ShaderNodeAttribute")
        a.attribute_name = n
        oc._try(a, "attribute_type", "GEOMETRY")
        return a.outputs[out]

    def math_(op, a, b=None, c=None, clamp=False):
        m = nodes.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                links.new(v, m.inputs[i])
        return m.outputs[0]

    frame = oc.frame_value_node(nt, last_frame).outputs[0]
    pol = polarizer_node_cb(nt) if polarizer_node_cb else 0.0

    # distance of this shading point from its spherulite's centre (object space)
    tc = nodes.new("ShaderNodeTexCoord")
    dist = nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    links.new(tc.outputs["Object"], dist.inputs[0])
    links.new(attr("center", "Vector"), dist.inputs[1])
    d = dist.outputs["Value"]

    # interference colour: per-spherulite retardation plus concentric banding
    ret = math_("FRACT", math_("MULTIPLY_ADD", d, band, attr("ret")))
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = MICHEL_LEVY[0][0], (*MICHEL_LEVY[0][1], 1)
    els[1].position, els[1].color = MICHEL_LEVY[-1][0], (*MICHEL_LEVY[-1][1], 1)
    for pos, col in MICHEL_LEVY[1:-1]:
        els.new(pos).color = (*col, 1)
    ramp.color_ramp.interpolation = "EASE"
    links.new(ret, ramp.inputs["Fac"])

    # extinction: brightness ~ sin^2(2(theta - phi))
    s = math_("SINE", math_("MULTIPLY", math_("SUBTRACT", attr("ang"), pol), 2.0))
    bright = math_("MULTIPLY_ADD", math_("MULTIPLY", s, s), extinction, 1.0 - extinction)

    # bright rim at the advancing growth front
    front = math_("MULTIPLY", math_("SUBTRACT", frame, attr("nbirth")), speed)
    behind = math_("DIVIDE", math_("SUBTRACT", front, d), front_width)
    rim = math_("SUBTRACT", 1.0, behind, clamp=True)
    glow = math_("MULTIPLY_ADD", rim, front_glow, 1.0)

    strength = math_("MULTIPLY", math_("MULTIPLY", bright, glow), emission)
    if master_cb:
        strength = math_("MULTIPLY", strength, master_cb(nt))
    links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    links.new(ramp.outputs["Color"], p.inputs.get("Emission Color") or p.inputs["Emission"])
    links.new(strength, p.inputs["Emission Strength"])
    oc.set_input(p, "Roughness", 0.12)
    oc.set_input(p, "IOR", 1.46)
    oc.set_input(p, ["Transmission Weight", "Transmission"], glass)
    return mat


def _basis(d, n):
    u = n.cross(d)
    if u.length < 1e-6:
        u = Vector((1, 0, 0)).cross(d)
    u.normalize()
    return u, d.cross(u).normalized()


def needle(verts, faces, root, d, n, length, width, flat=0.45, sides=5):
    """Append a tapered prismatic needle from `root` along `d`; returns vertex count."""
    u, v = _basis(d, n)
    base = len(verts)
    for along, wscale in ((0.0, 0.7), (0.85, 1.0)):
        c = root + d * (length * along)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(c + u * (math.cos(a) * width * wscale)
                         + v * (math.sin(a) * width * wscale * flat))
    verts.append(root + d * length)
    tip = len(verts) - 1
    faces.append([base + k for k in reversed(range(sides))])
    for k in range(sides):
        a0, a1 = base + k, base + (k + 1) % sides
        b0, b1 = a0 + sides, a1 + sides
        faces.append([a0, a1, b1, b0])
        faces.append([b0, b1, tip])
    return len(verts) - base


def build_crystals(name, nuclei, inside, plane_origin, ex, ey, normal, rng, speed,
                   width=(0.002, 0.005), max_len=0.6, needles_per=(40, 70), tilt=0.04,
                   branch_prob=0.35, slack=0.02, growth_kw=None):
    """Spherulites in the plane spanned by ex, ey (plane coordinates x, y).

    nuclei: dicts with pos=(x, y), birth=frame, ret=0..1 and optional
            fan=(direction, half_spread) for edge nuclei that grow inward.
    inside(x, y): region the crystals must stay within.
    speed: plane units per frame, shared with crystal_material().
    """
    verts, faces = [], []
    keys = ("root", "center", "nbirth", "birth", "dur", "ang", "ret")
    attrs = {k: [] for k in keys}
    o, ex, ey, n = Vector(plane_origin), Vector(ex), Vector(ey), Vector(normal)
    to3 = lambda x, y: o + ex * x + ey * y  # noqa: E731
    cs = [(nu["pos"][0], nu["pos"][1], nu["birth"]) for nu in nuclei]

    def owner_ok(i, x, y):
        cx, cy, b = cs[i]
        mine = b + math.hypot(x - cx, y - cy) / speed
        for j in neighbours[i]:
            jx, jy, jb = cs[j]
            if jb + math.hypot(x - jx, y - jy) / speed < mine - slack / speed:
                return False
        return True

    neighbours = []
    for i, (x, y, _) in enumerate(cs):
        neighbours.append([j for j, (x2, y2, _) in enumerate(cs)
                           if j != i and math.hypot(x2 - x, y2 - y) < 2.2 * max_len])

    def reach(i, x, y, a, lmax, steps=36):
        step, L = lmax / steps, 0.0
        while L < lmax:
            nx, ny = x + math.cos(a) * (L + step), y + math.sin(a) * (L + step)
            if not inside(nx, ny) or not owner_ok(i, nx, ny):
                break
            L += step
        return L

    def add(i, x, y, a, L, birth, ret, w):
        if L < 0.004:
            return
        d = (ex * math.cos(a) + ey * math.sin(a) + n * rng.uniform(-tilt, tilt)).normalized()
        root = to3(x, y)
        cnt = needle(verts, faces, root, d, n, L, w)
        row = (root, to3(cs[i][0], cs[i][1]), cs[i][2], birth, max(L / speed, 1.0), a, ret)
        for _ in range(cnt):
            for k, val in zip(keys, row):
                attrs[k].append(val)

    for i, nu in enumerate(nuclei):
        x0, y0 = nu["pos"]
        k = rng.randint(*needles_per)
        fan = nu.get("fan")
        for m in range(k):
            if fan:
                a = fan[0] + fan[1] * (2 * (m + rng.random()) / k - 1)
            else:
                a = 2 * math.pi * (m + rng.random()) / k
            L = reach(i, x0, y0, a, max_len * rng.uniform(0.75, 1.0))
            w = rng.uniform(*width)
            ret = (nu["ret"] + rng.uniform(-0.03, 0.03)) % 1.0
            add(i, x0, y0, a, L, nu["birth"], ret, w)
            if L > 0.08 and rng.random() < branch_prob:
                t = rng.uniform(0.35, 0.75)
                bx, by = x0 + math.cos(a) * L * t, y0 + math.sin(a) * L * t
                ba = a + rng.choice((-1, 1)) * rng.uniform(0.35, 0.6)
                bl = reach(i, bx, by, ba, L * (1 - t) * rng.uniform(0.6, 1.0))
                add(i, bx, by, ba, bl, nu["birth"] + L * t / speed, ret, w * 0.8)

    ob = oc.mesh_obj(name, [tuple(v) for v in verts], faces)
    me = ob.data
    for k in ("root", "center"):
        at = me.attributes.new(k, "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", [c for v in attrs[k] for c in v])
    for k in ("nbirth", "birth", "dur", "ang", "ret"):
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", attrs[k])
    oc.add_growth_modifier(ob, **(growth_kw or {}))
    print(f"[crystals] {name}: {len(nuclei)} nuclei, {len(verts)} verts")
    return ob
