

# ---------------------------------------------------------------------------------------------------- drawing the world
# 11.13: the ground is painted from textures (grass blades, needles, snow drifts, mud, ice cracks), blended softly
# where one ground meets another, then shaded. Colours are muted and natural.
RX_TCOL = {
    T_PATH: "#7E6A4E", T_CROP: "#A8904E", T_WATER: "#2C4B58", T_MUD: "#4A3C2C", T_PINE: "#3B4A30", T_ROCK: "#6E6D68",
    T_SNOW: "#DCE3EA", T_ICE: "#A9C4D2", T_DEEP: "#E9EEF2", T_CLIFF: "#47484C", T_FLOOR: "#7A5E42"}
RX_GRASS = ["#5F7C3C", "#566F35", "#41553A", "#9AAE96", "#C9D4DB"]
RX_ROOFS = ["#7B4136", "#4E5868", "#5E5141", "#4A5E48"]

# materials: what each texture is. The order is the painting order (later ones cover earlier ones at their edges).
RXM_PLAINS, RXM_FARM, RXM_FOREST, RXM_SNOW, RXM_DEEP, RXM_ROCK, RXM_SROCK, RXM_MUD, RXM_CROP, RXM_PATH, RXM_ICE, \
    RXM_SHORE, RXM_WATER, RXM_CLIFF, RXM_SCLIFF = range(15)
RXM_BASE = {RXM_PLAINS: "#5F7C3C", RXM_FARM: "#55693A", RXM_FOREST: "#46503A", RXM_SNOW: "#D9E1E8", RXM_DEEP: "#E8EDF1",
            RXM_ROCK: "#6B6A65", RXM_SROCK: "#A3A9B0", RXM_MUD: "#4B3D2D", RXM_CROP: "#A38B4C", RXM_PATH: "#7C6A4F",
            RXM_ICE: "#A4C1CF", RXM_SHORE: "#4A4535", RXM_WATER: "#2A4855", RXM_CLIFF: "#3F4044", RXM_SCLIFF: "#6C737C"}
def threading_current():
    import threading
    return threading.current_thread()


RX_REF = 14.0                    # textures are painted at 14 px a metre, then scaled to the zoom
RX_TEX: dict = {}


def _hash2(i, j, s=0) -> float:
    n = (i * 73856093) ^ (j * 19349663) ^ (s * 83492791)
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n & 0xFFFF) / 65535.0


def rx_material(w, i: int, j: int) -> int:
    if i < 0 or j < 0 or i >= RX_GW or j >= RX_GH:
        return RXM_CLIFF
    k = j * RX_GW + i
    t = w.grid[k]
    b = w.bio[k] if hasattr(w, "bio") else rx_biome_at(j * RX_CELL)
    if t == T_GRASS:
        return RXM_PLAINS if b == 0 else RXM_FARM if b == 1 else RXM_FOREST
    if t == T_ROCK:
        return RXM_SROCK if b >= 3 else RXM_ROCK
    if t == T_CLIFF:
        return RXM_SCLIFF if b >= 3 else RXM_CLIFF
    return {T_PINE: RXM_FOREST, T_SNOW: RXM_SNOW, T_DEEP: RXM_DEEP, T_ICE: RXM_ICE, T_MUD: RXM_MUD, T_PATH: RXM_PATH,
            T_FLOOR: RXM_PATH, T_CROP: RXM_CROP, T_WATER: RXM_WATER}.get(t, RXM_PLAINS)


