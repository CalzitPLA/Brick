"""Top of the Nikolaikirche tower above the lantern cap: neck, gilded ball, gilded star, the Krönchen and the vane.

The Krönchen (lukas-siegen.de): an eight-pointed crown, 2.35 m across at the rim, 1.90 m high, wind arrow almost
3 m long. Here 7 studs (2.8 m) across so the openwork reads at brick scale, rim at 334.4 m like the laser scan,
eight fleurons (tall on the axes, short on the diagonals) and a 7-stud (2.8 m) arrow. Heights follow the laser-scan
profile of the tower (work/tower_profile.png). Every shape is chosen so the packed plates interlock
(work/dev/connect.py checks that every part is connected to the base).

build_top(put, ic, jc, k, Z0, H) -> (kc0, kr, kv): first crown layer, first fleuron layer, vane layer.
"""
SOLID, TRUNK, CONE = 1, 4, 7
M_SPIRE, M_GOLD = 10, 11
GOLD = 297


def oct7(a, b): return abs(a) <= 3 and abs(b) <= 3 and abs(a) + abs(b) <= 4
def oct5(a, b): return abs(a) <= 2 and abs(b) <= 2 and abs(a) + abs(b) <= 3
def band(a, b): return oct7(a, b) and max(abs(a), abs(b)) >= 2           # 2-stud wide ring
def ring(a, b):                                                            # 4-connected outline of oct7
    return oct7(a, b) and not all(oct7(a + x, b + y) for x in (-1, 0, 1) for y in (-1, 0, 1))
POSTS = [(3, 0), (-3, 0), (0, 3), (0, -3), (2, 2), (2, -2), (-2, 2), (-2, -2)]


def build_top(put, ic, jc, k, Z0, H):
    z = lambda kk: Z0 + (kk + 0.5) * H
    while z(k) < 328.0:                                                    # copper neck
        put(ic, jc, k, 378, TRUNK, M_SPIRE); k += 1
    for lay in ("c", "p", "f", "f", "f", "f", "p", "c"):                  # gilded ball
        for a in range(-1, 2):
            for b in range(-1, 2):
                if lay == "f" or (lay == "p" and abs(a) + abs(b) <= 1) or (lay == "c" and a == b == 0):
                    put(ic + a, jc + b, k, GOLD, TRUNK if lay == "c" else SOLID, M_GOLD)
        k += 1
    while z(k) < 330.3:                                                    # mast
        put(ic, jc, k, GOLD, TRUNK, M_GOLD); k += 1
    for (ln, wd) in ((3, 1), (3, 3), (1, 3)):                              # gilded star on the mast
        for a in range(-(ln // 2), ln // 2 + 1):
            for b in range(-(wd // 2), wd // 2 + 1):
                put(ic + a, jc + b, k, GOLD, SOLID, M_GOLD)
        k += 1
    while z(k) < 333.0:
        put(ic, jc, k, GOLD, TRUNK, M_GOLD); k += 1
    # crown: 3 -> 5 -> 7 bowl, band, eight posts with openings, band + outline rim, eight fleurons
    kc0 = k
    CR = [lambda a, b: abs(a) <= 1 and abs(b) <= 1, oct5, oct7, band, "post", "post", "post", band, ring]
    for r, f in enumerate(CR):
        for a in range(-3, 4):
            for b in range(-3, 4):
                if f == "post":
                    if (a, b) in POSTS:
                        put(ic + a, jc + b, kc0 + r, GOLD, TRUNK, M_GOLD)
                elif f(a, b):
                    put(ic + a, jc + b, kc0 + r, GOLD, SOLID, M_GOLD)
    kr = kc0 + len(CR)
    for (a, b) in POSTS:                                                   # fleurons
        q0 = kr
        if a == 0 or b == 0:
            put(ic + a, jc + b, kr, GOLD, TRUNK, M_GOLD); q0 += 1
        for q in range(3):
            put(ic + a, jc + b, q0 + q, GOLD, CONE, M_GOLD)
    kk = kc0 + 3
    while z(kk) < 335.7:                                                   # the mast runs up through the crown
        put(ic, jc, kk, GOLD, TRUNK, M_GOLD); kk += 1
    kv = kk                                                                # vane: tail under two staggered bars
    for b in (-1, 0, 1):
        put(ic - 3, jc + b, kv - 1, GOLD, SOLID, M_GOLD)
    for a in range(-3, 3):
        put(ic + a, jc, kv, GOLD, SOLID, M_GOLD)
    for a in range(-2, 4):
        put(ic + a, jc, kv + 1, GOLD, SOLID, M_GOLD)
    put(ic, jc, kv + 2, GOLD, TRUNK, M_GOLD)                               # star on top
    for q in range(3):
        put(ic, jc, kv + 3 + q, GOLD, CONE, M_GOLD)
    return kc0, kr, kv
