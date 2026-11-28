"""Model frame: the grid is rotated so the church axis runs along the studs.

local (u, v) = R(-theta) * ((x, y) - (x0, y0)),  u along the church axis (east), v across (north).
cfg["frame"] = {"x0": .., "y0": .., "theta_deg": ..}; without it the frame is plain EPSG:25832.
"""
import numpy as np

class Frame:
    def __init__(self, cfg):
        f = cfg.get("frame") or {"x0": 0.0, "y0": 0.0, "theta_deg": 0.0}
        self.x0, self.y0 = f["x0"], f["y0"]
        t = np.radians(f["theta_deg"]); self.c, self.s = np.cos(t), np.sin(t)

    def to_local(self, x, y):
        dx, dy = np.asarray(x, float) - self.x0, np.asarray(y, float) - self.y0
        return dx * self.c + dy * self.s, -dx * self.s + dy * self.c

    def to_world(self, u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        return self.x0 + u * self.c - v * self.s, self.y0 + u * self.s + v * self.c

    def xy_local(self, P):
        """(n, >=2) array with world x, y in the first two columns -> copy with local u, v."""
        Q = np.array(P, float, copy=True)
        Q[:, 0], Q[:, 1] = self.to_local(P[:, 0], P[:, 1])
        return Q