def _tex_paint(m: int, q: QPainter, N: int, rnd) -> None:
    """One seamless texture tile (N px square at RX_REF px a metre)."""
    base = QColor(RXM_BASE[m])
    q.fillRect(0, 0, N, N, base)
    k = RX_REF

    def wrap(fn, x, y, ext):
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                if -ext < x + ox < N + ext and -ext < y + oy < N + ext:
                    fn(x + ox, y + oy)

    def blobs(n, rmin, rmax, cols, amin, amax):
        q.setPen(Qt.PenStyle.NoPen)
        for _ in range(n):
            x, y, r = rnd.uniform(0, N), rnd.uniform(0, N), rnd.uniform(rmin, rmax) * k
            c = QColor(rnd.choice(cols))

            def one(px, py, r=r, c=c):
                g = QRadialGradient(QPointF(px, py), r)
                c1 = QColor(c)
                c1.setAlpha(rnd.randint(amin, amax))
                c2 = QColor(c)
                c2.setAlpha(0)
                g.setColorAt(0, c1)
                g.setColorAt(1, c2)
                q.setBrush(g)
                q.drawEllipse(QPointF(px, py), r, r)
            wrap(one, x, y, r)

    def strokes(n, lmin, lmax, cols, amin, amax, wid, ang=None, spread=6.28):
        for _ in range(n):
            x, y = rnd.uniform(0, N), rnd.uniform(0, N)
            L = rnd.uniform(lmin, lmax) * k
            a = (ang if ang is not None else rnd.uniform(0, 6.28)) + rnd.uniform(-spread / 2, spread / 2)
            c = QColor(rnd.choice(cols))
            c.setAlpha(rnd.randint(amin, amax))
            q.setPen(QPen(c, max(1.0, wid * k), cap=Qt.PenCapStyle.RoundCap))
            dx, dy = _rxm.cos(a) * L, _rxm.sin(a) * L

            def one(px, py, dx=dx, dy=dy):
                q.drawLine(QPointF(px, py), QPointF(px + dx, py + dy))
            wrap(one, x, y, L + 2)

    def dots(n, rmin, rmax, cols, amin, amax):
        q.setPen(Qt.PenStyle.NoPen)
        for _ in range(n):
            x, y, r = rnd.uniform(0, N), rnd.uniform(0, N), rnd.uniform(rmin, rmax) * k
            c = QColor(rnd.choice(cols))
            c.setAlpha(rnd.randint(amin, amax))
            q.setBrush(c)

            def one(px, py, r=r):
                q.drawEllipse(QPointF(px, py), r, r * rnd.uniform(0.6, 1.0))
            wrap(one, x, y, r + 1)

    if m in (RXM_PLAINS, RXM_FARM, RXM_FOREST):
        d1, d2, l1 = base.darker(135).name(), base.darker(170).name(), base.lighter(135).name()
        blobs(46, 1.0, 3.2, [d1, l1, d2], 30, 75)
        if m == RXM_FOREST:
            blobs(30, 0.8, 2.2, ["#5A4A30", "#4E5E36", "#6A5A3A"], 50, 100)
            strokes(3200, 0.12, 0.32, ["#7A6440", "#5E4C30", "#3A4A2C", "#8A7450", "#55663A"], 120, 220, 0.035)
            dots(320, 0.03, 0.09, ["#6E5A3C", "#2B3322", "#58703E"], 130, 230)
        else:
            strokes(4200, 0.14, 0.36, [d1, d2, l1, base.lighter(150).name(), "#7A9648" if m == RXM_PLAINS else "#6A7E3E"],
                    120, 230, 0.035, -_rxm.pi / 2, 1.5)
            # tufts: little fans of blades
            for _ in range(140):
                x, y = rnd.uniform(0, N), rnd.uniform(0, N)
                c = QColor(rnd.choice([d2, d1, l1]))
                c.setAlpha(rnd.randint(150, 230))
                q.setPen(QPen(c, max(1.0, 0.04 * k), cap=Qt.PenCapStyle.RoundCap))
                for f in range(5):
                    a = -_rxm.pi / 2 + (f - 2) * 0.32 + rnd.uniform(-0.1, 0.1)
                    L = rnd.uniform(0.25, 0.45) * k

                    def one(px, py, a=a, L=L):
                        q.drawLine(QPointF(px, py), QPointF(px + _rxm.cos(a) * L, py + _rxm.sin(a) * L))
                    wrap(one, x, y, L + 2)
            if m == RXM_PLAINS:
                dots(26, 0.04, 0.07, ["#E9E4C9", "#E6D36A", "#D9DCE6"], 160, 230)
            else:
                blobs(10, 0.8, 1.6, ["#4B3D2D"], 30, 60)
    elif m == RXM_CROP:
        q.setPen(Qt.PenStyle.NoPen)
        for row in range(int(N / (0.9 * k)) + 1):
            y = row * 0.9 * k
            q.setBrush(QColor(80, 62, 34, 70))
            q.drawRect(QRectF(0, y + 0.55 * k, N, 0.32 * k))
        strokes(3000, 0.15, 0.4, ["#C2A35A", "#8E7740", "#B59A55", "#D4B86C", "#7D6A3A"], 120, 220, 0.04, -_rxm.pi / 2, 0.9)
    elif m == RXM_MUD:
        blobs(60, 0.6, 2.2, ["#3A2F23", "#5A4935", "#2E261C"], 50, 110)
        q.setPen(Qt.PenStyle.NoPen)
        for _ in range(9):
            x, y, r = rnd.uniform(0, N), rnd.uniform(0, N), rnd.uniform(0.4, 1.1) * k

            def pud(px, py, r=r):
                q.setBrush(QColor(42, 52, 56, 170))
                q.drawEllipse(QPointF(px, py), r, r * 0.6)
                q.setBrush(QColor(150, 165, 170, 45))
                q.drawEllipse(QPointF(px - r * 0.25, py - r * 0.18), r * 0.45, r * 0.2)
            wrap(pud, x, y, r)
        dots(300, 0.02, 0.07, ["#6B5A44", "#2A2219"], 100, 200)
    elif m == RXM_PATH:
        blobs(40, 0.8, 2.5, ["#6A583F", "#8C7A5C", "#5E4E38"], 40, 90)
        dots(500, 0.03, 0.1, ["#9A9188", "#5C544B", "#B0A48E", "#4A3F31"], 120, 230)
    elif m in (RXM_ROCK, RXM_SROCK):
        blobs(70, 0.5, 2.2, ["#55544F", "#8E8D86", "#4A4945", "#6E6A60"] if m == RXM_ROCK else ["#8A9098", "#C2C8CF", "#7A8088"], 50, 120)
        dots(400, 0.04, 0.16, ["#5A5954", "#9A988F", "#3E3D3A"] if m == RXM_ROCK else ["#8C929A", "#D4D9DE", "#6E747C"], 120, 220)
        for _ in range(22):
            x, y = rnd.uniform(0, N), rnd.uniform(0, N)
            pts = [QPointF(x, y)]
            a = rnd.uniform(0, 6.28)
            for _s in range(rnd.randint(2, 5)):
                a += rnd.uniform(-0.8, 0.8)
                L = rnd.uniform(0.3, 1.0) * k
                pts.append(QPointF(pts[-1].x() + _rxm.cos(a) * L, pts[-1].y() + _rxm.sin(a) * L))
            q.setPen(QPen(QColor(30, 30, 30, 110), max(1.0, 0.04 * k)))
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    q.drawPolyline(QPolygonF([QPointF(pp.x() + ox, pp.y() + oy) for pp in pts]))
        if m == RXM_ROCK:
            dots(90, 0.04, 0.12, ["#7C8A4E", "#9AA15A", "#5C6A3A"], 90, 170)
        else:
            blobs(30, 0.5, 1.4, ["#E6ECF1"], 80, 150)
    elif m in (RXM_SNOW, RXM_DEEP):
        blobs(40, 1.2, 3.6, ["#A9B9C8", "#FFFFFF", "#BCCAD7"], 50, 110 if m == RXM_SNOW else 80)
        # wind ripples (sastrugi): long blue-grey shadows with a bright lip, all one way
        for _ in range(130 if m == RXM_SNOW else 90):
            x, y = rnd.uniform(0, N), rnd.uniform(0, N)
            L = rnd.uniform(0.8, 2.6) * k
            a = 0.35 + rnd.uniform(-0.18, 0.18)
            bend = rnd.uniform(-0.25, 0.25) * L

            def rip(px, py, L=L, a=a, bend=bend):
                path = QPainterPath(QPointF(px, py))
                ex, ey = px + _rxm.cos(a) * L, py + _rxm.sin(a) * L
                path.quadTo(QPointF((px + ex) / 2 - _rxm.sin(a) * bend, (py + ey) / 2 + _rxm.cos(a) * bend), QPointF(ex, ey))
                q.setBrush(Qt.BrushStyle.NoBrush)
                q.setPen(QPen(QColor(140, 160, 182, 45), max(1.0, 0.16 * k), cap=Qt.PenCapStyle.RoundCap))
                q.drawPath(path)
                q.setPen(QPen(QColor(255, 255, 255, 90), max(1.0, 0.05 * k), cap=Qt.PenCapStyle.RoundCap))
                q.drawPath(path.translated(-0.04 * k, -0.06 * k))
            wrap(rip, x, y, L + 4)
        dots(320, 0.012, 0.035, ["#FFFFFF", "#8FA3B6"], 150, 255)
    elif m == RXM_ICE:
        blobs(30, 1.0, 3.0, ["#8FB0C2", "#C7DDE8", "#7FA3B6"], 50, 100)
        strokes(50, 1.0, 3.0, ["#E6F2F8"], 50, 110, 0.06, 0.6, 0.3)
        for _ in range(30):
            x, y = rnd.uniform(0, N), rnd.uniform(0, N)
            a = rnd.uniform(0, 6.28)
            pts = [QPointF(x, y)]
            for _s in range(rnd.randint(2, 4)):
                a += rnd.uniform(-1.0, 1.0)
                L = rnd.uniform(0.4, 1.5) * k
                pts.append(QPointF(pts[-1].x() + _rxm.cos(a) * L, pts[-1].y() + _rxm.sin(a) * L))
            q.setPen(QPen(QColor(255, 255, 255, 140), max(1.0, 0.03 * k)))
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    q.drawPolyline(QPolygonF([QPointF(pp.x() + ox, pp.y() + oy) for pp in pts]))
    elif m == RXM_WATER:
        blobs(40, 1.5, 4.0, ["#21404C", "#355A68", "#1C3540"], 50, 110)
        q.setBrush(Qt.BrushStyle.NoBrush)
        for _ in range(70):
            x, y = rnd.uniform(0, N), rnd.uniform(0, N)
            r = rnd.uniform(0.3, 0.9) * k
            q.setPen(QPen(QColor(170, 200, 210, rnd.randint(30, 70)), max(1.0, 0.035 * k)))

            def arc(px, py, r=r):
                q.drawArc(QRectF(px - r, py - r * 0.35, 2 * r, r * 0.7), 20 * 16, 140 * 16)
            wrap(arc, x, y, r)
    elif m == RXM_SHORE:
        blobs(40, 0.6, 1.8, ["#2E281E", "#4A4031", "#3A3A30"], 60, 120)
        dots(300, 0.03, 0.08, ["#5E5646", "#262019"], 120, 220)
    elif m in (RXM_CLIFF, RXM_SCLIFF):
        blobs(40, 1.0, 3.0, ["#2E2F33", "#55575C"] if m == RXM_CLIFF else ["#5A6068", "#9AA2AB", "#DDE4EA"], 60, 120)
        strokes(80, 0.8, 2.5, ["#1E1F22"], 60, 130, 0.06, 0.1, 0.4)


