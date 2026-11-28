"""Stage C: decompose the LEGO voxel model into real parts and write LDraw + BOM + viewer data.

- hollows the hidden interior (keeps a 2-stud shell, 3-plate skin under surfaces and 2x2 pillars)
- puts 1x1 cheese slopes on 2-plate steps of terrain and roofs
- packs bricks (3 plates) where possible, then plates, tiles and round parts
- alternates packing orientation per layer so seams are staggered
Usage: bricks.py work/model.npz out_dir
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
from scipy import ndimage as ndi
from palette import LEGO

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = range(8)
M_TERR, M_ROOF, M_FAC, M_PAVE, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_RAMP, M_RAMPE = range(1, 13)
FORCED = {M_RAMP: "W", M_RAMPE: "E"}        # ski jump: in-run slopes down to -x, back leg down to +x
CHURCH_MATS = [M_ROOF, M_FAC, M_PAVE, M_GLASS, M_SPIRE, M_RAMP, M_RAMPE, 13, 14, 15, 16, 17]   # + steel, stone, train, locks, statues

m = np.load(sys.argv[1]); outdir = sys.argv[2]; os.makedirs(outdir, exist_ok=True)
cfg = json.loads(str(m["cfg"]))
code = m["code"].astype(np.int16); kind = m["kind"].copy(); mat = m["mat"]; PL = int(m["plinth"])
NX, NY, NZ = code.shape
I, J = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")

# ------------------------------------------------------------------ catalogue  (short, long) -> part
PLATE = {(1, 1): "3024", (1, 2): "3023b", (1, 3): "3623", (1, 4): "3710", (1, 6): "3666", (1, 8): "3460",
         (1, 10): "4477", (1, 12): "60479", (2, 2): "3022", (2, 3): "3021", (2, 4): "3020", (2, 6): "3795",
         (2, 8): "3034", (2, 10): "3832", (2, 12): "2445", (2, 16): "4282", (4, 4): "3031", (4, 6): "3032",
         (4, 8): "3035", (4, 10): "3030", (4, 12): "3029", (6, 6): "3958", (6, 8): "3036", (6, 10): "3033",
         (6, 12): "3028", (6, 14): "3456", (6, 16): "3027", (6, 24): "3026", (8, 8): "41539", (8, 16): "92438",
         (16, 16): "91405"}
BRICK = {(1, 1): "3005", (1, 2): "3004", (1, 3): "3622", (1, 4): "3010", (1, 6): "3009", (1, 8): "3008",
         (1, 10): "6111", (1, 12): "6112", (1, 16): "2465", (2, 2): "3003", (2, 3): "3002", (2, 4): "3001",
         (2, 6): "2456", (2, 8): "3007", (2, 10): "3006", (4, 6): "2356", (4, 10): "6212", (4, 12): "4202"}
TILES = {(1, 1): "3070b", (1, 2): "3069b", (1, 3): "63864", (1, 4): "2431", (1, 6): "6636", (1, 8): "4162",
         (2, 2): "3068b", (2, 3): "26603", (2, 4): "87079", (2, 6): "69729"}
ROUND_PLATE, ROUND_BRICK, CHEESE, CONE_P = "6141", "3062b", "54200", "4589"
HEIGHT = {"plate": 1, "brick": 3, "tile": 1}
NAMES = {}

def sizes_of(cat):
    s = set()
    for (a, b) in cat:
        s.add((a, b)); s.add((b, a))
    return sorted(s, key=lambda t: (-t[0] * t[1], -max(t)))

SZ = {"plate": sizes_of(PLATE), "brick": sizes_of(BRICK), "tile": sizes_of(TILES)}
CAT = {"plate": PLATE, "brick": BRICK, "tile": TILES}

# ------------------------------------------------------------------ 1. hollowing
occ = code >= 0
vis = occ & (kind != HIDDEN)
near_h = ndi.maximum_filter(vis, size=(3, 3, 1))
near_v = vis.copy()
for s_ in range(1, 4):
    near_v[:, :, :-s_] |= vis[:, :, s_:]
pillar = ((I % 12) < 2) & ((J % 12) < 2)
keep = vis | (occ & (near_h | near_v | pillar[..., None]))
# regular shell: within each 3-plate brick layer the kept hidden cells are the same in all three plates (where all
# three are occupied), so the interior packs into bricks instead of loose plates
for k0 in range(PL, NZ - 2, 3):
    allocc = occ[:, :, k0:k0 + 3].all(2)
    u = keep[:, :, k0:k0 + 3].any(2) & allocc
    keep[:, :, k0:k0 + 3] |= u[..., None]
# plinth: full bottom and top plate, perimeter walls 2 studs thick, pillars
rim = (I < 2) | (I >= NX - 2) | (J < 2) | (J >= NY - 2)
for k in range(PL):
    if k in (0, PL - 2, PL - 1):
        keep[:, :, k] = occ[:, :, k]
    else:
        keep[:, :, k] = occ[:, :, k] & (rim | pillar | ndi.maximum_filter(vis[:, :, k], size=5))
# stud paths (Baubarkeit): ground and building columns stay solid down to DEPTH plates below the lowest neighbouring
# top, so the skins of neighbouring terrace strips overlap and the alternating plate directions bond them; tree crowns
# stay solid so they rest on their trunks; the plinth stays full
DEPTH = 4
KK = np.arange(NZ)[None, None, :]
bm2 = np.zeros((NX, NY), bool)
if "bm" in m.files:
    o_ = m["origin"]; b_ = m["bm"]
    bm2[int(o_[0]):int(o_[0]) + b_.shape[0], int(o_[1]):int(o_[1]) + b_.shape[1]] = b_
ground_like = occ & (np.isin(mat, [M_TERR, M_CUT, M_PLINTH, 0]) | (bm2[..., None] & np.isin(mat, [M_FAC, M_ROOF, M_GLASS])))
tt = np.where(ground_like.any(2), NZ - 1 - np.argmax(ground_like[:, :, ::-1], 2), 0)
nmin = ndi.minimum_filter(tt, size=3, mode="nearest")
keep |= ground_like & (KK >= (nmin - DEPTH)[..., None])
keep |= occ & (mat == M_VEG)
keep[:, :, :PL] = occ[:, :, :PL]
removed = (occ & ~keep).sum()
code[~keep] = -1; occ = code >= 0
print(f"hollowing removed {removed} of {int(keep.sum() + removed)} voxels")

# ------------------------------------------------------------------ 2. cheese slopes
parts = []        # dicts: part, color, X, Y(bottom layer), Z, w, d, h(layers), rot
air = ~occ
top = occ & np.pad(air[:, :, 1:], ((0, 0), (0, 0), (0, 1)), constant_values=True)
eligible = top & np.isin(mat, [M_TERR, M_ROOF, M_SPIRE, M_RAMP, M_RAMPE]) & ~np.isin(kind, [LETTER, LEAF, TRUNK, CONE])
eligible &= np.pad(occ[:, :, :-1], ((0, 0), (0, 0), (1, 0)))                  # voxel below exists
eligible &= np.pad(code[:, :, :-1], ((0, 0), (0, 0), (1, 0)), constant_values=-1) == code   # same colour below
eligible[:, :, :PL + 1] = False
DIRS = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
drops = {}
for nm, (di, dj) in DIRS.items():
    # neighbour has air at layers k and k-1 -> a step of >= 2 plates (outside the grid counts as solid)
    sh = np.ones_like(occ)
    src = occ
    xs = slice(max(di, 0), NX + min(di, 0)); xd = slice(max(-di, 0), NX + min(-di, 0))
    ys = slice(max(dj, 0), NY + min(dj, 0)); yd = slice(max(-dj, 0), NY + min(-dj, 0))
    sh[xd, yd] = src[xs, ys]
    below = np.pad(sh[:, :, :-1], ((0, 0), (0, 0), (1, 0)), constant_values=True)
    drops[nm] = eligible & ~sh & ~below
ndrop = sum(d.astype(np.int8) for d in drops.values())
opp_ok = ~((drops["N"] & drops["S"]) | (drops["E"] & drops["W"]))
forced = np.isin(mat, list(FORCED))
slope_at = eligible & (ndrop >= 1) & (ndrop <= 2) & opp_ok & ~forced
sl_dir = np.full(code.shape, "", dtype="<U1")
for mm_, dd_ in FORCED.items():
    fz = eligible & (mat == mm_) & drops[dd_]
    slope_at |= fz; sl_dir[fz] = dd_
for nm in ("N", "S", "E", "W"):
    sl_dir[slope_at & drops[nm] & (sl_dir == "")] = nm
ROT = {"N": (1, 0, 0, 0, 1, 0, 0, 0, 1), "S": (-1, 0, 0, 0, 1, 0, 0, 0, -1),
       "E": (0, 0, -1, 0, 1, 0, 1, 0, 0), "W": (0, 0, 1, 0, 1, 0, -1, 0, 0)}
for i, j, k in np.argwhere(slope_at):
    parts.append(dict(part=CHEESE, color=int(code[i, j, k]), i=int(i), j=int(j), k=int(k - 1), w=1, d=1, h=2,
                      rot=ROT[sl_dir[i, j, k]]))
code[slope_at] = -1
code[np.pad(slope_at[:, :, 1:], ((0, 0), (0, 0), (0, 1)))] = -1                 # the voxel under the slope
print("cheese slopes", int(slope_at.sum()))
slope_parts = parts
STUDLESS = {CHEESE} | set(TILES.values())

def build(code):
    parts = []
    occ = code >= 0
    air = ~occ
    top = occ & np.pad(air[:, :, 1:], ((0, 0), (0, 0), (0, 1)), constant_values=True)

    # ------------------------------------------------------------------ 3. families
    fam = np.zeros(code.shape, np.uint8)            # 1 plate 2 tile 3 round 4 round column 5 cone
    fam[occ] = 1
    fam[occ & top & np.isin(kind, [TILE, LETTER])] = 2
    fam[occ & top & (kind == LEAF)] = 3
    fam[occ & top & (mat == M_TERR) & np.isin(code, [14, 15])] = 3                   # meadow flowers
    fam[occ & (kind == TRUNK)] = 4
    fam[occ & (kind == CONE)] = 5

    # trunks: vertical runs -> round bricks + round plates
    for i, j in np.argwhere((fam == 4).any(2)):
        col = fam[i, j] == 4
        k = 0
        while k < NZ:
            if not col[k]:
                k += 1; continue
            e = k
            while e < NZ and col[e] and code[i, j, e] == code[i, j, k]:
                e += 1
            n = e - k; kk = k
            while n >= 3:
                parts.append(dict(part=ROUND_BRICK, color=int(code[i, j, kk]), i=int(i), j=int(j), k=int(kk), w=1, d=1, h=3, rot=None)); kk += 3; n -= 3
            while n > 0:
                parts.append(dict(part=ROUND_PLATE, color=int(code[i, j, kk]), i=int(i), j=int(j), k=int(kk), w=1, d=1, h=1, rot=None)); kk += 1; n -= 1
            k = e
    for i, j in np.argwhere((fam == 5).any(2)):
        ks = np.nonzero(fam[i, j] == 5)[0]
        for kk in ks[::3]:
            parts.append(dict(part=CONE_P, color=int(code[i, j, kk]), i=int(i), j=int(j), k=int(kk), w=1, d=1, h=3, rot=None))
    for i, j, k in np.argwhere(fam == 3):
        parts.append(dict(part=ROUND_PLATE, color=int(code[i, j, k]), i=int(i), j=int(j), k=int(k), w=1, d=1, h=1, rot=None))

    # ------------------------------------------------------------------ 4. greedy packing
    def pack(mask, sizes, flip):
        """Top-left greedy rectangle packing. Returns list of (i, j, w, d)."""
        if flip:
            # transposed and mirrored: thin members (1 stud wide runs) get their seams at other places than in the
            # neighbouring layers, so the plates of consecutive layers overlap (stud-connected trusses)
            res = pack(mask.T[::-1, ::-1], [(d, w) for (w, d) in sizes], False)
            ny_, nx_ = mask.shape[1], mask.shape[0]
            return [(nx_ - j - d, ny_ - i - w, d, w) for (i, j, w, d) in res]
        mask = mask.copy(); nx, ny = mask.shape; out = []
        # run lengths (upper bounds)
        rx = np.zeros((nx + 1, ny), np.int32)
        for i in range(nx - 1, -1, -1):
            rx[i] = np.where(mask[i], rx[i + 1] + 1, 0)
        ry = np.zeros((nx, ny + 1), np.int32)
        for j in range(ny - 1, -1, -1):
            ry[:, j] = np.where(mask[:, j], ry[:, j + 1] + 1, 0)
        for i, j in np.argwhere(mask):
            if not mask[i, j]:
                continue
            mx, my = rx[i, j], ry[i, j]
            for (w, d) in sizes:
                if w > mx or d > my:
                    continue
                if w == 1 and d == 1 or mask[i:i + w, j:j + d].all():
                    mask[i:i + w, j:j + d] = False; out.append((i, j, w, d)); break
        return out

    def emit(rects, family, color, k):
        cat = CAT[family]
        for (i, j, w, d) in rects:
            key = (min(w, d), max(w, d))
            rot = None if w >= d else (0, 0, 1, 0, 1, 0, -1, 0, 0)
            parts.append(dict(part=cat[key], color=int(color), i=int(i), j=int(j), k=int(k), w=w, d=d,
                              h=HEIGHT[family], rot=rot))

    def layer_groups():
        g = [(0, 3), (3, 3)] if PL == 6 else [(k, 1) for k in range(PL)]
        k = PL
        while k < NZ:
            g.append((k, min(3, NZ - k))); k += 3
        return g

    for gi, (k0, n) in enumerate(layer_groups()):
        plate_cells = [(fam[:, :, k] == 1) for k in range(k0, k0 + n)]
        used = [np.zeros((NX, NY), bool) for _ in range(n)]
        if n == 3:
            same = (code[:, :, k0] == code[:, :, k0 + 1]) & (code[:, :, k0] == code[:, :, k0 + 2])
            cand = plate_cells[0] & plate_cells[1] & plate_cells[2] & same
            # stud paths: no bricks in the steel truss (its members are bonded by plates that span the stud columns of
            # two consecutive layers), and elsewhere a brick needs a part directly above or below it in its own
            # column, otherwise it could only touch its neighbours side by side (loose crown fragments)
            vert = np.zeros((NX, NY), bool)
            if k0 > 0:
                vert |= occ[:, :, k0 - 1]
            if k0 + 3 < NZ:
                vert |= occ[:, :, k0 + 3]
            cand &= vert & ~np.isin(mat[:, :, k0], [13, 14, 16, 17]) & ~np.isin(mat[:, :, k0 + 2], [13, 14, 16, 17])
            for c in np.unique(code[:, :, k0][cand]):
                msk = cand & (code[:, :, k0] == c)
                rects = pack(msk, SZ["brick"], flip=(gi % 2 == 1))
                # only keep bricks bigger than 1x1 when the region is narrow, to keep plate texture on details
                emit(rects, "brick", c, k0)
                for (i, j, w, d) in rects:
                    for t in range(3):
                        used[t][i:i + w, j:j + d] = True
        for t in range(n):
            k = k0 + t
            rem = plate_cells[t] & ~used[t]
            flip = ((k + gi) % 2 == 1)
            for c in np.unique(code[:, :, k][rem]):
                emit(pack(rem & (code[:, :, k] == c), SZ["plate"], flip), "plate", c, k)
            tl = fam[:, :, k] == 2
            for c in np.unique(code[:, :, k][tl]):
                emit(pack(tl & (code[:, :, k] == c), SZ["tile"], flip), "tile", c, k)

    return parts

def floaters(parts):
    cnt = np.zeros(code.shape, bool)
    for q in parts:
        cnt[q["i"]:q["i"] + q["w"], q["j"]:q["j"] + q["d"], q["k"]:q["k"] + q["h"]] = True
    bad = []
    for n, q in enumerate(parts):
        i, j, k, w, d, h = q["i"], q["j"], q["k"], q["w"], q["d"], q["h"]
        if k == 0:
            continue
        below = cnt[i:i + w, j:j + d, k - 1].any()
        above = (q["part"] not in STUDLESS) and k + h < NZ and cnt[i:i + w, j:j + d, k + h].any()
        if not below and not above:
            bad.append(q)
    return bad

for it in range(6):
    parts = slope_parts + build(code)
    bad = floaters(parts)
    print(f"pass {it}: {len(parts)} parts, {len(bad)} unconnected")
    if not bad:
        break
    if it == 0 and os.environ.get("BR_DEBUG"):
        np.save("work/dbg_floaters.npy", np.array([[q["i"], q["j"], q["k"], q["w"], q["d"], q["h"]] for q in bad]))
    for q in bad:
        i, j, k, w, d, h = q["i"], q["j"], q["k"], q["w"], q["d"], q["h"]
        if q["part"] == CHEESE:
            slope_parts.remove(q)
            continue
        cells = (slice(i, i + w), slice(j, j + d), slice(k, k + h))
        hidden_only = (kind[cells] == HIDDEN).all()
        small = w * d <= 2
        if hidden_only or small or q["part"] in (ROUND_PLATE, ROUND_BRICK) or (kind[cells] == LEAF).all():
            code[cells] = -1
        else:
            occ_now = code >= 0
            for ii in range(i, i + w):
                for jj in range(j, j + d):
                    kk = k - 1
                    while kk >= 0 and not occ_now[ii, jj, kk]:
                        code[ii, jj, kk] = 72; kind[ii, jj, kk] = HIDDEN; kk -= 1
print("parts", len(parts))

# ------------------------------------------------------------------ 4b. stud paths to the base (global check)
# Same rule as _tools/check_project.py: parts are joined when one sits on the studs of another (tiles and cheese slopes
# have no studs on top). Tiny vegetation islands are dropped; every other island gets the shortest support column down
# to a grounded part (trunk colour under vegetation, dark grey elsewhere).
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def island_labels(parts):
    n = len(parts)
    P = np.array([[q["i"], q["j"], q["k"], q["w"], q["d"], q["h"]] for q in parts])
    sl = np.array([q["part"] in STUDLESS for q in parts])
    owner = np.full((NZ + 1, NX, NY), -1, np.int32)
    for idx, (i, j, k, w, d, h) in enumerate(P):
        owner[k:k + h, i:i + w, j:j + d] = idx
    rows, cols = [], []
    for idx, (i, j, k, w, d, h) in enumerate(P):
        if sl[idx] or k + h >= NZ:
            continue
        bb = owner[k + h, i:i + w, j:j + d].ravel(); bb = np.unique(bb[bb >= 0]); bb = bb[P[bb, 2] == k + h]
        rows += [idx] * len(bb); cols += bb.tolist()
    g = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    nc, lab = connected_components(g, directed=False)
    gr = np.zeros(nc, bool); gr[np.unique(lab[P[:, 2] == 0])] = True
    return P, sl, owner, lab, gr
for rep in range(5):
    P, sl, owner, lab, gr = island_labels(parts)
    lost = ~gr[lab]
    if rep == 0 and os.environ.get("BR_DEBUG"):
        np.savez_compressed("work/dbg_islands.npz", P=P, lost=lost, lab=lab,
                            part=np.array([q["part"] for q in parts]), color=np.array([q["color"] for q in parts]))
    print(f"stud paths, pass {rep}: {int(lost.sum())} of {len(parts)} parts without a path to the base, "
          f"{len(np.unique(lab[lost]))} islands")
    if not lost.any():
        break
    dropped = supported = 0
    for L in np.unique(lab[lost]):
        qq = np.nonzero(lab == L)[0]
        isveg = np.mean([mat[P[q, 0], P[q, 1], P[q, 2]] == M_VEG for q in qq]) > 0.5
        if isveg and len(qq) < 60:
            for q in qq:
                i, j, k, w, d, h = P[q]; code[i:i + w, j:j + d, k:k + h] = -1
                if parts[q]["part"] == CHEESE and parts[q] in slope_parts:
                    slope_parts.remove(parts[q])
            dropped += 1; continue
        # steel truss islands: a cleat (two plate cells) above or below a side-by-side joint with a grounded part
        isst = np.mean([mat[P[q, 0], P[q, 1], P[q, 2]] in (13, 14, 15, 16, 17) for q in qq]) > 0.5
        done = False
        if isst:
            for q in qq:
                i, j, k, w, d, h = P[q]
                for ii in range(i, i + w):
                    for jj in range(j, j + d):
                        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            i2, j2 = ii + di, jj + dj
                            if done or not (0 <= i2 < NX and 0 <= j2 < NY):
                                continue
                            for kk in range(k, k + h):
                                o2 = owner[kk, i2, j2]
                                if done or o2 < 0 or not gr[lab[o2]] or sl[o2]:
                                    continue
                                for kc in (kk + 1, kk - 1):
                                    if 0 < kc < NZ and code[ii, jj, kc] < 0 and code[i2, j2, kc] < 0:
                                        for (a_, b_) in ((ii, jj), (i2, j2)):
                                            code[a_, b_, kc] = parts[q]["color"]; kind[a_, b_, kc] = SOLID; mat[a_, b_, kc] = 13
                                        done = True; break
            if done:
                supported += 1; continue
            if len(qq) < 12:                                 # small loose truss piece: leave it out (no long stilts)
                for q in qq:
                    i, j, k, w, d, h = P[q]; code[i:i + w, j:j + d, k:k + h] = -1
                dropped += 1; continue
        best = None
        inisl = np.zeros(len(parts), bool); inisl[qq] = True
        cols_ = {}
        for q in qq:                                   # lowest island cell per column
            i, j, k, w, d, h = P[q]
            for ii in range(i, i + w):
                for jj in range(j, j + d):
                    if k > 0 and ((ii, jj) not in cols_ or k < cols_[(ii, jj)]):
                        cols_[(ii, jj)] = k
        for (ii, jj), k in cols_.items():
            kk = k - 1
            while kk >= 0 and k - kk < 160 and (owner[kk, ii, jj] < 0 or inisl[owner[kk, ii, jj]]):
                if owner[kk, ii, jj] >= 0:
                    k = kk                                 # island cell lower down: support from there
                kk -= 1
            if kk < 0 or owner[kk, ii, jj] < 0:
                continue
            ob = owner[kk, ii, jj]
            if gr[lab[ob]] and not sl[ob] and (best is None or k - 1 - kk < best[0]) and (not isst or k - 1 - kk <= 12):
                best = (k - 1 - kk, ii, jj, kk + 1, k)
        if best is not None:
            _, ii, jj, k0, k1 = best
            code[ii, jj, k0:k1] = 70 if isveg else 72; kind[ii, jj, k0:k1] = SOLID
            mat[ii, jj, k0:k1] = M_VEG if isveg else mat[ii, jj, k1]
            supported += 1
    print(f"  dropped {dropped} small vegetation islands, added {supported} support columns")
    parts = slope_parts + build(code)
print("parts", len(parts))

# ------------------------------------------------------------------ 5. LDraw output
from ldraw_lib import bbox
ymax = {}
def part_ymax(p):
    if p not in ymax:
        ymax[p] = float(bbox(p + ".dat")[1][1])
    return ymax[p]
def desc(p):
    if p not in NAMES:
        from ldraw_lib import find
        f = find(p + ".dat"); NAMES[p] = open(f, encoding="utf-8", errors="replace").readline()[2:].strip() if f else p
    return NAMES[p]

cx, cz = NX * 10, NY * 10
parts.sort(key=lambda q: (q["k"], q["j"], q["i"]))
title = cfg.get("name", "Model"); slug = cfg.get("slug", "model")
lines = [f"0 {title} - LEGO model generated from Geobasis NRW Digitaler Zwilling data",
         f"0 Name: {slug}.ldr", "0 Author: generated (Claude Code pipeline)",
         "0 !LICENSE Model derived from data under Datenlizenz Deutschland - Zero - Version 2.0 (Geobasis NRW)",
         f"0 // scale 1 stud = {cfg['stud_m']} m (approx. 1:{int(round(cfg['stud_m'] * 1000 / 8))}), footprint {NX} x {NY} studs",
         ""]
cur_k = None
viewer = []
for q in parts:
    if cur_k is not None and q["k"] != cur_k:
        lines.append("0 STEP")
    cur_k = q["k"]
    X = (q["i"] + q["w"] / 2) * 20 - cx
    Z = -(q["j"] + q["d"] / 2) * 20 + cz
    Yb = -q["k"] * 8
    Y = Yb - part_ymax(q["part"])
    r = q["rot"] or (1, 0, 0, 0, 1, 0, 0, 0, 1)
    lines.append("1 %d %g %g %g %s %s.dat" % (q["color"], X, Y, Z, " ".join(str(v) for v in r), q["part"]))
lines.append("0 STEP")
lpath = os.path.join(outdir, f"{slug}.ldr")
open(lpath, "w").write("\n".join(lines) + "\n")

# BOM
bom = Counter((q["part"], q["color"]) for q in parts)
with open(os.path.join(outdir, "parts_list.csv"), "w") as f:
    f.write("ldraw_part,description,ldraw_color,color_name,quantity\n")
    for (p, c), n in sorted(bom.items(), key=lambda t: (-t[1])):
        f.write(f"{p},\"{desc(p)}\",{c},{LEGO.get(c, ('?',))[0]},{n}\n")

# compact viewer data
ptypes = sorted({q["part"] for q in parts}); pidx = {p: n for n, p in enumerate(ptypes)}
ctypes = sorted({q["color"] for q in parts}); cidx = {c: n for n, c in enumerate(ctypes)}
DIRCODE = {None: 0, (0, 0, 1, 0, 1, 0, -1, 0, 0): 1, ROT["N"]: 0, ROT["S"]: 2, ROT["E"]: 3, ROT["W"]: 1}
castle_col = np.isin(mat, CHURCH_MATS).any(2)
def group(q):
    """0 plinth+nameplate, 1 terrain, 2 church, 3 vegetation"""
    if q["k"] < PL:
        return 0
    mv = mat[q["i"], q["j"], q["k"]]
    if mv == M_VEG:
        return 3
    if mv in CHURCH_MATS or (mv == 0 and castle_col[q["i"], q["j"]]):
        return 2
    return 1
arr = np.array([[pidx[q["part"]], cidx[q["color"]], q["i"], q["j"], q["k"], q["w"], q["d"], q["h"],
                 DIRCODE.get(q["rot"], 0), group(q)] for q in parts], np.int16)
np.save(os.path.join(outdir, "parts.npy"), arr)
json.dump({"ptypes": ptypes, "pdesc": {p: desc(p) for p in ptypes}, "colors": {int(c): LEGO[c] for c in ctypes},
           "ctypes": [int(c) for c in ctypes], "dims": [NX, NY, NZ], "plinth": PL,
           "stud_m": cfg["stud_m"]}, open(os.path.join(outdir, "parts_meta.json"), "w"))
st = Counter(q["part"] for q in parts)
print("wrote", lpath, "unique part types", len(ptypes), "colours", len(ctypes))
print("top parts", st.most_common(12))
