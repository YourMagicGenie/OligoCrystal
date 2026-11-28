"""Shared helpers for the OligoCrystal concept films (run inside Blender).

Everything is procedural: no downloaded assets, textures or HDRIs, so every
render can be repeated from these scripts alone.
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector


# ----------------------------------------------------------------- arguments

def parse_args(defaults):
    """Read `--key value` pairs after Blender's `--` separator."""
    args = dict(defaults)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    it = iter(argv)
    for key in it:
        val = next(it)
        key = key.lstrip("-").replace("-", "_")
        cur = args.get(key)
        if isinstance(cur, bool):
            args[key] = val.lower() in ("1", "true", "yes")
        elif isinstance(cur, int):
            args[key] = int(val)
        elif isinstance(cur, float):
            args[key] = float(val)
        else:
            args[key] = val
    return args


# --------------------------------------------------------------- scene setup

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    return scene


def _try(obj, attr, value):
    try:
        setattr(obj, attr, value)
        return True
    except (AttributeError, TypeError, ValueError):
        return False


def configure_render(scene, args, width, height, fps, frames):
    scene.render.resolution_x = int(width * args["scale"])
    scene.render.resolution_y = int(height * args["scale"])
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = frames
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False

    vs = scene.view_settings
    # PBR Neutral keeps the saturated interference colours that AgX washes out.
    for view in (args.get("view", "Khronos PBR Neutral"), "Standard"):
        if _try(vs, "view_transform", view):
            break
    print("[render] view transform:", vs.view_transform)
    vs.exposure = args.get("exposure", 0.0)

    if args["engine"] == "cycles":
        scene.render.engine = "CYCLES"
        cy = scene.cycles
        cy.device = "CPU"
        cy.samples = args["samples"]
        _try(cy, "use_adaptive_sampling", True)
        _try(cy, "adaptive_threshold", 0.02)
        _try(cy, "use_denoising", True)
        _try(cy, "denoiser", "OPENIMAGEDENOISE")
        _try(cy, "max_bounces", 12)
        _try(cy, "transmission_bounces", 12)
        _try(cy, "transparent_max_bounces", 8)
        _try(cy, "glossy_bounces", 4)
        _try(cy, "diffuse_bounces", 2)
        _try(cy, "caustics_reflective", True)
        _try(cy, "caustics_refractive", True)
        _try(cy, "blur_glossy", 0.5)
        _try(cy, "sample_clamp_indirect", 6.0)
        _try(scene.render, "use_persistent_data", True)
    else:
        for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            if _try(scene.render, "engine", engine):
                break
        ee = scene.eevee
        _try(ee, "taa_render_samples", args["samples"])
        _try(ee, "use_raytracing", True)
        _try(ee, "use_shadows", True)
        _try(ee, "use_gtao", True)
        opts = getattr(ee, "ray_tracing_options", None)
        if opts is not None:
            _try(opts, "resolution_scale", "1")
            _try(opts, "use_denoise", True)
        _try(ee, "ray_tracing_method", "SCREEN")
        _try(ee, "fast_gi_method", "GLOBAL_ILLUMINATION")
        _try(ee, "use_fast_gi", True)
        _try(ee, "volumetric_tile_size", "4")


def world(color=(0.004, 0.004, 0.008), strength=1.0):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    return w