def rx_texture(m: int) -> QImage:
    img = RX_TEX.get(m)
    if img is None:
        N = 320
        img = QImage(N, N, QImage.Format.Format_ARGB32_Premultiplied)
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        _tex_paint(m, q, N, _rxr.Random(1000 + m))
        q.end()
        RX_TEX[m] = img
    return img


import atexit as _rxatexit  # noqa: E402
import weakref as _rxweak  # noqa: E402
RX_WORKERS = _rxweak.WeakSet()            # everything that runs a thread: stopped and joined before Python exits


def _rx_stop_all() -> None:
    for w in list(RX_WORKERS):
        try:
            w.close()
        except Exception:  # noqa: BLE001
            pass


_rxatexit.register(_rx_stop_all)

RX_EDGE: list = []
RX_EDGE_LUT = bytes(0 if v < 112 else 255 if v > 144 else int((v - 112) / 32 * 255) for v in range(256))


def rx_edge_noise() -> QImage:
    """Grey noise (mid grey = no change) that frays the borders between grounds. Tiles seamlessly."""
    if RX_EDGE:
        return RX_EDGE[0]
    N = 256
    img = QImage(N, N, QImage.Format.Format_RGB32)
    img.fill(QColor(128, 128, 128))
    q = QPainter(img)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(Qt.PenStyle.NoPen)
    rnd = _rxr.Random(77)
    for r_min, r_max, n, amp in ((14, 30, 70, 60), (5, 12, 260, 50), (2, 4, 700, 40)):
        for _ in range(n):
            x, y, r = rnd.uniform(0, N), rnd.uniform(0, N), rnd.uniform(r_min, r_max)
            v = 255 if rnd.random() < 0.5 else 0
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    if -r < x + ox < N + r and -r < y + oy < N + r:
                        g = QRadialGradient(QPointF(x + ox, y + oy), r)
                        g.setColorAt(0, QColor(v, v, v, amp))
                        g.setColorAt(1, QColor(v, v, v, 0))
                        q.setBrush(g)
                        q.drawEllipse(QPointF(x + ox, y + oy), r, r)
    q.end()
    RX_EDGE.append(img)
    return img


