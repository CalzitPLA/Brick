#!/usr/bin/env python3
"""fix_connectivity.py – make every part of a brick model reachable from the base through stud connections.

Runs on a project's finished brick list (output/parts.npy + output/parts_meta.json, written by bricks.py) and
rewrites the four brick outputs in place: parts.npy, parts_meta.json, <slug>.ldr, parts_list.csv. Run it after
bricks.py and before render_blender.py / layer_guide.py / make_site.py (they all read parts.npy + parts_meta.json;
make_site copies the .ldr and parts_list.csv). Pure python3 + numpy (NumPy 1 and 2), ~150 MB RAM for 100k parts,
a few seconds; fine on the laptop. Read-only on everything except the project folder named on the command line.

Usage (from anywhere; PROJECT = the project folder):
    python3 -I _tools/fix_connectivity.py PROJECT --dry-run      # report only, writes nothing
    python3 -I _tools/fix_connectivity.py PROJECT                # fix; originals go to work/connectivity_backup_<time>/
  options: --min-veg N (drop unreachable vegetation islands with fewer than N parts, default 5)
           --interior-color C (LDraw colour of hidden support, default 72 Dark Bluish Gray as in bricks.py)
           --trunk-color C (default: most common colour of round 1x1 bricks in the vegetation, else 70)
           --model PATH|none (solid model for the "hidden" test, default work/model.npz when its grid = parts dims)
           --visible-cost W (cost of one visible support cell vs. one hidden cell, default 8)
  Idempotent: a second run finds nothing to do and writes nothing. After a new bricks.py run, run it again.
  Then: renders, layer_guide, make_site, add_buildup_play.py --apply, update part counts in e-mail/site texts,
  and check with check_project.py (line "Baubarkeit").

Layout of parts.npy (confirmed in bricks.py of Oberes_Schloss_Siegen, Schloss_Burg_Solingen, ENC_Uni_Siegen):
  int16 rows [ptype index, colour index, i, j, k, w, d, h, dir, group]; i/j in studs, k/h in plates (cheese
  slope h=2, brick h=3); dir 0 = identity, 1 = turned 90 deg (w < d, or cheese facing W), 2 = cheese S, 3 = cheese E;
  group 0 plinth, 1 terrain, 2 building, 3 vegetation. parts_meta.json: ptypes, pdesc, colors {code: [name, rgb]},
  ctypes, dims [NX, NY, NZ], plinth, stud_m. Rows and .ldr part lines are both sorted by (k, j, i); the .ldr lines of
  unchanged parts are kept verbatim (checked part by part, otherwise all lines are regenerated from the rows).

Connectivity (exactly the definition of check_project.py, line "Baubarkeit"): two parts are connected when a cell
at the top of the lower part is the bottom cell of the upper part, unless the lower part is studless (description
matches "Tile" without "Round", or "Slope Brick 31" = cheese slope). A part is reachable when its component holds
a part at layer 0. bricks.py only checks local contact (something directly above or below), so 1x1 stacks that
lean on neighbours, crowns lifted off their trunks and terrain carpets over the hollowed hill stay unreachable.

Approach (rounds until nothing floats or nothing changes; islands processed lowest first, each fix joins the
island to the reachable set at once so later islands can build on it):
  1. components with union-find over stud contacts; unreachable vegetation islands with < --min-veg parts are
     dropped (crumbs of foliage; supporting them would cost more parts than they have).
  2. candidates for every other island, all scored in "parts added + visible-cost x visible cells":
     - bridging plate (usually 1 part): a 1x2/1x3/1x4 plate in empty cells directly under a bottom cell (or on a
       stud-carrying top cell) of the island, reaching sideways under/onto a reachable part. This is the common
       fix for terrain carpets and roof pieces that only touch their neighbours at the side.
     - support column: from a bottom cell a ray goes down through empty cells to the first part below (from a
       stud-carrying top cell up to the first part above: the island then hangs from it). Hidden columns use
       1x1x5 (2453b) / 1x1x3 (14716) / 1x1 bricks + plates in the interior colour, visible ones 1x1 bricks + plates
       in the colour of the part they hold (eaves, overhangs). A tile or 1x1 cheese slope under the column is
       split into a 1x1 plate under the column + tiles around it (only if every piece keeps a reachable support).
     - hidden = inside the solid model (work/model.npz: code >= 0 and kind HIDDEN, i.e. the hollowed interior of
       buildings, hill and crowns); without model.npz: material above and on all four sides within 30 studs.
     - buildings, terrain, plinth: 1 + n/100 supports (max 6, at least 4 studs apart).
     - vegetation (tree crowns): one trunk (two above 800 parts, three above 2000) of round 1x1 bricks + round
       plates in trunk colour; rays onto an existing trunk (= the trunk is extended up into the crown) and near the
       crown centre are preferred; short gaps onto other foliage (<= 4 plates) use the crown's own colour.
     - when nothing reaches a reachable part, the cheapest column onto another floating island merges the two and
       the next round continues from there.
  3. new parts get the group of the part they hold; part types/colours are added to the meta when new.
  Report: floating parts per checker group before/after; parts added (and how many of them are visible), removed,
  columns, bridges, tile conversions, unsolved islands – per category (Sockel/Gelände/Gebäude/Vegetation).

Per-project notes (read and dry-run 2026-11-28; tool NOT applied there – the main session decides):
  - Oberes_Schloss_Siegen: applied 2026-11-28 (work/fix_connectivity.log): 36.1 % -> 0 floating, 93,784 -> 95,258
    parts (1,204 hidden bridging plates, 360 columns incl. 214 trunks, 1,613 parts of foliage crumbs dropped).
  - Schloss_Burg_Solingen: same bricks.py output section, work/model.npz with the parts grid and kind HIDDEN = 3
    (written in the same run as parts.npy, 27.11. 09:04). Dry run: 7.9 % (building island 119) -> 0 floating,
    118,397 -> 120,596 parts (+2,199; already above the 90k guide, README reason exists for trees/terrain);
    25 added building parts are visible (supports under overhangs in the facade colour: look at the renders).
        python3 -I _tools/fix_connectivity.py Schloss_Burg_Solingen
        ACQ_GPU=0 _tools/cluster.sh bg Schloss_Burg_Solingen '<its render / layer_guide / make_site commands>'
        python3 -I _tools/add_buildup_play.py --apply Schloss_Burg_Solingen
    Its e-mail is already sent: page/zip change, so the site must be re-uploaded (W5); the sent e-mail stays.
  - ENC_Uni_Siegen (/home/nemo/Documents/Me/Uni_Siegen/ENC_Uni_Siegen): same layout, model.npz 14:17 vs parts.npy
    14:18 (same run). Dry run: 20.1 % (building island 102) -> 0 floating, 68,990 -> 71,624 parts (+2,634, mostly
    trunks: 1,967 visible vegetation parts, the campus trees get trunks up into their crowns; 735 crumbs dropped).
        python3 -I _tools/fix_connectivity.py /home/nemo/Documents/Me/Uni_Siegen/ENC_Uni_Siegen
    then its renders/layer_guide/make_site on mahler (cluster.sh finds it under Me/Uni_Siegen) and
    add_buildup_play.py --apply; e-mail already sent (as above).
  - Any project: the run prints "ldr lines kept verbatim" (else it regenerates all lines from the rows – compare a
    few with the backup). After the fix, update the part count in the e-mail (subject, Eckdaten) and README; the
    site takes it from parts.npy. Renders change where trunks were added (crowns no longer float).
"""
import argparse, glob, json, os, re, shutil, sys, time
from collections import Counter, defaultdict
import numpy as np

