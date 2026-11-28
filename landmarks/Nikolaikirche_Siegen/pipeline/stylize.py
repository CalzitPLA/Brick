"""Stage B (Nikolaikirche Siegen): turn the raw voxel grid into an artistic LEGO voxel model of the church.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, steps, platform)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, railing posts, crown mast)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (crown fleurons, finial)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 tower top 11 gold
Church body: cadastre footprint + laser-scan roof facets (church_geom.py). Tower shaft decoration, gallery,
dome, lantern, ball, gilded star and the Krönchen are built here from the laser-scan profile and photos.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame
from kroenchen import build_top

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = 0, 1, 2, 3, 4, 5, 6, 7
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_GOLD = range(1, 12)
RED, WHITE, GOLD = 4, 15, 297

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S                                   # cells per metre
odd = lambda x: int(2 * round((x - 1) / 2) + 1)
rng = np.random.default_rng(7)
FR = Frame(cfg)
TW = cfg["tower"]

G, RGB, NS = v["G"], v["rgb"], v["n"]
CH = np.load(cfg["church_raster"])
LOCC, UNIT, EAVE = CH["occ"], CH["unit"], CH["eave"]
ic, jc, hs = [int(x) for x in CH["tower_ij"]]
GEO = json.load(open(os.path.join(os.path.dirname(cfg["church_raster"]), "church_geom.json")))
VEG, BLD, DSM, LOWVEG = v["veg"], v["bld"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC, VC = XA + (I2 + 0.5) * S, YA + (J2 + 0.5) * S             # cell centres, model metres
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))
# west steps and terrace in front of the tower: DGM1 smooths them into a ramp, heights from the laser scan
stair = (UC >= -28.2) & (UC < -22.6) & (VC >= -5.6) & (VC < 6.2)
G = np.where(stair, 280.0 + np.floor((UC + 28.2) / S) * H, G)
landing = (UC >= -22.6) & (UC < -19.9) & (VC >= -8.6) & (VC < 8.6)
terrace = (UC >= -26.0) & (UC < -19.9) & (((VC >= -8.6) & (VC < -5.6)) | ((VC >= 6.2) & (VC < 8.6)))
G = np.where(landing | terrace, np.maximum(G, 282.35), G)

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.3 * CM)
blot2f = blotch((NX, NY), 0.9)
blot3 = blotch((NX, NY, NZ), (1.2 * CM, 1.2 * CM, 2.0 * CM))
blot3f = blotch((NX, NY, NZ), (0.9, 0.9, 1.6))

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def to_cell(geom):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
osm_c = json.load(open(cfg["osm_church"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
houses = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                           if "building" in e.get("tags", {}) and e.get("id") != cfg["church_osm_id"]
                           and len(e.get("geometry", [])) > 2])
WIDTH = {"footway": 2.5, "path": 2.0, "steps": 3.2, "service": 4.0, "residential": 6.0, "tertiary": 8.0,
         "pedestrian": 5.0, "living_street": 5.0}
def lines(kinds, surf=None):
    def f(d):
        for e in osm_p:
            tg = e.get("tags", {}); hw = tg.get("highway")
            if hw in kinds and e.get("geometry") and tg.get("area") != "yes" and (surf is None or tg.get("surface") in surf):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
asphalt = lines({"residential", "tertiary"}, {"asphalt"})
road = lines({"service", "residential", "tertiary", "living_street"})
foot = lines({"footway", "path", "pedestrian"})
steps = lines({"steps"}) | stair
grass_osm = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                              if (e.get("tags", {}).get("landuse") in ("grass", "meadow") or e.get("tags", {}).get("leisure") == "park")
                              and len(e.get("geometry", [])) > 2])
church2d = UNIT >= 0
tower2d = UNIT == 0
nave2d = church2d & ~tower2d

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = church2d[..., None] & (LOCC >= 128)
struct |= church2d[..., None] & terrain                      # church stands on solid ground
solid = struct | terrain
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid
def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)
need = top_of(solid) < kB
solid[need, kB] = True
foot2d = np.ones((NX, NY), bool)
surf_k = top_of(solid & ~(struct & ~terrain))                # ground surface (under the church too)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]

# ------------------------------------------------------------------ photo colours (top surface)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=int(2 * CM)), iterations=int(CM))
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(church2d, iterations=1) & ~houses
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7 * CM)
mfa = ndi.maximum_filter(chs, size=odd(5 * CM)); mfb = ndi.maximum_filter(chs, size=odd(7 * CM))
tops = vegmask & (chs == mfa) & (chs > 3.0) & ((chs < 16) | (chs == mfb))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM                    # metres
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288),
           "yellow": (14, 115, 330), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}; tpos = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
edge_m = edge_d / CM
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3 * CM * CM:
        why["small"] = why.get("small", 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_m[ti, tj] < 2.0:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 2.5:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 1.5, 0.42 * hgt + 1.8)   # crown radius, metres
    zz = zv[segv == t]
    base = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base = np.clip(base, gt + max(1.6, 0.2 * hgt), zt - max(2.0, 0.52 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    if ss < 0.15 or vv < 0.2:
        fam = "deep"
    elif hh < 22:
        fam = "rust"
    elif hh < 42:
        fam = "orange"
    elif hh < 58:
        fam = "yellow" if vv > 0.45 else "olive"
    elif hh < 85:
        fam = "olive" if vv < 0.40 else "green"
    else:
        fam = "green" if vv > 0.36 else "deep"
    tree_fam[t] = fam; tpos[t] = (ti, tj)
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci, cj] < 0.75:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)            # crowns separate at their seams
        top_c -= 1.2 * max(0.0, 1.0 - (edge_m[ci, cj] - 0.5) / 3.0)     # round off at the model edge
        bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        cols = [(ti, tj)] + ([(ti + 1, tj), (ti, tj + 1), (ti + 1, tj + 1)] if hgt > 12 else [])
        for (a_, b_) in cols:
            if a_ < NX and b_ < NY:
                trunk[a_, b_, surf_k[a_, b_] + 1:kt] = True; trunk_id[a_, b_, surf_k[a_, b_] + 1:kt] = t
        nb = 2 + int(Rm > 3) + int(Rm > 5)
        for b in range(nb):
            ang = rng.uniform(0, 2 * np.pi) if b == 0 else ang + 2 * np.pi / nb + rng.uniform(-0.4, 0.4)
            ln = int(min(Rm * 0.45, 3) * CM) + 1
            kk = kt - 2 - rng.integers(0, 3)
            for s_ in range(1, ln + 1):
                bi, bj = int(round(ti + np.cos(ang) * s_)), int(round(tj + np.sin(ang) * s_))
                kz = min(kk + int(s_ * 1.2), NZ - 1)
                if 0 <= bi < NX and 0 <= bj < NY:
                    trunk[bi, bj, kz] = True; trunk_id[bi, bj, kz] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
near_masonry = ndi.binary_dilation(church2d, iterations=int(2 * CM))
dch = ndi.distance_transform_edt(~church2d) / CM                  # trees within 7 m hide the facades (user rule)
for t in list(tree_fam):
    if dch[tpos[t]] < 7.0:
        why["facade"] = why.get("facade", 0) + 1; print("  drop tree", t, "within 7 m of the church, %.1f m" % dch[tpos[t]])
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    ks_ = np.nonzero((tree_id == t).any((0, 1)))[0]
    hemmed = (fp & near_masonry).sum() > 0.3 * max(n, 1)
    narrow = hemmed and n > 16 and not ndi.binary_erosion(fp, structure=np.ones((5, 5)), border_value=0).any()
    columnar = hemmed and len(ks_) and (ks_.max() - ks_.min() + 1) * H > 2.2 * 2 * np.sqrt(max(n, 1) / np.pi) / CM
    if (n >= 8 and thin) or narrow or columnar:
        key = "thin" if (n >= 8 and thin) else ("narrow" if narrow else "columnar")
        why[key] = why.get(key, 0) + 1; print("  drop tree", t, key, "n", n, "hemmed", hemmed)
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

bushcol = (~(seg > 0)) & ~church2d & ~houses & ~road & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~church2d & ~houses & ~road & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(church2d, iterations=1)
bushcol = ndi.binary_opening(bushcol, iterations=1)
bh = np.clip(chm, 0.6, 2.2)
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

# ------------------------------------------------------------------ terrain
ter = solid & ~(struct & ~terrain) & ~church2d[..., None]
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.12) & (v_t > 0.12)) | ((v_t < 0.25) & under)
grass = (green & (grass_osm | under)) & ~road & ~foot & ~steps & ~houses
grass = ndi.binary_opening(grass, iterations=1) | (grass & under)
cob_blot = blotch((NX, NY), 0.7)
sett = pick([71, 72, 28, 151], [6, 3.2, 0.5, 0.3], np.clip(cob_blot * 0.8 + noise2d * 0.2, 0, 0.999))  # Markt setts
flag = pick([71, 151, 72], [7, 1, 1], blot2f)                      # paved footpaths: light flagstones
tar = pick([72, 72, 71, 0], [6, 2, 1, 0.4], noise2d)                # asphalt streets
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(under, pick([288, 2, 330, 28, 484], [4, 4, 2, 1, 0.6], blot2f), meadow)  # shade + leaves
meadow = np.where(noise2d < 0.018, 14, np.where(noise2d > 0.988, 15, meadow))              # scattered flowers
stepc = np.where(stair & (I2 % 2 == 0), 151, 71)
gcol = np.where(grass, meadow, np.where(steps, stepc, np.where(asphalt, tar, np.where(foot & ~road, flag, sett))))
gkind = np.where(grass, SOLID, TILE).astype(np.uint8)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: at the model edge Siegerland greywacke/slate strata, inside the model rubble retaining walls
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
rim = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
wave = (np.sin(I2 * 0.07 + J2 * 0.04) * 1.6 + np.sin(J2 * 0.05) * 1.2)[..., None]
band = np.floor(K + wave).astype(int) % 11
strata = np.select([band < 3, band < 4, band < 7, band < 8], [72, 308, 28, 0], 72)
strata = np.where(noise < 0.08, 71, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
rubble = pick([72, 28, 71, 308, 378], [5, 3, 1.5, 1, 0.3], np.clip(blot3f * 0.5 + noise * 0.5, 0, 0.999))
code[cut] = np.where(rim, strata, rubble)[cut]; kind[cut] = SOLID; mat[cut] = M_CUT
print("terrain: grass", int(grass.sum()), "steps", int(steps.sum()), "asphalt", int(asphalt.sum()))

# ------------------------------------------------------------------ church body: classes
st = struct & ~terrain & exposed
colTop = top_of(struct & ~terrain)
keave = np.where(nave2d, kof(np.nan_to_num(EAVE, nan=1e4)), NZ)
roofv = st & nave2d[..., None] & (K >= keave[..., None] - 1) & (K >= colTop[..., None] - 4)
facade = st & nave2d[..., None] & ~roofv
gz = G[..., None]
# white render, light grey plinth course, a few weathered patches
wall = np.where(blot3f > 0.94, 151, WHITE)
wall = np.where(ZC < gz + 0.35, 71, wall)
code[facade] = wall[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
# slate roofs (Dark Bluish Gray with darker slates), light hips on the hexagon and the choir
roofc = np.where(ndi.uniform_filter(noise, size=(2, 1, 1)) < 0.16, 0, 72)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = M_ROOF
kind[roofv & exp_top] = TILE
for un in ("1", "2"):
    pls = np.array(GEO["units"][un]["planes"])
    zs = np.sort(np.stack([p[0] * UC + p[1] * VC + p[2] for p in pls], -1), -1)
    hip = (zs[..., 1] - zs[..., 0] < 0.22) & (UNIT == int(un))
    hv = roofv & hip[..., None] & (K >= colTop[..., None] - 2)
    code[hv] = 71
    print("hip voxels unit", un, int(hv.sum()))

# red pilasters on the corners of the hexagon and the choir, red eave cornice ("Ochsenblutrot" on white render)
corners = [np.array(c) for c in GEO["hex_corners"]] + [np.array((18.96, 8.04)), np.array((18.88, -5.1))]
pil = np.zeros((NX, NY), bool)
for n_, c in enumerate(corners):
    rad = 1.25 if n_ in (1, 4) else 0.62                       # N and S corners carry square buttresses
    pil |= np.hypot(UC - c[0], VC - c[1]) < rad
redf = facade & ((pil[..., None] & (ZC >= gz + 0.35)) | (K >= keave[..., None] - 3))
code[redf] = RED
# apse: round-arched frieze under the eave (cusps every 3 studs along the curve)
ap_c = np.array((19.2, -0.5))
ang = np.arctan2(VC - ap_c[1], UC - ap_c[0]); arcs = np.round(ang * 4.4 / S).astype(int)
cusp = (arcs % 3 == 0)[..., None]
frz = facade & (UNIT == 3)[..., None] & (K < keave[..., None] - 3) & (
    (K >= keave[..., None] - 4) | (cusp & (K >= keave[..., None] - 6)))
code[frz] = RED
print("red pilaster/cornice/frieze voxels", int(redf.sum() + frz.sum()))

# ------------------------------------------------------------------ windows and doors in the nave walls
def carve_opening(a, t, nrm, s_c, nst, z0, z1, palette, arch="round", mullions=False, frame=True, back_kind=SOLID):
    """Cut an arched opening (nst studs wide) one stud deep into the wall, fill its back, frame it red.
    a: wall start, t: unit tangent, nrm: outward normal, s_c: centre along the wall (metres from a)."""
    Wm = nst * S; r = Wm / 2
    zs = z1 - (r if arch == "round" else Wm * 0.866)
    k0, k1 = kof(z0), kof(z1 + S * 1.2)
    pts = [a + t * (s_c - Wm), a + t * (s_c + Wm)]
    i_lo = max(0, int((min(p[0] for p in pts) - XA) / S) - 4); i_hi = min(NX, int((max(p[0] for p in pts) - XA) / S) + 5)
    j_lo = max(0, int((min(p[1] for p in pts) - YA) / S) - 4); j_hi = min(NY, int((max(p[1] for p in pts) - YA) / S) + 5)
    if i_hi <= i_lo or j_hi <= j_lo or k1 <= k0:
        return 0
    sub = (slice(i_lo, i_hi), slice(j_lo, j_hi), slice(k0, k1 + 1))
    U_, V_ = UC[sub[:2]][..., None], VC[sub[:2]][..., None]
    zc = ZC[..., k0:k1 + 1]
    s = (U_ - a[0]) * t[0] + (V_ - a[1]) * t[1] - s_c
    d = (U_ - a[0]) * nrm[0] + (V_ - a[1]) * nrm[1]
    h = np.maximum(zc - zs, 0)
    def halfw(rr, pad):
        if arch == "round":
            return np.where(zc <= zs, rr + pad, np.sqrt(np.maximum((rr + pad) ** 2 - h ** 2, 0)))
        return np.where(zc <= zs, rr + pad, np.sqrt(np.maximum((Wm + pad) ** 2 - h ** 2, 0)) - Wm / 2)
    hw = halfw(r, 0.0)
    shape = (np.abs(s) <= hw - 0.02) & (zc >= z0) & (zc <= z1)
    mcol = np.floor(s / S + nst / 2).astype(int)
    stone_bar = np.zeros(shape.shape, bool)
    if mullions and nst == 5:
        stone_bar = (mcol == 2) & (zc <= zs + 0.3 * (z1 - zs))
    near = struct[sub] & exposed[sub] & (d > -0.95 * S) & (d < 0.75 * S)
    surf = near & shape
    carve = surf & ~stone_bar
    if not carve.any():
        return 0
    if frame:
        fr = near & ~shape & (np.abs(s) <= halfw(r, S * 1.02)) & (zc >= z0 - H) & (zc <= z1 + S * 1.1)
        fi, fj, fk = np.nonzero(fr)
        code[fi + i_lo, fj + j_lo, fk + k0] = RED
    ii, jj, kk = np.nonzero(carve)
    gi, gj, gk = ii + i_lo, jj + j_lo, kk + k0
    solid[gi, gj, gk] = False; struct[gi, gj, gk] = False; occ[gi, gj, gk] = False
    code[gi, gj, gk] = -1; kind[gi, gj, gk] = AIR; mat[gi, gj, gk] = 0
    back = np.zeros(code.shape, bool)
    for di, dj in ((int(np.sign(-nrm[0])) if abs(nrm[0]) > 0.35 else 0, 0),
                   (0, int(np.sign(-nrm[1])) if abs(nrm[1]) > 0.35 else 0)):
        if di == 0 and dj == 0:
            continue
        bi, bj = np.clip(gi + di, 0, NX - 1), np.clip(gj + dj, 0, NY - 1)
        okb = struct[bi, bj, gk]
        back[bi[okb], bj[okb], gk[okb]] = True
    code[back] = palette(blot3f[back]) if callable(palette) else palette
    kind[back] = back_kind; mat[back] = M_GLASS
    sb = surf & stone_bar
    if sb.any():
        bi_, bj_, bk_ = np.nonzero(sb)
        code[bi_ + i_lo, bj_ + j_lo, bk_ + k0] = WHITE
    return int(carve.sum())

GLASS = lambda u: pick([0, 272, 72, 0], [5, 2.2, 0.6, 1], u)
STAINED = lambda u: pick([272, 320, 0, 14, 2], [4, 2.5, 2, 0.6, 0.6], u)
F = np.array(GEO["footprint"])
if np.allclose(F[0], F[-1]):
    F = F[:-1]
def wall_list():
    segs = []
    n = len(F); i0 = 0
    E = [(F[k], F[(k + 1) % n]) for k in range(n)]
    cur = None
    for a, b in E:
        if np.linalg.norm(b - a) < 1e-6:
            continue
        if cur is None:
            cur = [a, b]; continue
        d0 = cur[1] - cur[0]; d1 = b - a
        cosang = np.dot(d0, d1) / np.linalg.norm(d0) / np.linalg.norm(d1)
        if cosang > np.cos(np.radians(8)):
            cur[1] = b
        else:
            segs.append(cur); cur = [a, b]
    segs.append(cur)
    out_ = []
    for a, b in segs:
        Lw = float(np.linalg.norm(b - a))
        if Lw < 2.5:
            continue
        t = (b - a) / Lw; nrm = np.array([t[1], -t[0]]); mid = 0.5 * (a + b)
        def inside(pt):
            i, j = int((pt[0] - XA) / S), int((pt[1] - YA) / S)
            return 0 <= i < NX and 0 <= j < NY and church2d[i, j]
        if inside(mid + nrm * 0.9) and not inside(mid - nrm * 0.9):
            nrm = -nrm
        pin = mid - nrm * 0.9
        un = UNIT[int((pin[0] - XA) / S), int((pin[1] - YA) / S)]
        out_.append(dict(a=a, b=b, t=t, nrm=nrm, L=Lw, unit=int(un), mid=mid))
    return out_
walls = wall_list()
nwin = {"nave": 0, "choir": 0, "annex": 0, "door": 0, "apse": 0}
def gl(pt):
    i, j = int(np.clip((pt[0] - XA) / S, 0, NX - 1)), int(np.clip((pt[1] - YA) / S, 0, NY - 1))
    return float(G[i, j])
for wl in walls:
    a, t, nrm, Lw, un = wl["a"], wl["t"], wl["nrm"], wl["L"], wl["unit"]
    if un == 1 and Lw >= 7.0:
        for f_ in (0.27, 0.73):
            nwin["nave"] += carve_opening(a, t, nrm, Lw * f_, 4, 287.4, 291.7, GLASS)
        if nrm[0] > 0.3 and nrm[1] > 0.6:                          # north-east side: side door between the windows
            g0 = gl(wl["mid"] + nrm * 1.0)
            nwin["door"] += carve_opening(a, t, nrm, Lw * 0.5, 3, g0 + 0.05, g0 + 2.9, 70)
        print(f"  nave wall L={Lw:.1f} n=({nrm[0]:+.2f},{nrm[1]:+.2f})")
    elif un == 2 and Lw >= 5.0:
        nwin["choir"] += carve_opening(a, t, nrm, Lw * 0.5, 5, 287.0, 292.4, STAINED, arch="pointed", mullions=True)
        print(f"  choir wall L={Lw:.1f} n=({nrm[0]:+.2f},{nrm[1]:+.2f})")
    elif un >= 4 and Lw >= 3.4:
        g0 = gl(wl["mid"] + nrm * 1.0); ev = GEO["eave"][str(un)]
        if ev - g0 > 4.0:
            nwin["annex"] += carve_opening(a, t, nrm, Lw * 0.5, 2, g0 + 1.6, ev - 1.0, GLASS)
for angd in (-50, 0, 50):                                           # apse: three small round-arched windows
    an = np.radians(angd); rr = 4.4
    c = ap_c + rr * np.array([np.cos(an), np.sin(an)])
    nrm = np.array([np.cos(an), np.sin(an)]); t = np.array([-nrm[1], nrm[0]])
    nwin["apse"] += carve_opening(c - t * 1.5, t, nrm, 1.5, 3, 288.2, 292.0, STAINED)
print("opening voxels", nwin)

# ------------------------------------------------------------------ tower shaft (white render, red pilasters, bands, arched friezes)
BANDS = TW["bands"]; PLAT = TW["platform"]; CORN = PLAT - 0.5
i0, i1, j0, j1 = ic - hs, ic + hs, jc - hs, jc + hs
tw3 = tower2d[..., None]
tfac = st & tw3 & (ZC < CORN)
face_t = np.full((NX, NY), -1)
face_t[i0, j0:j1 + 1] = np.arange(2 * hs + 1); face_t[i1, j0:j1 + 1] = np.arange(2 * hs + 1)
face_t[i0:i1 + 1, j0] = np.arange(2 * hs + 1); face_t[i0:i1 + 1, j1] = np.arange(2 * hs + 1)
T3 = face_t[..., None]
tcol = np.full((NX, NY, NZ), WHITE, np.int16)
mid_lo, mid_hi = hs - 2, hs + 2                                     # 5-stud middle strip
tred = ((T3 <= 1) | (T3 >= 2 * hs - 1)) & np.ones((1, 1, NZ), bool)
tred |= (T3 >= mid_lo) & (T3 <= mid_hi) & (ZC >= BANDS[0])
for b in BANDS:
    tred |= (ZC >= b - 0.32) & (ZC < b)
tred |= ZC >= CORN - 0.32
for bn, b in enumerate(BANDS + [CORN]):                              # Rundbogenfries under every band
    top = b - 0.32 if bn < 3 else CORN - 0.32
    if bn == 0:
        p = T3 - 2; inpanel = (T3 >= 2) & (T3 <= 2 * hs - 2)
    else:
        p = np.where(T3 < mid_lo, T3 - 2, T3 - (mid_hi + 1)); inpanel = ((T3 >= 2) & (T3 < mid_lo)) | ((T3 > mid_hi) & (T3 <= 2 * hs - 2))
    cus = (p % 3 == 2)
    tred |= inpanel & (ZC < top) & ((ZC >= top - 0.16) | (cus & (ZC >= top - 0.48)))
tcol = np.where(tred, RED, tcol)
tcol = np.where(ZC < gz + 0.35, 71, tcol)
code[tfac] = tcol[tfac]; kind[tfac] = SOLID; mat[tfac] = M_FAC

def tower_face_cells(face):
    """(i, j, inward di, dj) cells of one tower face, ordered by t."""
    if face == "W": return [(i0, j0 + t, 1, 0) for t in range(2 * hs + 1)]
    if face == "E": return [(i1, j0 + t, -1, 0) for t in range(2 * hs + 1)]
    if face == "S": return [(i0 + t, j0, 0, 1) for t in range(2 * hs + 1)]
    return [(i0 + t, j1, 0, -1) for t in range(2 * hs + 1)]
def tower_opening(face, tc, half, z0, z1, color, arch="pointed", frame=False):
    cells = tower_face_cells(face); n = 0
    w = (2 * half + 1) * S / 2
    for t, (i, j, di, dj) in enumerate(cells):
        ds = (t - tc) * S
        if abs(t - tc) > half + (1 if frame else 0):
            continue
        for k in range(kof(z0), kof(z1 + 1.0) + 1):
            z = Z0 + (k + 0.5) * H
            if arch == "round":
                zs = z1 - w; hw = w if z <= zs else np.sqrt(max(w * w - (z - zs) ** 2, 0))
                hwf = w + S if z <= zs else np.sqrt(max((w + S) ** 2 - (z - zs) ** 2, 0))
            else:
                zs = z1 - 2 * w * 0.866; hw = w if z <= zs else np.sqrt(max((2 * w) ** 2 - (z - zs) ** 2, 0)) - w
                hwf = hw + S
            inside = abs(ds) <= hw - 0.02 + 1e-9 and z0 <= z <= z1
            if inside and struct[i, j, k] and exposed[i, j, k]:
                solid[i, j, k] = struct[i, j, k] = occ[i, j, k] = False
                code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
                code[i + di, j + dj, k] = color; kind[i + di, j + dj, k] = SOLID; mat[i + di, j + dj, k] = M_GLASS
                n += 1
            elif frame and abs(ds) <= hwf + 1e-9 and z0 - H <= z <= z1 + S and struct[i, j, k] and code[i, j, k] >= 0:
                code[i, j, k] = RED
    return n
def clock(face, zc_, rad=1.0):
    for t, (i, j, di, dj) in enumerate(tower_face_cells(face)):
        ds = (t - hs) * S
        for k in range(kof(zc_ - rad), kof(zc_ + rad) + 1):
            dz = Z0 + (k + 0.5) * H - zc_
            rr = np.hypot(ds, dz)
            if rr > rad or not (struct[i, j, k] and exposed[i, j, k]):
                continue
            c = 0
            if rr > rad - 0.22: c = GOLD                                # gilded ring
            if t == hs and 0 <= dz <= 0.62: c = GOLD                    # minute hand (twelve)
            if t == hs + 1 and abs(dz) < 0.09: c = GOLD                 # hour hand (three)
            code[i, j, k] = c; mat[i, j, k] = M_GOLD if c == GOLD else M_FAC
ntw = 0
gW = float(G[i0 - 1, jc])
for face in ("W", "N", "S", "E"):
    if face == "W":                                                  # main portal towards the Markt
        ntw += tower_opening("W", hs, 2, gW + 0.05, gW + 3.9, 70, arch="round", frame=True)
    else:
        ntw += tower_opening(face, hs, 1, BANDS[0] + 1.4, BANDS[1] - 1.6, 0)
    if face != "E":
        ntw += tower_opening(face, hs, 0, BANDS[1] + 1.3, BANDS[2] - 1.7, 0)
        if face == "W":
            ntw += tower_opening("W", hs, 1, BANDS[0] + 1.4, BANDS[1] - 1.6, 0)
    clock(face, BANDS[2] + 2.3)
    ntw += tower_opening(face, hs, 1, BANDS[2] + 4.1, CORN - 1.4, 0)   # belfry
print("tower opening voxels", ntw)

# ------------------------------------------------------------------ tower top: cornice, gallery, drum, dome, lantern, ball, star, Krönchen
def put(i, j, k, c, kd=SOLID, mt=M_FAC):
    if 0 <= i < NX and 0 <= j < NY and 0 <= k < NZ:
        occ[i, j, k] = True; code[i, j, k] = c; kind[i, j, k] = kd; mat[i, j, k] = mt
ktop = int(top_of(struct)[ic, jc]); kP = ktop + 1
print("tower platform layer", ktop, "z", Z0 + (ktop + 1) * H)
for i in range(i0 - 1, i1 + 2):                                      # cornice overhang + gallery floor
    for j in range(j0 - 1, j1 + 2):
        ring = i in (i0 - 1, i1 + 1) or j in (j0 - 1, j1 + 1)
        edge = i in (i0, i1) or j in (j0, j1)                       # outer shaft row: the overhang is tied to it
        for k in (ktop - 2, ktop - 1, ktop):
            if ring or k == ktop or (edge and k == ktop - 1):
                if k == ktop:
                    gal = not ring and not edge and (abs(i - ic) > 10 or abs(j - jc) > 10)
                    put(i, j, k, 71 if gal or ring or edge else 72, TILE if gal else SOLID, M_FLAT)
                else:
                    put(i, j, k, RED)
for i in range(i0 - 1, i1 + 2):                                      # black railing: posts + top rail
    for j in range(j0 - 1, j1 + 2):
        if not (i in (i0 - 1, i1 + 1) or j in (j0 - 1, j1 + 1)):
            continue
        if (i + j) % 2 == 0:
            for k in range(kP, kP + 4):
                put(i, j, k, 0, TRUNK)
        put(i, j, kP + 4, 0, SOLID)
hd = 10; kd0, kd1 = kP, kof(318.4)                                   # drum with a cross ornament on each face
for i in range(ic - hd, ic + hd + 1):
    for j in range(jc - hd, jc + hd + 1):
        for k in range(kd0, kd1):
            put(i, j, k, WHITE if (noise[i, j, k] > 0.06) else 151)
zc_ = 0.5 * (PLAT + 318.4)
for t in range(-1, 2):
    for k in range(kd0, kd1):
        dz = Z0 + (k + 0.5) * H - zc_
        if (t == 0 and abs(dz) < 0.45) or (abs(t) == 1 and abs(dz) < 0.09):
            for (i, j) in ((ic - hd, jc + t), (ic + hd, jc + t), (ic + t, jc - hd), (ic + t, jc + hd)):
                put(i, j, k, 0)
PROF = np.array([(318.4, 4.35), (318.8, 3.9), (319.2, 3.68), (319.6, 3.55), (320.0, 3.4), (320.4, 3.2), (320.8, 2.96),
                 (321.2, 2.66), (321.6, 2.22), (322.0, 1.45)])
dome = np.zeros((NX, NY, NZ), bool)
for k in range(kd1, kof(322.0) + 1):
    z = Z0 + (k + 0.5) * H
    hw = np.interp(z, PROF[:, 0], PROF[:, 1]); p = np.interp(z, [318.4, 322.0], [7.0, 2.4])
    da, db = np.abs(UC - UC[ic, jc]), np.abs(VC - VC[ic, jc])
    dome[..., k] = (da / hw) ** p + (db / hw) ** p <= 1.0
dsl = np.where(ndi.uniform_filter(noise, size=(2, 1, 1)) < 0.18, 0, 72)
occ |= dome
dpad = np.pad(dome, 1)
dexp = ~(dpad[2:, 1:-1, 1:-1] & dpad[:-2, 1:-1, 1:-1] & dpad[1:-1, 2:, 1:-1] & dpad[1:-1, :-2, 1:-1] & dpad[1:-1, 1:-1, 2:])
code[dome] = dsl[dome]; mat[dome] = M_ROOF
kind[dome] = SOLID                                                   # solid core: no hollowed shell fragments
kind[dome & dexp & ~np.pad(dome[:, :, 1:], ((0, 0), (0, 0), (0, 1)))] = TILE
def oct_(a, b, r, cut):
    return abs(a) <= r and abs(b) <= r and abs(a) + abs(b) <= cut
kl0, kl1 = kof(322.0) + 1, kof(325.2)                                # white octagonal lantern with arched openings
for a in range(-3, 4):
    for b in range(-3, 4):
        if not oct_(a, b, 3, 5):
            continue
        for k in range(kl0, kl1):
            z = Z0 + (k + 0.5) * H
            opening = ((abs(a) == 3 and abs(b) == 1) or (abs(b) == 3 and abs(a) == 1)) and 322.5 < z < 324.7
            put(ic + a, jc + b, k, 0 if opening else WHITE, mt=M_FAC)
k = kl1
for (r, cut, n) in ((3, 5, 2), (2, 3, 2), (1, 1, 2)):                # green copper cap
    for _ in range(n):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if oct_(a, b, r, cut):
                    put(ic + a, jc + b, k, 378, mt=M_ROOF)
        k += 1
kc0, kr, kv = build_top(put, ic, jc, k, Z0, H)                          # neck, ball, star, Krönchen, vane
print("crown layers", kc0, "..", kv + 5, "rim z %.2f" % (Z0 + kr * H), "top z %.2f" % (Z0 + (kv + 6) * H))

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
bc = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
covered = occ & np.pad(occ[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
kind[(kind == TILE) & covered] = SOLID                                # nothing may stand on a studless tile
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

# ------------------------------------------------------------------ plinth + nameplate (south side)
MW, ME, MS, MN, PL = 2, 2, 10, 2, 6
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
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    " ": ["..."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
icur = MW + NX // 2 - total // 2
j_top = MS - 2
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[icur + c_, j_top - r] = True
    icur += len(g[0]) + 1
code2[letters, PL - 1] = GOLD; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})
