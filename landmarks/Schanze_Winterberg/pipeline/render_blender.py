"""Render the brick model with real LDraw part geometry in Blender (Cycles, instanced).

blender -b --python pipeline/render_blender.py -- <out_dir> <view>[,<view>...] [samples] [res_x] [res_y]
views: hero, overview, top, bogen, springer, auslauf, nord, anlauf
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ldraw_lib import load

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; VIEWS = argv[1].split(","); SAMPLES = int(argv[2]) if len(argv) > 2 else 96
RX = int(argv[3]) if len(argv) > 3 else 1920; RY = int(argv[4]) if len(argv) > 4 else 1080

arr = np.load(os.path.join(OUT, "parts.npy")).astype(np.int64)
meta = json.load(open(os.path.join(OUT, "parts_meta.json")))
NX, NY, NZ = meta["dims"]
ptypes = meta["ptypes"]; ctypes = meta["ctypes"]; colors = {int(k): v for k, v in meta["colors"].items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
C = np.array([[1, 0, 0], [0, 0, -1], [0, -1, 0]], float)   # LDraw -> Blender axes
S = 1 / 20.0                                                 # 1 stud = 1 Blender unit

def srgb_to_lin(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

# ---------------------------------------------------------------- material
mat = bpy.data.materials.new("LegoPlastic"); mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_type = "INSTANCER"; att.attribute_name = "col"
met = nt.nodes.new("ShaderNodeAttribute"); met.attribute_type = "INSTANCER"; met.attribute_name = "met"
nt.links.new(att.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(met.outputs["Fac"], bsdf.inputs["Metallic"])
trn = nt.nodes.new("ShaderNodeAttribute"); trn.attribute_type = "INSTANCER"; trn.attribute_name = "tr"
try:
    nt.links.new(trn.outputs["Fac"], bsdf.inputs["Transmission Weight"])      # Trans-Clear stand of the jumper
except KeyError:
    pass
bsdf.inputs["Roughness"].default_value = 0.28
try:
    bsdf.inputs["Coat Weight"].default_value = 0.15; bsdf.inputs["Coat Roughness"].default_value = 0.1
except KeyError:
    pass
nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

# ---------------------------------------------------------------- templates
tcoll = bpy.data.collections.new("templates"); scene.collection.children.link(tcoll)
templates = {}
for p in ptypes:
    T, _ = load(p + ".dat")
    v = (T.reshape(-1, 3) @ C.T) * S
    me = bpy.data.meshes.new("t_" + p)
    n = len(T)
    me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel().astype(np.float32))
    me.loops.add(3 * n); me.loops.foreach_set("vertex_index", np.arange(3 * n, dtype=np.int32))
    me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32))
    me.update(); me.validate()
    me.materials.append(mat)
    ob = bpy.data.objects.new("t_" + p, me); tcoll.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    templates[p] = ob

# ---------------------------------------------------------------- instances via geometry nodes
def gn_group():
    g = bpy.data.node_groups.new("inst", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Instance", in_out="INPUT", socket_type="NodeSocketObject")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = g.nodes.new("NodeGroupInput"); go = g.nodes.new("NodeGroupOutput")
    oi = g.nodes.new("GeometryNodeObjectInfo"); oi.transform_space = "ORIGINAL"
    iop = g.nodes.new("GeometryNodeInstanceOnPoints")
    rot = g.nodes.new("GeometryNodeInputNamedAttribute"); rot.data_type = "FLOAT"; rot.inputs["Name"].default_value = "rotz"
    cmb = g.nodes.new("ShaderNodeCombineXYZ")
    g.links.new(rot.outputs["Attribute"], cmb.inputs["Z"])
    g.links.new(gi.outputs[0], iop.inputs["Points"])
    g.links.new(gi.outputs[1], oi.inputs["Object"])
    g.links.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    g.links.new(cmb.outputs["Vector"], iop.inputs["Rotation"])
    iop.inputs["Scale"].default_value = (0.992, 0.992, 0.996)     # hairline seams between parts
    g.links.new(iop.outputs["Instances"], go.inputs[0])
    return g
G = gn_group()
ROTZ = {0: 0.0, 1: math.pi / 2, 2: math.pi, 3: -math.pi / 2}
cx, cz = NX * 10, NY * 10
for pi, p in enumerate(ptypes):
    sel = arr[arr[:, 0] == pi]
    if not len(sel):
        continue
    ymax = load(p + ".dat")[0].reshape(-1, 3)[:, 1].max()
    i, j, k, w, d = sel[:, 2], sel[:, 3], sel[:, 4], sel[:, 5], sel[:, 6]
    X = (i + w / 2) * 20 - cx; Z = -(j + d / 2) * 20 + cz; Y = -k * 8 - ymax
    pos = np.stack([X, Y, Z], 1) @ C.T * S
    me = bpy.data.meshes.new("pts_" + p)
    me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.ravel().astype(np.float32))
    col = np.array([list(srgb_to_lin(colors[ctypes[c]][1])) + [1.0] for c in sel[:, 1]], np.float32)
    a = me.attributes.new("col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", col.ravel())
    r = me.attributes.new("rotz", "FLOAT", "POINT"); r.data.foreach_set("value", np.array([ROTZ[int(q)] for q in sel[:, 8]], np.float32))
    tr_ = me.attributes.new("tr", "FLOAT", "POINT")
    tr_.data.foreach_set("value", np.array([1.0 if ctypes[c] == 47 else 0.0 for c in sel[:, 1]], np.float32))
    mt = me.attributes.new("met", "FLOAT", "POINT")
    mt.data.foreach_set("value", np.array([0.85 if ctypes[c] == 297 else 0.0 for c in sel[:, 1]], np.float32))
    ob = bpy.data.objects.new("inst_" + p, me); scene.collection.objects.link(ob)
    mod = ob.modifiers.new("inst", "NODES"); mod.node_group = G
    key = [s.identifier for s in G.interface.items_tree if s.in_out == "INPUT" and s.socket_type == "NodeSocketObject"][0]
    mod[key] = templates[p]

# ---------------------------------------------------------------- stage
bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, -0.01))
floor = bpy.context.object
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fb = fm.node_tree.nodes["Principled BSDF"]; fb.inputs["Base Color"].default_value = (0.62, 0.60, 0.57, 1); fb.inputs["Roughness"].default_value = 0.9
floor.data.materials.append(fm)
floor.is_shadow_catcher = True

world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
wn = world.node_tree; bg = wn.nodes["Background"]
sky = wn.nodes.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(28); sky.sun_rotation = math.radians(215); sky.sun_intensity = 0.6
sky.altitude = 200; sky.air_density = 1.2; sky.dust_density = 2.0; sky.sun_disc = False
wn.links.new(sky.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = float(os.environ.get("SKY", "0.12"))
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = float(os.environ.get("SUN", "2.2")); sun.angle = math.radians(2.5); sun.color = (1.0, 0.93, 0.83)
so = bpy.data.objects.new("sun", sun); scene.collection.objects.link(so)
so.rotation_euler = (math.radians(58), 0, math.radians(215))

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
if os.environ.get("RENDER_CPU"):
    raise_gpu = False
try:
    if os.environ.get("RENDER_CPU"):
        raise RuntimeError("CPU requested")
    prefs.compute_device_type = "CUDA"; prefs.get_devices()
    for dv in prefs.devices:
        dv.use = dv.type == "CUDA"
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU not available:", e)
scene.cycles.samples = SAMPLES; scene.cycles.use_denoising = False
scene.cycles.sample_clamp_indirect = 3.0
scene.cycles.max_bounces = 6
scene.render.resolution_x = RX; scene.render.resolution_y = RY
scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.film_transparent = True
# studio backdrop: composite the render (with caught shadows) over a warm paper tone
scene.use_nodes = True
ctree = scene.node_tree; ctree.nodes.clear()
rl = ctree.nodes.new("CompositorNodeRLayers"); comp = ctree.nodes.new("CompositorNodeComposite")
ao = ctree.nodes.new("CompositorNodeAlphaOver")
ao.inputs[1].default_value = tuple(float(x) for x in os.environ.get("BG", "0.80,0.78,0.74").split(",")) + (1.0,)
ctree.links.new(rl.outputs["Image"], ao.inputs[2]); ctree.links.new(ao.outputs["Image"], comp.inputs["Image"])
scene.view_settings.exposure = float(os.environ.get("EXPOSURE", "-0.3"))

cam_data = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam); scene.camera = cam

def look(loc, target, lens=50, dof=None, fstop=4.0, ortho=None):
    cam.location = Vector(loc)
    if target is None:                       # straight down, long axis horizontal
        cam.rotation_euler = (0, 0, 0)
    else:
        dvec = Vector(target) - Vector(loc)
        cam.rotation_euler = dvec.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    cam_data.clip_end = 5000
    if ortho:
        cam_data.type = "ORTHO"; cam_data.ortho_scale = ortho
    else:
        cam_data.type = "PERSP"
    cam_data.dof.use_dof = dof is not None
    if dof is not None:
        cam_data.dof.focus_distance = dof; cam_data.dof.aperture_fstop = fstop

# model coords: x in [-NX/2, NX/2], y in [-NY/2, NY/2], z up (plate = 0.4)
H = NZ * 0.4
VIEW = {
    # model frame turned 14.7 deg: x = u + 15 along the jump axis (ENE, up to the tower), y = v - 1.5, z = height - 650 m.
    # apex (81, -1.5, 96), take-off (19, -1.5, 58), K-point (-52, -1.5, 18), out-run (-95, -1.5, 5), jumper (-22, -1.5, 44)
    "hero":      dict(loc=(-236, -150, 140), target=(-6, 4, 31), lens=36),
    "overview":  dict(loc=(75, -270, 185), target=(12, 0, 30), lens=38),
    "top":       dict(loc=(0, 0, 900), target=None, lens=50, ortho=240),
    "bogen":     dict(loc=(66, -62, 90), target=(79, 0, 82), lens=38),
    "springer":  dict(loc=(-62, -44, 64), target=(-22, -1, 44), lens=45, dof=67, fstop=5.0),
    "auslauf":   dict(loc=(-165, -52, 42), target=(-85, 0, 14), lens=40),
    "nord":      dict(loc=(-125, 235, 180), target=(5, 0, 35), lens=36),
    "anlauf":    dict(loc=(92, 16, 150), target=(-30, -1, 30), lens=32),
}
for vname in VIEWS:
    look(**VIEW[vname])
    scene.render.filepath = os.path.join(OUT, "renders", f"render_{vname}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", vname)