GROUPS = {0: "Sockel", 1: "Gelände", 2: "Gebäude", 3: "Vegetation"}
FALLBACK_DESC = {"3070b": "Tile  1 x  1 with Groove", "3069b": "Tile  1 x  2 with Groove", "63864": "Tile  1 x  3",
                 "2431": "Tile  1 x  4 with Groove", "6636": "Tile  1 x  6", "4162": "Tile  1 x  8",
                 "3068b": "Tile  2 x  2 with Groove", "26603": "Tile  2 x  3", "87079": "Tile  2 x  4", "69729": "Tile  2 x  6",
                 "3005": "Brick  1 x  1", "3024": "Plate  1 x  1", "3023b": "Plate  1 x  2", "3623": "Plate  1 x  3",
                 "3710": "Plate  1 x  4", "2453b": "Brick  1 x  1 x  5 with Solid Stud", "14716": "Brick  1 x  1 x  3",
                 "3062b": "Brick  1 x  1 Round with Hollow Stud", "6141": "Plate  1 x  1 Round"}
FALLBACK_COLORS = {72: ["Dark Bluish Gray", [108, 110, 104]], 70: ["Reddish Brown", [88, 42, 18]],
                   71: ["Light Bluish Gray", [160, 165, 169]], 0: ["Black", [27, 42, 52]]}
ROTS = {0: "1 0 0 0 1 0 0 0 1", 1: "0 0 1 0 1 0 -1 0 0", 2: "-1 0 0 0 1 0 0 0 -1", 3: "0 0 -1 0 1 0 1 0 0"}
GROUND = -2
TILES = {(1, 1): "3070b", (1, 2): "3069b", (1, 3): "63864", (1, 4): "2431", (1, 6): "6636", (1, 8): "4162",
         (2, 2): "3068b", (2, 3): "26603", (2, 4): "87079", (2, 6): "69729"}          # as in bricks.py
TILE_SIZES = sorted({s for a, b in TILES for s in ((a, b), (b, a))}, key=lambda s: (-s[0] * s[1], -max(s)))


def is_studless(desc):
    return bool(re.search(r"\bTile\b|Slope Brick 31", desc)) and "Round" not in desc