def link_obj(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_obj(name, verts, faces, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    return link_obj(bpy.data.objects.new(name, me))


def area_light(name, loc, rot, size, energy, color=(1, 1, 1), shape="RECTANGLE", size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if size_y is not None:
        ld.size_y = size_y
    ld.energy = energy
    ld.color = color
    ob = link_obj(bpy.data.objects.new(name, ld))
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def aim(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def camera(name, loc, target, lens=50, fstop=None, focus=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    ob = link_obj(bpy.data.objects.new(name, cd))
    ob.location = loc
    tgt = link_obj(bpy.data.objects.new(name + "Target", None))
    tgt.location = target
    con = ob.constraints.new("TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_object = focus or tgt
    bpy.context.scene.camera = ob
    return ob, tgt


# ---------------------------------------------------------------- animation

def key(owner, path, frame, value, interp="BEZIER"):
    """Insert one keyframe; `interp` applies to the segment that starts here."""
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = interp
    if isinstance(value, (tuple, list)):
        setattr(owner, path, value)
    elif "[" in path:
        base, idx = path[:-1].split("[")
        getattr(owner, base)[int(idx)] = value
        path, index = base, int(idx)
        owner.keyframe_insert(path, index=index, frame=frame)
        prefs.keyframe_new_interpolation_type = "BEZIER"
        return
    else:
        setattr(owner, path, value)
    owner.keyframe_insert(path, frame=frame)
    prefs.keyframe_new_interpolation_type = "BEZIER"


def frame_value_node(nt, last_frame):
    """A shader Value node that equals the current frame (linear keys)."""
    node = nt.nodes.new("ShaderNodeValue")
    node.label = "frame"
    sock = node.outputs[0]
    key(sock, "default_value", 0, 0.0, "LINEAR")
    key(sock, "default_value", last_frame + 10, float(last_frame + 10), "LINEAR")
    return node


# ------------------------------------------------------------------ shading

def new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    _try(mat, "surface_render_method", "DITHERED")
    _try(mat, "use_raytrace_refraction", True)
    _try(mat, "use_screen_refraction", True)
    _try(mat, "blend_method", "HASHED")
    return mat


def principled(mat):
    return mat.node_tree.nodes.get("Principled BSDF")


def set_input(node, names, value):
    for n in names if isinstance(names, (list, tuple)) else [names]:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return node.inputs[n]
    return None


def glass_material(name, ior=1.5, tint=(1, 1, 1), roughness=0.0, thickness=None):
    mat = new_material(name)
    p = principled(mat)
    set_input(p, "Base Color", (*tint, 1))
    set_input(p, "Roughness", roughness)
    set_input(p, "IOR", ior)
    set_input(p, ["Transmission Weight", "Transmission"], 1.0)
    set_input(p, ["Specular IOR Level", "Specular"], 0.5)
    if thickness is not None:
        _try(mat, "thickness_mode", "SLAB")
    return mat


def clear_coat_material(name, ior=1.33, tint=(1, 1, 1), roughness=0.02, glow=None):
    """Cheap 'glass' for Eevee: transparent body with Fresnel-weighted gloss.

    Eevee's screen-space refraction turns thin glass black when what lies behind
    it is not on screen; this keeps whatever is behind fully visible.
    Returns (material, emission_strength_socket or None).
    """
    mat = new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = roughness
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = ior
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    shader = mix.outputs[0]
    strength = None
    if glow is not None:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*glow, 1)
        em.inputs["Strength"].default_value = 0.0
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(shader, add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        shader, strength = add.outputs[0], em.inputs["Strength"]
    nt.links.new(shader, out.inputs["Surface"])
    return mat, strength


def metal_material(name, color, roughness=0.18):
    mat = new_material(name)
    p = principled(mat)
    set_input(p, "Base Color", (*color, 1))
    set_input(p, "Metallic", 1.0)
    set_input(p, "Roughness", roughness)
    return mat


def emission_material(name, color, strength):
    mat = new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat, em


def add_growth_modifier(ob, reverse_from=None, reverse_len=None):
    """GN: scale each needle about its root by clamp((frame - birth) / dur).

    Growth is linear, so all needles of one spherulite share a circular front.

    With `reverse_from`, needles shrink back to zero between reverse_from and
    reverse_from + reverse_len (used to make seamless loops).
    """
    tree = bpy.data.node_groups.new(ob.name + "Growth", "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = tree.nodes, tree.links
    gin = N.new("NodeGroupInput")
    gout = N.new("NodeGroupOutput")
    setpos = N.new("GeometryNodeSetPosition")
    time = N.new("GeometryNodeInputSceneTime")
    pos = N.new("GeometryNodeInputPosition")

    def named(nm, dtype):
        a = N.new("GeometryNodeInputNamedAttribute")
        a.data_type = dtype
        a.inputs["Name"].default_value = nm
        return a.outputs.get("Attribute") or a.outputs[0]

    def fmath(op, a, b, clamp=False):
        m = N.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]

    frame = time.outputs["Frame"]
    f = fmath("DIVIDE", fmath("SUBTRACT", frame, named("birth", "FLOAT")),
              named("dur", "FLOAT"))
    f = fmath("MINIMUM", fmath("MAXIMUM", f, 0.0), 1.0)
    if reverse_from is not None:
        r = fmath("DIVIDE", fmath("SUBTRACT", frame, float(reverse_from)), float(reverse_len))
        r = fmath("SUBTRACT", 1.0, fmath("MINIMUM", fmath("MAXIMUM", r, 0.0), 1.0))
        f = fmath("MULTIPLY", f, fmath("MULTIPLY", r, r))

    root = named("root", "FLOAT_VECTOR")
    sub = N.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    L.new(pos.outputs["Position"], sub.inputs[0])
    L.new(root, sub.inputs[1])
    sc = N.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    L.new(sub.outputs[0], sc.inputs[0])
    L.new(f, sc.inputs["Scale"])
    addv = N.new("ShaderNodeVectorMath")
    addv.operation = "ADD"
    L.new(sc.outputs[0], addv.inputs[0])
    L.new(root, addv.inputs[1])
    L.new(gin.outputs[0], setpos.inputs["Geometry"])
    L.new(addv.outputs[0], setpos.inputs["Position"])
    L.new(setpos.outputs[0], gout.inputs[0])
    mod = ob.modifiers.new("Growth", "NODES")
    mod.node_group = tree
    return mod


# ----------------------------------------------------------- primitive meshes

def revolve(name, profile, segments=96, squash_y=1.0, smooth=True):
    """Surface of revolution about Z from (r, z) profile points (top to bottom)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for s in range(segments):
            a = 2 * math.pi * s / segments
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a) * squash_y, z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segments):
            s2 = (s + 1) % segments
            bm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    return link_obj(bpy.data.objects.new(name, me))


def uv_sphere(name, radius=1.0, segments=96, rings=48, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = link_obj(bpy.data.objects.new(name, me))
    ob.location = loc
    return ob


def tube_curve(name, points, radius, resolution=6, closed=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = resolution
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1.0)
    sp.use_cyclic_u = closed
    return link_obj(bpy.data.objects.new(name, cu))


def torus_link(verts, faces, center, axis_dir, normal, R, r, seg=16, rseg=6, stretch=1.0):
    """Append a chain link (elongated torus) to verts/faces."""
    d = Vector(axis_dir).normalized()
    n = Vector(normal).normalized()
    u = d
    v = n.cross(d).normalized()
    base = len(verts)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring_c = Vector(center) + u * (math.cos(a) * R * stretch) + v * (math.sin(a) * R)
        radial = (u * math.cos(a) * stretch + v * math.sin(a)).normalized()
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            verts.append(ring_c + radial * (math.cos(b) * r) + n * (math.sin(b) * r))
    for i in range(seg):
        for j in range(rseg):
            i2, j2 = (i + 1) % seg, (j + 1) % rseg
            faces.append([base + i * rseg + j, base + i2 * rseg + j,
                          base + i2 * rseg + j2, base + i * rseg + j2])


def solidify(ob, thickness, offset=-1.0):
    m = ob.modifiers.new("Solidify", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    return m


def render(scene, out_dir, still=None):
    scene.render.filepath = out_dir.rstrip("/\\") + "/f_####"
    if still:
        for fr in [int(s) for s in str(still).split(",")]:
            scene.frame_set(fr)
            scene.render.filepath = out_dir.rstrip("/\\") + f"/still_{fr:04d}"
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


def seeded(seed):
    return random.Random(seed)


# Crystal generator and shader live in their own module.
from oc_crystals import MICHEL_LEVY, build_crystals, crystal_material, needle  # noqa: E402,F401
