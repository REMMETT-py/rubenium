

# ---------------------------------------------------------------------------------------------------- the world
def rx_biome_at(y: float) -> int:
    """y grows downwards: the summit is at the top of the map (y = 0), the plains at the bottom."""
    return max(0, min(RX_NB - 1, RX_NB - 1 - int(y // RX_BH)))


def rx_biome_top(b: int) -> float:
    return (RX_NB - 1 - b) * RX_BH


class _Noise:
    """Smooth value noise (pure Python, seeded)."""

    def __init__(self, seed: int) -> None:
        self.s = seed * 7919 + 17

    def _h(self, i: int, j: int) -> float:
        n = (i * 374761393 + j * 668265263 + self.s * 2147483647) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

    def at(self, x: float, y: float) -> float:
        i, j = int(_rxm.floor(x)), int(_rxm.floor(y))
        fx, fy = x - i, y - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = self._h(i, j), self._h(i + 1, j)
        c, d = self._h(i, j + 1), self._h(i + 1, j + 1)
        return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy

    def fbm(self, x: float, y: float) -> float:
        return 0.65 * self.at(x, y) + 0.35 * self.at(x * 2.3 + 11.1, y * 2.3 - 4.7)


class RxObj:
    """A thing on the map. shape 'c' (circle, r) or 'r' (box, w x h centred). solid: blocks walking and bullets.
    hide: how much it hides who stands in it (bushes, tree crowns, crops)."""
    __slots__ = ("kind", "x", "y", "r", "w", "h", "shape", "solid", "hide", "b", "var", "bld")

    def __init__(self, kind, x, y, shape="c", r=1.0, w=0.0, h=0.0, solid=True, hide=0.0, var=0, bld=-1) -> None:
        self.kind, self.x, self.y, self.shape, self.r, self.w, self.h = kind, x, y, shape, r, w, h
        self.solid, self.hide, self.var, self.bld = solid, hide, var, bld
        self.b = rx_biome_at(y)

    def box(self):
        if self.shape == "c":
            return self.x - self.r, self.y - self.r, self.x + self.r, self.y + self.r
        return self.x - self.w / 2, self.y - self.h / 2, self.x + self.w / 2, self.y + self.h / 2


class RxBuilding:
    __slots__ = ("x", "y", "w", "h", "kind", "b", "doors", "roof", "fire", "idx")

    def __init__(self, x, y, w, h, kind, idx) -> None:
        self.x, self.y, self.w, self.h, self.kind, self.idx = x, y, w, h, kind, idx   # x, y: top-left corner
        self.b = rx_biome_at(y + h / 2)
        self.doors = []
        self.roof = 0
        self.fire = None

    def inside(self, x, y, pad=0.0) -> bool:
        return self.x + 0.35 - pad < x < self.x + self.w - 0.35 + pad and self.y + 0.35 - pad < y < self.y + self.h - 0.35 + pad


class RxWorld:
    HC = 8.0                     # spatial hash cell (m)

    def __init__(self, seed: int) -> None:
        self.seed = seed
        rnd = self.rnd = _rxr.Random(seed)
        self.noise = _Noise(seed)
        self.n2 = _Noise(seed + 101)
        self.grid = bytearray(RX_GW * RX_GH)
        self.shade = bytearray(RX_GW * RX_GH)
        self.bio = bytearray(RX_GW * RX_GH)          # the biome of each cell (its border wanders)
        self.objs: list = []
        self.bld: list = []
        self.cont: list = []
        self.pads: list = []
        self.fires: list = []
        self.holes: list = []
        self.hash: dict = {}
        self._terrain()
        self._road()
        for b in range(RX_NB):
            self._biome_objects(b)
        self._edges()
        for i, o in enumerate(self.objs):
            self._hash_add(i, o)
        self._pads()
        self._loot()
        rnd.random()

    # -- terrain
    def g(self, x: float, y: float) -> int:
        i, j = int(x / RX_CELL), int(y / RX_CELL)
        if i < 0 or j < 0 or i >= RX_GW or j >= RX_GH:
            return T_CLIFF
        return self.grid[j * RX_GW + i]

    def _set(self, i, j, t) -> None:
        if 0 <= i < RX_GW and 0 <= j < RX_GH:
            self.grid[j * RX_GW + i] = t

    def _terrain(self) -> None:
        nz, n2 = self.noise, self.n2
        rnd = self.rnd
        rivers = []                                 # farmland streams: (y0, amplitude, phase, width)
        top = rx_biome_top(1)
        for k in range(3):
            rivers.append((top + 50 + k * 115 + rnd.uniform(-20, 20), rnd.uniform(8, 22), rnd.uniform(0, 6.28),
                           rnd.uniform(2.6, 4.2)))
        ponds = []
        for b, n in ((2, 4), (3, 5), (4, 2)):
            t0 = rx_biome_top(b)
            for _ in range(n):
                ponds.append((rnd.uniform(25, RX_W - 25), t0 + rnd.uniform(30, RX_BH - 30), rnd.uniform(6, 12), b))
        self.ponds = ponds
        fields = []
        t0 = rx_biome_top(1)
        for _ in range(26):
            w, h = rnd.uniform(18, 40), rnd.uniform(14, 30)
            fields.append((rnd.uniform(10, RX_W - 10 - w), t0 + rnd.uniform(8, RX_BH - 8 - h), w, h,
                           "flood" if rnd.random() < 0.22 else "crop"))
        self.fields = fields
        for j in range(RX_GH):
            y = (j + 0.5) * RX_CELL
            for i in range(RX_GW):
                x = (i + 0.5) * RX_CELL
                # the border between biomes wanders a little
                wob = (nz.at(x / 40.0, 3.3) - 0.5) * 36.0
                b = rx_biome_at(y + wob)
                n = nz.fbm(x / 26.0, y / 26.0)
                s = n2.fbm(x / 9.0, y / 9.0)
                t = T_GRASS
                if b == 0:
                    t = T_GRASS if n < 0.78 else T_MUD if n > 0.86 else T_GRASS
                elif b == 1:
                    t = T_MUD if (n > 0.6 and s > 0.35) or s > 0.8 else T_GRASS     # farmland: mud everywhere
                elif b == 2:
                    t = T_PINE if n < 0.62 else T_ROCK
                elif b == 3:
                    t = T_SNOW if n < 0.6 else (T_ROCK if s < 0.45 else T_ICE if n > 0.72 else T_SNOW)
                else:
                    t = T_DEEP if n < 0.55 else (T_SNOW if n < 0.75 else T_ROCK if s < 0.5 else T_ICE)
                self.grid[j * RX_GW + i] = t
                self.shade[j * RX_GW + i] = int(max(0.0, min(1.0, 0.55 * s + 0.45 * n)) * 255)
                self.bio[j * RX_GW + i] = b
        for fx, fy, fw, fh, kind in fields:
            for j in range(int(fy / RX_CELL), int((fy + fh) / RX_CELL)):
                for i in range(int(fx / RX_CELL), int((fx + fw) / RX_CELL)):
                    if rx_biome_at(j * RX_CELL) == 1:
                        if kind == "flood":
                            self._set(i, j, T_MUD if nz.at(i / 2.3 + 40, j / 2.3) > 0.74 else T_WATER)
                        else:
                            self._set(i, j, T_CROP)
        for y0, amp, ph, wd in rivers:
            for i in range(RX_GW):
                x = (i + 0.5) * RX_CELL
                yc = y0 + _rxm.sin(x / 23.0 + ph) * amp + _rxm.sin(x / 9.0 + ph * 2) * 3
                for j in range(int((yc - wd) / RX_CELL), int((yc + wd) / RX_CELL) + 1):
                    self._set(i, j, T_WATER)
                for j in (int((yc - wd) / RX_CELL) - 1, int((yc + wd) / RX_CELL) + 1):
                    if 0 <= j < RX_GH and self.grid[j * RX_GW + i] != T_WATER:
                        self._set(i, j, T_MUD)
        for px, py, pr, b in ponds:
            wt = T_WATER if b == 2 else T_ICE
            for j in range(int((py - pr) / RX_CELL), int((py + pr) / RX_CELL) + 1):
                for i in range(int((px - pr) / RX_CELL), int((px + pr) / RX_CELL) + 1):
                    dx, dy = (i + 0.5) * RX_CELL - px, (j + 0.5) * RX_CELL - py
                    if dx * dx + dy * dy < pr * pr * (0.75 + 0.25 * nz.at(i / 3.0, j / 3.0)):
                        self._set(i, j, wt)
            if b >= 3:
                for _ in range(2):
                    a = rnd.uniform(0, 6.28)
                    self.holes.append((px + _rxm.cos(a) * pr * 0.4, py + _rxm.sin(a) * pr * 0.4))
        # cliffs along both sides (the map's edge), a bit ragged
        for j in range(RX_GH):
            y = j * RX_CELL
            for side in (0, 1):
                d = 3 + int(nz.at(y / 30.0, 7.0 + side * 13) * 4)
                for k in range(d):
                    self._set(k if side == 0 else RX_GW - 1 - k, j, T_CLIFF)

    def _road(self) -> None:
        """A dirt track that winds up the whole mountain (easy to follow, easy to be seen on)."""
        rnd = self.rnd
        x = RX_W / 2 + rnd.uniform(-30, 30)
        pts = []
        y = RX_H - 2
        while y > 2:
            x += rnd.uniform(-6, 6)
            x = max(30, min(RX_W - 30, x))
            pts.append((x, y))
            y -= 6
        self.road = pts
        for x, y in pts:
            b = rx_biome_at(y)
            for di in range(-2, 3):
                for dj in range(-2, 3):
                    i, j = int(x / RX_CELL) + di, int(y / RX_CELL) + dj
                    if 0 <= i < RX_GW and 0 <= j < RX_GH and abs(di) + abs(dj) < 3:
                        cur = self.grid[j * RX_GW + i]
                        if cur not in (T_WATER, T_CLIFF):
                            self.grid[j * RX_GW + i] = T_PATH if b < 3 else T_SNOW

    # -- what stands on it
    def _free(self, x, y, r, others=True) -> bool:
        if x < 12 or x > RX_W - 12 or y < 6 or y > RX_H - 6:
            return False
        if self.g(x, y) in (T_WATER, T_CLIFF):
            return False
        for bd in self.bld:
            if bd.x - r - 2 < x < bd.x + bd.w + r + 2 and bd.y - r - 2 < y < bd.y + bd.h + r + 2:
                return False
        if others:
            for o in self._near_raw(x, y, r + 3):
                ax, ay, bx, by = o.box()
                if ax - r < x < bx + r and ay - r < y < by + r:
                    return False
        return True

    def _near_raw(self, x, y, d):
        res = []
        for o in self._recent:
            if abs(o.x - x) < d + 8 and abs(o.y - y) < d + 8:
                res.append(o)
        return res

    def _add(self, o) -> None:
        self.objs.append(o)
        self._recent.append(o)

    def _building(self, b: int, kind: str) -> None:
        rnd = self.rnd
        t0 = rx_biome_top(b)
        for _ in range(60):
            if kind == "radar":
                w, h = rnd.uniform(15, 19), rnd.uniform(13, 16)
            elif kind == "barn":
                w, h = rnd.uniform(13, 17), rnd.uniform(10, 13)
            else:
                w, h = rnd.uniform(8, 13), rnd.uniform(7, 10)
            x, y = rnd.uniform(16, RX_W - 16 - w), t0 + rnd.uniform(14, RX_BH - 14 - h)
            ok = all(not (x - 10 < bd.x + bd.w and bd.x - 10 < x + w and y - 10 < bd.y + bd.h and bd.y - 10 < y + h)
                     for bd in self.bld)
            if not ok:
                continue
            bad = False
            for jj in range(int(y / RX_CELL), int((y + h) / RX_CELL) + 1):
                for ii in range(int(x / RX_CELL), int((x + w) / RX_CELL) + 1):
                    if self.g(ii * RX_CELL + 1, jj * RX_CELL + 1) in (T_WATER, T_CLIFF):
                        bad = True
            if bad:
                continue
            bd = RxBuilding(x, y, w, h, kind, len(self.bld))
            bd.roof = rnd.randint(0, 3)
            self.bld.append(bd)
            th = 0.45 if kind != "radar" else 0.7
            # one or two doors: always on the long sides, never at a corner
            sides = rnd.sample(["n", "s", "e", "w"], 2 if kind != "cabin" or rnd.random() < 0.5 else 1)
            dw = 1.8
            for side in ("n", "s", "e", "w"):
                horiz = side in ("n", "s")
                length = w if horiz else h
                if side in sides:
                    dp = rnd.uniform(2.2, length - 2.2 - dw)
                    segs = [(0, dp), (dp + dw, length)]
                    if horiz:
                        bd.doors.append((x + dp + dw / 2, y if side == "n" else y + h))
                    else:
                        bd.doors.append((x if side == "w" else x + w, y + dp + dw / 2))
                else:
                    segs = [(0, length)]
                for a0, a1 in segs:
                    L = a1 - a0
                    if horiz:
                        cx, cy = x + (a0 + a1) / 2, (y if side == "n" else y + h)
                        self._add(RxObj("wall", cx, cy, "r", w=L, h=th, bld=bd.idx, var=1 if kind == "radar" else 0))
                    else:
                        cx, cy = (x if side == "w" else x + w), y + (a0 + a1) / 2
                        self._add(RxObj("wall", cx, cy, "r", w=th, h=L, bld=bd.idx, var=1 if kind == "radar" else 0))
            # inside: furniture as cover, containers, maybe a fire pit
            n_in = 2 if kind == "cabin" else 3
            for k in range(n_in):
                fx, fy = x + rnd.uniform(1.6, w - 1.6), y + rnd.uniform(1.6, h - 1.6)
                if all(abs(fx - dx) + abs(fy - dy) > 3 for dx, dy in bd.doors):
                    self._add(RxObj("table" if k == 0 else "shelf", fx, fy, "r", w=rnd.choice([1.2, 1.8]),
                                    h=rnd.choice([0.8, 1.0]), bld=bd.idx))
            fire_p = {0: 0.15, 1: 0.2, 2: 0.4, 3: 0.55, 4: 0.6}[b]
            if kind != "radar" and rnd.random() < fire_p:
                bd.fire = (x + w / 2 + rnd.uniform(-1.5, 1.5), y + h / 2 + rnd.uniform(-1.2, 1.2))
                self.fires.append({"x": bd.fire[0], "y": bd.fire[1], "bld": bd.idx, "until": 0.0})
            if kind == "radar":                 # sandbags around a radar station
                for k in range(8):
                    a = k / 8 * 6.283 + rnd.uniform(-0.2, 0.2)
                    rx_, ry_ = x + w / 2 + _rxm.cos(a) * (w / 2 + 6), y + h / 2 + _rxm.sin(a) * (h / 2 + 6)
                    if self._free(rx_, ry_, 1.6):
                        horiz = abs(_rxm.sin(a)) > 0.6
                        self._add(RxObj("sandbag", rx_, ry_, "r", w=3.2 if horiz else 1.1, h=1.1 if horiz else 3.2))
            return

    def _biome_objects(self, b: int) -> None:
        rnd = self.rnd
        self._recent = []
        bm = RX_BIOMES[b]
        for _ in range(bm["houses"]):
            kind = "cabin"
            if b == 1 and rnd.random() < 0.4:
                kind = "barn"
            if b == 4:
                kind = "radar" if rnd.random() < 0.6 else "cabin"
            self._building(b, kind)
        t0 = rx_biome_top(b)

        thick = {"fence": 0.3, "log": 0.8, "hay": 1.2, "barrier": 0.8, "tractor": 2.0, "crate_big": None}

        def scatter(kind, n, rmin, rmax, solid=True, hide=0.0, shape="c", on=None):
            for _ in range(n):
                for _try in range(6):
                    x, y = rnd.uniform(12, RX_W - 12), t0 + rnd.uniform(4, RX_BH - 4)
                    r = rnd.uniform(rmin, rmax)
                    if on is not None and self.g(x, y) not in on:
                        continue
                    if self._free(x, y, r):
                        if shape == "c":
                            self._add(RxObj(kind, x, y, "c", r=r, solid=solid, hide=hide, var=rnd.randint(0, 3)))
                        else:
                            horiz = rnd.random() < 0.5
                            th = thick.get(kind, r * 0.7)
                            if th is None:
                                th = r * 2
                            self._add(RxObj(kind, x, y, "r", w=r * 2 if horiz else th,
                                            h=th if horiz else r * 2, solid=solid, var=rnd.randint(0, 3)))
                        break

        if b == 0:
            scatter("rock", 55, 0.8, 2.2)
            scatter("tree", 45, 0.45, 0.6, hide=0.55)
            scatter("bush", 120, 0.9, 1.5, solid=False, hide=0.55)
            scatter("fence", 18, 2.5, 4.0, shape="r")
            scatter("log", 14, 1.4, 2.0, shape="r")
        elif b == 1:
            scatter("hay", 46, 1.0, 1.3, shape="r")
            scatter("fence", 40, 3.0, 5.0, shape="r")
            scatter("tree", 25, 0.45, 0.6, hide=0.55)
            scatter("bush", 60, 0.9, 1.4, solid=False, hide=0.55)
            scatter("rock", 25, 0.8, 1.8)
            scatter("tractor", 5, 1.6, 1.8, shape="r")
        elif b == 2:
            scatter("pine", 260, 0.45, 0.6, hide=0.6)
            scatter("rock", 90, 1.0, 2.8)
            scatter("bush", 60, 0.9, 1.4, solid=False, hide=0.55)
            scatter("log", 30, 1.5, 2.2, shape="r")
        elif b == 3:
            scatter("rock", 120, 1.0, 3.2)
            scatter("pine", 90, 0.45, 0.6, hide=0.55)
            scatter("log", 18, 1.5, 2.2, shape="r")
            scatter("barrier", 16, 1.4, 1.8, shape="r")
        else:
            scatter("rock", 120, 1.2, 3.6)
            scatter("barrier", 40, 1.4, 1.9, shape="r")
            scatter("pine", 25, 0.45, 0.6, hide=0.45)
            scatter("crate_big", 18, 1.0, 1.2, shape="r")

    def _edges(self) -> None:
        """Rocks, trees or cliff boulders thick along the sides so the edge reads as the edge."""
        rnd = self.rnd
        y = 0.0
        while y < RX_H:
            b = rx_biome_at(y)
            for side in (0, 1):
                x = rnd.uniform(4, 11) if side == 0 else RX_W - rnd.uniform(4, 11)
                kind = ["tree", "tree", "pine", "rock", "rock"][b] if rnd.random() < 0.6 else "rock"
                r = rnd.uniform(1.8, 3.6) if kind == "rock" else rnd.uniform(0.5, 0.7)
                self.objs.append(RxObj(kind, x, y, "c", r=r, hide=0.5 if kind != "rock" else 0, var=rnd.randint(0, 3)))
            y += rnd.uniform(3.5, 7.0)

    def _hash_add(self, i, o) -> None:
        ax, ay, bx, by = o.box()
        for cx in range(int(ax // self.HC), int(bx // self.HC) + 1):
            for cy in range(int(ay // self.HC), int(by // self.HC) + 1):
                self.hash.setdefault((cx, cy), []).append(i)

    def near(self, x, y, d=2.0):
        out = []
        seen = set()
        for cx in range(int((x - d) // self.HC), int((x + d) // self.HC) + 1):
            for cy in range(int((y - d) // self.HC), int((y + d) // self.HC) + 1):
                for i in self.hash.get((cx, cy), ()):
                    if i not in seen:
                        seen.add(i)
                        out.append(self.objs[i])
        return out

    def _pads(self) -> None:
        """Extraction is at the bottom of the mountain: one pad in each bottom corner and one near the bottom middle.
        Whoever climbs high has to come all the way back down, ahead of the storm."""
        rnd = self.rnd
        spots = [("A", 22, 55, RX_H - 60, RX_H - 18), ("B", RX_W - 55, RX_W - 22, RX_H - 60, RX_H - 18),
                 ("C", RX_W / 2 - 30, RX_W / 2 + 30, RX_H - 130, RX_H - 80)]
        for name, x0, x1, y0, y1 in spots:
            pos = None
            for k in range(300):
                x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
                if self.g(x, y) not in (T_WATER, T_CLIFF) and self._free_pad(x, y):
                    pos = (x, y)
                    break
            if pos is None:                     # clear a spot: nothing may block a pad
                x, y = (x0 + x1) / 2, (y0 + y1) / 2
                self.objs = [o for o in self.objs if (o.x - x) ** 2 + (o.y - y) ** 2 > 64]
                self.hash = {}
                for i, o in enumerate(self.objs):
                    self._hash_add(i, o)
                for jj in range(int((y - 5) / RX_CELL), int((y + 5) / RX_CELL) + 1):
                    for ii in range(int((x - 5) / RX_CELL), int((x + 5) / RX_CELL) + 1):
                        if 0 <= ii < RX_GW and 0 <= jj < RX_GH and self.grid[jj * RX_GW + ii] in (T_WATER, T_CLIFF):
                            self.grid[jj * RX_GW + ii] = T_GRASS
                pos = (x, y)
            first = rnd.uniform(RX_MIN_RUN, 300.0)
            sched = []
            t = first
            while t < RX_MAX_RUN + 60:
                if t >= RX_EVAC:
                    sched.append((t, RX_MAX_RUN + 600))
                    break
                on = rnd.uniform(75, 120)
                sched.append((t, t + on))
                t += on + rnd.uniform(40, 75)
            self.pads.append({"x": pos[0], "y": pos[1], "b": 0, "sched": sched, "name": name})

    def _free_pad(self, x, y) -> bool:
        for o in self.near(x, y, 7):
            ax, ay, bx, by = o.box()
            if ax - 6 < x < bx + 6 and ay - 6 < y < by + 6:
                return False
        return all(not (bd.x - 8 < x < bd.x + bd.w + 8 and bd.y - 8 < y < bd.y + bd.h + 8) for bd in self.bld)

    def pad_open(self, pad, t) -> tuple:
        """(open now, seconds until it changes)."""
        for a, z in pad["sched"]:
            if t < a:
                return False, a - t
            if t < z:
                return True, z - t
        return False, 9999.0

    def _loot(self) -> None:
        rnd = self.rnd
        for bd in self.bld:
            n = {"cabin": 2, "barn": 3, "radar": 3}[bd.kind] + (1 if rnd.random() < 0.35 else 0)
            for k in range(n):
                kind = "vault" if bd.kind == "radar" and k == 0 else ("cabinet" if rnd.random() < 0.6 else "crate")
                for _ in range(10):
                    x, y = bd.x + rnd.uniform(1.2, bd.w - 1.2), bd.y + rnd.uniform(1.2, bd.h - 1.2)
                    if all(abs(x - dx) + abs(y - dy) > 2.5 for dx, dy in bd.doors) and \
                            all((c["x"] - x) ** 2 + (c["y"] - y) ** 2 > 4 for c in self.cont):
                        self.cont.append(self._container(kind, x, y, bd.b, bd.idx))
                        break
        for b in range(RX_NB):                       # crates and stashes outside, fewer than inside
            t0 = rx_biome_top(b)
            for _ in range([10, 11, 11, 10, 9][b]):
                for _try in range(20):
                    x, y = rnd.uniform(15, RX_W - 15), t0 + rnd.uniform(10, RX_BH - 10)
                    if self.g(x, y) not in (T_WATER, T_CLIFF) and not self.solid_at(x, y, 0.8):
                        self.cont.append(self._container("crate" if rnd.random() < 0.7 else "bag", x, y, b, -1))
                        break
        for x, y, b in [(o.x, o.y, o.b) for o in self.objs if o.kind == "crate_big"]:
            if rnd.random() < 0.4:
                self.cont.append(self._container("crate", x + 1.8, y, b, -1))
        # small finds on the ground, tucked away: by rocks, under bushes and trees, in the crops. Few, and small.
        hide_spots = [o for o in self.objs if o.kind in ("rock", "bush", "tree", "pine", "log", "hay") and o.bld < 0
                      and 14 < o.x < RX_W - 14]
        for b in range(RX_NB):
            spots = [o for o in hide_spots if o.b == b]
            for kind, n in (("ground", 6), ("ammo_box", 5), ("med_box", 4), ("case", 2)):
                for _ in range(n):
                    for _try in range(25):
                        if spots and rnd.random() < 0.85:
                            o = rnd.choice(spots)
                            a = rnd.uniform(0, 6.283)
                            d = (o.r if o.shape == "c" else max(o.w, o.h) / 2) + 0.6
                            x, y = o.x + _rxm.cos(a) * d, o.y + _rxm.sin(a) * d
                        else:
                            t0 = rx_biome_top(b)
                            x, y = rnd.uniform(15, RX_W - 15), t0 + rnd.uniform(10, RX_BH - 10)
                        if rx_biome_at(y) == b and self.g(x, y) not in (T_WATER, T_CLIFF) and not self.solid_at(x, y, 0.5) \
                                and self.building_at(x, y) is None:
                            self.cont.append(self._small(kind, x, y, b))
                            break
        # those who didn't make it: bodies picked clean long ago (a little ammo, a bandage, often nothing at all)
        for b in range(RX_NB):
            t0 = rx_biome_top(b)
            for _ in range(2 + b // 2):
                for _try in range(20):
                    x, y = rnd.uniform(15, RX_W - 15), t0 + rnd.uniform(10, RX_BH - 10)
                    if self.g(x, y) not in (T_WATER, T_CLIFF) and not self.solid_at(x, y, 0.6) and self.building_at(x, y) is None:
                        junk = [["ammo", rnd.randint(3, 14)], ["bandage", 1], ["scrap", 1], ["wire", 1], ["cash", rnd.randint(2, 12)]]
                        items = [list(rnd.choice(junk))] if rnd.random() < 0.55 else []
                        self.cont.append({"kind": "body", "x": x, "y": y, "b": b, "bld": -1, "items": items, "open": False,
                                          "search": 1.4, "id": len(self.cont), "name": tr("A climber"), "old": True})
                        break
        # firewood: almost every cabin has some
        for bd in self.bld:
            if bd.kind == "cabin" and rnd.random() < 0.7:
                for c in self.cont:
                    if c["bld"] == bd.idx:
                        c["items"].append(["wood", rnd.randint(1, 2)])
                        break

    def _small(self, kind, x, y, b) -> dict:
        """A small find: one piece of gear lying on the ground, an ammo or med crate, or a locked case."""
        rnd = self.rnd
        if kind == "ammo_box":
            items = [["ammo", rnd.randint(25, 60 + 15 * b)]]
        elif kind == "med_box":
            pool = [("bandage", 1, 3), ("medkit", 1, 2), ("cell", 1, 1)] + ([("trauma", 1, 1), ("shieldpack", 1, 1)] if b >= 2 else []) \
                + ([("tea", 1, 1), ("warmers", 1, 2)] if b >= 2 else [])
            k, lo, hi = rnd.choice(pool)
            items = [[k, rnd.randint(lo, hi)]]
        elif kind == "case":
            items = rx_roll_loot(rnd, min(RX_NB - 1, b + 1), 1, 1.4)
            items += [["cash", rnd.randint(30, 90) * (1 + b)]]
        else:
            gear = [k for k, it in RX_ITEMS.items() if it["kind"] in ("gun", "body", "head", "feet", "cloak", "rod")
                    and it["lvl"] <= b and it["price"] > 0]
            weights = [{"standard": 8, "rare": 4, "special": 2, "epic": 1, "exotic": 0.3}[rx_item(k)["tier"]] for k in gear]
            k = rnd.choices(gear, weights=weights)[0]
            items = [[k, 1]]
        return {"kind": kind, "x": x, "y": y, "b": b, "bld": -1, "items": items, "open": False,
                "search": {"ground": 0.6, "ammo_box": 1.0, "med_box": 1.0, "case": 2.6}[kind], "id": len(self.cont)}

    def _container(self, kind, x, y, b, bld) -> dict:
        rnd = self.rnd
        n = {"crate": rnd.randint(1, 3), "cabinet": rnd.randint(2, 3), "bag": rnd.randint(1, 2),
             "vault": rnd.randint(3, 5)}[kind]
        bb = b + (1 if kind == "vault" and b < RX_NB - 1 else 0)
        items = rx_roll_loot(rnd, min(RX_NB - 1, bb), n, 1.25 if kind == "vault" else 1.0)
        return {"kind": kind, "x": x, "y": y, "b": b, "bld": bld, "items": items, "open": False,
                "search": {"crate": 1.2, "cabinet": 1.6, "bag": 0.9, "vault": 4.0}[kind], "id": len(self.cont)}

    # -- collision and sight
    def solid_at(self, x, y, r) -> bool:
        if self.g(x, y) == T_CLIFF:
            return True
        for o in self.near(x, y, r + 0.2):
            if not o.solid:
                continue
            if o.shape == "c":
                if (o.x - x) ** 2 + (o.y - y) ** 2 < (o.r + r) ** 2:
                    return True
            else:
                if abs(o.x - x) < o.w / 2 + r and abs(o.y - y) < o.h / 2 + r:
                    return True
        return False

    def push_out(self, x, y, r):
        """Move a circle out of anything solid. Returns the new position."""
        for _ in range(3):
            moved = False
            for o in self.near(x, y, r + 0.2):
                if not o.solid:
                    continue
                if o.shape == "c":
                    dx, dy = x - o.x, y - o.y
                    d2 = dx * dx + dy * dy
                    rr_ = o.r + r
                    if d2 < rr_ * rr_:
                        d = _rxm.sqrt(d2) or 0.001
                        x, y = o.x + dx / d * rr_, o.y + dy / d * rr_
                        moved = True
                else:
                    hw, hh = o.w / 2 + r, o.h / 2 + r
                    dx, dy = x - o.x, y - o.y
                    if abs(dx) < hw and abs(dy) < hh:
                        px, py = hw - abs(dx), hh - abs(dy)
                        if px < py:
                            x = o.x + (hw if dx > 0 else -hw)
                        else:
                            y = o.y + (hh if dy > 0 else -hh)
                        moved = True
            # the cliff band
            for sx, sy in ((r, 0), (-r, 0), (0, r), (0, -r)):
                if self.g(x + sx, y + sy) == T_CLIFF:
                    x -= sx * 0.5
                    y -= sy * 0.5
                    moved = True
            if not moved:
                break
        return x, y

    def ray(self, x0, y0, x1, y1, through_hide=True) -> float:
        """First thing that stops a bullet (or a look) on the way from (x0, y0) to (x1, y1): 0..1 of the way, 1 = clear."""
        dx, dy = x1 - x0, y1 - y0
        L = _rxm.hypot(dx, dy)
        if L < 1e-6:
            return 1.0
        best = 1.0
        cand = set()
        steps = int(L / 6.0) + 1
        for k in range(steps + 1):
            px, py = x0 + dx * k / steps, y0 + dy * k / steps
            cx, cy = int(px // self.HC), int(py // self.HC)
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1):
                    for i in self.hash.get((cx + ox, cy + oy), ()):
                        cand.add(i)
        for i in cand:
            o = self.objs[i]
            if not o.solid:
                continue
            if o.shape == "c":
                fx, fy = x0 - o.x, y0 - o.y
                a = dx * dx + dy * dy
                bq = 2 * (fx * dx + fy * dy)
                c = fx * fx + fy * fy - o.r * o.r
                disc = bq * bq - 4 * a * c
                if disc >= 0:
                    sq = _rxm.sqrt(disc)
                    t = (-bq - sq) / (2 * a)
                    if 0 <= t < best:
                        best = t
                    elif c < 0:
                        pass
            else:
                tmin, tmax = 0.0, best
                ok = True
                for p0, d, lo, hi in ((x0, dx, o.x - o.w / 2, o.x + o.w / 2), (y0, dy, o.y - o.h / 2, o.y + o.h / 2)):
                    if abs(d) < 1e-9:
                        if p0 < lo or p0 > hi:
                            ok = False
                            break
                    else:
                        t1, t2 = (lo - p0) / d, (hi - p0) / d
                        if t1 > t2:
                            t1, t2 = t2, t1
                        tmin, tmax = max(tmin, t1), min(tmax, t2)
                        if tmin > tmax:
                            ok = False
                            break
                if ok and tmin < best:
                    best = tmin
        # the cliffs on the sides
        steps = int(L / 1.5) + 1
        for k in range(1, steps + 1):
            t = k / steps
            if t >= best:
                break
            if self.g(x0 + dx * t, y0 + dy * t) == T_CLIFF:
                best = t
                break
        return best

    def hide_at(self, x, y) -> float:
        """How much the spot hides you (0 = open ground)."""
        h = 0.0
        t = self.g(x, y)
        if t == T_CROP:
            h = 0.55
        for o in self.near(x, y, 3.5):
            if o.hide <= 0:
                continue
            rr_ = o.r * (3.6 if o.kind in ("tree", "pine") else 1.0)
            if (o.x - x) ** 2 + (o.y - y) ** 2 < rr_ * rr_:
                h = max(h, o.hide)
        return h

    def building_at(self, x, y):
        for bd in self._bld_near(x, y):
            if bd.inside(x, y):
                return bd
        return None

    def _bld_near(self, x, y):
        if not hasattr(self, "_bhash"):
            self._bhash = {}
            for bd in self.bld:
                for cy in range(int(bd.y // 40), int((bd.y + bd.h) // 40) + 1):
                    self._bhash.setdefault(cy, []).append(bd)
        return self._bhash.get(int(y // 40), ())

    def water_near(self, x, y, d=2.6) -> bool:
        for ox in (-d, 0, d):
            for oy in (-d, 0, d):
                if self.g(x + ox, y + oy) == T_WATER:
                    return True
        return any((hx - x) ** 2 + (hy - y) ** 2 < 6.0 for hx, hy in self.holes)
