"""Join the two parts of the Bonn diorama on one L-shaped black plinth with gold name plates.

Part A (Markt with the Altes Rathaus) lies along the long side; Part B (Bonngasse with the Beethoven-Haus) sits behind
its west end, 3 studs apart (footprint 237 x 192 studs = extended station 256 x 192). Both main facades face west (-i), the side with the name plates:
"BONN · ALTES RATHAUS" in front of part A and "BEETHOVEN" in front of part B (5x7 letters, read from the west side).
Usage: compose.py pipeline/config.json work/model_A.npz work/model_B.npz work/model.npz
"""
import json, sys, numpy as np

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = 0, 1, 2, 3, 4, 5, 6, 7
M_PLINTH, M_LET = 6, 8
cfg = json.load(open(sys.argv[1]))
A, B = np.load(sys.argv[2]), np.load(sys.argv[3]); out = sys.argv[4]
MW, ME, MS, GAP, MN, PL = 10, 2, 2, 3, 2, 6
def used(m):
    o = m["code"] >= 0
    return int(np.nonzero(o.any((0, 1)))[0].max()) + 1
nxA, nyA, _ = A["code"].shape; nxB, nyB, _ = B["code"].shape
nzA, nzB = used(A), used(B)
NX = MW + max(nxA, nxB) + ME
jB0 = MS + nyA + GAP
NY = jB0 + nyB + MN
NZ = PL + max(nzA, nzB)
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8); mat = np.zeros((NX, NY, NZ), np.uint8)
for m, i0, j0, nz in ((A, MW, MS, nzA), (B, MW, jB0, nzB)):
    nx, ny = m["code"].shape[:2]
    code[i0:i0 + nx, j0:j0 + ny, PL:PL + nz] = m["code"][:, :, :nz]
    kind[i0:i0 + nx, j0:j0 + ny, PL:PL + nz] = m["kind"][:, :, :nz]
    mat[i0:i0 + nx, j0:j0 + ny, PL:PL + nz] = m["mat"][:, :, :nz]
# L-shaped plinth footprint
fp = np.zeros((NX, NY), bool)
fp[:MW + nxA + ME, :jB0] = True
fp[:MW + nxB + ME, MS + nyA:] = True
covered = np.zeros((NX, NY), bool)
covered[MW:MW + nxA, MS:MS + nyA] = True; covered[MW:MW + nxB, jB0:jB0 + nyB] = True
for k in range(PL):
    code[fp, k] = 0; kind[fp, k] = HIDDEN; mat[fp, k] = M_PLINTH
kind[fp & ~covered, PL - 1] = TILE
edge = fp & ~(np.roll(fp, 1, 0) & np.roll(fp, -1, 0) & np.roll(fp, 1, 1) & np.roll(fp, -1, 1))
edge[[0, -1], :] |= fp[[0, -1], :]; edge[:, [0, -1]] |= fp[:, [0, -1]]
for k in range(PL - 1):
    kind[edge, k] = SOLID
FONT = {
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "V": ["1...1", "1...1", "1...1", "1...1", ".1.1.", ".1.1.", "..1.."],
    "·": ["...", "...", "...", ".1.", "...", "...", "..."],
    " ": ["..."] * 7,
}
def stamp(text, jmid):
    """letters in the west margin, read from the west: top of the glyph towards +i, reading direction -j"""
    gl = [FONT[ch] for ch in text]
    total = sum(len(g[0]) for g in gl) + len(gl) - 1
    jc = int(jmid + total // 2)
    for g in gl:
        for r in range(7):
            for c_, ch in enumerate(g[r]):
                if ch == "1":
                    i, j = 1 + (6 - r) + (MW - 9) // 2, jc - c_
                    code[i, j, PL - 1] = 297; kind[i, j, PL - 1] = LETTER; mat[i, j, PL - 1] = M_LET
        jc -= len(g[0]) + 1
    return total
tA = stamp("BONN · ALTES RATHAUS", MS + nyA / 2)
tB = stamp("BEETHOVEN", jB0 + nyB / 2)
print("letters", tA, tB, "studs long")
cfg_out = dict(cfg); cfg_out.pop("parts", None)
cfg_out["layout"] = {"A": [MW, MS], "B": [MW, jB0], "plinth": PL}
np.savez_compressed(out, code=code, kind=kind, mat=mat, plinth=PL, cfg=json.dumps(cfg_out), foot=fp)
occ = code >= 0
print("model grid", code.shape, f"= {NX * 0.8:.0f} x {NY * 0.8:.0f} cm footprint, {NZ * 0.32:.1f} cm high;",
      "voxels", int(occ.sum()), "visible", int((occ & (kind != HIDDEN)).sum()))
