"""Twentyz's black panel, rendered in Blender 5.x (Cycles). Scene helpers come from Strataz.

    python tools/panel_paint.py
    blender -b -P tools/render_plates.py -- [--page 00 ...] [--cords] [--draft]

Each page is one plate. Pages with jacks get a second one (_on) with every plug in, which make_skin.py cuts up.
--cords bakes the 32 patch cords of PANEL as clear pictures; both products use the same ones.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.dont_write_bytecode = True
import panel_geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
WANT = [b for a, b in zip(ARGS, ARGS[1:]) if a == "--page"]
OUT = TOOLS / "chassis"
T = math.radians(G.TILT)
ST, CT = math.sin(T), math.cos(T)
Z = G.PANEL_Z


def wx(px):
    return (px - G.W / 2.0) / G.PPU


def wy(py, z):
    return ((G.H / 2.0 - py) / G.PPU - z * ST) / CT


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def setup_scene(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(dev.type == backend for dev in prefs.devices):
                for dev in prefs.devices:
                    dev.use = dev.type == backend
                scene.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    scene.render.resolution_x, scene.render.resolution_y = G.W, G.H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("Warm studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.185, 0.20, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.42
    return scene


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.10
    if spec is not None:
        p.inputs["Specular IOR Level"].default_value = spec
    return m


def grain(m, scale, strength):
    nt = m.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def projected(m, picture, x0, y0, w, h, z, top_only=None, emit=0.0):
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (G.PPU / w, G.PPU * CT / h, 1)
    mp.inputs["Location"].default_value = ((G.W / 2.0 - x0) / w, 1.0 - (G.H / 2.0 - y0) / h + z * ST * G.PPU / h, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(OUT / picture))
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    out = tex.outputs["Color"]
    if top_only is not None:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        top = nt.nodes.new("ShaderNodeMapRange")
        top.inputs["From Min"].default_value, top.inputs["From Max"].default_value = 0.55, 0.90
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*top_only, 1)
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], top.inputs["Value"])
        nt.links.new(top.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(out, mix.inputs["B"])
        out = mix.outputs["Result"]
    nt.links.new(out, bsdf.inputs["Base Color"])
    if emit:
        nt.links.new(out, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def finish(o, name, mat, bevel=0.0, segments=4):
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("Rolled edge", "BEVEL")
        mod.width, mod.segments = bevel, segments
        normal = o.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return o


def box(name, loc, dims, mat, bevel=0.03, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def slab(name, x0, y0, x1, y1, z1, h, mat, bevel=0.03, segments=4):
    ya, yb = wy(y0, z1), wy(y1, z1)
    return box(name, (wx((x0 + x1) / 2.0), (ya + yb) / 2.0, z1 - h / 2.0),
               ((x1 - x0) / G.PPU, ya - yb, h), mat, bevel, segments)


def lathe(scene, name, x, y, z0, profile, mat, flutes=0, depth=0.0, seg=200):
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            g = (0.5 - 0.5 * math.cos(flutes * a)) ** 1.6 if flutes else 0.0
            r = rf * (1.0 - depth * kw * g)
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    bm.faces.new(loops[-1])
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = len(f.vertices) == 4
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def area(name, loc, power, color, size, height, aim=(0, 0, 0.3)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
    o.data.energy, o.data.color = power, color
    o.data.shape = "RECTANGLE"
    o.data.size, o.data.size_y = size, height


def studio(scene):
    area("Key softbox", (-8, 6, 15), 860, (1.0, 0.98, 0.95), 9, 6)
    area("Front fill", (2, -12, 9), 330, (1.0, 0.99, 0.97), 14, 4)
    area("Right edge", (12, 2, 7), 300, (0.88, 0.94, 1.0), 4, 8)
    area("Back strip", (0, 10, 7), 340, (1.0, 0.97, 0.92), 13, 1.2)
    bpy.ops.object.camera_add(location=(0, -ST * 40, CT * 40), rotation=(T, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = G.W / G.PPU
    cam.data.clip_end = 500
    scene.camera = cam


def cord_material(j):
    return material("Cord %d" % j, srgb(G.CORD[j]), 0.0, 0.42, 0.15, 0.35)


def jack(scene, px, py, nickel, slot):
    x, y = wx(px), wy(py, Z)
    lathe(scene, "Jack nut", x, y, Z, [(0, .185, 1), (.045, .185, 1), (.06, .168, 0), (.062, .135, 0)], nickel,
          flutes=12, depth=.06, seg=192)
    lathe(scene, "Jack collar", x, y, Z, [(.05, .135, 0), (.085, .13, 0), (.09, .118, 0), (.082, .092, 0), (.07, .088, 0)],
          nickel, seg=96)
    lathe(scene, "Jack bore", x, y, Z, [(.05, .09, 0), (.084, .09, 0), (.084, .01, 0)], slot, seg=48)


def plug(scene, px, py, mat, steel):
    x, y = wx(px), wy(py, Z)
    lathe(scene, "Plug sleeve", x, y, Z, [(.06, .10, 0), (.13, .10, 0)], steel, seg=64)
    lathe(scene, "Plug body", x, y, Z, [(.11, .135, 0), (.13, .15, 1), (.30, .142, 1), (.35, .118, 0), (.365, .07, 0),
                                        (.368, .01, 0)], mat, flutes=18, depth=.05, seg=180)


def normal_ring(scene, px, py, mat):
    bpy.ops.mesh.primitive_torus_add(location=(wx(px), wy(py, Z), Z + .092), major_radius=.112, minor_radius=.024,
                                     major_segments=96, minor_segments=16)
    bpy.context.object.data.materials.append(mat)


def render_page(page, plugs=False):
    scene = setup_scene(40 if DRAFT else 192)
    BASE = srgb((33, 34, 36))
    black = material("Knob black", (0.013, 0.013, 0.014), 0.0, 0.38, 0.0, 0.40)
    captop = material("Knob cap", (0.011, 0.011, 0.012), 0.0, 0.62, 0.0, 0.06)
    edge = material("Turned edge", (0.20, 0.20, 0.205), 1.0, 0.36)
    rim = material("Window rim", (0.012, 0.012, 0.013), 0.0, 0.30, 0.35)
    slot = material("Slot", (0.002, 0.002, 0.002), 0.0, 0.8)
    glass = material("Readout glass", (0.005, 0.005, 0.005), 0.0, 0.45, 0.0, 0.08)
    nickel = material("Nickel", (0.56, 0.55, 0.53), 1.0, 0.38)
    vinyl = grain(material("End cheek", (0.014, 0.014, 0.015), 0.0, 0.62, 0.0, 0.25), 42.0, 0.5)
    lit = material("Normal ring", srgb((255, 238, 190)), 0.0, 0.5)
    b = lit.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*srgb((255, 226, 160)), 1)
    b.inputs["Emission Strength"].default_value = 0.8

    def knob(px, py, R):
        x, y, h = wx(px), wy(py, Z), G.KNOB_H
        lathe(scene, "Skirt", x, y, Z, [(0, .97 * R, 0), (.02, R, 0), (.045, R, 0), (.065, .96 * R, 0), (.075, .88 * R, 0)], black)
        lathe(scene, "Grip", x, y, Z, [(.06, .90 * R, 1), (.10, .895 * R, 1), (.90 * h, .845 * R, 1), (.93 * h, .835 * R, 0)],
              black, flutes=30, depth=.075, seg=360)
        lathe(scene, "Edge", x, y, Z, [(.92 * h, .835 * R, 0), (.95 * h, .825 * R, 0), (.965 * h, .80 * R, 0), (.965 * h, .77 * R, 0)], edge)
        lathe(scene, "Cap", x, y, Z, [(.96 * h, .78 * R, 0), (.99 * h, .775 * R, 0), (1.0 * h, .75 * R, 0), (.995 * h, .4 * R, 0), (.994 * h, .02 * R, 0)], captop)

    slab("Chassis", -120, -120, G.W + 120, G.H + 160, 0.10, 0.4, vinyl, 0)
    panel = grain(projected(material("Black panel", BASE, 0.0, 0.62, 0.0, 0.14), "print_%s.png" % page["slug"],
                            0, 0, G.W, G.H, Z, top_only=BASE), 300.0, 0.05)
    slab("Panel", G.CHEEK - 2, -60, G.W - G.CHEEK + 2, G.H + 90, Z, 0.30, panel, 0.02, 3)
    for x0, x1 in ((-80, G.CHEEK - 4), (G.W - G.CHEEK + 4, G.W + 80)):
        slab("Cheek", x0, -90, x1, G.H + 140, Z + 0.30, 0.9, vinyl, 0.07, 8)
    for x0 in (G.CHEEK - 4, G.W - G.CHEEK + 1):
        slab("Trim", x0, -90, x0 + 3, G.H + 140, Z + 0.05, 0.3, material("Trim", (0.16, 0.16, 0.16), 0.0, 0.6), 0)
    for _, box_, small in G.cells(page):
        knob(*G.parts(box_, small)["knob"], G.R_SMALL if small else G.R_BIG)
    for x0, y0, x1, y1 in G.windows(page):
        slab("Well", x0 - 2, y0 - 2, x1 + 2, y1 + 2, Z + 0.004, 0.02, slot, 0)
        slab("Glass", x0, y0, x1, y1, Z + 0.012, 0.02, glass, 0)
        w = 3
        for a in ((x0 - w, y0 - w, x1 + w, y0), (x0 - w, y1, x1 + w, y1 + w),
                  (x0 - w, y0 - w, x0, y1 + w), (x1, y0 - w, x1 + w, y1 + w)):
            slab("Rim", *a, Z + 0.04, 0.05, rim, 0.012, 3)
    cords = [cord_material(j) for j in range(6)]
    for px, py, row, j in G.jacks(page):
        jack(scene, px, py, nickel, slot)
        if plugs and row == 0:
            normal_ring(scene, px, py, lit)
        elif plugs and j is not None:
            plug(scene, px, py, cords[j], nickel)
    for sx in (42, G.W - 42):
        x, y, r = wx(sx), wy(32, Z), .08
        lathe(scene, "Screw", x, y, Z, [(0, r, 0), (.02, r, 0), (.035, .8 * r, 0), (.04, .5 * r, 0), (.04, .01, 0)], nickel, seg=48)
        for q in ((1.3 * r, .26 * r, .02), (.26 * r, 1.3 * r, .02)):
            box("Cross slot", (x, y, Z + .04), q, slot, 0)
    studio(scene)
    scene.render.filepath = str(OUT / (("draft_" if DRAFT else "plate_") + page["slug"] + ("_on" if plugs else "") + ".png"))
    bpy.ops.render.render(write_still=True)


def render_cords():
    """cord_<destination>_<source>.png, clear, cropped to F_CROP."""
    scene = setup_scene(24 if DRAFT else 96)
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    x0, y0, x1, y1 = G.F_CROP
    r = scene.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = x0 / G.W, x1 / G.W
    r.border_min_y, r.border_max_y = 1 - y1 / G.H, 1 - y0 / G.H
    slab("Catcher", 0, 0, G.W, G.H, Z, 0.1, material("Catcher", (.02, .02, .02)), 0)
    bpy.context.object.is_shadow_catcher = True
    steel = material("Nickel", (0.56, 0.55, 0.53), 1.0, 0.38)
    studio(scene)
    keep = set(scene.objects)
    for j, dst in enumerate(G.F_DST):
        mat = cord_material(j)
        for i, src in enumerate(G.F_SRC, 1):
            if DRAFT and (j, i) not in ((0, 1), (1, 2), (2, 5), (3, 3), (0, 7), (3, 2)):
                continue
            for o in [o for o in scene.objects if o not in keep]:
                bpy.data.objects.remove(o)
            plug(scene, *src, mat, steel)
            plug(scene, *dst, mat, steel)
            a, b = Vector((wx(src[0]), wy(src[1], Z), Z + .34)), Vector((wx(dst[0]), wy(dst[1], Z), Z + .34))
            cu = bpy.data.curves.new("Cord", "CURVE")
            cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", .042, 6, 40
            sp = cu.splines.new("BEZIER")
            sp.bezier_points.add(2)
            # the lowest point hangs a little under the lower jack; each pair hangs differently
            sag = min(.55, .30 + .05 * ((i * 3 + j) % 5))
            low = max(min(a.y, b.y) - sag, wy(604, Z))
            mid = Vector((a.x + (b.x - a.x) * (.45 if a.y < b.y else .40), low, Z + .10))
            for p, co, d in zip(sp.bezier_points, (a, mid, b),
                                (Vector((.10, -.05, .16)), Vector(((b.x - a.x) * .30, (b.y - a.y) * .10, 0)), Vector((.50, .02, -.02)))):
                p.co, p.handle_left, p.handle_right = co, co - d, co + d
            o = bpy.data.objects.new("Cord", cu)
            o.data.materials.append(mat)
            scene.collection.objects.link(o)
            r.filepath = str(OUT / ("cord_%d_%d.png" % (j, i)))
            bpy.ops.render.render(write_still=True)


for p in G.PAGES:
    if p["slug"] in WANT or (not WANT and "--cords" not in ARGS):
        render_page(p)
        if G.jacks(p):
            render_page(p, True)
if "--cords" in ARGS:
    render_cords()