class RxChunks:
    """Terrain painted once per 32 m square and kept. The painting happens on a worker thread (QImage and QPainter
    are safe there, and Qt lets go of the GIL while it paints): the game never waits for the ground."""
    CH = 32.0
    MG = 2                       # margin cells, so neighbouring squares blend the same way

    def __init__(self, world: RxWorld) -> None:
        import threading
        self.w = world
        self.cache: dict = {}
        self.order: list = []
        self.want: list = []                     # keys to paint, the newest first
        self.pending: set = set()
        self.done: list = []                     # (key, QImage) painted and waiting to become pixmaps
        self.lock = threading.Condition()
        self.stop = False
        self.th = threading.Thread(target=self._run, name="rx-chunks", daemon=True)
        self.th.start()
        RX_WORKERS.add(self)

    def close(self) -> None:
        with self.lock:
            self.stop = True
            self.want.clear()
            self.lock.notify_all()
        if self.th.is_alive() and threading_current() is not self.th:
            self.th.join(2.0)

    def _run(self) -> None:
        rx_edge_noise()
        if self.stop:
            return
        for m in range(15):                      # every texture first, before any square needs it
            if self.stop:
                return
            rx_texture(m)
        while True:
            with self.lock:
                while not self.want and not self.stop:
                    self.lock.wait(0.5)
                if self.stop:
                    return
                key = self.want.pop(0)
            try:
                img = self._paint(key[0], key[1], key[2] / 4.0)
            except Exception as exc:  # noqa: BLE001
                log.warning("rx chunk %s failed: %s", key, exc)
                img = None
            with self.lock:
                self.done.append((key, img))

    @staticmethod
    def qppm(ppm: float) -> int:
        return max(4, int(round(ppm * 4)))       # squares are kept per quarter pixel of zoom

    def pump(self) -> None:
        """Main thread: turn finished squares into pixmaps."""
        with self.lock:
            done, self.done = self.done, []
        for key, img in done:
            self.pending.discard(key)
            if img is None:
                continue
            self.cache[key] = QPixmap.fromImage(img)
            self.order.append(key)
            if len(self.order) > 110:
                old = self.order.pop(0)
                self.cache.pop(old, None)

    def request(self, ci, cj, ppm, urgent=True) -> None:
        key = (ci, cj, self.qppm(ppm))
        if key in self.cache or key in self.pending:
            if urgent and key in self.pending:
                with self.lock:
                    if key in self.want and self.want.index(key) > 0:
                        self.want.remove(key)
                        self.want.insert(0, key)
            return
        self.pending.add(key)
        with self.lock:
            if urgent:
                self.want.insert(0, key)
            else:
                self.want.append(key)
            self.lock.notify()

    def get(self, ci, cj, ppm):
        """The square if it is painted (None while the worker is on it: it is asked for now)."""
        key = (ci, cj, self.qppm(ppm))
        pm = self.cache.get(key)
        if pm is None:
            self.request(ci, cj, ppm)
        return pm

    def paint_now(self, ci, cj, ppm):
        """Main thread, blocking: for tests and screenshots."""
        key = (ci, cj, self.qppm(ppm))
        if key not in self.cache:
            self.cache[key] = QPixmap.fromImage(self._paint(ci, cj, key[2] / 4.0))
        return self.cache[key]

    def mats(self, ci, cj):
        """The material of every cell of this square plus a margin (cells next to water become wet shore)."""
        w = self.w
        n = int(self.CH / RX_CELL)
        MG = self.MG
        M = n + 2 * MG
        i0, j0 = int(ci * n) - MG, int(cj * n) - MG
        out = bytearray(M * M)
        for v in range(M):
            for u in range(M):
                out[v * M + u] = rx_material(w, i0 + u, j0 + v)
        wet = (RXM_PLAINS, RXM_FARM, RXM_FOREST, RXM_PATH, RXM_CROP)
        for v in range(M):
            for u in range(M):
                if out[v * M + u] in wet:
                    for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        uu, vv = u + du, v + dv
                        if 0 <= uu < M and 0 <= vv < M and out[vv * M + uu] == RXM_WATER:
                            out[v * M + u] = RXM_SHORE
                            break
        return out, M, i0, j0

    def _paint(self, ci, cj, ppm):
        size = int(self.CH * ppm) + 1
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        mats, M, i0, j0 = self.mats(ci, cj)
        p = QPainter(img)
        cs = RX_CELL * ppm
        off = -self.MG * cs
        present = sorted(set(mats))
        sc = ppm / RX_REF
        for li, m in enumerate(present):
            tex = rx_texture(m)
            br = QBrush(tex)
            tw = tex.width() * sc
            tf = QTransform()
            tf.translate(-((ci * self.CH * ppm) % tw), -((cj * self.CH * ppm) % tw))
            tf.scale(sc, sc)
            br.setTransform(tf)
            if li == 0:
                p.fillRect(QRectF(0, 0, size, size), br)
                continue
            # where this ground is: the cell mask, smoothed, pushed around by world-fixed noise, then cut sharp
            # again. The border wanders like real ground does and lines up across squares.
            if not any(x >= m for x in mats):
                continue
            SUBP = 12
            F = M * SUBP
            gm = QImage(F, F, QImage.Format.Format_RGB32)
            gm.fill(QColor(0, 0, 0))
            q = QPainter(gm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.setPen(Qt.PenStyle.NoPen)
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            Rr = SUBP * 1.3
            blob = QRadialGradient(QPointF(0, 0), Rr)
            blob.setColorAt(0, QColor(170, 170, 170))
            blob.setColorAt(1, QColor(0, 0, 0))
            for v in range(M):
                for u in range(M):
                    if mats[v * M + u] < m:
                        continue
                    c = QPointF((u + 0.5) * SUBP, (v + 0.5) * SUBP)
                    q.setBrush(blob)
                    q.translate(c)
                    q.drawEllipse(QPointF(0, 0), Rr, Rr)
                    q.translate(-c.x(), -c.y())
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
            nz = rx_edge_noise()
            nb = QBrush(nz)
            tfn = QTransform()
            nw = nz.width()
            # the noise is fixed to the world (6 px a metre here), so borders line up across squares
            tfn.translate(-((i0 * SUBP) % nw), -((j0 * SUBP) % nw))
            nb.setTransform(tfn)
            q.fillRect(0, 0, F, F, nb)
            q.end()
            # a steep curve (not a hard cut): crisp borders that still blend over a few pixels
            gm = gm.convertToFormat(QImage.Format.Format_Grayscale8)
            ptr = gm.constBits()
            ptr.setsize(gm.sizeInBytes())
            raw = bytes(ptr).translate(RX_EDGE_LUT)
            gm = QImage(raw, gm.width(), gm.height(), gm.bytesPerLine(), QImage.Format.Format_Grayscale8).scaled(
                int(M * cs) + 1, int(M * cs) + 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            lay = QImage(gm.width(), gm.height(), QImage.Format.Format_ARGB32_Premultiplied)
            q = QPainter(lay)
            q.translate(-off, -off)
            q.fillRect(QRectF(off, off, gm.width(), gm.height()), br)
            q.end()
            lay.setAlphaChannel(gm)
            ox = oy = off
            p.drawImage(QPointF(ox, oy), lay)
        # soft light and shade over everything: gentle relief, no flat colour fields
        w = self.w
        n = int(self.CH / RX_CELL)
        g = n + 2 * self.MG
        i0, j0 = int(ci * n) - self.MG, int(cj * n) - self.MG
        sh = bytearray(g * g)
        for v in range(g):
            jj = j0 + v
            for u in range(g):
                ii = i0 + u
                sh[v * g + u] = w.shade[jj * RX_GW + ii] if 0 <= ii < RX_GW and 0 <= jj < RX_GH else 110
        shb = bytes(sh)
        simg = QImage(shb, g, g, g, QImage.Format.Format_Grayscale8).scaled(
            int(g * cs) + 1, int(g * cs) + 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SoftLight)
        p.setOpacity(0.38)
        p.drawImage(QPointF(off, off), simg)
        p.setOpacity(1.0)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.end()
        return img


def rx_overview(world: RxWorld) -> QImage:
    """The whole map at one pixel per 2 m (the plane, the biome picker, and the map until the detailed one is ready)."""
    img = QImage(RX_GW, RX_GH, QImage.Format.Format_RGB32)
    for j in range(RX_GH):
        for i in range(RX_GW):
            m = rx_material(world, i, j)
            c = QColor(RXM_BASE[m])
            s = (world.shade[j * RX_GW + i] - 128) / 128.0
            c = c.lighter(100 + int(s * 14)) if s > 0 else c.darker(100 + int(-s * 14))
            img.setPixel(i, j, c.rgb())
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    sc = 1 / RX_CELL
    for o in world.objs:
        if o.kind in ("tree", "pine", "bush"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2C4426" if o.b < 3 else "#55705E") if o.kind != "bush" else QColor(40, 66, 34, 150))
            p.drawEllipse(QPointF(o.x * sc, o.y * sc), 1.1, 1.1)
        elif o.kind == "rock":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#5E5F62") if o.b < 3 else QColor("#9AA1A8"))
            p.drawEllipse(QPointF(o.x * sc, o.y * sc), max(0.6, o.r * sc), max(0.6, o.r * sc))
    for bd in world.bld:
        p.setPen(QPen(QColor(0, 0, 0, 160), 0.6))
        p.setBrush(QColor(RX_ROOFS[bd.roof] if bd.kind != "radar" else "#5A6068"))
        p.drawRect(QRectF(bd.x * sc, bd.y * sc, bd.w * sc, bd.h * sc))
    p.end()
    return img


class RxMapImage:
    """The detailed map: the same textured ground at 3 px a metre, then every tree, rock, building, the track and a
    grid on top. Painted on a thread of its own during the flight; the overview stands in until it is ready."""
    PPM = 3.0

    def __init__(self, world: RxWorld, chunks: RxChunks) -> None:
        import threading
        self.w = world
        self.ch = chunks
        self.img = QImage(int(RX_W * self.PPM), int(RX_H * self.PPM), QImage.Format.Format_RGB32)
        self.img.fill(QColor("#2A2C30"))
        self.ready = False
        self.stop = False
        self.pm = None
        self.th = threading.Thread(target=self._run, name="rx-map", daemon=True)
        self.th.start()
        RX_WORKERS.add(self)

    def close(self) -> None:
        self.stop = True
        if self.th.is_alive() and threading_current() is not self.th:
            self.th.join(2.0)

    def _run(self) -> None:
        try:
            n = int(RxChunks.CH)
            p = QPainter(self.img)
            for cj in range(int(RX_H // n) + 1):
                for ci in range(int(RX_W // n) + 1):
                    if self.stop:
                        p.end()
                        return
                    img = self.ch._paint(ci, cj, self.PPM)
                    p.drawImage(QPointF(ci * RxChunks.CH * self.PPM, cj * RxChunks.CH * self.PPM), img)
            p.end()
            if self.stop:
                return
            self._details()
            self.ready = True
        except Exception as exc:  # noqa: BLE001
            log.warning("rx map failed: %s", exc)

    def pixmap(self):
        """Main thread: the finished map (None until it is ready)."""
        if self.ready and self.pm is None:
            self.pm = QPixmap.fromImage(self.img)
        return self.pm

    def _details(self) -> None:
        w = self.w
        k = self.PPM
        p = QPainter(self.img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # the track
        if getattr(w, "road", None):
            path = QPainterPath()
            for i, (x, y) in enumerate(w.road):
                if i == 0:
                    path.moveTo(x * k, y * k)
                else:
                    path.lineTo(x * k, y * k)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(40, 30, 20, 120), 4.2, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
            p.setPen(QPen(QColor(214, 196, 160, 200), 1.6, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        for o in w.objs:
            x, y = o.x * k, o.y * k
            if o.kind in ("tree", "pine", "bush"):
                r = (o.r * (3.2 if o.kind != "bush" else 1.0)) * k
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 60))
                p.drawEllipse(QPointF(x + r * 0.25, y + r * 0.3), r, r)
                col = QColor("#2E4A27") if o.kind == "tree" else QColor("#24392A") if o.kind == "pine" else QColor("#3A5A30")
                if o.b >= 3:
                    col = QColor("#5D7568")
                p.setBrush(col)
                p.drawEllipse(QPointF(x, y), r, r)
                p.setBrush(QColor(255, 255, 255, 28 if o.b < 3 else 70))
                p.drawEllipse(QPointF(x - r * 0.3, y - r * 0.3), r * 0.45, r * 0.45)
            elif o.kind == "rock":
                p.setPen(QPen(QColor(0, 0, 0, 90), 0.8))
                p.setBrush(QColor("#77766F") if o.b < 3 else QColor("#A9B0B7"))
                p.drawPath(rx_rock_path(o, k, x, y))
            elif o.bld < 0 and o.shape == "r":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#6A5034") if o.kind in ("fence", "log") else QColor("#C9A64E") if o.kind == "hay" else
                           QColor("#8C9096"))
                p.drawRect(QRectF(x - o.w / 2 * k, y - o.h / 2 * k, o.w * k, o.h * k))
        for bd in w.bld:
            r = QRectF(bd.x * k, bd.y * k, bd.w * k, bd.h * k)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawRect(r.translated(2.0, 2.5))
            col = QColor(RX_ROOFS[bd.roof]) if bd.kind != "radar" else QColor("#596069")
            if bd.b >= 3:
                col = mix(col, QColor("#E8EEF3"), 0.55)
            p.setPen(QPen(col.darker(160), 1.0))
            p.setBrush(col)
            p.drawRect(r)
            p.setPen(QPen(col.darker(125), 0.8))
            if bd.w > bd.h:
                p.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))
            else:
                p.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
        # grid every 30 m
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        x = 0.0
        while x <= RX_W:
            p.drawLine(QPointF(x * k, 0), QPointF(x * k, RX_H * k))
            x += 30.0
        y = 0.0
        while y <= RX_H:
            p.drawLine(QPointF(0, y * k), QPointF(RX_W * k, y * k))
            y += 30.0
        # biome borders
        p.setPen(QPen(QColor(255, 255, 255, 110), 1.4, Qt.PenStyle.DashLine))
        for b in range(1, RX_NB):
            y = rx_biome_top(b) * k
            p.drawLine(QPointF(0, y), QPointF(RX_W * k, y))
        p.end()


def rx_rock_path(o: RxObj, ppm: float, sx: float, sy: float) -> QPainterPath:
    path = QPainterPath()
    n = 9
    for k in range(n):
        a = k / n * 6.283 + o.var
        rr_ = o.r * (0.8 + 0.32 * _hash2(o.var * 7 + k, int(o.r * 10)))
        px, py = sx + _rxm.cos(a) * rr_ * ppm, sy + _rxm.sin(a) * rr_ * ppm
        if k == 0:
            path.moveTo(px, py)
        else:
            path.lineTo(px, py)
    path.closeSubpath()
    return path


RX_SPRITES: dict = {}


def rx_draw_obj(p: QPainter, o: RxObj, sx: float, sy: float, ppm: float, layer: int, al: float = 1.0) -> None:
    """Rocks, crowns and bushes are drawn once per size and zoom, then reused (they are most of what is on screen)."""
    k = o.kind
    if (layer == 0 and k in ("rock", "tree", "pine")) or (layer == 2 and k in ("tree", "pine", "bush")):
        rb = round(o.r * 4) / 4
        key = (k, layer, o.var, rb, o.b >= 3, o.b, round(ppm, 1))
        spr = RX_SPRITES.get(key)
        if spr is None:
            ext = rb * (4.6 if k in ("tree", "pine") else 2.0) * ppm + 6
            size = int(ext * 2) + 2
            pm = QPixmap(size, size)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            proto = RxObj(k, 0, 0, "c", r=rb, var=o.var)
            proto.b = o.b
            _rx_draw_obj_raw(q, proto, size / 2, size / 2, ppm, layer, 1.0)
            q.end()
            if len(RX_SPRITES) > 1200:
                RX_SPRITES.clear()
            spr = RX_SPRITES[key] = pm
        p.setOpacity(al)
        p.drawPixmap(QPointF(sx - spr.width() / 2, sy - spr.height() / 2), spr)
        p.setOpacity(1.0)
        return
    _rx_draw_obj_raw(p, o, sx, sy, ppm, layer, al)


def _clump(p, cx, cy, r, col: QColor, light=1.0) -> None:
    """One leafy clump: lit from the top left, dark underneath."""
    g = QRadialGradient(QPointF(cx - r * 0.35, cy - r * 0.4), r * 1.35)
    g.setColorAt(0, col.lighter(int(118 + 12 * light)))
    g.setColorAt(0.55, col)
    g.setColorAt(1, col.darker(165))
    p.setBrush(g)
    p.drawEllipse(QPointF(cx, cy), r, r)


def _rx_draw_obj_raw(p: QPainter, o: RxObj, sx: float, sy: float, ppm: float, layer: int, al: float = 1.0) -> None:
    """layer 0: on the ground (under people). layer 2: crowns and bushes (over people)."""
    k = o.kind
    p.setOpacity(al)
    snow = o.b >= 3
    if layer == 0:
        if k == "rock":
            path = rx_rock_path(o, ppm, sx, sy)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawPath(path.translated(o.r * ppm * 0.22, o.r * ppm * 0.28))
            base = QColor("#75746E") if not snow else QColor("#8A9098")
            g = QLinearGradient(QPointF(sx - o.r * ppm, sy - o.r * ppm), QPointF(sx + o.r * ppm, sy + o.r * ppm))
            g.setColorAt(0, base.lighter(135))
            g.setColorAt(0.5, base)
            g.setColorAt(1, base.darker(150))
            p.setPen(QPen(QColor(20, 20, 22, 150), max(1.0, ppm * 0.06)))
            p.setBrush(g)
            p.drawPath(path)
            # facets
            p.setPen(QPen(QColor(25, 25, 28, 90), max(1.0, ppm * 0.05)))
            a = o.var * 1.3
            p.drawLine(QPointF(sx - _rxm.cos(a) * o.r * ppm * 0.6, sy - _rxm.sin(a) * o.r * ppm * 0.5),
                       QPointF(sx + _rxm.cos(a + 0.6) * o.r * ppm * 0.3, sy + _rxm.sin(a + 0.6) * o.r * ppm * 0.4))
            p.setPen(Qt.PenStyle.NoPen)
            if snow:
                cap = QPainterPath()
                cap.addEllipse(QPointF(sx - o.r * ppm * 0.15, sy - o.r * ppm * 0.2), o.r * ppm * 0.72, o.r * ppm * 0.55)
                p.setBrush(QColor(240, 245, 250, 235))
                p.drawPath(cap.intersected(path))
            elif o.b <= 1:
                p.setBrush(QColor(110, 130, 70, 90))
                p.drawEllipse(QPointF(sx - o.r * ppm * 0.3, sy + o.r * ppm * 0.25), o.r * ppm * 0.3, o.r * ppm * 0.2)
        elif k in ("tree", "pine"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 55))
            p.drawEllipse(QPointF(sx + o.r * ppm * 1.6, sy + o.r * ppm * 2.0), o.r * ppm * 3.0, o.r * ppm * 2.6)
            p.setBrush(QColor("#4A3626"))
            p.drawEllipse(QPointF(sx, sy), o.r * ppm, o.r * ppm)
        elif k == "wall":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2F261F") if not o.var else QColor("#4E535B"))
            p.drawRect(QRectF(sx - o.w / 2 * ppm, sy - o.h / 2 * ppm, o.w * ppm, o.h * ppm))
        elif k in ("table", "shelf"):
            r = QRectF(sx - o.w / 2 * ppm, sy - o.h / 2 * ppm, o.w * ppm, o.h * ppm)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRect(r.translated(ppm * 0.12, ppm * 0.15))
            p.setPen(QPen(QColor(0, 0, 0, 140), 1))
            p.setBrush(QColor("#6A4C31") if k == "table" else QColor("#4E3A29"))
            p.drawRect(r)
            p.setPen(QPen(QColor(0, 0, 0, 50), 1))
            p.drawLine(QPointF(r.left() + ppm * 0.1, r.center().y()), QPointF(r.right() - ppm * 0.1, r.center().y()))
        elif k == "fence":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 50))
            p.drawRect(QRectF(sx - o.w / 2 * ppm + ppm * 0.12, sy - o.h / 2 * ppm + ppm * 0.18, o.w * ppm, o.h * ppm))
            p.setBrush(QColor("#6E5236"))
            p.drawRect(QRectF(sx - o.w / 2 * ppm, sy - o.h / 2 * ppm, o.w * ppm, o.h * ppm))
            p.setBrush(QColor("#4A3624"))
            L = max(o.w, o.h)
            for t in range(int(L / 1.5) + 1):
                f = -L / 2 + t * 1.5
                px, py = (sx + f * ppm, sy) if o.w > o.h else (sx, sy + f * ppm)
                p.drawRect(QRectF(px - ppm * 0.16, py - ppm * 0.16, ppm * 0.32, ppm * 0.32))
        elif k in ("hay", "log", "tractor", "barrier", "sandbag", "crate_big"):
            col = {"hay": "#C4A452", "log": "#5E4129", "tractor": "#8E3A32", "barrier": "#8C9097",
                   "sandbag": "#A3926A", "crate_big": "#7A5D36"}[k]
            r = QRectF(sx - o.w / 2 * ppm, sy - o.h / 2 * ppm, o.w * ppm, o.h * ppm)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRoundedRect(r.translated(ppm * 0.2, ppm * 0.28), ppm * 0.25, ppm * 0.25)
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor(col).lighter(120))
            g.setColorAt(1, QColor(col).darker(130))
            p.setPen(QPen(QColor(0, 0, 0, 120), max(1.0, ppm * 0.06)))
            p.setBrush(g)
            p.drawRoundedRect(r, ppm * 0.22, ppm * 0.22)
            p.setPen(QPen(QColor(col).darker(140), max(1.0, ppm * 0.05)))
            if k in ("hay", "sandbag", "log"):
                L = max(o.w, o.h)
                step = 0.9 if k != "log" else 0.45
                for t in range(1, int(L / step) + 1):
                    f = -L / 2 + t * step
                    if o.w > o.h:
                        p.drawLine(QPointF(sx + f * ppm, r.top() + 1), QPointF(sx + f * ppm, r.bottom() - 1)) if k != "log" else \
                            p.drawLine(QPointF(sx + f * ppm, r.top() + r.height() * 0.3), QPointF(sx + f * ppm + ppm * 0.3, r.top() + r.height() * 0.3))
                    else:
                        p.drawLine(QPointF(r.left() + 1, sy + f * ppm), QPointF(r.right() - 1, sy + f * ppm)) if k != "log" else \
                            p.drawLine(QPointF(r.left() + r.width() * 0.3, sy + f * ppm), QPointF(r.left() + r.width() * 0.3, sy + f * ppm + ppm * 0.3))
            elif k == "barrier":
                p.setPen(QPen(QColor("#C9A040"), max(1.0, ppm * 0.1)))
                for t in range(3):
                    f = (t + 0.5) / 3
                    if o.w > o.h:
                        x = r.left() + r.width() * f
                        p.drawLine(QPointF(x - ppm * 0.2, r.top() + 1), QPointF(x + ppm * 0.2, r.bottom() - 1))
                    else:
                        y = r.top() + r.height() * f
                        p.drawLine(QPointF(r.left() + 1, y - ppm * 0.2), QPointF(r.right() - 1, y + ppm * 0.2))
            elif k == "crate_big":
                p.drawLine(r.topLeft(), r.bottomRight())
                p.drawLine(r.topRight(), r.bottomLeft())
            elif k == "tractor":
                p.setBrush(QColor("#1E1E20"))
                p.setPen(Qt.PenStyle.NoPen)
                for fx_, fy_ in ((-0.4, -0.5), (0.4, -0.5), (-0.4, 0.5), (0.4, 0.5)):
                    p.drawRect(QRectF(sx + fx_ * o.w * ppm - ppm * 0.25, sy + fy_ * o.h * ppm - ppm * 0.18, ppm * 0.5, ppm * 0.36))
            if snow and k in ("barrier", "crate_big", "sandbag"):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(240, 245, 250, 200))
                p.drawRoundedRect(QRectF(r.left(), r.top(), r.width(), r.height() * 0.4), ppm * 0.2, ppm * 0.2)
    else:
        if k == "tree":
            rr_ = o.r * 3.6 * ppm
            p.setPen(Qt.PenStyle.NoPen)
            base = QColor("#3D5E2E") if o.b < 2 else QColor("#36502E") if o.b == 2 else QColor("#4E6658")
            rnd = _rxr.Random(o.var * 31 + int(o.r * 40))
            parts = []
            for t in range(9):
                a = t * 2.4 + o.var
                d = rr_ * (0.42 if t < 6 else 0.18) * rnd.uniform(0.8, 1.1)
                parts.append((sx + _rxm.cos(a) * d, sy + _rxm.sin(a) * d, rr_ * rnd.uniform(0.42, 0.56)))
            p.setBrush(QColor(0, 0, 0, 40))
            p.drawEllipse(QPointF(sx, sy), rr_ * 1.02, rr_ * 1.02)
            for i, (cx, cy, r) in enumerate(sorted(parts, key=lambda q: q[1] + q[0] * 0.5)):
                _clump(p, cx, cy, r, base.darker(100 + (i % 3) * 7))
            # leaf speckle
            for _ in range(int(14 + rr_ * 0.6)):
                a, d = rnd.uniform(0, 6.28), rr_ * _rxm.sqrt(rnd.random()) * 0.92
                p.setBrush(QColor(255, 255, 230, rnd.randint(14, 40)) if rnd.random() < 0.5 else QColor(0, 0, 0, rnd.randint(20, 50)))
                p.drawEllipse(QPointF(sx + _rxm.cos(a) * d, sy + _rxm.sin(a) * d), rr_ * 0.06, rr_ * 0.06)
            if snow:
                p.setBrush(QColor(240, 246, 250, 170))
                for cx, cy, r in parts[:5]:
                    p.drawEllipse(QPointF(cx - r * 0.3, cy - r * 0.35), r * 0.45, r * 0.32)
        elif k == "pine":
            rr_ = o.r * 3.4 * ppm
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QPointF(sx, sy), rr_ * 1.0, rr_ * 1.0)
            base = QColor("#25402C") if not snow else QColor("#2C4636")
            for t, f in enumerate((1.0, 0.74, 0.48, 0.24)):
                path = QPainterPath()
                spikes = 15
                for q in range(spikes * 2):
                    a = q / (spikes * 2) * 6.283 + o.var * 0.4 + t * 0.35
                    rad = rr_ * f * (1.0 if q % 2 == 0 else 0.8) * (0.93 + 0.07 * _hash2(q, t, o.var))
                    pt = QPointF(sx + _rxm.cos(a) * rad, sy + _rxm.sin(a) * rad)
                    if q == 0:
                        path.moveTo(pt)
                    else:
                        path.lineTo(pt)
                path.closeSubpath()
                g = QRadialGradient(QPointF(sx - rr_ * f * 0.3, sy - rr_ * f * 0.3), rr_ * f * 1.3)
                c = base.lighter(100 + t * 16)
                g.setColorAt(0, c.lighter(125))
                g.setColorAt(1, c.darker(150))
                p.setBrush(g)
                p.drawPath(path)
                if snow and t >= 1:
                    p.setBrush(QColor(236, 242, 247, 210 if t >= 2 else 120))
                    p.drawPath(path.translated(-rr_ * 0.04, -rr_ * 0.05).intersected(path))
            p.setBrush(QColor("#3A2B1E") if not snow else QColor("#EEF3F7"))
            p.drawEllipse(QPointF(sx, sy), rr_ * 0.07, rr_ * 0.07)
        elif k == "bush":
            rr_ = o.r * ppm
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 50))
            p.drawEllipse(QPointF(sx + rr_ * 0.18, sy + rr_ * 0.22), rr_ * 1.05, rr_ * 1.0)
            base = QColor("#44622F") if o.b < 2 else QColor("#3A5232") if o.b == 2 else QColor("#5D7568")
            rnd = _rxr.Random(o.var * 17 + int(o.r * 40))
            for t in range(6):
                a = t * 1.9 + o.var
                d = rr_ * rnd.uniform(0.25, 0.5)
                _clump(p, sx + _rxm.cos(a) * d, sy + _rxm.sin(a) * d, rr_ * rnd.uniform(0.45, 0.62), base.darker(100 + t * 5), 0.6)
            if o.b <= 1 and o.var == 2:
                p.setBrush(QColor("#9C2F2F"))
                for _ in range(5):
                    a, d = rnd.uniform(0, 6.28), rr_ * rnd.uniform(0.2, 0.7)
                    p.drawEllipse(QPointF(sx + _rxm.cos(a) * d, sy + _rxm.sin(a) * d), rr_ * 0.06, rr_ * 0.06)
            if snow:
                p.setBrush(QColor(240, 246, 250, 160))
                p.drawEllipse(QPointF(sx - rr_ * 0.2, sy - rr_ * 0.25), rr_ * 0.5, rr_ * 0.35)
    p.setOpacity(1.0)