class Model:
    """Parts as parallel python lists/arrays; rows can be removed (keep=False), changed or appended."""

    def __init__(self, out, model_path, args):
        self.out = out
        self.meta = json.load(open(os.path.join(out, "parts_meta.json"), encoding="utf-8"))
        a = np.load(os.path.join(out, "parts.npy")).astype(np.int64)
        if a.ndim != 2 or a.shape[1] < 10:
            sys.exit(f"unexpected parts.npy shape {a.shape}")
        self.n0 = len(a)
        m = self.meta
        self.NX, self.NY, self.NZ = [int(v) for v in m["dims"]]
        self.PL = int(m.get("plinth", 0))
        self.pdesc = dict(m.get("pdesc", {}))
        self.colors = {int(k): v for k, v in m.get("colors", {}).items()}
        pt, ct = m["ptypes"], [int(c) for c in m["ctypes"]]
        self.part = [pt[p] for p in a[:, 0]]
        self.col = [ct[c] for c in a[:, 1]]
        self.geo = a[:, 2:10].tolist()            # i j k w d h dir group
        self.keep = [True] * len(a)
        self.line = [None] * len(a)               # verbatim .ldr line or None (regenerate)
        self.studless = [is_studless(self.pdesc.get(p, "")) for p in self.part]
        self.ymax = {}
        self._read_ldr()
        self._read_csv_desc()
        # hidden-cell test
        self.hidden = None
        if model_path and os.path.isfile(model_path):
            try:
                z = np.load(model_path)
                code = z["code"]
                if tuple(code.shape) == (self.NX, self.NY, self.NZ):
                    # interior = occupied in the solid model and not a visible surface cell (kind HIDDEN = 3 in
                    # stylize/bricks.py); cells of removed visible parts are therefore not hidden
                    self.hidden = (code >= 0) & ((z["kind"] == 3) if "kind" in z.files else True)
                    self.hidden_src = f"solid model {model_path}" + (" (kind HIDDEN)" if "kind" in z.files else "")
                else:
                    print(f"note: {model_path} grid {code.shape} != parts dims {m['dims']}: heuristic hidden test")
            except (KeyError, ValueError, OSError) as e:
                print(f"note: cannot use {model_path} ({e}): heuristic hidden test")
        if self.hidden is None:
            self.hidden = self._enclosed()
            self.hidden_src = "enclosure heuristic"
        hc = np.zeros((self.NX, self.NY, self.NZ + 1), np.int16)
        np.cumsum(self.hidden, axis=2, out=hc[:, :, 1:])
        self.hcum = hc
        # project colours/parts
        self.interior = args.interior_color
        tc = Counter(self.col[q] for q in range(len(a))
                     if self.geo[q][7] == 3 and re.search(r"Brick\s+1 x\s+1 Round", self.pdesc.get(self.part[q], "")))
        self.trunk_col = args.trunk_color if args.trunk_color is not None else (tc.most_common(1)[0][0] if tc else 70)
        rb = [p for p in self.pdesc if re.match(r"Brick\s+1 x\s+1 Round with Hollow Stud", self.pdesc[p])]
        rp = [p for p in self.pdesc if re.match(r"Plate\s+1 x\s+1 Round$", self.pdesc[p])]
        self.round_brick = "3062b" if "3062b" in self.pdesc or not rb else rb[0]
        self.round_plate = "6141" if "6141" in self.pdesc or not rp else rp[0]

    # ---------------------------------------------------------------------------------------------- inputs
    def _ldr_path(self):
        cands = sorted(glob.glob(os.path.join(self.out, "*.ldr")))
        if len(cands) == 1:
            return cands[0]
        slug = None
        cfgp = os.path.join(os.path.dirname(self.out.rstrip("/")), "pipeline", "config.json")
        if os.path.isfile(cfgp):
            slug = json.load(open(cfgp, encoding="utf-8")).get("slug")
        for c in cands:
            if slug and os.path.basename(c) == f"{slug}.ldr":
                return c
        return cands[0] if cands else None

    def _read_ldr(self):
        self.ldr = self._ldr_path()
        self.header = []
        self.verbatim = False
        if not self.ldr:
            print("note: no .ldr in", self.out, "- it will be written from the rows")
            return
        lines = open(self.ldr, encoding="utf-8", errors="replace").read().splitlines()
        first = next((n for n, l in enumerate(lines) if l.startswith("1 ")), len(lines))
        self.header = lines[:first]
        if self.header and self.header[-1].strip() == "0 STEP":
            self.header = self.header[:-1]
        plines = [l for l in lines if l.startswith("1 ")]
        ok = len(plines) == len(self.part)
        cx, cz = self.NX * 10, self.NY * 10
        for q, l in enumerate(plines if ok else []):
            t = l.split()
            i, j, k, w, d, h, r, g = self.geo[q]
            name = t[-1][:-4] if t[-1].lower().endswith(".dat") else t[-1]
            X, Y, Z = float(t[2]), float(t[3]), float(t[4])
            if (name != self.part[q] or int(t[1]) != self.col[q] or abs(X - ((i + w / 2) * 20 - cx)) > 0.01
                    or abs(Z - (-(j + d / 2) * 20 + cz)) > 0.01):
                ok = False
                break
            self.ymax.setdefault(name, -(Y + 8 * k))
        if ok:
            self.line = plines
            self.verbatim = True
        else:
            print("WARNING: .ldr part lines do not match parts.npy row by row; all lines will be regenerated")
            self.ymax = {}          # LDraw y offset = 8 x height in plates (bricks.py convention)

    def _read_csv_desc(self):
        p = os.path.join(self.out, "parts_list.csv")
        self.csv_desc = {}
        if os.path.isfile(p):
            import csv
            with open(p, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    self.csv_desc[row.get("ldraw_part")] = row.get("description")

    def _enclosed(self, R=30):
        occ = self.grid() >= 0
        hid = np.zeros_like(occ)
        above = np.flip(np.logical_or.accumulate(np.flip(occ, 2), 2), 2)
        hid[:, :, :-1] = above[:, :, 1:]
        for ax in (0, 1):
            for flip in (False, True):
                o = np.flip(occ, ax) if flip else occ
                # occupied within R cells in front (excluding the cell itself)
                c = np.cumsum(o, axis=ax, dtype=np.int32)
                n = o.shape[ax]
                cpad = np.concatenate([c, np.repeat(np.take(c, [n - 1], axis=ax), R, axis=ax)], axis=ax)
                hi = np.take(cpad, np.arange(n) + R, axis=ax)          # count up to R cells ahead
                ahead = (hi - c) > 0
                if flip:
                    ahead = np.flip(ahead, ax)
                hid &= ahead
        return hid

    # ---------------------------------------------------------------------------------------------- grid
    def grid(self):
        own = np.full((self.NX, self.NY, self.NZ), -1, np.int32)
        for q, (i, j, k, w, d, h, r, g) in enumerate(self.geo):
            if self.keep[q]:
                own[i:i + w, j:j + d, k:k + h] = q
        return own

    def components(self, own):
        """cid per row: GROUND for reachable rows, 0.. for floating components (-1 removed rows)."""
        n = len(self.geo)
        lo, up = own[:, :, :-1], own[:, :, 1:]
        m = (lo >= 0) & (up >= 0) & (lo != up)
        a, b = lo[m].astype(np.int64), up[m].astype(np.int64)
        sl = np.array(self.studless, bool)
        ok = ~sl[a]
        key = np.unique(a[ok] * n + b[ok])
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for x, y in zip((key // n).tolist(), (key % n).tolist()):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[rx] = ry
        roots = [find(q) for q in range(n)]
        grounded = {roots[q] for q in range(n) if self.keep[q] and self.geo[q][2] == 0}
        cid = np.full(n, -1, np.int64)
        ids = {}
        for q in range(n):
            if not self.keep[q]:
                continue
            r = roots[q]
            if r in grounded:
                cid[q] = GROUND
            else:
                cid[q] = ids.setdefault(r, len(ids))
        return cid

    def floating_stats(self, cid):
        st = Counter()
        big_b = 0
        comps = defaultdict(list)
        for q in np.nonzero(cid >= 0)[0].tolist():
            comps[int(cid[q])].append(q)
            st[self.geo[q][7]] += 1
        for v in comps.values():
            if sum(1 for q in v if self.geo[q][7] == 2) > len(v) // 2:
                big_b = max(big_b, len(v))
        return st, len(comps), big_b, comps

    # ---------------------------------------------------------------------------------------------- edits
    def add(self, part, col, i, j, k, w, d, h, r, g):
        self.part.append(part); self.col.append(int(col)); self.geo.append([int(i), int(j), int(k), w, d, h, r, g])
        self.keep.append(True); self.line.append(None)
        self.studless.append(is_studless(self.pdesc.get(part, FALLBACK_DESC.get(part, ""))))
        if part not in self.pdesc:
            self.pdesc[part] = self.csv_desc.get(part) or FALLBACK_DESC.get(part, part)
        if int(col) not in self.colors:
            self.colors[int(col)] = FALLBACK_COLORS.get(int(col), [str(col), [128, 128, 128]])
        return len(self.geo) - 1

    def split_plan(self, q, ci, cj, own, cid):
        """Pieces [(part, i, j, w, d, dir)] that replace studless part q when a column stands on cell (ci, cj):
        a plate under the column, tiles of the same colour on the rest (the surface keeps its look). None when a
        piece would lose its support (every piece needs a reachable stud-carrying part directly below)."""
        i, j, k, w, d, h, r, g = self.geo[q]
        desc = self.pdesc.get(self.part[q], "")
        if "Slope Brick 31" in desc:
            return [("3024", i, j, 1, 1, 0)] if w * d == 1 else None     # second plate on top added by convert()
        if "Tile" not in desc:
            return None
        pieces = [("3024", ci, cj, 1, 1, 0)]
        free = {(a, b) for a in range(i, i + w) for b in range(j, j + d)} - {(ci, cj)}
        for a, b in sorted(free):
            if (a, b) not in free:
                continue
            for tw, td in TILE_SIZES:
                cells = {(a + x, b + y) for x in range(tw) for y in range(td)}
                if cells <= free:
                    free -= cells
                    pieces.append((TILES[(min(tw, td), max(tw, td))], a, b, tw, td, 0 if tw >= td else 1))
                    break
        if k == 0:
            return pieces
        for part, a, b, tw, td, _ in pieces:
            below = own[a:a + tw, b:b + td, k - 1].ravel()
            if not any(p_ >= 0 and p_ != q and not self.studless[p_] and cid[p_] == GROUND for p_ in below.tolist()):
                return None
        return pieces

    def convert(self, q, pieces):
        """Apply a split_plan: row q becomes the first piece, the rest are new rows; returns the new row ids."""
        i, j, k, w, d, h, r, g = self.geo[q]
        cheese = "Slope Brick 31" in self.pdesc.get(self.part[q], "")
        self.line[q] = None
        part, a, b, tw, td, rr = pieces[0]
        self.part[q] = part; self.geo[q] = [a, b, k, tw, td, 1, rr, g]; self.studless[q] = False
        self.pdesc.setdefault(part, self.csv_desc.get(part) or FALLBACK_DESC.get(part, part))
        new = []
        if cheese:
            new.append(self.add("3024", self.col[q], i, j, k + 1, 1, 1, 1, 0, g))
        for part, a, b, tw, td, rr in pieces[1:]:
            new.append(self.add(part, self.col[q], a, b, k, tw, td, 1, rr, g))
        return new

    # ---------------------------------------------------------------------------------------------- outputs
    def line_of(self, q):
        if self.line[q] is not None:
            return self.line[q]
        i, j, k, w, d, h, r, g = self.geo[q]
        p = self.part[q]
        ym = self.ymax.get(p)
        if ym is None:
            ym = 8 * h
        X = (i + w / 2) * 20 - self.NX * 10
        Z = -(j + d / 2) * 20 + self.NY * 10
        Y = -k * 8 - ym
        return "1 %d %g %g %g %s %s.dat" % (self.col[q], X, Y, Z, ROTS.get(r, ROTS[0]), p)

    def write(self, backup_dir):
        out = self.out
        os.makedirs(backup_dir, exist_ok=True)
        for f in ("parts.npy", "parts_meta.json", "parts_list.csv") + ((os.path.basename(self.ldr),) if self.ldr else ()):
            if os.path.isfile(os.path.join(out, f)):
                shutil.copy2(os.path.join(out, f), os.path.join(backup_dir, f))
        rows = [q for q in range(len(self.geo)) if self.keep[q]]
        rows.sort(key=lambda q: (self.geo[q][2], self.geo[q][1], self.geo[q][0]))
        ptypes = sorted({self.part[q] for q in rows})
        ctypes = sorted({self.col[q] for q in rows})
        pidx = {p: n for n, p in enumerate(ptypes)}
        cidx = {c: n for n, c in enumerate(ctypes)}
        arr = np.array([[pidx[self.part[q]], cidx[self.col[q]]] + self.geo[q] for q in rows], np.int16)
        np.save(os.path.join(out, "parts.npy"), arr)
        meta = dict(self.meta)
        meta["ptypes"] = ptypes
        meta["pdesc"] = {p: self.pdesc.get(p, FALLBACK_DESC.get(p, p)) for p in ptypes}
        meta["colors"] = {str(c): self.colors[c] for c in ctypes}
        meta["ctypes"] = ctypes
        json.dump(meta, open(os.path.join(out, "parts_meta.json"), "w"))
        # LDraw
        slug = os.path.splitext(os.path.basename(self.ldr))[0] if self.ldr else "model"
        lines = list(self.header) if self.header else [f"0 Name: {slug}.ldr", ""]
        cur = None
        for q in rows:
            k = self.geo[q][2]
            if cur is not None and k != cur:
                lines.append("0 STEP")
            cur = k
            lines.append(self.line_of(q))
        lines.append("0 STEP")
        lpath = self.ldr or os.path.join(out, f"{slug}.ldr")
        open(lpath, "w").write("\n".join(lines) + "\n")
        # parts list
        bom = Counter((self.part[q], self.col[q]) for q in rows)
        with open(os.path.join(out, "parts_list.csv"), "w") as f:
            f.write("ldraw_part,description,ldraw_color,color_name,quantity\n")
            for (p, c), n in sorted(bom.items(), key=lambda t: -t[1]):
                f.write(f"{p},\"{meta['pdesc'][p]}\",{c},{self.colors[c][0]},{n}\n")
        return len(rows), lpath


# -------------------------------------------------------------------------------------------------- fixing
TALL = [("2453b", 15), ("14716", 9), ("3005", 3), ("3024", 1)]       # hidden columns (1x1x5, 1x1x3, 1x1, plate)
PLAIN = [("3005", 3), ("3024", 1)]
BRIDGE = {2: "3023b", 3: "3623", 4: "3710"}


def column_parts(L, table):
    """[(part, h)] bottom-up for a column of L plates, greedy from the tallest part."""
    res = []
    for p, h in table:
        while L >= h:
            res.append((p, h)); L -= h
    return res


def n_parts(L, table):
    n = np.zeros_like(L)
    for p, h in table:
        n += L // h; L = L % h
    return n


def fix(M, args, log):
    NX, NY, NZ = M.NX, M.NY, M.NZ
    zidx = np.arange(NZ, dtype=np.int16)
    added = Counter(); removed = Counter(); columns = Counter(); bridges = Counter(); conv = Counter()
    unsolved = Counter()
    W = args.visible_cost
    DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for rnd in range(args.max_rounds):
        own = M.grid()
        cid = M.components(own)
        st, ncomp, bigb, comps = M.floating_stats(cid)
        log(f"round {rnd}: {sum(st.values())} floating parts in {ncomp} islands "
            f"({', '.join(f'{GROUPS[g]} {v}' for g, v in sorted(st.items()))}), largest building island {bigb}")
        if not comps:
            break
        changed = False
        unsolved = Counter()
        # 1. tiny vegetation islands are dropped
        for c, v in list(comps.items()):
            gmaj = Counter(M.geo[q][7] for q in v).most_common(1)[0][0]
            if gmaj == 3 and len(v) < args.min_veg:
                for q in v:
                    M.keep[q] = False
                    i, j, k, w, d, h, r, g = M.geo[q]
                    own[i:i + w, j:j + d, k:k + h] = -1
                    cid[q] = -1
                removed["Vegetation"] += len(v)
                del comps[c]
                changed = True
        # ray helpers: highest occupied layer <= z, lowest occupied layer >= z
        occ = own >= 0
        bt = np.maximum.accumulate(np.where(occ, zidx, np.int16(-1)), axis=2).astype(np.int16)
        ab = np.flip(np.minimum.accumulate(np.flip(np.where(occ, zidx, np.int16(NZ)), 2), axis=2), 2).astype(np.int16)
        del occ

        def refresh(i, j):
            o = own[i, j] >= 0
            bt[i, j] = np.maximum.accumulate(np.where(o, zidx, np.int16(-1)))
            ab[i, j] = np.minimum.accumulate(np.where(o, zidx, np.int16(NZ))[::-1])[::-1]

        cidl = [int(x) for x in cid]          # python list, grows with new rows
        members = {c: list(v) for c, v in comps.items()}
        order = sorted(members, key=lambda c: min(M.geo[q][2] for q in members[c]))
        for c in order:
            if c not in members:
                continue                      # merged into another island this round
            v = members[c]
            if cidl[v[0]] == GROUND:
                continue
            cida = np.array(cidl, np.int64)
            sl = np.array(M.studless, bool)
            gmaj = Counter(M.geo[q][7] for q in v).most_common(1)[0][0]
            cat = GROUPS[gmaj]
            veg = gmaj == 3
            g = np.array([M.geo[q] for q in v], np.int64)
            vq = np.array(v, np.int64)
            nc = g[:, 3] * g[:, 4]
            rep = np.repeat(np.arange(len(v)), nc)
            t = np.arange(nc.sum()) - np.repeat(np.cumsum(nc) - nc, nc)
            ci = np.clip(g[rep, 0] + t // g[rep, 4], 0, NX - 1)
            cj = np.clip(g[rep, 1] + t % g[rep, 4], 0, NY - 1)
            src = vq[rep]
            gi = (g[:, 0] + g[:, 3] / 2).mean(); gj = (g[:, 1] + g[:, 4] / 2).mean()
            # ---- anchors: empty cell under a bottom cell / over a stud-carrying top cell
            kb = g[rep, 2] - 1
            m = kb >= 0
            d_i, d_j, d_k, d_s = ci[m], cj[m], kb[m], src[m]
            occd = own[d_i, d_j, d_k]
            ku = g[rep, 2] + g[rep, 5]
            m = (ku < NZ) & ~sl[src]
            u_i, u_j, u_k, u_s = ci[m], cj[m], ku[m], src[m]
            e = own[u_i, u_j, np.minimum(u_k, NZ - 1)] < 0
            u_i, u_j, u_k, u_s = u_i[e], u_j[e], u_k[e], u_s[e]
            C = []      # candidates: (cost, type, data)
            # ---- column candidates, down
            empty = occd < 0
            hz = np.where(empty, bt[d_i, d_j, d_k], d_k)
            ok = hz >= 0
            a_i, a_j, a_k, a_s, hz, empty = d_i[ok], d_j[ok], d_k[ok], d_s[ok], hz[ok], empty[ok]
            P = own[a_i, a_j, hz].astype(np.int64)
            z0 = np.where(empty, hz + 1, a_k + 1); z1 = a_k + 1
            down = np.ones(len(P), bool)
            # ---- column candidates, up
            hu = ab[u_i, u_j, u_k]
            ok = hu < NZ
            P2 = own[u_i[ok], u_j[ok], hu[ok]].astype(np.int64)
            ci_ = np.concatenate([a_i, u_i[ok]]); cj_ = np.concatenate([a_j, u_j[ok]])
            z0 = np.concatenate([z0, u_k[ok]]); z1 = np.concatenate([z1, hu[ok]])
            ss = np.concatenate([a_s, u_s[ok]]); P = np.concatenate([P, P2])
            down = np.concatenate([down, np.zeros(len(P2), bool)])
            if len(P):
                tcid = cida[P]
                area = np.array([M.geo[p][3] * M.geo[p][4] for p in P.tolist()])
                need_conv = down & sl[P]
                convok = np.zeros(len(P), bool)
                plans = {}
                for n in np.nonzero(need_conv)[0].tolist():
                    key = (int(P[n]), int(ci_[n]), int(cj_[n]))
                    if key not in plans:
                        plans[key] = M.split_plan(key[0], key[1], key[2], own, cida)
                    convok[n] = plans[key] is not None
                usable = ~need_conv | convok
                L = (z1 - z0).astype(np.int64)
                hid = M.hcum[ci_, cj_, z1].astype(np.int64) - M.hcum[ci_, cj_, z0]
                vis = L - hid
                pen = np.where(need_conv, np.where(area == 1, 2, 3 + np.minimum(area, 12) // 2), 0)
                if veg:
                    dist = np.hypot(ci_ + 0.5 - gi, cj_ + 0.5 - gj)
                    trunk = np.array([M.col[p] == M.trunk_col and "Round" in M.pdesc.get(M.part[p], "")
                                      for p in P.tolist()])
                    cost = ((n_parts(L, PLAIN) + 0.5 * dist + pen) * np.where(trunk & down, 0.5, 1.0)
                            * np.where(down, 1.0, 1.5))
                else:
                    cost = np.where(vis == 0, n_parts(L, TALL), n_parts(L, PLAIN)) + W * vis + pen + np.where(down, 0, 2)
                for n in np.nonzero(usable & ((tcid == GROUND) | ((tcid >= 0) & (tcid != c))))[0].tolist():
                    C.append((float(cost[n]), "col", (int(ci_[n]), int(cj_[n]), int(z0[n]), int(z1[n]), int(ss[n]),
                                                      int(P[n]), bool(need_conv[n])), tcid[n] == GROUND))
            # ---- bridge candidates: one 1x2..1x4 plate in empty cells, from an anchor sideways to a reachable part
            b_i = np.concatenate([d_i[occd < 0], u_i]); b_j = np.concatenate([d_j[occd < 0], u_j])
            b_k = np.concatenate([d_k[occd < 0], u_k]); b_s = np.concatenate([d_s[occd < 0], u_s])
            if len(b_i):
                hid0 = M.hidden[b_i, b_j, b_k].astype(np.int64)
                for dx, dy in DIRS:
                    ok = np.ones(len(b_i), bool); found = np.zeros(len(b_i), bool); hidc = hid0.copy()
                    for s in (1, 2, 3):
                        ni = b_i + s * dx; nj = b_j + s * dy
                        ok &= (ni >= 0) & (ni < NX) & (nj >= 0) & (nj < NY)
                        ni = np.clip(ni, 0, NX - 1); nj = np.clip(nj, 0, NY - 1)
                        ok &= own[ni, nj, b_k] < 0
                        hidc = hidc + M.hidden[ni, nj, b_k]
                        upp = np.where(b_k + 1 < NZ, own[ni, nj, np.minimum(b_k + 1, NZ - 1)], -1).astype(np.int64)
                        dnp = np.where(b_k >= 1, own[ni, nj, np.maximum(b_k - 1, 0)], -1).astype(np.int64)
                        gu = (upp >= 0) & (cida[np.maximum(upp, 0)] == GROUND)
                        gd = (dnp >= 0) & ~sl[np.maximum(dnp, 0)] & (cida[np.maximum(dnp, 0)] == GROUND)
                        hit = ok & (gu | gd) & ~found
                        found |= hit
                        cells = s + 1
                        vis = cells - hidc
                        for n in np.nonzero(hit)[0].tolist():
                            cost = 1 + (2 if veg else W) * float(vis[n]) + 0.1 * s
                            P_ = int(upp[n]) if gu[n] else int(dnp[n])
                            C.append((cost, "bridge", (int(b_i[n]), int(b_j[n]), int(b_k[n]), dx, dy, s, int(b_s[n]),
                                                       P_, int(vis[n]) == 0), True))
            ground_c = [x for x in C if x[3]]
            if ground_c:
                pool = sorted(ground_c, key=lambda x: x[0])
                want = (1 + (len(v) > 800) + (len(v) > 2000)) if veg else min(6, 1 + len(v) // 100)
            elif C:
                pool = sorted(C, key=lambda x: x[0]); want = 1
            else:
                unsolved[cat] += len(v); continue
            best = pool[0][0]
            chosen = [pool[0]]
            for x in pool[1:]:
                if len(chosen) >= want or x[0] > best * 1.5 + 6:
                    break
                if min(max(abs(x[2][0] - y[2][0]), abs(x[2][1] - y[2][1])) for y in chosen) >= 4:
                    chosen.append(x)
            # ---- apply
            targets = set()
            for cost, typ, dat, _ in chosen:
                if typ == "bridge":
                    i, j, z, dx, dy, s, q0, p, allhid = dat
                    cells = [(i + t_ * dx, j + t_ * dy) for t_ in range(s + 1)]
                    if any(own[a, b, z] >= 0 for a, b in cells):
                        continue
                    i0, j0 = min(a for a, b in cells), min(b for a, b in cells)
                    w, d = (s + 1, 1) if dx else (1, s + 1)
                    colr = M.col[q0] if veg or not allhid else M.interior
                    nq = M.add(BRIDGE[s + 1], colr, i0, j0, z, w, d, 1, 0 if w >= d else 1, M.geo[q0][7])
                    for a, b in cells:
                        own[a, b, z] = nq
                        refresh(a, b)
                    cidl.append(c)
                    added[cat] += 1; bridges[cat] += 1
                    targets.add(cidl[p]); changed = True
                    continue
                i, j, a0, a1, q0, p, nconv = dat
                if (own[i, j, a0:a1] >= 0).any():
                    continue                                   # taken by an earlier column this round
                if nconv:
                    pb = int(own[i, j, a0 - 1])
                    if pb < 0 or (M.studless[pb] and cidl[pb] != GROUND):
                        continue
                    if M.studless[pb]:
                        plan = M.split_plan(pb, i, j, own, cidl)
                        if plan is None:
                            continue
                        for nq in [pb] + M.convert(pb, plan):
                            ni, nj, nk, nw, nd, nh = M.geo[nq][:6]
                            own[ni:ni + nw, nj:nj + nd, nk:nk + nh] = nq
                            if nq != pb:
                                cidl.append(GROUND)
                                added[cat] += 1
                        conv[cat] += 1
                    p = pb
                Lc = a1 - a0
                gq = M.geo[q0][7]
                if veg:
                    short_leaf = Lc <= 4 and M.geo[p][7] == 3 and M.col[p] != M.trunk_col
                    colr = M.col[q0] if short_leaf else M.trunk_col
                    table = [(M.round_brick, 3), (M.round_plate, 1)]
                else:
                    allhid = int(M.hcum[i, j, a1]) - int(M.hcum[i, j, a0]) == Lc
                    colr = M.interior if allhid else M.col[q0]
                    table = TALL if allhid else PLAIN
                kk = a0
                for part, h in column_parts(Lc, table):
                    nq = M.add(part, colr, i, j, kk, 1, 1, h, 0, gq)
                    own[i, j, kk:kk + h] = nq
                    cidl.append(c)
                    kk += h
                    added[cat] += 1
                columns[cat] += 1
                refresh(i, j)
                targets.add(cidl[p])
                changed = True
            # ---- bookkeeping: the island joins its targets
            if GROUND in targets:
                grp = {c} | {t_ for t_ in targets if t_ >= 0}
                for q in range(len(cidl)):
                    if cidl[q] in grp:
                        cidl[q] = GROUND
                for t_ in grp:
                    members.pop(t_, None)
            else:
                for t_ in targets:
                    if t_ >= 0 and t_ != c and t_ in members:
                        for q in range(len(cidl)):
                            if cidl[q] == c:
                                cidl[q] = t_
                        members[t_] += members.pop(c, [])
                        break
        if not changed:
            break
    own = M.grid()
    cid = M.components(own)
    return cid, dict(added=added, removed=removed, columns=columns, bridges=bridges, converted=conv,
                     unsolved=unsolved)



def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("project")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-veg", type=int, default=5)
    ap.add_argument("--interior-color", type=int, default=72)
    ap.add_argument("--trunk-color", type=int, default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--visible-cost", type=float, default=8.0)
    ap.add_argument("--max-rounds", type=int, default=12)
    args = ap.parse_args()
    proj = os.path.abspath(args.project)
    out = os.path.join(proj, "output")
    for f in ("parts.npy", "parts_meta.json"):
        if not os.path.isfile(os.path.join(out, f)):
            sys.exit(f"missing {os.path.join(out, f)}")
    model_path = None if args.model == "none" else (args.model or os.path.join(proj, "work", "model.npz"))
    t0 = time.time()
    M = Model(out, model_path, args)
    log = print
    log(f"{os.path.basename(proj)}: {M.n0} parts, dims {M.NX}x{M.NY}x{M.NZ}, hidden test: {M.hidden_src}, "
        f"ldr lines {'kept verbatim' if M.verbatim else 'regenerated'}, trunk colour {M.trunk_col}, "
        f"interior colour {M.interior}")
    cid0 = M.components(M.grid())
    st0, n0, big0, _ = M.floating_stats(cid0)
    cid, rep = fix(M, args, log)
    st1, n1, big1, comps1 = M.floating_stats(cid)
    n_new = sum(M.keep)
    fmt = lambda st: ", ".join(f"{GROUPS[g]} {st.get(g, 0)}" for g in range(4))
    log("")
    log(f"before: {sum(st0.values())} floating parts ({100 * sum(st0.values()) / M.n0:.1f} %) in {n0} islands – "
        f"{fmt(st0)}; largest building island {big0}")
    log(f"after:  {sum(st1.values())} floating parts ({100 * sum(st1.values()) / max(n_new, 1):.1f} %) in {n1} islands – "
        f"{fmt(st1)}; largest building island {big1}")
    vis = Counter()
    for q in range(M.n0, len(M.geo)):
        i, j, k, w, d, h, r, g = M.geo[q]
        if M.keep[q] and not M.hidden[i:i + w, j:j + d, k:k + h].all():
            vis[GROUPS[g]] += 1
    rep["visible"] = vis          # added parts with at least one cell outside the solid model (trunks: wanted)
    for key in ("added", "visible", "removed", "columns", "bridges", "converted", "unsolved"):
        d = rep[key]
        log(f"  {key:9s}: " + (", ".join(f"{k} {v}" for k, v in sorted(d.items())) if d else "–"))
    log(f"parts: {M.n0} -> {n_new} ({n_new - M.n0:+d})   [{time.time() - t0:.1f} s]")
    if args.dry_run:
        log("dry run: nothing written")
        return
    if n_new == M.n0 and not any(rep[k] for k in ("added", "removed", "converted")):
        log("nothing to change: nothing written")
        return
    bdir = os.path.join(proj, "work", "connectivity_backup_" + time.strftime("%Y%m%d_%H%M%S"))
    n, lpath = M.write(bdir)
    log(f"wrote {n} parts: {os.path.join(out, 'parts.npy')}, parts_meta.json, parts_list.csv, {lpath}")
    log(f"originals in {bdir}")


if __name__ == "__main__":
    main()
