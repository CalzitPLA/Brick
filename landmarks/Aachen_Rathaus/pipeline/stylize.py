"""Stage B (Rathaus Aachen): turn the raw voxel grid into an artistic LEGO voxel model of the town hall.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paving, walkways)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (statues, tree trunks)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (pinnacles, spire tips)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 tower top 11 gold
Body: cadastre footprint + laser-scan roof facets (rathaus_geom.py). Parapets, pinnacles, window rows, the two
statue friezes of the Markt facade, dormers, the tops of Marktturm and Granusturm (laser-scan profiles), the
Postwagen and the Karlsbrunnen are built here after photos.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = 0, 1, 2, 3, 4, 5, 6, 7
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_GOLD = range(1, 12)
BLACK, RED, TAN, DTAN, LBG, DBG, VLBG, WHITE = 0, 4, 19, 28, 71, 72, 151, 15
DRED, DBROWN, RBROWN, GOLD, SANDG, DGREEN, WATER, DBLUE = 320, 308, 70, 297, 378, 288, 73, 272

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S                                   # cells per metre
odd = lambda x: int(2 * round((x - 1) / 2) + 1)
rng = np.random.default_rng(7)
FR = Frame(cfg)
RT = cfg["rathaus"]

G, RGB, NS = v["G"], v["rgb"], v["n"]
CH = np.load(cfg["church_raster"])
LOCC, UNIT, EAVE = CH["occ"], CH["unit"], CH["eave"]
GEO = json.load(open(os.path.join(os.path.dirname(cfg["church_raster"]), "church_geom.json")))
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC, VC = XA + (I2 + 0.5) * S, YA + (J2 + 0.5) * S             # cell centres, model metres
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))
ci = lambda u: int(np.clip(np.floor((u - XA) / S), 0, NX - 1))
cj = lambda w: int(np.clip(np.floor((w - YA) / S), 0, NY - 1))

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
osm = json.load(open(cfg["osm_paths"]))["elements"]
SKIP = {cfg["church_osm_id"], RT["osm_postwagen"], RT["osm_granusturm"]}
houses = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm
                           if e["type"] == "way" and "building" in e.get("tags", {}) and e["id"] not in SKIP
                           and len(e.get("geometry", [])) > 2])
def lines(kinds, width):
    def f(d):
        for e in osm:
            tg = e.get("tags", {})
            if tg.get("highway") in kinds and e.get("geometry") and tg.get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(width * CM))))
    return raster(f)
steps = lines({"steps"}, 2.6)
fnt = [e for e in osm if e.get("id") == RT["osm_fountain"]][0]
basin = raster(lambda d: d.polygon(to_cell(fnt["geometry"]), fill=1))
bld2d = UNIT >= 0
post2d = UNIT >= 95
gran2d = UNIT == 0
mt2d = UNIT == 90
tur2d = UNIT == 91
rat2d = bld2d & ~post2d
steps &= ~bld2d

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = bld2d[..., None] & (LOCC >= 128)
struct |= bld2d[..., None] & terrain                         # the hall stands on solid ground
solid = struct | terrain
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid
def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)
need = top_of(solid) < kB
solid[need, kB] = True
foot2d = np.ones((NX, NY), bool)
surf_k = top_of(solid & ~(struct & ~terrain))                # ground surface (under the building too)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]

# parapet walk: outer ring of the main roofs (eave ~196 m) raised as a crenellated parapet, the next ring cut down
# to the eave as the walk behind it (the roofs start behind the parapet, as on the building)
eav = np.nan_to_num(EAVE, nan=-1.0)
four = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
par_u = rat2d & ~gran2d & ~tur2d & (eav > 195.0) & (eav < 197.5)
ring1 = par_u & ndi.binary_dilation(~rat2d, four)
ring2 = par_u & ~ring1 & ndi.binary_dilation(ring1, four)
ke2 = kof(np.where(par_u, eav, Z0)).astype(int)
cren = ((I2 + J2) % 2 == 1)
for (i, j) in np.argwhere(ring1):
    top = ke2[i, j] + (3 if cren[i, j] else 5)
    struct[i, j, :top + 1] |= solid[i, j, :top + 1] | (np.arange(top + 1) >= kB)
    struct[i, j, top + 1:] = False
for (i, j) in np.argwhere(ring2):
    struct[i, j, ke2[i, j] + 1:] = False
solid = struct | terrain
solid[:, :, :kB] = False; struct &= solid
solid[need, kB] = True
print("parapet cells", int(ring1.sum()), "walk cells", int(ring2.sum()))

# ------------------------------------------------------------------ photo colours (top surface)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees (laser CHM); none within 7 m of the hall
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=int(2 * CM)), iterations=int(CM))
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bld2d, iterations=1) & ~ndi.binary_dilation(houses, iterations=int(1.5 * CM))
vegmask &= ~ndi.binary_dilation(basin, iterations=2)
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
    for (ci_, cj_) in cells:
        rr = np.hypot(ci_ - ti, cj_ - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci_, cj_] < 0.75:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci_, cj_] + 0.4, zm + a * f)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci_, cj_] / 2.0)
        top_c -= 1.2 * max(0.0, 1.0 - (edge_m[ci_, cj_] - 0.5) / 3.0)
        bot_c = max(zm - a * f * 0.9, ground_z[ci_, cj_] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci_, cj_] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci_, cj_, k0:k1 + 1] = True; tree_id[ci_, cj_, k0:k1 + 1] = t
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
dch = ndi.distance_transform_edt(~bld2d) / CM                     # trees within 7 m hide the facades (user rule)
for t in list(tree_fam):
    if dch[tpos[t]] < 7.0:
        why["facade"] = why.get("facade", 0) + 1; print("  drop tree", t, "within 7 m of the hall, %.1f m" % dch[tpos[t]])
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    ks_ = np.nonzero((tree_id == t).any((0, 1)))[0]
    columnar = len(ks_) and (ks_.max() - ks_.min() + 1) * H > 2.2 * 2 * np.sqrt(max(n, 1) / np.pi) / CM
    if (n >= 8 and thin) or columnar or n < 10:
        why["thin"] = why.get("thin", 0) + 1
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE},
      "at", [(round(float(UC[p]), 1), round(float(VC[p]), 1)) for t, p in tpos.items() if t in tree_fam])

bushcol = (~(seg > 0)) & ~bld2d & ~houses & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~bld2d & ~houses & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bld2d, iterations=int(4 * CM)) & ~ndi.binary_dilation(basin, iterations=2)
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
ter = solid & ~(struct & ~terrain) & ~bld2d[..., None]
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.12) & (v_t > 0.12)) | ((v_t < 0.25) & under)
grass = green & under & ~steps & ~houses & ~basin
grass = ndi.binary_opening(grass, iterations=1) | (grass & under)
cob_blot = blotch((NX, NY), 0.7)
sett = pick([72, 71, 0], [9, 1.3, 0.25], np.clip(cob_blot * 0.95 + noise2d * 0.05, 0, 0.999))   # Markt setts (dark)
# Katschhof (south of the hall): light setts with a grid of light bands
kat = (VC < -19.0) & ~bld2d
katc = np.where(((I2 % 16) == 0) | ((J2 % 16) == 0), VLBG, pick([71, 71, 72], [6, 2, 1.2], blot2))
plots = ndi.binary_dilation(houses, iterations=1) & ~bld2d                 # plots of omitted houses: flagstones
flag = pick([71, 151, 72], [7, 1, 1], blot2f)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(under, pick([288, 2, 330, 28, 484], [4, 4, 2, 1, 0.6], blot2f), meadow)
stepc = np.where((I2 + J2) % 2 == 0, VLBG, LBG)
gcol = np.where(grass, meadow, np.where(steps, stepc, np.where(kat, katc, sett)))     # omitted houses: paved like the square
gkind = np.where(kat | steps, TILE, SOLID).astype(np.uint8)          # Markt setts studded (cobbles), Katschhof + steps smooth
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: at the model edge layered soil and rubble of the old town, inside the model retaining walls
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
rim = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
wave = (np.sin(I2 * 0.07 + J2 * 0.04) * 1.6 + np.sin(J2 * 0.05) * 1.2)[..., None]
band = np.floor(K + wave).astype(int) % 11
strata = np.select([band < 3, band < 4, band < 7, band < 8], [28, 308, 84, 0], 28)
strata = np.where(noise < 0.08, 72, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 72, 71), strata)
rubble = pick([72, 28, 71, 308], [5, 3, 1.5, 1], np.clip(blot3f * 0.5 + noise * 0.5, 0, 0.999))
code[cut] = np.where(rim, strata, rubble)[cut]; kind[cut] = SOLID; mat[cut] = M_CUT
print("terrain: grass", int(grass.sum()), "steps", int(steps.sum()), "house plots", int(plots.sum()))

# ------------------------------------------------------------------ building body: classes
st = struct & ~terrain & exposed
colTop = top_of(struct & ~terrain)
keave = np.where(bld2d, kof(np.nan_to_num(EAVE, nan=1e4)), NZ)
roofv = st & bld2d[..., None] & (K >= keave[..., None] - 1) & (K >= colTop[..., None] - 4) & ~ring1[..., None]
facade = st & bld2d[..., None] & ~roofv
gz = G[..., None]
# one stone per building: dressed sandstone of the hall (Tan, a few weathered stones), Blaustein plinth course,
# rubble masonry of the Granusturm (Dark Tan with scattered darker and lighter stones)
wall = np.where(blot3f > 0.975, DTAN, TAN)
wall = np.where(ZC < gz + 0.9, DBG, wall)
gwall = pick([DTAN, DBG, TAN], [10, 1.2, 0.8], noise)
code[facade] = wall[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
gsel = facade & gran2d[..., None]
code[gsel] = gwall[gsel]
# slate roofs (Dark Bluish Gray, a few black slates); walks and flat roofs light grey tiles
roofc = np.where(ndi.uniform_filter(noise, size=(2, 1, 1)) < 0.14, BLACK, DBG)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = M_ROOF
kind[roofv & exp_top] = TILE
flat_units = [int(u) for u, d in GEO["units"].items() if max(abs(p[0]) + abs(p[1]) for p in d["planes"]) < 0.12]
walk = roofv & exp_top & (ring2 | np.isin(UNIT, flat_units))[..., None] & (K == colTop[..., None])
code[walk] = LBG; mat[walk] = M_FLAT
print("flat units", flat_units, "walk tiles", int(walk.sum()))

# ------------------------------------------------------------------ helpers: openings in axis-aligned faces
def carve(mask, di, dj, back, back_kind=SOLID):
    """Remove the face cells in mask (one stud deep) and colour the cell behind (opposite to the normal di,dj)."""
    ii, jj, kk = np.nonzero(mask)
    solid[ii, jj, kk] = False; struct[ii, jj, kk] = False; occ[ii, jj, kk] = False
    code[ii, jj, kk] = -1; kind[ii, jj, kk] = AIR; mat[ii, jj, kk] = 0
    bi, bj = np.clip(ii - di, 0, NX - 1), np.clip(jj - dj, 0, NY - 1)
    ok = struct[bi, bj, kk]
    bi, bj, bk = bi[ok], bj[ok], kk[ok]
    code[bi, bj, bk] = back[bi, bj, bk] if isinstance(back, np.ndarray) else back
    kind[bi, bj, bk] = back_kind; mat[bi, bj, bk] = M_GLASS
    tops = {}
    for a, b, c in zip(ii, jj, kk):                                     # lintel: face + back cell above the opening
        tops[(a, b)] = max(tops.get((a, b), -1), c)                      # share the wall colour -> packed as one plate
    for (a, b), c in tops.items():
        c1 = c + 1; a2, b2 = int(np.clip(a - di, 0, NX - 1)), int(np.clip(b - dj, 0, NY - 1))
        if c1 < NZ and struct[a, b, c1] and struct[a2, b2, c1] and code[a, b, c1] >= 0:
            code[a2, b2, c1] = code[a, b, c1]; kind[a2, b2, c1] = SOLID; mat[a2, b2, c1] = M_FAC
            kind[a, b, c1] = SOLID
    return len(ii)
def put(i, j, k, c, kd=SOLID, mt=M_FAC):
    if 0 <= i < NX and 0 <= j < NY and 0 <= k < NZ:
        occ[i, j, k] = True; code[i, j, k] = c; kind[i, j, k] = kd; mat[i, j, k] = mt
        return True
    return False
GLASS = pick([BLACK, DBLUE, DBG, BLACK], [5, 1.6, 0.6, 1], blot3f)
fN = facade & air["yp"] & rat2d[..., None]
fS = facade & air["ym"] & rat2d[..., None]
fE = facade & air["xp"] & rat2d[..., None]
fW = facade & air["xm"] & rat2d[..., None]
IK = lambda a: a[:, None, :]                                       # (NX, NZ) pattern -> broadcast over j
JK = lambda a: a[None, :, :]
kk_ = np.arange(NZ)[None, :]; zk = Z0 + (kk_ + 0.5) * H
ii_ = np.arange(NX)[:, None]; jj_ = np.arange(NY)[:, None]

def window_pattern(n, pos, centres, width, z0, z1, arch=True, transom=None):
    """(n, NZ) masks: opening cells and stone bars of 2-light windows. pos = cell index array (n,1)."""
    op = np.zeros((n, NZ), bool); bar = np.zeros((n, NZ), bool)
    for c in centres:
        lo = int(round(c - (width - 1) / 2)); hi = lo + width - 1
        inw = (pos >= lo) & (pos <= hi) & (zk >= z0) & (zk <= z1)
        if arch and width >= 2:                                        # pointed head: the outer lights stop lower
            head = (zk > z1 - 0.75) & ((pos == lo) | (pos == hi))
            inw &= ~head
        op |= inw
        if width == 3:
            bar |= inw & (pos == lo + 1) & (zk < z1 - 0.75)              # mullion
        if transom is not None:
            bar |= inw & (np.abs(zk - transom) < H / 2)
    return op & ~bar, bar

# ------------------------------------------------------------------ Markt facade (north): piers, windows, statue friezes
PIERS_N = RT["piers_north"]                                         # pinnacle piers (laser scan + photos)
pi_ = [ci(u) for u in PIERS_N]
nw = 0; nst = 0
bays = list(zip(pi_[:-1], pi_[1:])) + [(pi_[-1], ci(RT["ne_corner"][0]) - 1)]
win_op = np.zeros((NX, NZ), bool); win_bar = np.zeros((NX, NZ), bool)
statue = np.zeros((NX, NZ), bool); niche = np.zeros((NX, NZ), bool)
ZF = RT["z_north"]                                                    # storey heights of the Markt facade
for a_, b_ in bays:
    w = b_ - a_
    c1, c2 = a_ + w * 0.28, a_ + w * 0.72
    o, br = window_pattern(NX, ii_, [c1, c2], 3, ZF["gf"][0], ZF["gf"][1], arch=False)
    win_op |= o; win_bar |= br
    o, br = window_pattern(NX, ii_, [c1, c2], 3, ZF["hall"][0], ZF["hall"][1], arch=True, transom=ZF["hall_transom"])
    win_op |= o; win_bar |= br
    band_lo = (zk >= ZF["statues_low"][0]) & (zk <= ZF["statues_low"][1])
    band_hi = (zk >= ZF["statues_high"][0]) & (zk <= ZF["statues_high"][1])
    inner = (ii_ > a_ + 1) & (ii_ < b_ - 1)
    niche |= inner & band_hi
    for c in np.linspace(a_ + 2.5, b_ - 2.5, 4):
        statue |= (ii_ == int(round(c))) & band_hi
    for c in (c1, c2):
        niche |= (np.abs(ii_ - c) <= 1.6) & band_lo
        statue |= (ii_ == int(round(c))) & band_lo
cbay = (UC >= RT["central_bay"][0]) & (UC <= RT["central_bay"][1])
door_n = (np.abs(ii_ - ci(RT["door_north_u"])) <= 1) & (zk <= ZF["gf"][1] + 0.3)
sel = fN & IK(win_op & ~door_n)
nw += carve(sel, 0, 1, GLASS)
code[fN & IK(win_bar)] = TAN
selst = fN & IK(statue)
code[selst] = LBG; kind[selst] = TRUNK; mat[selst] = M_FAC; nst = int(selst.sum())
code[fN & IK(niche & ~statue)] = DTAN
# main door in the central bay (a pointed portal), reached by the Freitreppe
gdoor = float(G[ci(RT["door_north_u"]), cj(RT["central_bay"][2] + 0.8)])
door = fN & IK(door_n) & (ZC >= gdoor) & (ZC <= gdoor + 3.4) & cbay[..., None]
carve(door, 0, 1, RBROWN)
print("north: window voxels", nw, "statue voxels", nst, "bays", len(bays))

# pinnacle piers in front of the facade (1 x 1 stud, cone on top) and the corner turret at the north-east
def jface_n(i, z):
    col = struct[i, :, kof(z)] & rat2d[i, :]
    return int(np.nonzero(col)[0].max()) if col.any() else None
npier = 0
for i in pi_:
    jf = jface_n(i, 190.0)
    if jf is None:
        continue
    j = jf + 1
    ktop = kof(RT["pinnacle_top"])
    for k in range(surf_k[i, j] + 1, ktop - 2):
        put(i, j, k, DBG if Z0 + (k + 0.5) * H < G[i, j] + 0.9 else TAN)
    for k in range(ktop - 2, ktop + 1):
        put(i, j, k, TAN, CONE)
    for k in range(kof(197.0), ktop - 2):                              # pinnacle shaft also rises above the parapet
        put(i, jf, k, TAN)
    npier += 1
u0n, v0n = RT["ne_corner"]
i0n, j0n = ci(u0n), cj(v0n)
for i in (i0n, i0n + 1):
    for j in (j0n, j0n + 1):
        for k in range(surf_k[i, j] + 1, kof(RT["ne_corner_top"])):
            put(i, j, k, DBG if Z0 + (k + 0.5) * H < G[i, j] + 0.9 else TAN)
kk0 = kof(RT["ne_corner_top"])
for d_ in range(4):
    for i in (i0n, i0n + 1):
        for j in (j0n, j0n + 1):
            put(i, j, kk0 + d_, DBG, mt=M_SPIRE)
for k in range(kk0 + 4, kof(RT["ne_corner_tip"]) - 2):
    put(i0n, j0n, k, DBG, mt=M_SPIRE)
for k in range(kof(RT["ne_corner_tip"]) - 2, kof(RT["ne_corner_tip"]) + 1):
    put(i0n, j0n, k, DBG, CONE, M_SPIRE)
print("north piers", npier)

# ------------------------------------------------------------------ Katschhof facade (south): arcades, windows, stair tower
ZS = RT["z_south"]
s_op = np.zeros((NX, NZ), bool); s_bar = np.zeros((NX, NZ), bool); arc = np.zeros((NX, NZ), bool)
for ua in RT["arcades_south"]:
    c = ci(ua); w = 7
    hw = (ii_ - c)
    zs_ = ZS["arcade"][1] - 1.6
    shape = (np.abs(hw) <= 3) & (zk >= ZS["arcade"][0]) & (zk <= ZS["arcade"][1])
    shape &= ~((zk > zs_) & (np.abs(hw) > 3 - (zk - zs_) / 0.55))
    arc |= shape
piers_s = [ci(u) for u in RT["piers_south"]]
for a_, b_ in zip(piers_s[:-1], piers_s[1:]):
    if b_ - a_ > 12:
        continue
    c = 0.5 * (a_ + b_)
    o, br = window_pattern(NX, ii_, [c], 3, ZS["hall"][0], ZS["hall"][1], arch=True, transom=ZS["hall_transom"])
    s_op |= o; s_bar |= br
    o, br = window_pattern(NX, ii_, [c], 2, ZS["gf"][0], ZS["gf"][1], arch=False)
    s_op |= o
wing = (UC > RT["south_wing"][0]) & (UC < RT["south_wing"][1])
sw_face = fS & wing[..., None] & (VC < RT["south_wing"][2])[..., None]
side = fS & ~sw_face & ~mt2d[..., None] & ~gran2d[..., None]
nw = carve(side & IK(s_op & ~arc), 0, -1, GLASS)
code[side & IK(s_bar & ~arc)] = TAN
nw += carve(side & IK(arc), 0, -1, BLACK)
# stair-tower front (south wing): portal, windows, oriel window (Erker)
uc_w = 0.5 * (RT["south_wing"][0] + RT["south_wing"][1]); icw = ci(uc_w)
gsw = float(G[icw, max(cj(RT["south_wing"][2] - 2.5), 0)])
o1, b1 = window_pattern(NX, ii_, [icw - 4, icw + 4], 2, ZS["gf"][0], ZS["gf"][1], arch=False)
o2, b2 = window_pattern(NX, ii_, [icw - 4, icw + 4], 2, ZS["hall"][0], ZS["hall"][1], arch=True)
o3, _ = window_pattern(NX, ii_, [icw], 3, gsw + 0.1, gsw + 3.6, arch=True)
nw += carve(sw_face & IK(o1 | o2), 0, -1, GLASS)
nw += carve(sw_face & IK(o3), 0, -1, RBROWN)
jsw = None
col = struct[icw, :, kof(185.0)] & rat2d[icw, :]
if col.any():
    jsw = int(np.nonzero(col)[0].min())
    for k in range(kof(ZS["oriel"][0]), kof(ZS["oriel"][1]) + 1):
        z = Z0 + (k + 0.5) * H
        wid = 1 if z < ZS["oriel"][0] + 0.7 else 2                     # corbelled foot
        for i in range(icw - wid, icw + wid + 1):
            glass = abs(i - icw) <= 1 and ZS["oriel"][0] + 1.0 < z < ZS["oriel"][1] - 0.9 and i != icw - 2 and i != icw + 2
            put(i, jsw - 1, k, GLASS[i, jsw - 1, k] if glass and wid == 2 and abs(i - icw) == 1 else TAN)
    for i in range(icw - 2, icw + 3):
        put(i, jsw - 1, kof(ZS["oriel"][1]) + 1, DBG, mt=M_ROOF)
    put(icw, jsw - 1, kof(ZS["oriel"][1]) + 2, DBG, mt=M_ROOF)
# pinnacles of the south front: 1 x 1 shafts in the wall plane above the parapet, cone on top
nps = 0
for u in RT["piers_south"] + RT["south_wing_pinnacles"]:
    i = ci(u)
    col = struct[i, :, kof(190.0)] & rat2d[i, :]
    if not col.any():
        continue
    j = int(np.nonzero(col)[0].min())
    ktop = kof(RT["pinnacle_top_south"] if u in RT["piers_south"] else RT["wing_pinnacle_top"])
    for k in range(kof(196.0), ktop - 2):
        put(i, j, k, TAN)
    for k in range(ktop - 2, ktop + 1):
        put(i, j, k, TAN, CONE)
    nps += 1
print("south: opening voxels", nw, "pinnacles", nps)

# ------------------------------------------------------------------ Marktturm round wall and the Granusturm: small windows
def radial_windows(mask2d, cu, cv, angles, half_m, zlo, zhi, back):
    n = 0
    fr = facade & mask2d[..., None] & (ZC >= zlo) & (ZC <= zhi)
    ang = np.degrees(np.arctan2(VC - cv, UC - cu)) % 360
    rr = np.hypot(UC - cu, VC - cv)
    for a in angles:
        da = (ang - a + 180) % 360 - 180
        sel = fr & (np.abs(np.radians(da)) * rr < half_m)[..., None]
        ii, jj, kk = np.nonzero(sel)
        if not len(ii):
            continue
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))           # axis-aligned back cell (packs with the lintel)
        di, dj = (int(np.sign(ca)), 0) if abs(ca) >= abs(sa) else (0, int(np.sign(sa)))
        mm = np.zeros_like(sel); mm[ii, jj, kk] = True
        n += carve(mm, di, dj, back)
    return n
mc_ = GEO["markt_centre"]
nmt = radial_windows(mt2d, mc_[0], mc_[1], [120, 150, 180, 210, 240], 0.65, 186.5, 192.5, GLASS)
nmt += radial_windows(mt2d, mc_[0], mc_[1], [135, 180, 225], 0.65, 179.5, 182.5, GLASS)
GB = GEO["granus_box"]
gcu, gcv = 0.5 * (GB[0] + GB[1]), 0.5 * (GB[2] + GB[3])
ngt = radial_windows(gran2d, gcu, gcv, [0, 90, 270], 0.35, 189.0, 190.6, BLACK)
ngt += radial_windows(gran2d, gcu, gcv, [0, 90, 270], 0.35, 195.0, 196.6, BLACK)
print("Marktturm wall windows", nmt, "Granusturm slits", ngt)

# ------------------------------------------------------------------ dormers on the main roof (red frames, black windows)
nd = 0
ridge_v = RT["ridge_v"]
for z_s in RT["dormer_rows"]:
    ks = kof(z_s)
    for u in np.arange(RT["dormer_u"][0], RT["dormer_u"][1] + 0.01, RT["dormer_step"]):
        i = ci(u)
        if (RT["central_bay"][0] - 1 < u < RT["central_bay"][1] + 1) and z_s < 201:
            continue
        for side_ in (1, -1):
            js = [j for j in range(NY) if UNIT[i, j] == 1 and side_ * (VC[i, j] - ridge_v) > 0]
            if not js:
                continue
            js = sorted(js, key=lambda j: -side_ * j)                  # from the eave towards the ridge
            jf = next((j for j in js if colTop[i, j] >= ks + 5), None)
            if jf is None:
                continue
            jd = jf + side_
            if not all(UNIT[i + d, jd] == 1 for d in (-1, 0, 1)):
                continue
            for d in (-1, 0, 1):
                for k in range(ks, ks + 5):
                    face = BLACK if (d == 0 and ks + 1 <= k <= ks + 3) else RED
                    put(i + d, jd, k, face, mt=M_FAC)
                put(i + d, jd, ks + 5, DBG, mt=M_ROOF)
                put(i + d, jf, ks + 5, DBG, mt=M_ROOF)
            put(i, jd, ks + 6, DBG, mt=M_ROOF)
            nd += 1
print("dormers", nd)

# ------------------------------------------------------------------ tower tops (laser-scan profiles)
def octo(du, dv, r):
    return (np.abs(du) <= r) & (np.abs(dv) <= r) & (np.abs(du) + np.abs(dv) <= r * 1.42)
def ring_of(m2):
    return m2 & ~ndi.binary_erosion(m2, four)
def lantern_and_spire(ic, jc, kbase):
    """Gallery, open lantern, crown cornice, flared slate spire with red lucarnes, iron finial (both towers)."""
    P = RT["top"]
    du, dv = (I2 - ic) * S, (J2 - jc) * S
    k = kbase
    g = octo(du, dv, P["gallery_r"])
    for (i, j) in np.argwhere(g):
        put(i, j, k, LBG, SOLID, M_FLAT)
    gr = ring_of(g)
    for kk in range(k + 1, k + 4):                                       # stone balustrade
        for (i, j) in np.argwhere(gr):
            put(i, j, kk, LBG)
    lt = octo(du, dv, P["lantern_r"]); lr = ring_of(lt)
    ang = np.degrees(np.arctan2(dv, du)) % 45
    opening = lr & ((ang < 9) | (ang > 36))                              # one arch per face, on the axes
    core = octo(du, dv, P["lantern_r"] - 1.3)
    k1 = kof(P["lantern"][1])
    for kk in range(k + 1, k1):
        z = Z0 + (kk + 0.5) * H
        arch = P["lantern"][0] + 0.9 < z < P["lantern"][1] - 0.7
        for (i, j) in np.argwhere(lt):
            if lr[i, j]:
                if arch and opening[i, j]:
                    continue
                put(i, j, kk, LBG)
            elif core[i, j]:
                put(i, j, kk, BLACK)
            else:
                put(i, j, kk, BLACK, mt=M_GLASS)
    kc = k1
    cr = octo(du, dv, P["crown_r"])
    for kk in range(kc, kc + 2):
        for (i, j) in np.argwhere(cr):
            put(i, j, kk, LBG)
    ks0 = kc + 2; ks1 = kof(P["spire_top"])
    for kk in range(ks0, ks1 + 1):
        z = Z0 + (kk + 0.5) * H
        if z < P["eave_top"]:
            r = P["eave_r"]
        else:
            r = np.interp(z, [P["eave_top"], P["spire_top"]], [P["spire_r0"], 0.31])
        sp = octo(du, dv, r)
        rs = ring_of(sp)
        for (i, j) in np.argwhere(sp):
            c = BLACK if (noise[i, j, kk] < 0.12 and z >= P["eave_top"] + 0.5) else DBG
            if rs[i, j] and abs(z - P["lucarne_z"]) < 0.45 and (i == ic or j == jc):
                c = RED
            put(i, j, kk, c, SOLID, M_SPIRE)
    kk = ks1 + 1
    for z_ in np.arange(Z0 + (kk + 0.5) * H, P["finial"][0], H):         # iron neck
        put(ic, jc, kof(z_), BLACK, mt=M_SPIRE)
    kf = kof(P["finial"][0])
    put(ic, jc, kf, BLACK, mt=M_SPIRE)                                     # iron finial (laser: 2 m wide): crossed bars
    for a in (-1, 0, 1):
        put(ic + a, jc, kf + 1, BLACK, mt=M_SPIRE)
        put(ic, jc + a, kf + 2, BLACK, mt=M_SPIRE)
    kt = kof(P["finial"][1])
    for z_ in range(kf + 3, kt - 2):
        put(ic, jc, z_, BLACK, mt=M_SPIRE)
    for z_ in range(kt - 2, kt + 1):
        put(ic, jc, z_, BLACK, CONE, M_SPIRE)
    return kt

# Marktturm: octagonal slate shaft above the cone with small red windows, then the common top
mic, mjc = ci(mc_[0]), cj(mc_[1])
P = RT["top"]
du, dv = (I2 - mic) * S, (J2 - mjc) * S
sh = octo(du, dv, RT["shaft_r"])
k_s0 = kof(RT["shaft_from"]); k_s1 = kof(P["gallery_z"])
for kk in range(k_s0, k_s1):
    z = Z0 + (kk + 0.5) * H
    rs = ring_of(sh)
    for (i, j) in np.argwhere(sh):
        c = BLACK if noise[i, j, kk] < 0.12 else DBG
        if rs[i, j] and abs(z - RT["shaft_window_z"]) < 0.5 and (i == mic or j == mjc):
            c = RED
        put(i, j, kk, c, SOLID, M_SPIRE)
kt_m = lantern_and_spire(mic, mjc, k_s1)
print("Marktturm top layer", kt_m, "z %.1f" % (Z0 + (kt_m + 1) * H))

# Granusturm: crenellated parapet, four corbelled corner turrets with slate cones, steep slate roof, drum, top
gic, gjc = ci(gcu), cj(gcv)
gt = gran2d
kw = int(np.median(colTop[gran2d])) + 1
gr_ring = ring_of(gt)
for (i, j) in np.argwhere(gr_ring):
    top = kw + (2 if (i + j) % 2 else 4)
    for kk in range(max(int(colTop[i, j]) + 1, kw - 2), top + 1):       # from the shaft top of this column
        put(i, j, kk, DTAN if kk < kw + 2 else gwall[i, j, kk])
for (cu_, cv_) in ((GB[0], GB[2]), (GB[0], GB[3]), (GB[1], GB[2]), (GB[1], GB[3])):
    tu = np.hypot(UC - (cu_ + np.sign(gcu - cu_) * 0.35), VC - (cv_ + np.sign(gcv - cv_) * 0.35))
    cyl = tu <= RT["granus_turret_r"]
    for kk in range(kof(RT["granus_turret"][0]), kof(RT["granus_turret"][1])):
        z = Z0 + (kk + 0.5) * H
        rr = RT["granus_turret_r"] if z > RT["granus_turret"][0] + 0.7 else RT["granus_turret_r"] - 0.6
        for (i, j) in np.argwhere(tu <= rr):
            put(i, j, kk, gwall[i, j, kk])
    for kk in range(kof(RT["granus_turret"][1]), kof(RT["granus_turret"][2]) + 1):
        z = Z0 + (kk + 0.5) * H
        r = np.interp(z, [RT["granus_turret"][1], RT["granus_turret"][2]], [RT["granus_turret_r"] + 0.3, 0.3])
        for (i, j) in np.argwhere(tu <= r):
            put(i, j, kk, DBG, SOLID, M_SPIRE)
    ii_t, jj_t = np.unravel_index(np.argmin(tu), tu.shape)
    for kk in range(kof(RT["granus_turret"][2]) + 1, kof(RT["granus_turret"][2]) + 4):
        put(ii_t, jj_t, kk, DBG, CONE, M_SPIRE)
du, dv = (I2 - gic) * S, (J2 - gjc) * S
hx0 = 0.5 * (GB[1] - GB[0]) - 0.9; hy0 = 0.5 * (GB[3] - GB[2]) - 0.9
kr0, kr1 = kw, kof(RT["granus_roof_top"])
for kk in range(kr0, kr1):
    z = Z0 + (kk + 0.5) * H
    f = (z - RT["granus_walk"]) / (RT["granus_roof_top"] - RT["granus_walk"])
    hx = hx0 + (RT["shaft_r"] - 0.3 - hx0) * f; hy = hy0 + (RT["shaft_r"] - 0.3 - hy0) * f
    sel = (np.abs(du) <= hx) & (np.abs(dv) <= hy) & gt
    for (i, j) in np.argwhere(sel):
        put(i, j, kk, BLACK if noise[i, j, kk] < 0.12 else DBG, SOLID, M_SPIRE)
sh = octo(du, dv, P["gallery_r"])
for kk in range(kr1, kof(P["gallery_z"])):
    z = Z0 + (kk + 0.5) * H
    rs = ring_of(sh)
    for (i, j) in np.argwhere(sh):
        c = BLACK if noise[i, j, kk] < 0.12 else DBG
        if rs[i, j] and abs(z - (RT["granus_roof_top"] + 0.9)) < 0.4 and (i == gic or j == gjc):
            c = RED
        put(i, j, kk, c, SOLID, M_SPIRE)
kt_g = lantern_and_spire(gic, gjc, kof(P["gallery_z"]))
print("Granusturm top layer", kt_g)

# south-west stair turret: round wall up, slate cone
tc_ = RT["turret_centre"]
tu = np.hypot(UC - tc_[0], VC - tc_[1])
for kk in range(kof(RT["turret_wall"]), kof(RT["turret_cone"][0])):
    for (i, j) in np.argwhere(tu <= RT["turret_r"] - 0.1):
        put(i, j, kk, TAN)
for kk in range(kof(RT["turret_cone"][0]), kof(RT["turret_cone"][1]) + 1):
    z = Z0 + (kk + 0.5) * H
    r = np.interp(z, RT["turret_cone"], [RT["turret_r"] + 0.25, 0.3])
    for (i, j) in np.argwhere(tu <= r):
        put(i, j, kk, DBG, SOLID, M_SPIRE)
ii_t, jj_t = np.unravel_index(np.argmin(tu), tu.shape)
for kk in range(kof(RT["turret_cone"][1]) + 1, kof(RT["turret_cone"][1]) + 4):
    put(ii_t, jj_t, kk, DBG, CONE, M_SPIRE)

# ------------------------------------------------------------------ Postwagen: dark timber front, red twisted columns, gilded brackets
pf = facade & post2d[..., None]
gp = gz
pw = np.where(ZC < gp + 0.45, DRED, DBROWN)
code[pf] = pw[pf]
up = (ZC > gp + 3.3) & (ZC < RT["postwagen_eave"] - 0.5)
lo_ = (ZC > gp + 0.9) & (ZC < gp + 2.9)
colstripe = ((I2 + J2) % 3 == 0)[..., None]
code[pf & up & colstripe] = DRED
win_p = pf & ((up & ~colstripe & (ZC > gp + 3.7) & (ZC < RT["postwagen_eave"] - 0.9)) |
              (lo_ & ((I2 + J2) % 4 != 0)[..., None]))
code[win_p] = BLACK; mat[win_p] = M_GLASS
brk = pf & colstripe & (np.abs(ZC - (gp + 3.1)) < H / 2)
code[brk] = GOLD; mat[brk] = M_GOLD
print("Postwagen facade voxels", int(pf.sum()))

# ------------------------------------------------------------------ Karlsbrunnen: stone basin, water, bronze bowl, Charlemagne
FB = RT["fountain"]
bi_, bj_ = np.nonzero(basin)
fic, fjc = int(round(bi_.mean())), int(round(bj_.mean()))
kg = int(np.median(surf_k[basin]))
rim_ = ring_of(basin)
for (i, j) in np.argwhere(basin):
    k0_ = surf_k[i, j] + 1
    for kk in range(k0_, kg + 4):
        if rim_[i, j]:
            put(i, j, kk, LBG if kk < kg + 3 else VLBG, SOLID if kk < kg + 3 else TILE, M_FAC)
        elif kk < kg + 3:
            put(i, j, kk, DBG if kk < kg + 2 else WATER, SOLID if kk < kg + 2 else TILE, M_FLAT)
fr = np.hypot((I2 - fic) * S, (J2 - fjc) * S)
kb0 = kg + 2                                                                # pedestal replaces the water tile
kbowl = kof(G[fic, fjc] + FB["bowl"][0])
for kk in range(kb0, kbowl):                                               # pedestal in the water
    for (i, j) in np.argwhere(fr <= 0.7):
        put(i, j, kk, LBG)
kbt = kof(G[fic, fjc] + FB["bowl"][1])
for n_, kk in enumerate(range(kbowl, kbt + 1)):                            # bronze bowl, widening upwards
    r = [1.0, 1.6, FB["bowl_r"]][min(n_, 2)]
    for (i, j) in np.argwhere(fr <= r):
        put(i, j, kk, DGREEN)
for (i, j) in np.argwhere(fr <= FB["bowl_r"]):                             # rim and water on the solid bowl
    if fr[i, j] > FB["bowl_r"] - 0.7:
        put(i, j, kbt + 1, DGREEN)
    elif fr[i, j] > 0.7:
        put(i, j, kbt + 1, WATER, TILE, M_FLAT)
for kk in range(kbt + 1, kof(G[fic, fjc] + FB["statue"][0])):              # upper pedestal
    for (i, j) in np.argwhere(fr <= 0.7):
        put(i, j, kk, LBG)
ks_ = kof(G[fic, fjc] + FB["statue"][0]); ke_ = kof(G[fic, fjc] + FB["statue"][1])
for kk in range(ks_, ke_):                                                  # bronze Charlemagne
    put(fic, fjc, kk, BLACK, TRUNK, M_FAC)
put(fic, fjc, ks_ + 5, BLACK, SOLID, M_FAC); put(fic + 1, fjc, ks_ + 5, BLACK, SOLID, M_FAC)   # arm (1x2 plate)
for kk in range(ks_ + 6, ks_ + 7):
    put(fic + 1, fjc, kk, BLACK, TRUNK, M_FAC)
for kk in range(ks_ + 7, ks_ + 9):
    put(fic + 1, fjc, kk, BLACK, TRUNK, M_FAC)
put(fic, fjc, ke_, GOLD, SOLID, M_GOLD)                                     # crown (gilt accent)
print("fountain centre cell", fic, fjc, "ground layer", kg, "statue top z %.1f" % (Z0 + (ke_ + 1) * H))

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

# ------------------------------------------------------------------ plinth + nameplate (north side, towards the Markt)
MW, ME, MS, MN, PL = 2, 2, 2, 10, 6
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
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    " ": ["..."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
# read from the Markt (north): left-to-right runs west (-i), the glyph tops point to the model (south)
icur = MW + NX // 2 + total // 2
j_top = MS + NY + 2
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[icur - c_, j_top + r] = True
    icur -= len(g[0]) + 1
code2[letters, PL - 1] = GOLD; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})
