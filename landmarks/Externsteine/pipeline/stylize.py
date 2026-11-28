"""Stage B (Externsteine): turn the raw voxel grid into an artistic LEGO voxel model of the Externsteine sandstone
towers (Grottenfels, Turmfels, Treppenfels, Wackelsteinfels and the smaller rocks to the south-east) with the
Wiembecketeich (Oberer Teich) in front, the forest of the Teutoburg Forest, the rock stairs, the bridge from the
Treppenfels to the Turmfels and a hint of the Kreuzabnahme relief.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, steps, water, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, railing posts)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone
mat: 1 terrain 2 rock top 3 rock face / structures 4 paths 5 vegetation 6 plinth 7 cut 8 letter

Geometry: the valley from DGM1. The rocks are real 3D voxels: inside the rock zones (DGM relief over a rock-free base)
the DGM column is carved where the photo mesh is clearly empty (clefts, overhangs) and grown where the mesh is solid
next to laser ground/solid returns; floating bits are dropped. Trees from the laser canopy model. Rock colours from the
photo mesh mapped to sandstone tones (Tan, Dark Tan, weathered greys, lichen). Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = range(8)
M_TERR, M_ROOF, M_FAC, M_PAVE, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE = range(1, 11)

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
odd = lambda x: int(2 * round((x - 1) / 2) + 1)
rng = np.random.default_rng(7)
FR = Frame(cfg)

G, RGB, NS = v["G"], v["rgb"], v["n"]
MESH = v["mesh"]
VEG, VEGM, BLD, DSM, LOWVEG = v["veg"], v["vegm"], v["bld"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
kB = int(kof(ZCUT))
Ksn = np.clip(kB + 3 * ((np.arange(NZ) - kB) // 3), 0, NZ - 1)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.3)
blot2f = blotch((NX, NY), 0.9)
blot3 = blotch((NX, NY, NZ), (1.0, 1.0, 1.6))
blot3f = blotch((NX, NY, NZ), (0.7, 0.7, 1.0))
blot3c = blotch((NX, NY, NZ), (2.2, 2.2, 4.0))                       # coarse patches (lichen, leaves)

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def srgb2lab(c):
    c = np.asarray(c, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def to_cell(geom):
    geom = [p for p in geom if p]
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
def cell_of(lon, lat):
    x, y = tr.transform(lon, lat); u, w = FR.to_local(x, y)
    return int(np.floor((u - XA) / S)), int(np.floor((w - YA) / S))
def inside_grid(c):
    return 0 <= c[0] < NX and 0 <= c[1] < NY
osm = json.load(open(cfg["osm_paths"]))["elements"]
WIDTH = {"footway": 2.0, "path": 2.0, "steps": 2.0, "track": 3.0, "service": 4.0}
def lines(kinds, scale=1.0):
    def f(d):
        for e in osm:
            hw = e.get("tags", {}).get("highway")
            if e["type"] == "way" and hw in kinds and e.get("geometry"):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * scale * CM))))
    return raster(f)
foot = lines({"footway", "path", "track", "service"})
steps = lines({"steps"})
def way_polys(pred):
    """closed ways and the outer/inner members of multipolygon relations matching pred(tags)"""
    outer, inner = [], []
    for e in osm:
        t = e.get("tags", {})
        if not pred(t):
            continue
        if e["type"] == "way" and e.get("geometry") and len(e["geometry"]) > 3 and e["nodes"][0] == e["nodes"][-1]:
            outer.append(e["geometry"])
        elif e["type"] == "relation":
            for mm in e["members"]:
                if mm.get("geometry") and len(mm["geometry"]) > 3:
                    (inner if mm.get("role") == "inner" else outer).append(mm["geometry"])
    return outer, inner
def poly_raster(pred):
    o, i_ = way_polys(pred)
    r = raster(lambda d: [d.polygon(to_cell(g), fill=1) for g in o])
    if i_:
        r &= ~raster(lambda d: [d.polygon(to_cell(g), fill=1) for g in i_])
    return r
rock_osm = poly_raster(lambda t: t.get("natural") in ("bare_rock", "cliff") or t.get("name") == "Externsteine" and t.get("natural"))
pond = poly_raster(lambda t: t.get("natural") == "water")
stream = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=1) for e in osm
                           if e["type"] == "way" and e.get("tags", {}).get("waterway") == "stream"
                           and e["tags"].get("layer") != "-1" and e.get("geometry")])
bld_osm = poly_raster(lambda t: "building" in t and t.get("building") != "roof")
steps_ways = [e for e in osm if e["type"] == "way" and e.get("tags", {}).get("highway") == "steps" and e.get("geometry")]
def nodes_where(fn):
    return [c for c in (cell_of(e["lon"], e["lat"]) for e in osm if e["type"] == "node" and fn(e.get("tags", {})))
            if inside_grid(c)]
benches = nodes_where(lambda t: t.get("amenity") == "bench" or t.get("leisure") == "picnic_table")
boards = nodes_where(lambda t: t.get("tourism") == "information" and t.get("information") in ("board", None) and "ele" not in t)
print("OSM: path cells", int(foot.sum()), "steps", int(steps.sum()), "rock polygons", int(rock_osm.sum()),
      "benches", len(benches), "boards", len(boards), "pond", int(pond.sum()), "stream", int(stream.sum()), "buildings", int(bld_osm.sum()))

# ------------------------------------------------------------------ LiDAR per column / voxel
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
lk = np.floor((L[:, 2] - Z0) / H).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY) & (lk >= 0) & (lk < NZ)
L, li, lj, lk = L[m], li[m], lj[m], lk[m]
lin = (li * NY + lj) * NZ + lk
gr3 = np.bincount(lin[(L[:, 3] == 2) | ((L[:, 3] == 20) & (L[:, 5] == 1))], minlength=NX * NY * NZ).reshape(NX, NY, NZ) > 0
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ rock zones (DGM relief over a rock-free base)
base = ndi.grey_opening(G, size=(41, 41)); base = np.minimum(ndi.gaussian_filter(base, 6), G)
rel = G - base
cand = rel > 2.0
lab_, nl_ = ndi.label(cand)
keep_ids = []
osm_d = ndi.binary_dilation(rock_osm, iterations=2)
for t, sl in enumerate(ndi.find_objects(lab_), 1):
    cells = lab_[sl] == t
    rmax = rel[sl][cells].max(); n = int(cells.sum())
    if (rmax > 10 and n >= 6) or (rmax > 4 and (osm_d[sl] & cells).any()):
        keep_ids.append(t)
# only the Externsteine chain: within cfg["chain_m"] of the line through the mapped rocks (the quarry cliffs of the
# Holzhauser Steinbruch in the north-west forest and the slopes at the edge stay terrain)
(cx0, cy0), (cx1, cy1) = cfg["chain"]
cu0, cv0 = FR.to_local(cx0, cy0); cu1, cv1 = FR.to_local(cx1, cy1)
pu = XA + (I2 + 0.5) * S; pv = YA + (J2 + 0.5) * S
tt = np.clip(((pu - cu0) * (cu1 - cu0) + (pv - cv0) * (cv1 - cv0)) / ((cu1 - cu0) ** 2 + (cv1 - cv0) ** 2), 0, 1)
chain = np.hypot(pu - (cu0 + tt * (cu1 - cu0)), pv - (cv0 + tt * (cv1 - cv0))) <= cfg.get("chain_m", 25.0)
rock_osm &= chain
osm_d = ndi.binary_dilation(rock_osm, iterations=2)
keep_ids = [t for t, sl in enumerate(ndi.find_objects(lab_), 1)
            if (osm_d[sl] & (lab_[sl] == t)).any() and rel[sl][lab_[sl] == t].max() > 4]
rock2d = np.isin(lab_, keep_ids) & ndi.binary_dilation(rock_osm, iterations=3)
rock2d = ndi.binary_closing(rock2d, iterations=1) | (rock_osm & (rel > 1.0))
rockcol = ndi.binary_dilation(rock2d, iterations=1)
print("rock columns", int(rock2d.sum()), "zone", int(rockcol.sum()), "components", len(keep_ids))

# ------------------------------------------------------------------ occupancy: terrain + true-3D rock
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
kbase = np.clip(np.round((base - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
veg3 = ndi.binary_dilation(VEGM > 0, iterations=1) & ~gr3
lidar_solid = ndi.binary_dilation(gr3, iterations=1)
zone3 = rockcol[..., None] & (K >= kbase[..., None] + 1)
# carve: below the DGM surface, but the photo mesh is clearly empty there and no laser point hit it
carve = zone3 & terrain & (MESH < 40) & ~gr3
print("carve candidates", int(carve.sum()))
carve = ndi.binary_opening(carve, structure=np.ones((1, 1, 3), bool))       # vertical runs: 1-stud clefts survive
openair = ~terrain
lab3, n3 = ndi.label(carve | openair)
outside = np.unique(lab3[openair])
carve &= np.isin(lab3, outside[outside > 0])            # only hollows that open to the air (no inner bubbles)
del lab3
# grow: mesh solid above the DGM surface next to laser rock returns, not foliage, not above the local rock top
Gmax = ndi.maximum_filter(G, size=3)
grow = zone3 & ~terrain & (MESH >= 128) & lidar_solid & ~veg3 & (ZC <= Gmax[..., None] + 0.4)
solid = (terrain & ~carve) | grow
# drop floating pieces (keep what is connected to the ground block)
solid[:, :, :kB] = False
lab3, n3 = ndi.label(solid)
grounded = np.unique(lab3[:, :, kB][solid[:, :, kB]])
solid &= np.isin(lab3, grounded[grounded > 0])
del lab3
rock = solid & zone3
print("rock voxels", int(rock.sum()), "carved", int((carve & ~solid).sum()), "grown", int((grow & solid).sum()))

foot2d = np.ones((NX, NY), bool)
need = top_of(solid) < kB
solid[need, kB] = True
surf_k = top_of(solid)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]
edge_m = edge_d / CM

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]
have = w > 0
frgb = np.zeros_like(acc)
frgb[have] = acc[have] / w[have][..., None]
del acc
kern = np.ones((3, 3, 3), np.float32)
for it in range(4):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]
    have |= newly
del a2, w2
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.6)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.6) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
del frgb, sm_w
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees (laser scan): beech round, spruce conical
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=1), iterations=1)
vegmask &= (chm > 2.0) & ~pond
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.6)
mfa = ndi.maximum_filter(chs, size=3); mfb = ndi.maximum_filter(chs, size=5)
tops = vegmask & (chs == mfa) & (chs > 3.0) & ((chs < 18) | (chs == mfb))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM
rockdist = ndi.distance_transform_edt(~rock2d) / CM          # metres to the nearest rock column
CLEAR_T, CLEAR_C = cfg.get("tree_clear_m", [7.0, 4.0])      # no trunks / no crown columns this close to the rocks
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "green2": (2, 2, 288), "deep": (288, 2, 288), "olive": (330, 2, 288),
           "yellow": (115, 330, 2), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}; conifer = {}; young = np.zeros((NX, NY), bool); trunk_at = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_m[ti, tj] < 2.0:
        why["edge"] = why.get("edge", 0) + 1; continue
    if rockdist[ti, tj] < CLEAR_T:
        why["rock"] = why.get("rock", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < cfg.get("tree_min_h", 7.0):     # young growth (clear-cut, rock heads): shrubs, see bushcol below
        why["low"] = why.get("low", 0) + 1; young[cells[:, 0], cells[:, 1]] = True; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.1, 2.0, 0.40 * hgt + 2.0)
    zz = zv[segv == t]
    base_c = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base_c = np.clip(base_c, gt + max(1.6, 0.25 * hgt), zt - max(2.0, 0.45 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    if ss < 0.15 or vv < 0.22:
        fam = "deep"
    elif hh < 22:
        fam = "rust"
    elif hh < 42:
        fam = "orange"
    elif hh < 58:
        fam = "yellow" if vv > 0.45 else "olive"
    elif hh < 85:
        fam = "olive" if vv < 0.36 else "green"
    else:
        fam = "green" if vv > 0.34 else "deep"
    con = fam == "deep" and hgt > 8
    if fam in ("orange", "rust", "yellow") and rng.random() < 0.8:      # the mesh was flown in autumn
        fam = pick(["green", "green2", "olive"], [4, 3, 2], rng.random())
    if fam == "green":                     # beech canopy: a little variety between the crowns
        fam = pick(["green", "green2", "olive"], [5, 3, 1.5], rng.random())
    tree_fam[t] = fam; conifer[t] = con; trunk_at[t] = (ti, tj)
    zm = 0.5 * (base_c + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci, cj] < 0.75 or rockdist[ci, cj] < CLEAR_C:
            continue
        if con:      # spruce: cone from the laser top down to the crown base
            top_c = min(DSM[ci, cj] + 0.6, zt - rr * (zt - base_c) * 1.05)
            bot_c = max(base_c - 1.0 + rr * 1.5, ground_z[ci, cj] + 1.0)
        else:
            f = (1 - rr ** 2.4) ** (1 / 2.4)
            top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
            top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
            bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        # crowns are snapped to the 3-plate brick layers of the plinth grid so their sides pack into bricks
        k0 = max(kB + 3 * int(round((kof(bot_c) - kB) / 3)), surf_k[ci, cj] + 1)
        k1 = min(kB + 3 * int(round((kof(top_c) + 1 - kB) / 3)) - 1, NZ - 1)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = min(kof(zm - a * 0.4) + 1, NZ - 1) if not con else min(kof(base_c) + 3, NZ - 1)
    if kt > kb:
        trunk[ti, tj, kb:kt] = True; trunk_id[ti, tj, kb:kt] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
# forest aisles: keep the hiking paths and the stairs visible from above (artistic)
aisle = foot | steps
crown &= ~aisle[..., None]
fp_id = np.where(crown, tree_id, 0).max(2)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((2, 2)), border_value=0).any()
    if n < 3 or thin:
        why["thin"] = why.get("thin", 0) + 1
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
# trunks run up through the (hollow) crown to just below its top brick layer, so the crown sits on the trunk
# (stud path to the base); the trunk column is the crown column nearest to the stem position
nmoved = 0
for t in list(tree_fam):
    sel = tree_id == t
    fp = sel.any(2)
    cells = np.argwhere(fp)
    ti, tj = trunk_at[t]
    ci, cj = cells[np.argmin((cells[:, 0] - ti) ** 2 + (cells[:, 1] - tj) ** 2)]
    ks = np.nonzero(sel[ci, cj])[0]
    ktop, kbot = ks.max(), ks.min()
    # the trunk ends one brick layer inside the crown, where the (solid) crown is wide: the bricks resting on the
    # trunk top span the neighbouring crown columns and tie the whole crown to the trunk
    kstop = kB + 3 * (-(-(kbot - kB) // 3)) + 3
    kstop = min(kstop, kB + 3 * ((ktop - kB) // 3))
    k0 = surf_k[ci, cj] + 1
    kstop = max(kstop, kbot + 1, k0 + 2)
    kstop = min(kstop, ktop)
    trunk[trunk_id == t] = False; trunk_id[trunk_id == t] = 0
    trunk[ci, cj, k0:kstop] = True; trunk_id[ci, cj, k0:kstop] = t
    crown[ci, cj, k0:kstop] = False; tree_id[ci, cj, k0:kstop] = 0
    nmoved += (ci, cj) != (ti, tj)
print("trunks up into the crowns:", len(tree_fam), "moved to the nearest crown column:", nmoved)
print(why)
print("trees", len(tree_fam), "of", ntree, "conifers", sum(1 for t in tree_fam if conifer[t]),
      {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

bushcol = (~(seg > 0)) & ~rock2d & ~foot & ~steps & (LOWVEG >= 2) & (chm > 0.6) & (edge_m >= 1.5)
bushcol |= (~(seg > 0)) & ~rock2d & ~foot & ~steps & (chm > 0.8) & (chm <= 3.0) & (Vc >= 2) & (edge_m >= 1.5)
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.08))
bushcol |= young & ~rock2d & ~foot & ~steps & (edge_m >= 1.5)
bushcol &= ~crown.any(2) & ~pond & ~stream
bh = np.where(young, np.clip(0.45 * chm, 1.6, 3.2), np.clip(chm, 0.8, 2.4))
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
occ = solid | crown | trunk | bush
def airmap(o):
    pad = np.pad(o, 1)
    return {nm: ~pad[1 + dx:1 + dx + NX, 1 + dy:1 + dy + NY, 1 + dz:1 + dz + NZ]
            for nm, (dx, dy, dz) in {"xp": (1, 0, 0), "xm": (-1, 0, 0), "yp": (0, 1, 0), "ym": (0, -1, 0),
                                     "zp": (0, 0, 1)}.items()}
air = airmap(occ)
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top
sk = surf_k[..., None]

# ------------------------------------------------------------------ terrain (forest floor, clearings, paths)
ter = solid & ~rock
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10))
near_rock = ndi.binary_dilation(rock2d, iterations=2) & ~rock2d
forest_floor = pick([28, 308, 70, 484, 288, 330], [5, 3, 2, 1, 2, 2], blot2)            # beech litter, moss
blot2m = blotch((NX, NY), 2.2)
clearing = np.where(green, pick([2, 10, 330, 288], [7, 2.5, 1.5, 0.6], blot2m),
                    pick([28, 330, 308, 19], [5, 3, 1.5, 1], blot2m))                   # lawn / bare ground
gcol = np.where(under, forest_floor, clearing)
covered = crown.any(2) | ndi.binary_erosion(under, iterations=1)      # floor hidden under the canopy: calm colours
blot2c = blotch((NX, NY), 3.0)
gcol = np.where(covered, np.where(blot2c < 0.7, 28, 308), gcol)
scree = pick([72, 71, 28, 0], [5, 3, 2, 0.5], blot2f)
gcol = np.where(near_rock & ((rel > 0.8) | (noise2d < 0.5)), scree, gcol)
gravel = pick([19, 28, 19, 84], [5, 3, 1, 0.5], blot2f)                                # forest paths
gcol = np.where(foot, gravel, gcol)
gcol = np.where(steps, 71, gcol)
# Wiembecketeich (Oberer Teich) and the Wiembecke: dark water with lighter ripples, reed/mud along the shore
water = pond & ~rock2d
shore = ndi.binary_dilation(water, iterations=1) & ~water & ~rock2d & ~foot
wcol = np.where(blot2c > 0.82, 379, 272)
wcol = np.where((blot2f > 0.93) & (blot2c > 0.5), 379, wcol)
gcol = np.where(shore & (noise2d < 0.55), pick([330, 28, 288], [3, 2, 2], blot2f), gcol)
gcol = np.where(stream & ~water & ~rock2d, 272, gcol)
gcol = np.where(water, wcol, gcol)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
psel = ter & (K == sk) & (foot | steps | water | (stream & ~rock2d))[..., None]
kind[psel] = TILE; mat[psel] = M_PAVE
# cut faces: soil band, then the gently tilted beds of the Osning sandstone (artistic)
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.05 + J2 * 0.03) * 1.5 + (I2 - J2) * 0.04)[..., None]
band = np.floor(K + wave).astype(int) % 17
strata = np.select([band < 3, band < 8, band < 9, band < 14, band < 16], [28, 19, 72, 28, 84], 72)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ rock: Osning sandstone (tan, dark tan, weathered greys)
rs = rock & exposed
up = rs & exp_top & ~exp_side                       # ledges and rock heads
# photo lightness, redness and yellowness smoothed over the rock surface (patches, not per-voxel camouflage)
labr = srgb2lab(frgb_s[rs]).astype(np.float32)
# remove the light of the flight day: subtract the mean lightness per facing direction (sunlit SW vs shaded NE faces)
face = np.select([exp_top[rs] & ~exp_side[rs], air["xp"][rs], air["xm"][rs], air["yp"][rs], air["ym"][rs]], [0, 1, 2, 3, 4], 5)
for f_ in range(6):
    sel_ = face == f_
    if sel_.sum() > 20:
        for ch in range(3):
            labr[sel_, ch] += np.median(labr[:, ch]) - np.median(labr[sel_, ch])
def rock_smooth(vals, sig=(2.0, 2.0, 5.0)):
    f = np.zeros((NX, NY, NZ), np.float32); f[rs] = vals
    wsum = ndi.gaussian_filter(rs.astype(np.float32), sig)
    return (ndi.gaussian_filter(f, sig) / np.maximum(wsum, 1e-3))[rs]
Ls = rock_smooth(labr[:, 0]); As = rock_smooth(labr[:, 1]); Bs = rock_smooth(labr[:, 2])
del labr
def rank(x):
    r = np.empty(len(x)); r[np.argsort(x)] = np.arange(len(x)) / max(len(x) - 1, 1); return r
Lr = rank(Ls); Wr = rank(Bs + 0.5 * As)                  # lightness rank, warmth rank (yellow/red vs grey)
bc3 = blot3c[:, :, Ksn][rs]; bl = blot3[rs]; up_ = up[rs]
warm = Wr > 0.30                                          # sandstone first, grey where the photos are clearly cold
side_c = np.select([Lr > 0.78, Lr > 0.32, Lr > 0.12], [np.where(warm, 19, 71), np.where(warm, 28, 71),
                                                         np.where(warm, 28, 72)], 72)
side_c = np.where((bc3 > 0.92) & (Lr > 0.25) & (Lr < 0.85), 378, side_c)                    # lichen crusts
side_c = np.where((bc3 < 0.03) & warm & (Lr > 0.3), 84, side_c)                            # iron-stained streaks
top_c = np.where(Lr > 0.6, np.where(warm, 19, 71), 28)
mossy = (As < -3.5) & (Lr > 0.1)
heath = pick([330, 288, 28, 2], [4, 3, 2, 1.5], bl)
top_c = np.where(mossy, heath, np.where((bc3 > 0.92), 378, top_c))
rc = np.where(up_, top_c, side_c)
code[rs] = rc
kind[rs] = SOLID
mat[rock] = M_FAC
mat[rs & exp_top & ~exp_side] = M_ROOF
print("rock surface colours", {LEGO[int(c)][0]: int(n) for c, n in zip(*np.unique(rc, return_counts=True))})

# ------------------------------------------------------------------ tourist details
def put(i, j, k, color, knd, mt=M_FAC):
    if 0 <= i < NX and 0 <= j < NY and 0 <= k < NZ and not occ[i, j, k]:
        occ[i, j, k] = True; code[i, j, k] = color; kind[i, j, k] = knd; mat[i, j, k] = mt
        return True
    return False

def cell_xy(x, y):
    u, w_ = FR.to_local(x, y)
    return int(np.clip(np.floor((u - XA) / S), 0, NX - 1)), int(np.clip(np.floor((w_ - YA) / S), 0, NY - 1))
rlab, nrl = ndi.label(rock2d)
def near_cells(x, y, r_m):
    ci, cj = cell_xy(x, y)
    return (np.hypot(I2 - ci, J2 - cj) / CM <= r_m)
# --- viewing platforms with railings on the Grottenfels and the Treppenfels (posts along the platform edge)
nrail = 0; platforms = {}
for nm in ("Grottenfels", "Treppenfels"):
    x, y = cfg["rocks"][nm]
    zone = near_cells(x, y, 7.0) & rock2d
    if not zone.any():
        continue
    kmax = surf_k[zone].max()
    plat = zone & (surf_k >= kmax - 2)
    plat = ndi.binary_opening(plat, iterations=0) if False else plat
    platforms[nm] = (plat, kmax)
    edge = plat & ~ndi.binary_erosion(plat, iterations=1, border_value=0)
    for (i, j) in np.argwhere(edge):
        if (i + j) % 2 == 0:
            k = surf_k[i, j] + 1
            nrail += put(i, j, k, 0, TRUNK)
    print("platform", nm, "cells", int(plat.sum()), "top z %.1f" % (Z0 + (kmax + 1) * H))
print("railing posts", nrail)
# --- rock stairs: an even flight from the ground to the viewing platform along the path in the config (OSM steps
#     ways 319322444 ff. on the Treppenfels, 852059385/87 on the Grottenfels); support below, carved above
nst = 0
for nm, path in cfg["stairs"].items():
    path = [tuple(c) for c in path]
    k_lo = surf_k[path[0]] + 1
    k_hi = platforms[nm][1] if nm in platforms else surf_k[path[-1]]
    for t, (i, j) in enumerate(path):
        kt = int(round(k_lo + (k_hi - k_lo) * (t + 1) / (len(path) + 0.5)))
        for k in range(kB, NZ):
            if k <= kt and not solid[i, j, k]:
                solid[i, j, k] = True; occ[i, j, k] = True; code[i, j, k] = 28; kind[i, j, k] = SOLID; mat[i, j, k] = M_FAC
            elif k > kt and solid[i, j, k]:
                solid[i, j, k] = False; occ[i, j, k] = False; code[i, j, k] = -1; kind[i, j, k] = AIR
        for k in range(kt - 2, kt):
            if solid[i, j, k]:
                code[i, j, k] = 28; kind[i, j, k] = SOLID
        code[i, j, kt] = 71; kind[i, j, kt] = TILE; mat[i, j, kt] = M_PAVE
        surf_k[i, j] = kt; nst += 1
    print("stairs", nm, "k", k_lo, "->", k_hi, "cells", len(path))
# --- the bridge from the Treppenfels platform over the cleft to the Turmfels: one black 1 x n plate resting on the
#     Treppenfels top (stud path to the base), two posts at its ends
bk = cfg["bridge_k"]; bcells = [tuple(c) for c in cfg["bridge_cells"]]
# keep the cleft under the bridge open (the DGM fills it partly): rock above the cleft floor in these cells goes
ncl = 0
for (i, j) in [tuple(c) for c in cfg.get("cleft_cells", [])]:
    kf = cfg["cleft_floor_k"]
    for k in range(kf + 1, NZ):
        if solid[i, j, k]:
            solid[i, j, k] = False; occ[i, j, k] = False; code[i, j, k] = -1; kind[i, j, k] = AIR; ncl += 1
    surf_k[i, j] = min(surf_k[i, j], kf)
print("cleft under the bridge: removed", ncl, "voxels")
for (i, j) in bcells:
    for k in range(bk, bk + 3):
        if solid[i, j, k] and k > bk:
            solid[i, j, k] = False; occ[i, j, k] = False; code[i, j, k] = -1; kind[i, j, k] = AIR
    solid[i, j, bk] = True; occ[i, j, bk] = True; code[i, j, bk] = 0; kind[i, j, bk] = SOLID; mat[i, j, bk] = M_SPIRE
for (i, j) in bcells:                                   # railing: a black round plate on every bridge stud
    occ[i, j, bk + 1] = False
    put(i, j, bk + 1, 0, TRUNK)
print("bridge", bcells, "k", bk, "z %.1f" % (Z0 + bk * H), "support below first cell:", bool(solid[bcells[0] + (bk - 1,)]))
# --- diagnostics: solid profile along the line Treppenfels -> Turmfels (bridge)
(xt, yt), (xr, yr) = cfg["rocks"]["Treppenfels"], cfg["rocks"]["Turmfels"]
line_cells = []
for f in np.linspace(-0.2, 1.2, 25):
    c = cell_xy(xt + f * (xr - xt), yt + f * (yr - yt))
    if c not in line_cells:
        line_cells.append(c)
print("bridge line cells", line_cells)
for (i, j) in line_cells:
    col = solid[i, j]
    print("  cell", i, j, "rock" if rock2d[i, j] else "----", "top z %.1f" % (Z0 + (surf_k[i, j] + 1) * H),
          "solid runs", [(int(a_), int(b_)) for a_, b_ in zip(*[np.nonzero(np.diff(np.r_[0, col.astype(int), 0]))[0][q::2] for q in (0, 1)])])
print("top k (rock cells upper case) i 106..125 across, j 62..40 down")
for j in range(62, 39, -1):
    print("  j%3d " % j + " ".join(("%2d" % surf_k[i, j]) + ("*" if rock2d[i, j] else " ") for i in range(106, 126)))
# --- Kreuzabnahme relief on the Grottenfels: a framed panel with the cross on the rock face next to the OSM node
rx, ry = cfg["relief"]
ri, rj = cell_xy(rx, ry)
cand = np.argwhere(rock2d & (np.hypot(I2 - ri, J2 - rj) <= 4))
best = None
for (i, j) in cand:
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a2, b2 = i + di, j + dj
        if 0 <= a2 < NX and 0 <= b2 < NY and not rock2d[a2, b2]:
            d = np.hypot(i - ri, j - rj)
            if best is None or d < best[0]:
                best = (d, i, j, di, dj)
if best:
    _, i, j, di, dj = best
    tvec = (-dj, di)                                  # along the face
    kg = surf_k[i + di, j + dj] + 1                   # ground level in front of the face
    npan = 0
    for t in (-1, 0, 1):
        a2, b2 = i + t * tvec[0], j + t * tvec[1]
        if not (0 <= a2 < NX and 0 <= b2 < NY):
            continue
        for dk in range(1, 9):
            k = kg + dk
            if 0 <= k < NZ and solid[a2, b2, k]:
                cross = (t == 0 and dk >= 2) or (dk == 6)
                code[a2, b2, k] = 70 if cross else 19
                kind[a2, b2, k] = SOLID; mat[a2, b2, k] = M_FAC; npan += 1
    print("relief panel at", i, j, "facing", (di, dj), "voxels", npan)
# --- the kiosk at the foot of the rocks (OSM building, height from the laser surface model)
nb = 0
blab, nbl = ndi.label(bld_osm & ~rock2d)
for t in range(1, nbl + 1):
    cells = np.argwhere(blab == t)
    hh = np.median(DSM[cells[:, 0], cells[:, 1]] - G[cells[:, 0], cells[:, 1]])
    nk = int(np.clip(round(hh / H), 3, 6))
    kb_ = surf_k[cells[:, 0], cells[:, 1]].max() + 1
    for (i, j) in cells:
        for k in range(surf_k[i, j] + 1, kb_ + nk):
            occ[i, j, k] = False
            put(i, j, k, 72 if k == kb_ + nk - 1 else 71, TILE if k == kb_ + nk - 1 else SOLID)
        nb += 1
print("building cells", nb)
# benches / picnic tables and information boards
for (i, j) in benches:
    put(i, j, surf_k[i, j] + 1, 70, TILE)
for (i, j) in boards:
    k = surf_k[i, j] + 1
    if put(i, j, k, 308, TRUNK):
        put(i, j, k + 1, 308, TRUNK); put(i, j, k + 2, 19, TILE)
print("benches", len(benches), "boards", len(boards))

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
blotL = blot3c[:, :, Ksn]                                            # constant within each brick layer
cvis = crown & exposed
# the whole brick layer (3 plates) of a crown column takes the top colour when its top plate is exposed upwards,
# so crown columns pack into bricks instead of three loose plates
ctop = crown & exp_top
topb = np.zeros_like(crown)
for k0 in range(kB, NZ, 3):
    topb[:, :, k0:k0 + 3] = ctop[:, :, k0:k0 + 3].any(2)[..., None]
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = crown & (tree_id == t)          # hidden crown cells too: rims and interior pack into the same parts
    c_top = np.where(blotL < 0.6, l1, l2); c_side = np.where(blotL < 0.55, l2, l3)
    code[sel] = np.where(topb, c_top, c_side)[sel]
kind[crown] = LEAF
# round 1x1 plates only along the crown rims and as a sprinkle; flat crown tops pack into larger plates
flat_top = cvis & exp_top & ~exp_side
kind[cvis & exp_top & (noise > 0.25)] = SOLID
cin = crown & ~exposed
kind[cin] = HIDDEN
bc_ = pick([288, 2, 330, 10, 28], [4, 4, 3, 1, 1], blot3)
code[bush] = bc_[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
air = airmap(occ)                                     # again: stairs, bridge and kiosk changed the surface
exposed = air["xp"] | air["xm"] | air["yp"] | air["ym"] | air["zp"]
newx = occ & exposed & (kind == HIDDEN) & (mat == M_FAC)
code[newx] = 28; kind[newx] = SOLID
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

# ------------------------------------------------------------------ plinth + nameplate (west side, read from the west)
MW, ME, MS, MN, PL = 9, 2, 2, 2, 6
NX2, NY2 = NX + MW + ME, NY + MS + MN
kmin = kB - PL; NZ2 = NZ - kmin
code2 = np.full((NX2, NY2, NZ2), -1, np.int16); kind2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2[MW:MW + NX, MS:MS + NY, PL:] = mat[:, :, kB:]
mat2[:, :, :PL] = M_PLINTH
code2[MW:MW + NX, MS:MS + NY, PL:] = code[:, :, kB:]
kind2[MW:MW + NX, MS:MS + NY, PL:] = kind[:, :, kB:]
code2[:, :, :PL] = 0; kind2[:, :, :PL] = HIDDEN
kind2[:, :, PL - 1] = TILE
kind2[[0, -1], :, :PL] = SOLID; kind2[:, [0, -1], :PL] = SOLID
inside = np.zeros((NX2, NY2), bool); inside[MW:MW + NX, MS:MS + NY] = foot2d
kind2[inside, PL - 1] = HIDDEN
FONT = {
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "X": ["1...1", "1...1", ".1.1.", "..1..", ".1.1.", "1...1", "1...1"],
    " ": ["..."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
# read from the west: text runs north -> south (decreasing j), the top of a glyph points east (away from the reader)
jcur = MS + NY // 2 + total // 2
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[1 + (6 - r), jcur - c_] = True
    jcur -= len(g[0]) + 1
code2[letters, PL - 1] = 297; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})