def rx_draw_container(p, c, sx, sy, ppm, al=1.0) -> None:
    p.setOpacity(al * (0.45 if c["open"] and not c["items"] else 1.0))
    s = ppm * {"crate": 0.95, "cabinet": 0.9, "bag": 0.7, "vault": 1.3, "body": 0.8, "drop": 0.55, "ground": 0.7,
               "ammo_box": 0.55, "med_box": 0.55, "case": 0.62}.get(c["kind"], 0.6)
    k = c["kind"]
    if k == "ground":
        if c["items"]:
            rx_item_icon(p, c["items"][0][0], QRectF(sx - s, sy - s, 2 * s, 2 * s))
        if not c["open"]:
            tw = 0.5 + 0.5 * _rxm.sin(time.perf_counter() * 3 + c["x"])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, int(120 * tw)))
            p.drawEllipse(QPointF(sx + s * 0.4, sy - s * 0.4), s * 0.15, s * 0.15)
        p.setOpacity(1.0)
        return
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 70))
    p.drawEllipse(QPointF(sx + s * 0.12, sy + s * 0.15), s * 0.6, s * 0.5)
    if k in ("ammo_box", "med_box", "case"):
        col = {"ammo_box": "#56602F", "med_box": "#C9CDD3", "case": "#262A31"}[k]
        p.setPen(QPen(QColor(0, 0, 0, 150), max(1.0, ppm * 0.06)))
        p.setBrush(QColor(col))
        r = QRectF(sx - s / 2, sy - s * 0.36, s, s * 0.72)
        p.drawRoundedRect(r, s * 0.08, s * 0.08)
        if k == "med_box":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#C24040"))
            p.drawRect(QRectF(sx - s * 0.07, sy - s * 0.24, s * 0.14, s * 0.48))
            p.drawRect(QRectF(sx - s * 0.24, sy - s * 0.07, s * 0.48, s * 0.14))
        elif k == "ammo_box":
            p.setPen(QPen(QColor("#C9A64E"), max(1.0, ppm * 0.05)))
            p.drawLine(QPointF(r.left() + s * 0.15, sy), QPointF(r.right() - s * 0.15, sy))
        else:
            p.setPen(QPen(QColor("#D9B04A"), max(1.0, ppm * 0.06)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(s * 0.08, s * 0.08, -s * 0.08, -s * 0.08), s * 0.05, s * 0.05)
        p.setOpacity(1.0)
        return
    if k == "crate":
        r = QRectF(sx - s / 2, sy - s / 2, s, s)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#9A7848"))
        g.setColorAt(1, QColor("#6A4E2C"))
        p.setPen(QPen(QColor("#3A2C18"), max(1.0, ppm * 0.07)))
        p.setBrush(g)
        p.drawRect(r)
        p.drawLine(r.topLeft(), r.bottomRight())
        p.drawLine(QPointF(r.left(), r.top() + s * 0.5), QPointF(r.right(), r.top() + s * 0.5))
    elif k == "cabinet":
        p.setPen(QPen(QColor("#1C2630"), max(1.0, ppm * 0.07)))
        p.setBrush(QColor("#475D6E"))
        p.drawRect(QRectF(sx - s / 2, sy - s * 0.35, s, s * 0.7))
        p.drawLine(QPointF(sx, sy - s * 0.35), QPointF(sx, sy + s * 0.35))
    elif k == "bag":
        p.setPen(QPen(QColor("#262C1A"), max(1.0, ppm * 0.07)))
        p.setBrush(QColor("#59623A"))
        p.drawEllipse(QPointF(sx, sy), s * 0.55, s * 0.42)
    elif k == "vault":
        p.setPen(QPen(QColor("#B89140"), max(1.5, ppm * 0.1)))
        p.setBrush(QColor("#4C5158"))
        p.drawRect(QRectF(sx - s / 2, sy - s / 2, s, s))
        p.drawEllipse(QPointF(sx, sy), s * 0.22, s * 0.22)
    elif k == "body":
        # someone lying face down: dark clothes, a stain on the ground
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(90, 20, 20, 110 if not c.get("old") else 50))
        p.drawEllipse(QPointF(sx + s * 0.1, sy + s * 0.05), s * 0.85, s * 0.6)
        p.setPen(QPen(QColor("#141414"), max(1.0, ppm * 0.06)))
        p.setBrush(QColor("#3A3E46") if not c.get("old") else QColor("#4E4A40"))
        p.drawEllipse(QPointF(sx, sy), s * 0.62, s * 0.42)
        p.setBrush(QColor("#5A4A3E") if not c.get("old") else QColor("#6E6455"))
        p.drawEllipse(QPointF(sx + s * 0.55, sy - s * 0.1), s * 0.26, s * 0.26)
    else:
        p.setPen(QPen(QColor("#2A2A2A"), 1))
        p.setBrush(QColor("#9A784A"))
        p.drawEllipse(QPointF(sx, sy), s * 0.5, s * 0.5)
    if not c["open"] and k != "body":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 220, 120, 40))
        p.drawEllipse(QPointF(sx, sy), s * 0.9, s * 0.9)
    p.setOpacity(1.0)


