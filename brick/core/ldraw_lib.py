"""Minimal LDraw library reader: resolves sub-files and returns triangle soups.

load(name) -> (tris float32 (n,3,3) in LDU, colors int32 (n,)); colour 16 = inherit.
Only geometry (line types 1, 3, 4) is used; edge lines are ignored.
"""
import os, numpy as np
from functools import lru_cache

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ldraw", "ldraw")
DIRS = ["parts", "p", "models", "unofficial/parts", "unofficial/p"]

def find(name):
    n = name.strip().replace("\\", "/").lower()
    for d in DIRS:
        p = os.path.join(LIB, d, n)
        if os.path.exists(p):
            return p
    return None

@lru_cache(maxsize=None)
def load(name, lowres=False):
    path = find(name)
    if path is None:
        return np.zeros((0, 3, 3), np.float32), np.zeros(0, np.int32)
    T, C = [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            t = line.split()
            if not t:
                continue
            if t[0] == "1" and len(t) >= 15:
                c = int(t[1]); x, y, z = map(float, t[2:5]); M = np.array(list(map(float, t[5:14]))).reshape(3, 3)
                sub = " ".join(t[14:])
                if lowres and sub.lower().replace("\\", "/") in ("stud.dat", "stud2.dat"):
                    sub = "stud-lowres.dat" if find("stud-lowres.dat") else sub
                st, sc = load(sub, lowres)
                if len(st):
                    T.append((st @ M.T + np.array([x, y, z])).astype(np.float32))
                    C.append(np.where(sc == 16, c, sc))
            elif t[0] == "3" and len(t) >= 11:
                T.append(np.array(list(map(float, t[2:11])), np.float32).reshape(1, 3, 3)); C.append(np.array([int(t[1])]))
            elif t[0] == "4" and len(t) >= 14:
                q = np.array(list(map(float, t[2:14])), np.float32).reshape(4, 3)
                T.append(np.stack([q[[0, 1, 2]], q[[0, 2, 3]]])); C.append(np.array([int(t[1])] * 2))
    if not T:
        return np.zeros((0, 3, 3), np.float32), np.zeros(0, np.int32)
    return np.concatenate(T), np.concatenate(C).astype(np.int32)

def bbox(name):
    T, _ = load(name)
    v = T.reshape(-1, 3)
    return v.min(0), v.max(0)