def rx_draw_actor(p, a: RxActor, sx, sy, ppm, al, col: QColor) -> None:
    """Someone seen from above: shoulders, a pack, a head, arms out to the gun."""
    if al <= 0.01:
        return
    p.setOpacity(al)
    r = a.R * ppm * 1.15
    f = a.face
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 70))
    p.drawEllipse(QPointF(sx + r * 0.25, sy + r * 0.32), r * 1.15, r * 1.0)
    body = QColor(col)
    if a.body is not None:
        body = mix(body, QColor({"vest_f": "#5A5E48", "sweater": "#7A5444", "vest_k": "#3E4450", "fleece": "#4F6A7A",
                                 "hunter": "#6A5A3A", "carrier": "#3A4034", "parka": "#5A6E86", "alpine": "#8A4A3A",
                                 "jugger": "#2E3238", "expedition": "#C25A2A", "arctic": "#D8DEE4", "exo": "#3A3E44"}
                                .get(a.body[0], "#555")), 0.45)
    if a.cloak is not None:
        body = mix(body, QColor({"crop_suit": "#B39A4A", "ghillie": "#4A6A36", "snow_cloak": "#E8EEF3"}.get(a.cloak[0], "#888")), 0.65)
    if a.hit_flash > 0:
        body = mix(body, QColor("#FFFFFF"), min(1.0, a.hit_flash * 3))
    p.save()
    p.translate(sx, sy)
    p.rotate(_rxm.degrees(f))
    # pack (behind), shoulders, arms
    p.setBrush(body.darker(150))
    p.drawRoundedRect(QRectF(-r * 1.15, -r * 0.6, r * 0.7, r * 1.2), r * 0.2, r * 0.2)
    g = a.gun()
    th = a.hot[a.sel]
    held = th is not None and rx_item(th[0])["kind"] in ("light", "throw")
    p.setBrush(body.darker(118))
    if g is not None or held:
        p.drawEllipse(QPointF(r * 0.55, r * 0.62), r * 0.24, r * 0.24)
        p.drawEllipse(QPointF(r * 0.85, -r * 0.05), r * 0.22, r * 0.22)
    p.setPen(QPen(QColor(0, 0, 0, 150), max(1.0, ppm * 0.05)))
    gr = QLinearGradient(QPointF(0, -r), QPointF(0, r))
    gr.setColorAt(0, body.lighter(118))
    gr.setColorAt(1, body.darker(125))
    p.setBrush(gr)
    p.drawEllipse(QPointF(0, 0), r * 0.62, r * 1.0)
    if g is not None:
        L = r * (2.3 if rx_item(g[0])["range"] > 40 else 1.8)
        p.setPen(QPen(QColor("#121418"), max(2.0, ppm * 0.16), cap=Qt.PenCapStyle.FlatCap))
        p.drawLine(QPointF(r * 0.3, r * 0.12), QPointF(r * 0.3 + L, r * 0.12))
        mods = rx_mods(g)
        if "m_supp" in mods:
            p.setPen(QPen(QColor("#2A2D33"), max(3.0, ppm * 0.24), cap=Qt.PenCapStyle.FlatCap))
            p.drawLine(QPointF(r * 0.3 + L, r * 0.12), QPointF(r * 0.3 + L + r * 0.6, r * 0.12))
        if "m_light" in mods or "m_laser" in mods:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FFE9A8") if a.light_on and "m_light" in mods else QColor("#2A2D33"))
            p.drawRect(QRectF(r * 0.3 + L * 0.55, r * 0.22, r * 0.35, r * 0.18))
    elif held:
        p.setPen(Qt.PenStyle.NoPen)
        it = rx_item(th[0])
        if it["kind"] == "light":
            p.setBrush(QColor("#2A2D33"))
            p.drawRoundedRect(QRectF(r * 0.7, -r * 0.12, r * 0.7, r * 0.26), r * 0.08, r * 0.08)
            if a.light_on:
                p.setBrush(QColor("#FFF2C4"))
                p.drawEllipse(QPointF(r * 1.4, 0), r * 0.12, r * 0.14)
        else:
            p.setBrush(QColor("#3E4A2E"))
            p.drawEllipse(QPointF(r * 0.95, 0), r * 0.2, r * 0.2)
    # head
    p.setPen(QPen(QColor(0, 0, 0, 140), max(1.0, ppm * 0.04)))
    hc = QColor({"beanie": "#8E3A3A", "helmet": "#4A5236", "furhat": "#7A5E40", "goggles": "#2A3038",
                 "insul_helm": "#525C68", "summit_hood": "#D8DEE4"}.get(a.head[0], "#666")) if a.head is not None else QColor("#C9A27E")
    hg = QRadialGradient(QPointF(-r * 0.1, -r * 0.12), r * 0.6)
    hg.setColorAt(0, hc.lighter(130))
    hg.setColorAt(1, hc.darker(130))
    p.setBrush(hg)
    p.drawEllipse(QPointF(r * 0.05, 0), r * 0.42, r * 0.42)
    p.restore()
    p.setOpacity(1.0)


def rx_draw_chute(p, sx, sy, ppm, f, col) -> None:
    """A parachute seen from above (f: 1 = high, 0 = landed)."""
    s = ppm * (1.6 + 2.6 * f)
    p.setPen(QPen(QColor(0, 0, 0, 90), 1))
    for k in range(6):
        p.setBrush(QColor(col) if k % 2 == 0 else QColor("#EDEDED"))
        p.drawPie(QRectF(sx - s, sy - s, 2 * s, 2 * s), int(k * 60 * 16), 60 * 16)
