

# ---------------------------------------------------------------------------------------------------- the raid on screen
# 11.13 look: flat dark glass, thin borders, square corners, one amber accent. Numbers in tabular figures.
RX_ACC = "#E8B04A"          # accent
RX_DIM = "#7D8696"          # labels
RX_TXT = "#E4E8EE"


def rx_text(p, s, x, y, px, col, bold=False, al="l", w=600, h=None):
    p.setFont(font(px, QFont.Weight.Bold if bold else QFont.Weight.Normal))
    p.setPen(QColor(col))
    h = h or S(px * 1.7)
    if al == "l":
        r, f = QRectF(x, y, w, h), Qt.AlignmentFlag.AlignLeft
    elif al == "c":
        r, f = QRectF(x - w / 2, y, w, h), Qt.AlignmentFlag.AlignHCenter
    else:
        r, f = QRectF(x - w, y, w, h), Qt.AlignmentFlag.AlignRight
    p.drawText(r, f | Qt.AlignmentFlag.AlignVCenter, s)


def rx_label(p, s, x, y, col=RX_DIM, px=8.5, al="l", w=300):
    """Small spaced capitals, for section labels."""
    f = font(px, QFont.Weight.Bold)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, S(1.2))
    p.setFont(f)
    p.setPen(QColor(col))
    h = S(px * 1.8)
    r = QRectF(x, y, w, h) if al == "l" else QRectF(x - w / 2, y, w, h) if al == "c" else QRectF(x - w, y, w, h)
    fl = Qt.AlignmentFlag.AlignLeft if al == "l" else Qt.AlignmentFlag.AlignHCenter if al == "c" else Qt.AlignmentFlag.AlignRight
    p.drawText(r, fl | Qt.AlignmentFlag.AlignVCenter, s.upper())


def rx_panel(p, r: QRectF, a=0.78, rad=None, line=None):
    p.setPen(QPen(QColor(line), S(1.2)) if line else QPen(QColor(255, 255, 255, 20), 1))
    p.setBrush(QColor(9, 11, 15, int(255 * a)))
    rad = S(4) if rad is None else min(rad, S(6))
    p.drawRoundedRect(r, rad, rad)


def rx_bar(p, r: QRectF, v, col, back=QColor(255, 255, 255, 18), ticks=0):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(back)
    p.drawRect(r)
    if v > 0:
        c = QColor(col)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, c.lighter(118))
        g.setColorAt(1, c.darker(115))
        p.setBrush(g)
        p.drawRect(QRectF(r.x(), r.y(), r.width() * min(1.0, v), r.height()))
    if ticks:
        p.setPen(QPen(QColor(9, 11, 15, 200), max(1.0, S(1.5))))
        for t in range(1, ticks):
            x = r.left() + r.width() * t / ticks
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))


def rx_item_icon(p, key, r: QRectF):
    """Small flat icon for an item inside r."""
    it = rx_item(key)
    k = it["kind"]
    cx, cy, s = r.center().x(), r.center().y(), min(r.width(), r.height())
    col = rx_tier_col(it["tier"])
    p.setPen(Qt.PenStyle.NoPen)
    if k == "gun":
        p.setBrush(QColor("#D8DEE8"))
        L = s * (0.85 if it["range"] > 40 else 0.7)
        p.drawRoundedRect(QRectF(cx - L / 2, cy - s * 0.08, L, s * 0.16), 2, 2)
        p.drawRect(QRectF(cx - L * 0.1, cy, s * 0.12, s * 0.26))
        p.drawRect(QRectF(cx - L / 2, cy - s * 0.04, s * 0.18, s * 0.2))
        if it["key"] == "warden":
            p.drawRoundedRect(QRectF(cx, cy + s * 0.05, s * 0.2, s * 0.2), 2, 2)
    elif k in ("heal", "shield", "warm"):
        c = {"heal": "#E25555", "shield": "#4DA3FF", "warm": "#FFA726"}[k]
        p.setBrush(QColor(c))
        p.drawRoundedRect(QRectF(cx - s * 0.28, cy - s * 0.22, s * 0.56, s * 0.44), 4, 4)
        p.setBrush(QColor("#FFFFFF"))
        if k == "heal":
            p.drawRect(QRectF(cx - s * 0.05, cy - s * 0.15, s * 0.1, s * 0.3))
            p.drawRect(QRectF(cx - s * 0.15, cy - s * 0.05, s * 0.3, s * 0.1))
        elif k == "shield":
            p.drawEllipse(QPointF(cx, cy), s * 0.09, s * 0.09)
        else:
            p.drawRect(QRectF(cx - s * 0.04, cy - s * 0.14, s * 0.08, s * 0.24))
    elif k == "ammo":
        p.setBrush(QColor("#D9B65A"))
        for t in range(3):
            p.drawRoundedRect(QRectF(cx - s * 0.22 + t * s * 0.16, cy - s * 0.2, s * 0.1, s * 0.4), 2, 2)
    elif k == "feet":
        p.setBrush(col.darker(110))
        for dx in (-0.2, 0.06):
            path = QPainterPath()
            path.moveTo(cx + s * dx, cy - s * 0.26)
            path.lineTo(cx + s * (dx + 0.12), cy - s * 0.26)
            path.lineTo(cx + s * (dx + 0.14), cy + s * 0.1)
            path.lineTo(cx + s * (dx + 0.24), cy + s * 0.18)
            path.lineTo(cx + s * (dx + 0.24), cy + s * 0.27)
            path.lineTo(cx + s * dx, cy + s * 0.27)
            path.closeSubpath()
            p.drawPath(path)
    elif k in ("body", "head", "cloak"):
        p.setBrush(col.darker(115))
        if k == "head":
            p.drawPie(QRectF(cx - s * 0.28, cy - s * 0.22, s * 0.56, s * 0.56), 0, 180 * 16)
        else:
            path = QPainterPath()
            path.moveTo(cx - s * 0.3, cy - s * 0.22)
            path.lineTo(cx - s * 0.1, cy - s * 0.28)
            path.lineTo(cx + s * 0.1, cy - s * 0.28)
            path.lineTo(cx + s * 0.3, cy - s * 0.22)
            path.lineTo(cx + s * 0.22, cy + s * 0.28)
            path.lineTo(cx - s * 0.22, cy + s * 0.28)
            path.closeSubpath()
            p.drawPath(path)
    elif k == "rod":
        p.setPen(QPen(QColor("#B48A50"), max(2.0, s * 0.06)))
        p.drawLine(QPointF(cx - s * 0.3, cy + s * 0.3), QPointF(cx + s * 0.3, cy - s * 0.3))
        p.setPen(QPen(QColor("#DDDDDD"), 1))
        p.drawLine(QPointF(cx + s * 0.3, cy - s * 0.3), QPointF(cx + s * 0.32, cy + s * 0.1))
    elif k == "wood":
        p.setBrush(QColor("#7A5232"))
        for t in range(3):
            p.drawRoundedRect(QRectF(cx - s * 0.3, cy - s * 0.2 + t * s * 0.14, s * 0.6, s * 0.11), 3, 3)
    elif k == "cash":
        p.setBrush(QColor("#7CE08A"))
        p.drawRoundedRect(QRectF(cx - s * 0.3, cy - s * 0.16, s * 0.6, s * 0.32), 3, 3)
        p.setBrush(QColor("#2E6B3A"))
        p.drawEllipse(QPointF(cx, cy), s * 0.08, s * 0.08)
    elif k == "fish":
        p.setBrush(QColor("#8FB8D6"))
        p.drawEllipse(QRectF(cx - s * 0.28, cy - s * 0.12, s * 0.46, s * 0.24))
        p.drawPolygon(QPolygonF([QPointF(cx + s * 0.16, cy), QPointF(cx + s * 0.32, cy - s * 0.13),
                                 QPointF(cx + s * 0.32, cy + s * 0.13)]))
    elif k == "tool":                         # a folded map
        p.setBrush(QColor("#CDBF95"))
        p.drawPolygon(QPolygonF([QPointF(cx - s * 0.32, cy - s * 0.22), QPointF(cx - s * 0.1, cy - s * 0.28),
                                 QPointF(cx + s * 0.1, cy - s * 0.22), QPointF(cx + s * 0.32, cy - s * 0.28),
                                 QPointF(cx + s * 0.32, cy + s * 0.22), QPointF(cx + s * 0.1, cy + s * 0.28),
                                 QPointF(cx - s * 0.1, cy + s * 0.22), QPointF(cx - s * 0.32, cy + s * 0.28)]))
        p.setPen(QPen(QColor("#8A6E44"), max(1.0, s * 0.03)))
        p.drawLine(QPointF(cx - s * 0.1, cy - s * 0.28), QPointF(cx - s * 0.1, cy + s * 0.22))
        p.drawLine(QPointF(cx + s * 0.1, cy - s * 0.22), QPointF(cx + s * 0.1, cy + s * 0.28))
        p.setPen(QPen(QColor("#B8453A"), max(1.0, s * 0.04)))
        p.drawLine(QPointF(cx - s * 0.24, cy + s * 0.1), QPointF(cx + s * 0.2, cy - s * 0.08))
    elif k == "light":                        # a torch
        p.setBrush(QColor("#3A3F48"))
        p.drawRoundedRect(QRectF(cx - s * 0.3, cy - s * 0.08, s * 0.44, s * 0.16), 2, 2)
        p.drawPolygon(QPolygonF([QPointF(cx + s * 0.12, cy - s * 0.08), QPointF(cx + s * 0.26, cy - s * 0.14),
                                 QPointF(cx + s * 0.26, cy + s * 0.14), QPointF(cx + s * 0.12, cy + s * 0.08)]))
        p.setBrush(QColor(255, 236, 170, 120))
        p.drawPolygon(QPolygonF([QPointF(cx + s * 0.26, cy - s * 0.12), QPointF(cx + s * 0.42, cy - s * 0.26),
                                 QPointF(cx + s * 0.42, cy + s * 0.26), QPointF(cx + s * 0.26, cy + s * 0.12)]))
    elif k == "throw":                        # a frag
        p.setBrush(QColor("#4F5B36"))
        p.drawEllipse(QPointF(cx, cy + s * 0.04), s * 0.2, s * 0.24)
        p.setBrush(QColor("#8A8F96"))
        p.drawRect(QRectF(cx - s * 0.07, cy - s * 0.27, s * 0.14, s * 0.08))
        p.setPen(QPen(QColor("#C9CED6"), max(1.0, s * 0.03)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx + s * 0.14, cy - s * 0.26), s * 0.06, s * 0.06)
    elif k == "mod":
        p.setBrush(QColor("#3A3F48"))
        if it["key"] == "m_supp":
            p.drawRoundedRect(QRectF(cx - s * 0.34, cy - s * 0.09, s * 0.68, s * 0.18), 3, 3)
            p.setBrush(QColor("#555B66"))
            for t in range(4):
                p.drawRect(QRectF(cx - s * 0.24 + t * s * 0.14, cy - s * 0.09, s * 0.03, s * 0.18))
        elif it["key"] == "m_mag":
            p.drawPolygon(QPolygonF([QPointF(cx - s * 0.1, cy - s * 0.32), QPointF(cx + s * 0.08, cy - s * 0.32),
                                     QPointF(cx + s * 0.2, cy + s * 0.3), QPointF(cx + s * 0.02, cy + s * 0.32)]))
            p.setBrush(QColor("#D9B65A"))
            p.drawRect(QRectF(cx - s * 0.08, cy - s * 0.36, s * 0.14, s * 0.06))
        else:
            p.drawRoundedRect(QRectF(cx - s * 0.26, cy - s * 0.1, s * 0.44, s * 0.2), 3, 3)
            if it["key"] == "m_laser":
                p.setBrush(QColor("#FF3B3B"))
                p.drawEllipse(QPointF(cx + s * 0.18, cy), s * 0.05, s * 0.05)
                p.setPen(QPen(QColor(255, 60, 60, 170), max(1.0, s * 0.025)))
                p.drawLine(QPointF(cx + s * 0.22, cy), QPointF(cx + s * 0.42, cy))
            else:
                p.setBrush(QColor(255, 236, 170, 150))
                p.drawPolygon(QPolygonF([QPointF(cx + s * 0.18, cy - s * 0.08), QPointF(cx + s * 0.4, cy - s * 0.2),
                                         QPointF(cx + s * 0.4, cy + s * 0.2), QPointF(cx + s * 0.18, cy + s * 0.08)]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRect(QRectF(cx - s * 0.34, cy + s * 0.26, s * 0.12, s * 0.06))
    elif k == "token":
        p.setBrush(col)
        p.drawEllipse(QPointF(cx, cy), s * 0.3, s * 0.3)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawEllipse(QPointF(cx, cy), s * 0.18, s * 0.18)
    else:
        p.setBrush(col)
        p.drawPolygon(QPolygonF([QPointF(cx, cy - s * 0.26), QPointF(cx + s * 0.24, cy), QPointF(cx, cy + s * 0.26),
                                 QPointF(cx - s * 0.24, cy)]))


def rx_slot(p, r: QRectF, st, hot=False, label="", dim=False):
    tier = rx_item(st[0])["tier"] if st else None
    col = rx_tier_col(tier) if tier else QColor(255, 255, 255, 40)
    p.setPen(QPen(QColor(RX_ACC) if hot else QColor(255, 255, 255, 30), S(1.6) if hot else 1))
    p.setBrush(QColor(16, 19, 25, 230) if not dim else QColor(16, 19, 25, 130))
    p.drawRoundedRect(r, S(3), S(3))
    if st:
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, alpha(col, 0.0))
        g.setColorAt(1, alpha(col, 0.16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, S(3), S(3))
        p.setBrush(alpha(col, 0.9))
        p.drawRect(QRectF(r.left() + S(3), r.bottom() - S(3), r.width() - S(6), S(2)))
        rx_item_icon(p, st[0], r.adjusted(S(6), S(4), -S(6), -S(14)))
        it = rx_item(st[0])
        if it["kind"] == "gun" and len(st) > 2:
            rx_text(p, f"{st[2]}/{rx_mag(st)}", r.right() - S(4), r.bottom() - S(18), 9, RX_TXT, True, "r", int(r.width()))
            for i, m in enumerate(rx_mods(st)):              # attachments: little squares in the corner
                q = QRectF(r.right() - S(9) - i * S(9), r.top() + S(4), S(6), S(6))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(rx_tier_col(rx_item(m)["tier"]))
                p.drawRect(q)
        elif st[1] > 1:
            rx_text(p, f"{st[1]}", r.right() - S(4), r.bottom() - S(18), 9.5, RX_TXT, True, "r", int(r.width()))
    if label:
        rx_text(p, label, r.left() + S(5), r.top() + S(1), 8.5, RX_DIM, True, "l", int(r.width()))


def rx_pocket_slot(p, r: QRectF, st, locked: bool, hot: bool) -> None:
    """The golden safe pocket: whatever is locked in here survives death."""
    p.setPen(QPen(QColor("#E8B04A"), S(2.0) if locked or hot else S(1.3)))
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor(78, 60, 22, 235))
    g.setColorAt(1, QColor(34, 26, 10, 235))
    p.setBrush(g)
    p.drawRoundedRect(r, S(3), S(3))
    if st:
        rx_item_icon(p, st[0], r.adjusted(S(6), S(4), -S(6), -S(14)))
        if st[1] > 1:
            rx_text(p, f"{st[1]}", r.right() - S(4), r.bottom() - S(17), 10, "#FFFFFF", True, "r", int(r.width()))
    else:
        rx_text(p, tr("safe"), r.center().x(), r.center().y() - S(8), 9.5, "#FFC94A", True, "c", int(r.width()))
    # the padlock
    lx, ly = r.left() + S(10), r.top() + S(9)
    p.setPen(QPen(QColor("#FFC94A"), S(1.6)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if locked:
        p.drawArc(QRectF(lx - S(4), ly - S(6), S(8), S(8)), 0, 180 * 16)
    else:
        p.drawArc(QRectF(lx - S(1), ly - S(8), S(8), S(8)), 0, 180 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFC94A"))
    p.drawRoundedRect(QRectF(lx - S(5), ly - S(2), S(10), S(8)), S(2), S(2))


class RxView(QWidget):
    """Plane, drop, raid and the result, all painted. The game runs at a fixed 60 steps a second."""

    def __init__(self, hub, run: dict) -> None:
        super().__init__(hub)
        self.hub = hub
        self.run = run
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.game = RxGame(int(run["seed"]), int(run["biome"]), run.get("loadout") or {}, run.get("tokens") or [],
                           run.get("practice", False))
        g = self.game
        self.chunks = RxChunks(g.world)
        self.over_img = rx_overview(g.world)
        self.over_pm = QPixmap.fromImage(self.over_img)
        self.map_img = RxMapImage(g.world, self.chunks)
        self.audio = RxAudio(self)
        self.fol = {}                                 # crown and bush fade (they clear when you are under or aim there)
        self.flash_lit = 0.0
        self.shake_v = 0.0
        self.hurt_dirs = []                           # (angle, time): where the last hits came from
        self._last_hp = 100.0
        self._heart_t = 0.0
        self._pre_t = 0.0
        self._dusk_hint = False
        self.phase = "clouds"
        self.ph_t = 0.0
        lx, ly = g.landing_spot(int(run["biome"]))
        self.land = (lx, ly)
        self.plane_x = lx
        self.plane_y = RX_H + 600.0
        self.jumped = False
        self.jumpers = []
        for bt in g.bots:
            bt.in_plane = True
        self.keys = set()
        self.mouse = QPointF(0, 0)
        self.lmb = self.rmb = False
        self.lmb_was = False
        self.crouch = False
        self.inv_open = False
        self.map_open = False
        self.cont_open = None
        self.searching = None
        self.drag = None
        self.cam = [lx, ly]
        self.zoom = 1.0
        self.ins_t = 0.0
        self.ins_bld = None
        self.particles = []
        self.prnd = _rxr.Random(3)
        self.shake = 0.0
        self.hint = ""
        self.end_sent = False
        self.result = None
        self.e_down = False
        self.e_press = False
        self.acc = 0.0
        self.last = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(15)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._fps_t = 0.0
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)      # quitting mid-raid: the threads stop before Qt goes

    def shutdown(self) -> None:
        """The raid view is going away: stop the painters and the sound (safe to call twice)."""
        try:
            self.timer.stop()
        except RuntimeError:
            pass
        self.chunks.close()
        self.map_img.close()
        self.audio.close()

    # -- scale
    def base_ppm(self) -> float:
        v = max(S(17), min(S(24), self.height() / 36.0)) if self.height() > 0 else S(20)
        return round(v * 4) / 4.0                       # the ground squares are kept per quarter pixel

    def ppm(self) -> float:
        return self.base_ppm() * self.zoom

    def has_map(self) -> bool:
        me = self.game.me
        return any(s is not None and s[0] == "tmap" for s in me.hot + me.inv) or (me.pocket is not None and me.pocket[0] == "tmap")

    def w2s(self, x, y):
        k = self.ppm()
        return (x - self.cam[0]) * k + self.width() / 2, (y - self.cam[1]) * k + self.height() / 2

    def s2w(self, sx, sy):
        k = self.ppm()
        return (sx - self.width() / 2) / k + self.cam[0], (sy - self.height() / 2) / k + self.cam[1]

    # -- clock
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self.last)
        self.last = now
        if self.phase in ("clouds", "plane", "drop"):
            self._plane(dt)
        if self.phase in ("plane", "drop", "raid"):
            self.acc += dt
            n = 0
            while self.acc >= 1 / 60 and n < 5:
                self.acc -= 1 / 60
                n += 1
                self._step(1 / 60)
        self._fx(dt)
        self._sound(dt)
        self.chunks.pump()
        self.update()

    def _sound(self, dt: float) -> None:
        g, me, au = self.game, self.game.me, self.audio
        if self.phase in ("raid", "end", "drop"):
            au.listener(me.x, me.y)
        else:
            au.listener(self.plane_x, self.plane_y)
        for e in g.sfx:
            au.play(e[0], e[1], e[2], e[3], e[4] if len(e) > 4 else 0.0)
        g.sfx.clear()
        if self.phase != "raid":
            au.stop_loops()
            if self.phase in ("clouds", "plane"):
                au.set_loop("wind", 0.35)
            return
        b = rx_biome_at(me.y)
        wv = g.weather(b)
        ins = 0.45 if me.inside is not None else 1.0
        au.set_loop("wind", (0.06 + 0.1 * b + (0.25 * wv if b >= 3 else 0.0)) * ins)
        au.set_loop("rain", (0.32 * wv if b <= 1 and wv > 0.15 else 0.0) * ins)
        sy = g.storm_y()
        st = 0.0
        if sy > 0:
            st = 0.75 if g.in_storm(me.y) else max(0.0, 1.0 - (me.y - sy) / 160.0) * 0.5
        au.set_loop("storm", st)
        fire = min(((f["x"] - me.x) ** 2 + (f["y"] - me.y) ** 2, f) for f in g.world.fires if f["until"] > g.t) \
            if any(f["until"] > g.t for f in g.world.fires) else None
        if fire is not None and fire[0] < 225:
            au.set_loop("fire", (1 - _rxm.sqrt(fire[0]) / 15) * 0.5, max(-1.0, min(1.0, (fire[1]["x"] - me.x) / 10)))
        else:
            au.set_loop("fire", 0.0)
        pad = min(g.world.pads, key=lambda q: (q["x"] - me.x) ** 2 + (q["y"] - me.y) ** 2)
        pd = _rxm.hypot(pad["x"] - me.x, pad["y"] - me.y)
        au.set_loop("hum", (1 - pd / 22) * 0.3 if pd < 22 and g.world.pad_open(pad, g.t)[0] else 0.0)
        # low health: your heart
        if me.alive and me.hp < 32:
            self._heart_t -= dt
            if self._heart_t <= 0:
                self._heart_t = 0.55 + me.hp / 50
                au.play("heart", me.x, me.y, 0.5 + (32 - me.hp) / 40)

    def _plane(self, dt: float) -> None:
        g = self.game
        self.ph_t += dt
        fast = 3.0 if Qt.Key.Key_Space in self.keys else 1.0
        if self.phase == "clouds":
            if self.ph_t > 2.6:
                self.phase, self.ph_t = "plane", 0.0
            return
        # 15 s over the lowlands to the bottom of the map, then fast up the mountain
        sp = (40.0 if self.plane_y > RX_H else 80.0) * fast
        self.plane_y -= sp * dt
        for bt in g.bots:
            if getattr(bt, "in_plane", False):
                top = rx_biome_top(bt.home_b)
                jump_y = top + RX_BH * (1.0 - bt.drop_at)
                if self.plane_y <= jump_y:
                    bt.in_plane = False
                    bt.dropping = 3.0
                    self.jumpers.append({"x0": self.plane_x, "y0": self.plane_y, "bt": bt, "t": 0.0})
        for j in self.jumpers:
            j["t"] += dt
        self.jumpers = [j for j in self.jumpers if j["t"] < 3.2]
        if not self.jumped and self.plane_y <= self.land[1]:
            self.jumped = True
            g.place_me(self.land[0], self.land[1])
            self.phase, self.ph_t = "drop", 0.0
        if self.phase == "drop" and self.ph_t > 3.2:
            self.phase = "raid"
            self.ph_t = 0.0
        if self.plane_y < -200:
            for bt in g.bots:
                if getattr(bt, "in_plane", False):
                    bt.in_plane = False
                    bt.dropping = 0.1

    def _step(self, dt: float) -> None:
        g = self.game
        for bt in g.bots:
            if bt.dropping > 0 and not getattr(bt, "in_plane", False):
                bt.dropping -= dt
        if self.phase == "plane":
            g.t += dt
            return
        me = g.me
        inp = {}
        if self.phase == "raid" and not self.map_open:
            mx = (1 if Qt.Key.Key_D in self.keys else 0) - (1 if Qt.Key.Key_A in self.keys else 0)
            my = (1 if Qt.Key.Key_S in self.keys else 0) - (1 if Qt.Key.Key_W in self.keys else 0)
            inp["mx"], inp["my"] = mx, my
            inp["sprint"] = Qt.Key.Key_Shift in self.keys
            inp["crouch"] = self.crouch
            wx, wy = self.s2w(self.mouse.x(), self.mouse.y())
            inp["aim"] = _rxm.atan2(wy - me.y, wx - me.x)
            inp["aim_d"] = _rxm.hypot(wx - me.x, wy - me.y)
            inp["focus"] = self.rmb and not self.inv_open
            st = me.hot[me.sel]
            kind = rx_item(st[0])["kind"] if st else ""
            over_ui = self.inv_open and self._inv_hit(self.mouse) is not None
            if kind == "gun" and self.lmb and not over_ui and not self.drag:
                inp["fire"] = True
                inp["fire_held"] = self.lmb_was
            self.lmb_was = self.lmb and inp.get("fire", False)
            inp["interact"] = self.e_down
        g.step(dt, inp)
        if self.e_press:
            self.e_press = False
            self._interact()
        if self.searching is not None:
            c, t = self.searching
            if _rxm.hypot(c["x"] - me.x, c["y"] - me.y) > 2.6 or me.moving > 2.5:
                self.searching = None
            else:
                t += dt
                if t >= c["search"] * me.fx.get("search", 1.0):
                    c["open"] = True
                    g.opened += 1
                    g.sfx.append(("open", c["x"], c["y"], 0.7))
                    self.searching = None
                    self.cont_open = c
                    self.inv_open = True
                    self.setCursor(Qt.CursorShape.ArrowCursor)
                    g.sounds.append((c["x"], c["y"], 7.0, g.t))
                else:
                    self.searching = (c, t)
        if self.cont_open is not None and _rxm.hypot(self.cont_open["x"] - me.x, self.cont_open["y"] - me.y) > 3.2:
            self.cont_open = None
        if g.done and not self.end_sent:
            self.end_sent = True
            self.phase = "end"
            self.inv_open = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.hub.raid_over(self, g)

    def _interact(self) -> None:
        g, me = self.game, self.game.me
        f = g.fire_near(me.x, me.y)
        if f is not None and f["until"] <= g.t:
            g.light_fire(f)
            return
        c = g.cont_near(me.x, me.y)
        if c is not None:
            if c["open"]:
                self.cont_open = c
                self.inv_open = True
                self.setCursor(Qt.CursorShape.ArrowCursor)
            elif self.searching is None:
                self.searching = (c, 0.0)
            return
        if self.inv_open:
            self._toggle_inv()

    def _fx(self, dt: float) -> None:
        g = self.game
        me = g.me
        if self.phase in ("raid", "end"):
            wx, wy = self.s2w(self.mouse.x(), self.mouse.y())
            lead = 0.16 if not self.rmb else 0.3
            tx, ty = me.x + (wx - me.x) * lead, me.y + (wy - me.y) * lead
            if self.inv_open or self.map_open:
                tx, ty = me.x, me.y
            k = min(1.0, dt * 6)
            self.cam[0] += (tx - self.cam[0]) * k
            self.cam[1] += (ty - self.cam[1]) * k
            self.zoom += (1.0 - self.zoom) * min(1.0, dt * 3)
            want = me.inside
            if want is not None:
                self.ins_bld = want
                self.ins_t = min(1.0, self.ins_t + dt / 0.6)
            else:
                self.ins_t = max(0.0, self.ins_t - dt / 0.6)
                if self.ins_t <= 0:
                    self.ins_bld = None
            for bt in g.bots:
                vis = self._bot_visible(bt)
                bt.fade += ((1.0 if vis else 0.0) - bt.fade) * min(1.0, dt * (6.0 if vis else 3.5))
            # crowns and bushes clear when you stand under them or aim into them
            wx, wy = self.s2w(self.mouse.x(), self.mouse.y())
            w = g.world
            seen = set()
            for px, py in ((me.x, me.y), (wx, wy)):
                for o in w.near(px, py, 4.0):
                    if o.kind in ("tree", "pine", "bush"):
                        rr_ = (o.r * 3.5 if o.kind != "bush" else o.r) + 0.3
                        if (o.x - px) ** 2 + (o.y - py) ** 2 < rr_ * rr_:
                            seen.add(id(o))
            for o in w.near(me.x, me.y, 6.0) + w.near(wx, wy, 6.0):
                if o.kind in ("tree", "pine", "bush"):
                    self.fol.setdefault(id(o), 1.0)
            for key in list(self.fol):
                want = 0.22 if key in seen else 1.0
                v = self.fol[key] + (want - self.fol[key]) * min(1.0, dt * 7)
                if v > 0.995 and want == 1.0:
                    del self.fol[key]
                else:
                    self.fol[key] = v
            # hits: remember where they came from (red marks around you)
            if me.hp < self._last_hp - 0.5 and me.last_hit_from is not None and g.t - me.last_hit_from[2] < 0.2:
                self.hurt_dirs.append((_rxm.atan2(me.last_hit_from[1] - me.y, me.last_hit_from[0] - me.x), g.t))
            self._last_hp = me.hp
            self.hurt_dirs = [h for h in self.hurt_dirs if g.t - h[1] < 1.6][-6:]
            self.shake_v = max(me.suppress * 0.6, self.shake_v - dt * 2)
            if not self._dusk_hint and g.night() > 0.5 and me.light() is not None and not me.light_on:
                self._dusk_hint = True
                g.say(tr("It's dark: press F for your light (bots see it too)"), "#E8B04A")
            # paint the ground just outside the screen before you get there
            self._pre_t -= dt
            if self._pre_t <= 0:
                self._pre_t = 0.25
                self._prefetch(me.x + me.vx * 1.5, me.y + me.vy * 1.5)
        elif self.phase == "drop":
            f = min(1.0, self.ph_t / 3.0)
            e = f * f * (3 - 2 * f)
            self.cam[0] = self.plane_x + (self.land[0] - self.plane_x) * e
            self.cam[1] = self.land[1]
            self.zoom = 0.18 + (1.0 - 0.18) * e
            for bt in g.bots:
                bt.fade = 0.0
        else:
            self.cam[0], self.cam[1] = self.plane_x, self.plane_y
            self.zoom = 0.18
            if self.phase == "plane" and self.ph_t > 0.5 and not getattr(self, "_pre_land", False):
                self._pre_land = True                  # the landing area gets painted while you fly
                self._prefetch(self.land[0], self.land[1], 2)
        # weather particles (screen space)
        b = rx_biome_at(self.cam[1])
        wv = g.weather(b)
        want_n = 0
        kind = None
        if self.phase in ("raid", "end", "drop"):
            if b <= 1 and wv > 0.15:
                kind, want_n = "rain", int(160 * wv)
            elif b >= 3:
                kind, want_n = "snow", int(110 * wv + (160 if b == 4 and wv > 0.9 else 0))
        self.particles = [q for q in self.particles if q[4] == kind]
        W, H = max(1, self.width()), max(1, self.height())
        while len(self.particles) < want_n:
            self.particles.append([self.prnd.uniform(0, W), self.prnd.uniform(-H, H), self.prnd.uniform(0.6, 1.4),
                                   self.prnd.uniform(0, 6.28), kind])
        del self.particles[want_n:]
        wind = 1.0 + (3.0 if b == 4 and wv > 0.9 else 0.0)
        for q in self.particles:
            if kind == "rain":
                q[0] += -S(120) * dt * q[2]
                q[1] += S(900) * dt * q[2]
            else:
                q[0] += (S(30) * wind + _rxm.sin(q[3] + g.t) * S(20)) * dt * q[2]
                q[1] += S(70) * dt * q[2] * (1 + wind * 0.3)
            if q[1] > H:
                q[1] -= H + S(20)
                q[0] = self.prnd.uniform(0, W)
            if q[0] > W:
                q[0] -= W
            if q[0] < 0:
                q[0] += W

    def _prefetch(self, x, y, ring=1) -> None:
        kb = self.base_ppm()
        W, H = self.width(), self.height()
        CH = RxChunks.CH
        hw, hh = W / 2 / kb + CH * ring, H / 2 / kb + CH * ring
        for cj in range(int(_rxm.floor((y - hh) / CH)), int(_rxm.floor((y + hh) / CH)) + 1):
            for ci in range(int(_rxm.floor((x - hw) / CH)), int(_rxm.floor((x + hw) / CH)) + 1):
                if -1 <= ci and ci * CH <= RX_W + CH and -1 <= cj and cj * CH <= RX_H + CH:
                    self.chunks.request(ci, cj, kb, urgent=False)

    def _bot_visible(self, bt) -> bool:
        g, me = self.game, self.game.me
        if not bt.alive or getattr(bt, "in_plane", False):
            return False
        d = _rxm.hypot(bt.x - me.x, bt.y - me.y)
        rng = 44.0 * g.sight(rx_biome_at(me.y)) * me.sight_bonus()
        if bt.inside is not None and bt.inside != me.inside:
            return False
        if me.inside is not None and bt.inside != me.inside:
            return False
        if g.night() > 0.45:
            # in the dark you see what is lit: close by, in your beam, by a fire, or carrying a light
            if d < 6.5 or bt.lit() or bt.loud > 0:
                return d < 70
            lt = me.light() if me.light_on else None
            if lt is not None and d < lt[1]:
                a = abs((_rxm.atan2(bt.y - me.y, bt.x - me.x) - me.face + _rxm.pi) % (2 * _rxm.pi) - _rxm.pi)
                if a < _rxm.radians(lt[0] / 2) and g.world.ray(me.x, me.y, bt.x, bt.y) > 0.98:
                    return True
            for f in g.world.fires:
                if f["until"] > g.t and (f["x"] - bt.x) ** 2 + (f["y"] - bt.y) ** 2 < 81:
                    return d < rng * 1.5
            return False
        return d <= rng

    # -- input
    def focusNextPrevChild(self, _next) -> bool:
        return False                                        # Tab opens the backpack, it never moves the focus

    def keyPressEvent(self, e) -> None:
        k = e.key()
        if e.isAutoRepeat():
            return
        self.keys.add(k)
        g, me = self.game, self.game.me
        if self.phase == "end":
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape, Qt.Key.Key_Space):
                self.hub.close_raid()
            return
        if k == Qt.Key.Key_E:
            self.e_down = True
            self.e_press = True
        elif k == Qt.Key.Key_Tab:
            self._toggle_inv()
        elif k == Qt.Key.Key_M:
            if self.has_map() or self.map_open:
                self.map_open = not self.map_open
            else:
                g.say(tr("You have no map: buy a Trail Map in the shop or find one"), "#8B95A8")
        elif k in (Qt.Key.Key_C, Qt.Key.Key_Control):
            self.crouch = not self.crouch
        elif k in (Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3):
            me.sel = {Qt.Key.Key_1: 0, Qt.Key.Key_2: 1, Qt.Key.Key_3: 2}[k]
            me.reload = 0.0
            me.using = None
            g.fishing = None
        elif k == Qt.Key.Key_R:
            g._start_reload(me)
        elif k == Qt.Key.Key_F:
            if me.light() is not None:
                me.light_on = not me.light_on
                g.sfx.append(("dry", me.x, me.y, 0.25))
            else:
                g.say(tr("No light in your hand: hold a torch or a gun with a weapon light"), "#8B95A8")
        elif k == Qt.Key.Key_Escape:
            if self.inv_open:
                self._toggle_inv()
            elif self.map_open:
                self.map_open = False
            else:
                self.hub.ask_abandon()

    def keyReleaseEvent(self, e) -> None:
        if e.isAutoRepeat():
            return
        self.keys.discard(e.key())
        if e.key() == Qt.Key.Key_E:
            self.e_down = False

    def focusOutEvent(self, _e) -> None:
        self.keys.clear()
        self.lmb = self.rmb = False
        self.e_down = False

    def _toggle_inv(self) -> None:
        self.inv_open = not self.inv_open
        if not self.inv_open:
            self.cont_open = None
            self.drag = None
        self.setCursor(Qt.CursorShape.ArrowCursor if self.inv_open else Qt.CursorShape.BlankCursor)

    def mouseMoveEvent(self, e) -> None:
        self.mouse = e.position()

    def wheelEvent(self, e) -> None:
        if self.phase != "raid":
            return
        if self.map_open:
            self.map_span = max(160.0, min(700.0, getattr(self, "map_span", 300.0) * (1.15 if e.angleDelta().y() < 0 else 0.87)))
            return
        me = self.game.me
        me.sel = (me.sel + (1 if e.angleDelta().y() < 0 else -1)) % RX_HOT
        me.reload = 0.0
        me.using = None

    def mousePressEvent(self, e) -> None:
        self.mouse = e.position()
        if self.phase == "end":
            if self._end_btn().contains(e.position()):
                self.hub.close_raid()
            return
        if e.button() == Qt.MouseButton.RightButton:
            if self.inv_open:
                ref = self._inv_hit(e.position())
                if ref is not None:
                    self._quick(ref)
                    return
            self.rmb = True
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.inv_open:
            if self._lock_rect().contains(e.position()):
                self._ask_lock()
                return
            ref = self._inv_hit(e.position())
            if ref is not None:
                if self._get(ref) is not None:
                    self.drag = ref
                return
        self.lmb = True
        g, me = self.game, self.game.me
        st = me.hot[me.sel]
        if st is not None and self.phase == "raid":
            kind = rx_item(st[0])["kind"]
            if kind in ("heal", "shield", "warm", "rod"):
                g.use_selected(me)
            elif kind == "throw":
                wx, wy = self.s2w(e.position().x(), e.position().y())
                g.throw(me, wx, wy)
            elif kind == "light":
                me.light_on = not me.light_on

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.RightButton:
            self.rmb = False
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.lmb = False
        if self.drag is not None:
            src = self.drag
            self.drag = None
            dst = self._inv_hit(e.position())
            if dst is None:
                if src[0] == "pocket" and self.game.me.pocket_locked:
                    self.game.say(tr("The safe pocket is locked: its item can't be dropped"), "#FFC94A")
                    return
                if not self._panel_rect().contains(e.position()):
                    st = self._get(src)
                    if st is not None:
                        self._set(src, None)
                        self.game.drop(self.game.me, st)
                return
            if dst != src:
                self._move(src, dst)

    # -- the bags
    def _get(self, ref):
        me = self.game.me
        k, i = ref
        if k == "hot":
            return me.hot[i]
        if k == "inv":
            return me.inv[i]
        if k == "gear":
            return getattr(me, i)
        if k == "pocket":
            return me.pocket
        if k == "mod":
            mods = rx_mods(self._mod_gun())
            return [mods[i], 1] if i < len(mods) else None
        if k == "cont":
            c = self.cont_open
            return c["items"][i] if c is not None and i < len(c["items"]) else None
        return None

    def _set(self, ref, st) -> None:
        me = self.game.me
        k, i = ref
        if k == "hot":
            me.hot[i] = st
        elif k == "inv":
            me.inv[i] = st
        elif k == "gear":
            setattr(me, i, st)
        elif k == "pocket":
            me.pocket = st
        elif k == "mod":
            gun = self._mod_gun()
            mods = rx_mods(gun)
            if st is None:
                if i < len(mods):
                    mods.pop(i)
            elif gun is not None:
                rx_attach(gun, st[0])
        elif k == "cont" and self.cont_open is not None:
            items = self.cont_open["items"]
            if st is None:
                if i < len(items):
                    items.pop(i)
            elif i < len(items):
                items[i] = st
            else:
                items.append(st)

    def _accepts(self, ref, st) -> bool:
        if st is None:
            return True
        if ref[0] == "gear":
            return rx_item(st[0])["kind"] == ref[1]
        return True

    def _mod_gun(self):
        st = self.game.me.hot[self.game.me.sel]
        return st if st is not None and rx_item(st[0])["kind"] == "gun" else None

    def _move(self, src, dst) -> None:
        a, b = self._get(src), self._get(dst)
        if a is None:
            return
        if self.game.me.pocket_locked and "pocket" in (src[0], dst[0]):
            self.game.say(tr("The safe pocket is locked: its item can't be moved"), "#FFC94A")
            return
        me = self.game.me
        g = self.game
        # attachments: onto a gun, off a gun, from one slot to another
        if src[0] == "mod":
            if dst[0] == "mod":
                return
            gun = self._mod_gun()
            if b is None and dst[0] != "gear":
                rx_mods(gun).remove(a[0])
                self._set(dst, [a[0], 1])
                if gun[2] > rx_mag(gun):
                    me.give(["ammo", gun[2] - rx_mag(gun)])
                    gun[2] = rx_mag(gun)
                g.sfx.append(("reload_end", me.x, me.y, 0.35))
            elif b is not None and rx_item(b[0])["kind"] == "gun" and dst[0] in ("hot", "inv") and rx_can_mod(b, a[0]):
                rx_mods(gun).remove(a[0])
                rx_attach(b, a[0])
            return
        akind = rx_item(a[0])["kind"]
        if akind == "mod" and (dst[0] == "mod" or (b is not None and rx_item(b[0])["kind"] == "gun" and dst[0] in ("hot", "inv"))):
            gun = self._mod_gun() if dst[0] == "mod" else b
            if gun is None:
                g.say(tr("Select a gun on your hotbar first"), "#8B95A8")
                return
            if not rx_can_mod(gun, a[0]):
                g.say(tr("No free slot for that on this gun (main guns take 2, pistol and SMG 1, never two of a kind)"),
                      "#8B95A8")
                return
            rx_attach(gun, a[0])
            a[1] -= 1
            if a[1] <= 0:
                self._set(src, None)
            g.say(tr("{m} attached to the {g}").format(m=tr(rx_item(a[0])["name"]), g=tr(rx_item(gun[0])["name"])), "#7CE08A")
            g.sfx.append(("reload_end", me.x, me.y, 0.35))
            return
        if dst[0] == "mod":
            return
        if dst[0] == "cont" and b is None:
            self._set(src, None)
            self.cont_open["items"].append(a)
            return
        if b is not None and b[0] == a[0] and rx_item(a[0])["kind"] != "gun":
            mx = me.stack_max(a[0])
            k = min(a[1], mx - b[1])
            if k > 0:
                b[1] += k
                a[1] -= k
                if a[1] <= 0:
                    self._set(src, None)
                return
        if not self._accepts(dst, a) or not self._accepts(src, b):
            return
        if src[0] == "cont" and dst[0] != "cont":
            items = self.cont_open["items"]
            idx = src[1]
            self._set(dst, a)
            if b is not None:
                items[idx] = b
            else:
                items.pop(idx)
            return
        self._set(dst, a)
        self._set(src, b)
        if a is not None and rx_item(a[0])["kind"] == "gun" and len(a) < 3:
            a.append(0)

    def _quick(self, ref) -> None:
        """Right click: from the container into your bags (or onto you if it's gear), and back."""
        st = self._get(ref)
        if st is None:
            return
        if ref[0] == "pocket":
            if self.game.me.pocket_locked:
                self.game.say(tr("The safe pocket is locked: its item can't be moved"), "#FFC94A")
                return
            if None in self.game.me.inv:
                self.game.me.inv[self.game.me.inv.index(None)] = st
                self.game.me.pocket = None
            return
        me = self.game.me
        kind = rx_item(st[0])["kind"]
        if ref[0] == "mod":
            if None in me.inv:
                self._move(ref, ("inv", me.inv.index(None)))
            return
        if ref[0] == "cont":
            if kind in ("body", "head", "cloak", "feet") and getattr(me, kind) is None:
                setattr(me, kind, st)
                self._set(ref, None)
                return
            left = me.give(list(st))
            if left is None:
                self._set(ref, None)
            else:
                st[1] = left[1]
        elif self.cont_open is not None:
            self._set(ref, None)
            self.cont_open["items"].append(st)
        elif ref[0] == "gear":
            if None in me.inv:
                me.inv[me.inv.index(None)] = st
                self._set(ref, None)
        elif kind in ("body", "head", "cloak", "feet"):
            old = getattr(me, kind)
            setattr(me, kind, st)
            self._set(ref, old)

    def _lock_rect(self) -> QRectF:
        r = [q for q, ref in self._inv_slots() if ref[0] == "pocket"][0]
        return QRectF(r.right() + S(10), r.top() + S(8), S(150), S(46))

    def _ask_lock(self) -> None:
        g, me = self.game, self.game.me
        if me.pocket_locked:
            return
        if me.pocket is None:
            g.say(tr("Put an item in the golden safe pocket first"), "#FFC94A")
            return
        if getattr(self, "_lock_armed", 0) > time.perf_counter():
            g.lock_pocket()
            self._lock_armed = 0
        else:
            self._lock_armed = time.perf_counter() + 3.0
            g.say(tr("Click again to lock it for good: it can't be moved, used or swapped after"), "#FFC94A")

    def _panel_rect(self) -> QRectF:
        W, H = self.width(), self.height()
        pw = S(900) if self.cont_open is not None else S(570)
        ph = S(470)
        return QRectF((W - pw) / 2, (H - ph) / 2 - S(20), pw, ph)

    def _inv_slots(self):
        r = self._panel_rect()
        sz, gap = S(62), S(8)
        out = []
        x0, y0 = r.left() + S(20), r.top() + S(56)
        for k, nm in enumerate(("body", "head", "cloak", "feet")):
            out.append((QRectF(x0 + k * (sz + gap), y0, sz, sz), ("gear", nm)))
        y1 = y0 + sz + S(34)
        for i in range(RX_HOT):
            out.append((QRectF(x0 + i * (sz + gap), y1, sz, sz), ("hot", i)))
        out.append((QRectF(x0, y1 + sz + S(34), sz, sz), ("pocket", 0)))
        x2 = x0 + 4 * (sz + gap) + S(28)
        for i in range(RX_INV):
            out.append((QRectF(x2 + (i % 3) * (sz + gap), y0 + (i // 3) * (sz + gap), sz, sz), ("inv", i)))
        gun = self._mod_gun()
        if gun is not None:
            for i in range(rx_mod_slots(gun[0])):
                out.append((QRectF(x2 + i * (sz + gap), y0 + 4 * (sz + gap) + S(26), sz, sz), ("mod", i)))
        if self.cont_open is not None:
            x3 = x2 + 3 * (sz + gap) + S(30)
            n = max(12, len(self.cont_open["items"]) + 1)
            for i in range(min(n, 16)):
                out.append((QRectF(x3 + (i % 4) * (sz + gap), y0 + (i // 4) * (sz + gap), sz, sz), ("cont", i)))
        return out

    def _inv_hit(self, pos):
        if not self.inv_open:
            return None
        for r, ref in self._inv_slots():
            if r.contains(pos):
                return ref
        return None

    # ------------------------------------------------------------------------------------------------ painting
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0B0E14"))
        if self.phase in ("clouds", "plane"):
            self._paint_flight(p, W, H)
        else:
            self._paint_world(p, W, H)
            if self.phase == "drop":
                self._paint_drop(p, W, H)
            else:
                self._paint_hud(p, W, H)
                if self.inv_open:
                    self._paint_inv(p, W, H)
                if self.map_open:
                    self._paint_map(p, W, H)
                if self.phase == "end":
                    self._paint_end(p, W, H)
        p.end()

    # flight
    def _paint_flight(self, p, W, H) -> None:
        k = self.ppm()
        ox, oy = W / 2 - self.cam[0] * k, H / 2 - self.cam[1] * k
        p.fillRect(self.rect(), QColor("#4E7E46"))
        grd = QLinearGradient(0, oy + RX_H * k, 0, oy + RX_H * k + 600 * k)
        grd.setColorAt(0, QColor("#5E9A50"))
        grd.setColorAt(1, QColor("#3B6F8C"))
        p.fillRect(QRectF(0, oy + RX_H * k, W, 600 * k + 4), grd)
        p.fillRect(QRectF(0, oy + RX_H * k + 600 * k, W, H), QColor("#2E5C7A"))
        p.fillRect(QRectF(0, 0, ox, H), QColor("#3D4149"))
        p.fillRect(QRectF(ox + RX_W * k, 0, W, H), QColor("#3D4149"))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(ox, oy, RX_W * k, RX_H * k), self.over_pm, QRectF(0, 0, RX_GW, RX_GH))
        for b in range(RX_NB):
            y = oy + rx_biome_top(b) * k
            rx_text(p, tr(RX_BIOMES[b]["name"]).upper(), ox + RX_W * k + S(14), y + RX_BH * k / 2 - S(10), 12,
                    RX_BIOMES[b]["col"], True)
            if b == self.run["biome"]:
                p.setPen(QPen(QColor("#FFC94A"), S(2), Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(QRectF(ox, y, RX_W * k, RX_BH * k))
        lx, ly = ox + self.land[0] * k, oy + self.land[1] * k
        p.setPen(QPen(QColor("#FFC94A"), S(2)))
        p.drawEllipse(QPointF(lx, ly), S(7), S(7))
        for j in self.jumpers:
            bt = j["bt"]
            f = min(1.0, j["t"] / 3.0)
            x = j["x0"] + (bt.x - j["x0"]) * f
            y = j["y0"] + (bt.y - j["y0"]) * f
            p.setOpacity(max(0.0, 1.0 - f))
            rx_draw_chute(p, ox + x * k, oy + y * k, S(3), 1 - f, "#FF6B5A")
            p.setOpacity(1.0)
        # clouds drift by under the plane
        t = time.perf_counter()
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(14):
            cx = (i * 211 + t * 30) % (W + 400) - 200
            cy = ((i * 137 - self.plane_y * k * 0.6) % (H + 300)) - 150
            p.setBrush(QColor(255, 255, 255, 60))
            p.drawEllipse(QPointF(cx, cy), S(90), S(40))
        # the plane
        px, py = W / 2, H / 2
        p.save()
        p.translate(px, py)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QPointF(S(30), S(40)), S(26), S(10))
        p.setBrush(QColor("#E9EDF4"))
        p.drawRoundedRect(QRectF(-S(7), -S(40), S(14), S(80)), S(7), S(7))
        p.drawPolygon(QPolygonF([QPointF(-S(52), S(4)), QPointF(S(52), S(4)), QPointF(S(6), -S(10)), QPointF(-S(6), -S(10))]))
        p.drawPolygon(QPolygonF([QPointF(-S(18), S(36)), QPointF(S(18), S(36)), QPointF(S(3), S(28)), QPointF(-S(3), S(28))]))
        p.setBrush(QColor("#5A6578"))
        p.drawRoundedRect(QRectF(-S(4), -S(34), S(8), S(10)), S(3), S(3))
        p.restore()
        # header
        left = max(0.0, (self.plane_y - self.land[1]) / (40.0 if self.plane_y > RX_H else 80.0))
        rx_panel(p, QRectF(W / 2 - S(220), S(16), S(440), S(64)))
        rx_text(p, tr("Dropping into {b}").format(b=tr(RX_BIOMES[self.run["biome"]]["name"])), W / 2, S(20), 15,
                "#FFC94A", True, "c", S(420))
        rx_text(p, tr("Auto jump in {s}   ·   hold Space to fly faster").format(s=rx_fmt_time(left)), W / 2, S(46),
                11.5, "#C9D1DE", False, "c", S(420))
        if self.phase == "clouds":
            f = self.ph_t / 2.6
            p.setOpacity(max(0.0, 1.0 - f * 1.1))
            p.fillRect(self.rect(), QColor("#EEF3F8"))
            p.setOpacity(1.0)
            for i in range(26):
                a = (i * 0.9 + f * 2.0)
                cx = W / 2 + _rxm.cos(a * 3.1 + i) * W * (0.2 + f * 0.9)
                cy = H / 2 + _rxm.sin(a * 2.3 + i * 1.7) * H * (0.2 + f * 0.9)
                p.setBrush(QColor(255, 255, 255, int(220 * (1 - f))))
                p.drawEllipse(QPointF(cx, cy), S(160), S(90))

    def _paint_drop(self, p, W, H) -> None:
        me = self.game.me
        f = max(0.0, 1.0 - self.ph_t / 3.0)
        # the plane carries on up the mountain and fades away
        px, py = self.w2s(self.plane_x, self.plane_y)
        sc = max(0.25, self.zoom * 1.2) * 0.6
        p.save()
        p.setOpacity(max(0.0, f))
        p.translate(px, py)
        p.scale(sc, sc)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#E9EDF4"))
        p.drawRoundedRect(QRectF(-S(7), -S(40), S(14), S(80)), S(7), S(7))
        p.drawPolygon(QPolygonF([QPointF(-S(52), S(4)), QPointF(S(52), S(4)), QPointF(S(6), -S(10)), QPointF(-S(6), -S(10))]))
        p.drawPolygon(QPolygonF([QPointF(-S(18), S(36)), QPointF(S(18), S(36)), QPointF(S(3), S(28)), QPointF(-S(3), S(28))]))
        p.restore()
        sx, sy = self.w2s(me.x, me.y)
        rx_draw_chute(p, sx, sy - S(10) * f, self.ppm() * (0.8 + f * 1.5), f, "#38D6E8")
        rx_text(p, tr("Landing in {b}").format(b=tr(RX_BIOMES[self.run["biome"]]["name"])), W / 2, S(30), 18,
                "#FFFFFF", True, "c", S(500))

    # world
    def _paint_world(self, p, W, H) -> None:
        g = self.game
        w = g.world
        me = g.me
        k = self.ppm()
        kb = self.base_ppm()
        sh = self.shake_v
        p.save()
        if sh > 0.02 and self.phase == "raid":
            p.translate(_rxm.sin(g.t * 61) * S(5) * sh, _rxm.cos(g.t * 47) * S(5) * sh)
        x0, y0 = self.s2w(0, 0)
        x1, y1 = self.s2w(W, H)
        CH = RxChunks.CH
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.zoom < 0.55:
            ox, oy = self.w2s(0, 0)
            mp = self.map_img.pixmap()
            p.fillRect(self.rect(), QColor("#3A3B40"))
            if mp is not None:
                p.drawPixmap(QRectF(ox, oy, RX_W * k, RX_H * k), mp, QRectF(0, 0, mp.width(), mp.height()))
            else:
                p.drawPixmap(QRectF(ox, oy, RX_W * k, RX_H * k), self.over_pm, QRectF(0, 0, RX_GW, RX_GH))
        else:
            exact = abs(self.zoom - 1.0) < 1e-3
            for cj in range(int(_rxm.floor(y0 / CH)), int(_rxm.floor(y1 / CH)) + 1):
                for ci in range(int(_rxm.floor(x0 / CH)), int(_rxm.floor(x1 / CH)) + 1):
                    if ci < -1 or ci * CH > RX_W + CH or cj < -1 or cj * CH > RX_H + CH:
                        continue
                    sx, sy = self.w2s(ci * CH, cj * CH)
                    pm = self.chunks.get(ci, cj, kb)
                    if pm is not None:
                        if exact:
                            p.drawPixmap(QPointF(round(sx), round(sy)), pm)
                        else:
                            p.drawPixmap(QRectF(sx, sy, CH * k + 1, CH * k + 1), pm, QRectF(0, 0, pm.width(), pm.height()))
                    else:                                     # not painted yet: the overview stands in
                        p.drawPixmap(QRectF(sx, sy, CH * k + 1, CH * k + 1), self.over_pm,
                                     QRectF(ci * CH / RX_CELL, cj * CH / RX_CELL, CH / RX_CELL, CH / RX_CELL))
        ins = self.ins_t
        ib = self.ins_bld
        out_a = 1.0 - ins
        # footprints in snow and mud: they last a minute, so you can follow someone (and they can follow you)
        p.setPen(Qt.PenStyle.NoPen)
        for q in g.prints:
            if not (x0 - 2 < q[0] < x1 + 2 and y0 - 2 < q[1] < y1 + 2):
                continue
            age = g.t - q[3]
            a = max(0.0, 1.0 - age / 60.0)
            snow = rx_biome_at(q[1]) >= 3
            sx, sy = self.w2s(q[0], q[1])
            side = 0.16 if q[4] else -0.16
            ang = q[2]
            px_, py_ = sx - _rxm.sin(ang) * side * k, sy + _rxm.cos(ang) * side * k
            p.save()
            p.translate(px_, py_)
            p.rotate(_rxm.degrees(ang))
            p.setBrush(QColor(110, 130, 150, int(110 * a)) if snow else QColor(30, 22, 14, int(120 * a)))
            p.drawEllipse(QRectF(-k * 0.16, -k * 0.07, k * 0.32, k * 0.14))
            p.restore()
        # building floors: planks
        vis_b = [bd for bd in w.bld if bd.y + bd.h > y0 - 2 and bd.y < y1 + 2 and bd.x + bd.w > x0 and bd.x < x1]
        for bd in vis_b:
            sx, sy = self.w2s(bd.x, bd.y)
            r = QRectF(sx, sy, bd.w * k, bd.h * k)
            p.setPen(Qt.PenStyle.NoPen)
            if bd.kind == "radar":
                p.setBrush(QColor("#4A4F57"))
                p.drawRect(r)
                p.setPen(QPen(QColor(0, 0, 0, 40), 1))
                for t in range(1, int(bd.w / 2)):
                    p.drawLine(QPointF(sx + t * 2 * k, sy), QPointF(sx + t * 2 * k, r.bottom()))
            else:
                p.setBrush(QColor("#6A5038"))
                p.drawRect(r)
                for t in range(int(bd.h / 0.4)):
                    shade = int(_hash2(bd.idx, t) * 26) - 13
                    p.setBrush(QColor(106 + shade, 80 + shade, 56 + shade // 2))
                    p.drawRect(QRectF(sx, sy + t * 0.4 * k + 1, bd.w * k, 0.4 * k - 1))
        objs = []
        for cy in range(int((y0 - 4) // w.HC), int((y1 + 4) // w.HC) + 1):
            for cx in range(int((x0 - 4) // w.HC), int((x1 + 4) // w.HC) + 1):
                objs.extend(w.hash.get((cx, cy), ()))
        objs = [w.objs[i] for i in set(objs)]
        for o in objs:
            if o.bld >= 0 and o.kind != "wall":
                if o.bld != ib:
                    continue
            sx, sy = self.w2s(o.x, o.y)
            rx_draw_obj(p, o, sx, sy, k, 0)
        # pads, fires, holes
        for pad in w.pads:
            if y0 - 10 < pad["y"] < y1 + 10:
                self._paint_pad(p, pad, k)
        for f in w.fires:
            if y0 - 5 < f["y"] < y1 + 5 and (f["bld"] == ib):
                self._paint_fire(p, f, k)
        for hx, hy in w.holes:
            if y0 - 3 < hy < y1 + 3:
                sx, sy = self.w2s(hx, hy)
                p.setPen(QPen(QColor("#E8F4FA"), max(1.0, k * 0.1)))
                p.setBrush(QColor("#1D4E6B"))
                p.drawEllipse(QPointF(sx, sy), k * 0.6, k * 0.6)
        for c in w.cont:
            if not (y0 - 3 < c["y"] < y1 + 3 and x0 - 3 < c["x"] < x1 + 3):
                continue
            if c["bld"] >= 0 and c["bld"] != ib:
                continue
            al = 1.0 if c["bld"] == ib and ib is not None else out_a
            if c["kind"] in ("ground", "ammo_box", "med_box", "case"):
                d = _rxm.hypot(c["x"] - me.x, c["y"] - me.y)
                if d > 16 or (not c["items"] and c["open"]):
                    continue
                al *= min(1.0, (16 - d) / 4)
            sx, sy = self.w2s(c["x"], c["y"])
            rx_draw_container(p, c, sx, sy, k, al)
        # grenades: in the air (bigger, with a shadow), then ticking on the ground
        for n in g.nades:
            sx, sy = self.w2s(n["x"], n["y"])
            f = min(1.0, n["t"] / n["fly"])
            hgt = _rxm.sin(f * _rxm.pi) * k * 1.2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 80))
            p.drawEllipse(QPointF(sx, sy), k * 0.2, k * 0.14)
            p.setBrush(QColor("#4F5B36"))
            p.drawEllipse(QPointF(sx, sy - hgt), k * 0.2, k * 0.2)
            if f >= 1 and int(g.t * 8) % 2 == 0:
                p.setBrush(QColor("#FF3B3B"))
                p.drawEllipse(QPointF(sx, sy - hgt - k * 0.12), k * 0.07, k * 0.07)
        # shots and muzzle flashes
        for s_ in g.shots:
            a1 = max(0.0, s_.t / 0.09)
            x0s, y0s = self.w2s(s_.x0, s_.y0)
            x1s, y1s = self.w2s(s_.x1, s_.y1)
            grd = QLinearGradient(QPointF(x0s, y0s), QPointF(x1s, y1s))
            col = QColor("#FFD98A") if not s_.bot else QColor("#FF8A6A")
            grd.setColorAt(0, alpha(col, 0.0))
            grd.setColorAt(1, alpha(col, 0.85 * a1))
            p.setPen(QPen(QBrush(grd), max(1.2, k * 0.07)))
            p.drawLine(QPointF(x0s, y0s), QPointF(x1s, y1s))
        for fl in g.flashes:
            if fl[3]:
                continue
            sx, sy = self.w2s(fl[0], fl[1])
            rg = QRadialGradient(QPointF(sx, sy), k * 0.9)
            rg.setColorAt(0, QColor(255, 240, 190, 230))
            rg.setColorAt(0.4, QColor(255, 190, 90, 140))
            rg.setColorAt(1, QColor(255, 140, 40, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rg)
            p.drawEllipse(QPointF(sx, sy), k * 0.9, k * 0.9)
        # people
        for bt in g.bots:
            if bt.fade <= 0.01 or not bt.alive or bt.dropping > 0 or getattr(bt, "in_plane", False):
                continue
            sx, sy = self.w2s(bt.x, bt.y)
            al = bt.fade * (1.0 if (ib is not None and bt.inside == ib) else out_a if ib is not None else 1.0)
            rx_draw_actor(p, bt, sx, sy, k, al, QColor("#9E4A44"))
            gg = bt.gun()
            if gg is not None and "m_laser" in rx_mods(gg) and bt.state == "fight" and al > 0.3:
                self._laser(p, bt.x, bt.y, bt.face, 28.0, al * 0.8)
        for bt in g.bots:
            if bt.alive and 0 < bt.dropping < 3.0 and not getattr(bt, "in_plane", False):
                d = _rxm.hypot(bt.x - me.x, bt.y - me.y)
                if d < 60:
                    sx, sy = self.w2s(bt.x, bt.y)
                    p.setOpacity(min(1.0, bt.dropping) * 0.9)
                    rx_draw_chute(p, sx, sy, k, bt.dropping / 3.0, "#B85A4A")
                    p.setOpacity(1.0)
        sx, sy = self.w2s(me.x, me.y)
        if me.alive:
            rx_draw_actor(p, me, sx, sy, k, 1.0, QColor("#3E8FB0"))
        # crowns, bushes (over people): they clear when you are under them or aim into them
        for o in objs:
            if o.kind in ("tree", "pine", "bush"):
                sx2, sy2 = self.w2s(o.x, o.y)
                rx_draw_obj(p, o, sx2, sy2, k, 2, self.fol.get(id(o), 1.0) * (0.95 if o.kind == "bush" else 1.0))
        # roofs: every building you're not in is closed; yours opens as you go in, closes as you leave
        for bd in vis_b:
            a = 1.0 if bd.idx != ib else 1.0 - ins
            if a <= 0.01:
                continue
            self._paint_roof(p, bd, k, a)
        # going inside: the world outside greys out and a shadow closes in
        if ins > 0.001 and ib is not None:
            bd = w.bld[ib]
            sx, sy = self.w2s(bd.x, bd.y)
            hole = QRectF(sx, sy, bd.w * k, bd.h * k)
            path = QPainterPath()
            path.addRect(QRectF(self.rect()).adjusted(-S(20), -S(20), S(20), S(20)))
            inner = QPainterPath()
            inner.addRect(hole)
            path = path.subtracted(inner)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 22, 27, int(215 * ins)))
            p.drawPath(path)
            img = self._overlay("shadow", W, H, [(0, QColor(0, 0, 0, 0)), (0.42, QColor(0, 0, 0, 0)),
                                                 (1, QColor(0, 0, 0, 210))], rad=0.62)
            self._draw_overlay(p, img, ins, W, H)
        # explosions: a flash, a ring, smoke
        for bm in g.booms:
            sx, sy = self.w2s(bm[0], bm[1])
            t = bm[2]
            p.setPen(Qt.PenStyle.NoPen)
            if t < 0.25:
                rg = QRadialGradient(QPointF(sx, sy), k * 7)
                rg.setColorAt(0, QColor(255, 245, 210, int(255 * (1 - t / 0.25))))
                rg.setColorAt(0.35, QColor(255, 170, 60, int(200 * (1 - t / 0.25))))
                rg.setColorAt(1, QColor(255, 120, 30, 0))
                p.setBrush(rg)
                p.drawEllipse(QPointF(sx, sy), k * 7, k * 7)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, int(120 * max(0.0, 1 - t / 0.5))), max(1.0, k * 0.15)))
            p.drawEllipse(QPointF(sx, sy), k * 9 * min(1.0, t / 0.5), k * 9 * min(1.0, t / 0.5))
            p.setPen(Qt.PenStyle.NoPen)
            for q in range(7):
                a = q * 0.9 + bm[0]
                d = k * (1.5 + 3.5 * min(1.0, t / 0.8))
                p.setBrush(QColor(60, 58, 55, int(150 * max(0.0, 1 - t / 1.2))))
                p.drawEllipse(QPointF(sx + _rxm.cos(a) * d * 0.6, sy + _rxm.sin(a) * d * 0.6), k * (1.2 + t * 2), k * (1.2 + t * 2))
        # night and fires
        n = g.night()
        if n > 0.01:
            self._paint_night(p, W, H, n)
        # fog / blizzard
        b = rx_biome_at(me.y)
        wv = g.weather(b)
        if b == 2 or (b == 4 and wv > 0.6):
            fog = (0.45 * wv) if b == 2 else 0.75 * (wv - 0.6) / 0.4
            fc = QColor("#DCE3E8") if b == 2 else QColor("#F2F6FA")
            img = self._overlay("fog" + str(b), W, H, [(0, alpha(fc, 0.15)), (0.4, alpha(fc, 0.55)), (1, alpha(fc, 0.95))])
            self._draw_overlay(p, img, fog * 1.1, W, H)
        self._paint_storm(p, W, H)
        for q in self.particles:
            if q[4] == "rain":
                p.setPen(QPen(QColor(200, 220, 255, 110), 1))
                p.drawLine(QPointF(q[0], q[1]), QPointF(q[0] - S(4), q[1] + S(14)))
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 200))
                p.drawEllipse(QPointF(q[0], q[1]), S(1.6) * q[2], S(1.6) * q[2])
        # cold: frost at the edges
        if me.warm < 40:
            f = (40 - me.warm) / 40
            img = self._overlay("frost", W, H, [(0.55, QColor(180, 225, 255, 0)), (1, QColor(200, 235, 255, 210))], rad=0.65)
            self._draw_overlay(p, img, f, W, H)
        if me.hit_flash > 0:
            p.fillRect(self.rect().adjusted(-S(20), -S(20), S(20), S(20)), QColor(255, 40, 40, int(70 * me.hit_flash / 0.25)))
        p.restore()
        # badly hurt: the edges pulse red; under fire: they darken
        if me.alive and me.hp < 35 and self.phase == "raid":
            pulse = 0.55 + 0.45 * _rxm.sin(g.t * (4 + (35 - me.hp) / 6))
            img = self._overlay("lowhp", W, H, [(0.5, QColor(120, 0, 0, 0)), (1, QColor(150, 0, 0, 230))], rad=0.72)
            self._draw_overlay(p, img, (35 - me.hp) / 35 * pulse, W, H)
        if me.suppress > 0.05:
            img = self._overlay("supp", W, H, [(0.45, QColor(0, 0, 0, 0)), (1, QColor(0, 0, 0, 220))], rad=0.68)
            self._draw_overlay(p, img, me.suppress * 0.8, W, H)

    def _laser(self, p, x, y, face, reach, al=1.0, to=None) -> None:
        """A laser from the muzzle; it stops on walls and rocks, with a dot where it lands."""
        mx, my = x + _rxm.cos(face) * 0.9, y + _rxm.sin(face) * 0.9
        if to is not None:
            ex, ey = to
        else:
            ex, ey = x + _rxm.cos(face) * reach, y + _rxm.sin(face) * reach
        t = self.game.world.ray(mx, my, ex, ey)
        hx, hy = mx + (ex - mx) * t, my + (ey - my) * t
        a = self.w2s(mx, my)
        b = self.w2s(hx, hy)
        n = self.game.night()
        grd = QLinearGradient(QPointF(*a), QPointF(*b))
        grd.setColorAt(0, QColor(255, 50, 50, int((140 + 80 * n) * al)))
        grd.setColorAt(1, QColor(255, 50, 50, int((60 + 60 * n) * al)))
        p.setPen(QPen(QBrush(grd), max(1.0, S(1.2))))
        p.drawLine(QPointF(*a), QPointF(*b))
        p.setPen(Qt.PenStyle.NoPen)
        rg = QRadialGradient(QPointF(*b), S(6))
        rg.setColorAt(0, QColor(255, 80, 80, int(240 * al)))
        rg.setColorAt(1, QColor(255, 40, 40, 0))
        p.setBrush(rg)
        p.drawEllipse(QPointF(*b), S(6), S(6))

    def _paint_roof(self, p, bd, k, a) -> None:
        g = self.game
        w = g.world
        sx, sy = self.w2s(bd.x, bd.y)
        r = QRectF(sx - k * 0.35, sy - k * 0.35, bd.w * k + k * 0.7, bd.h * k + k * 0.7)
        p.setOpacity(a)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRect(r.translated(k * 0.6, k * 0.8))
        col = QColor(RX_ROOFS[bd.roof]) if bd.kind != "radar" else QColor("#596069")
        if bd.kind == "barn":
            col = QColor("#7E3A30")
        if bd.kind == "radar":
            p.setBrush(col)
            p.setPen(QPen(col.darker(150), max(1.5, k * 0.1)))
            p.drawRect(r)
            p.setPen(QPen(QColor(0, 0, 0, 40), 1))
            for t in range(1, int(bd.w / 3) + 1):
                p.drawLine(QPointF(r.left() + t * 3 * k, r.top()), QPointF(r.left() + t * 3 * k, r.bottom()))
            if bd.b >= 3:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(236, 242, 247, 170))
                p.drawRect(QRectF(r.left(), r.top(), r.width(), r.height() * 0.35))
            p.setPen(QPen(QColor(0, 0, 0, 120), 1))
            p.setBrush(QColor("#C2C8D0"))
            p.drawEllipse(r.center(), k * 2.2, k * 2.2)
            p.setBrush(QColor("#7E858E"))
            p.drawEllipse(r.center(), k * 0.7, k * 0.7)
            p.setOpacity(1.0)
            return
        horiz = bd.w >= bd.h
        # two slopes, lit and shaded, with rows of shingles; snow on the high roofs
        if horiz:
            r1 = QRectF(r.left(), r.top(), r.width(), r.height() / 2)
            r2 = QRectF(r.left(), r.center().y(), r.width(), r.height() / 2)
        else:
            r1 = QRectF(r.left(), r.top(), r.width() / 2, r.height())
            r2 = QRectF(r.center().x(), r.top(), r.width() / 2, r.height())
        for rr, c in ((r1, col.lighter(112)), (r2, col.darker(122))):
            if bd.b >= 3:
                c = mix(c, QColor("#EEF3F7"), 0.6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRect(rr)
            p.setPen(QPen(c.darker(125), max(1.0, k * 0.05)))
            step = 0.55 * k
            if horiz:
                y = rr.top() + step
                while y < rr.bottom() - 1:
                    p.drawLine(QPointF(rr.left(), y), QPointF(rr.right(), y))
                    y += step
            else:
                x = rr.left() + step
                while x < rr.right() - 1:
                    p.drawLine(QPointF(x, rr.top()), QPointF(x, rr.bottom()))
                    x += step
        p.setPen(QPen(col.darker(170), max(1.5, k * 0.14)))
        if horiz:
            p.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))
        else:
            p.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
        p.setPen(QPen(col.darker(160), max(1.0, k * 0.08)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r)
        if bd.fire is not None:
            ch = QPointF(*self.w2s(bd.fire[0], bd.fire[1]))
            p.setPen(QPen(QColor(0, 0, 0, 120), 1))
            p.setBrush(QColor("#5A4A40"))
            p.drawRect(QRectF(ch.x() - k * 0.4, ch.y() - k * 0.4, k * 0.8, k * 0.8))
            f = next((f for f in w.fires if f["bld"] == bd.idx), None)
            if f is not None and f["until"] > g.t:
                p.setPen(Qt.PenStyle.NoPen)
                for q in range(4):
                    ph = (g.t * 0.8 + q * 0.25) % 1.0
                    p.setBrush(QColor(200, 200, 205, int(110 * (1 - ph))))
                    p.drawEllipse(QPointF(ch.x() + _rxm.sin(g.t * 2 + q) * k * 0.4 + ph * k * 1.2, ch.y() - k * (0.4 + ph * 2.4)),
                                  k * (0.3 + ph * 0.5), k * (0.3 + ph * 0.5))
        p.setOpacity(1.0)

    def _overlay(self, key, W, H, stops, cx=0.5, cy=0.5, rad=0.7):
        """A radial overlay painted at a quarter size once, then stretched (much faster than a full-size gradient)."""
        cache = self.__dict__.setdefault("_ovl", {})
        k2 = (key, W // 8, H // 8)
        img = cache.get(k2)
        if img is None:
            w4, h4 = max(1, W // 4), max(1, H // 4)
            img = QImage(w4, h4, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            q = QPainter(img)
            rg = QRadialGradient(QPointF(w4 * cx, h4 * cy), max(w4, h4) * rad)
            for t, c in stops:
                rg.setColorAt(t, c)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(rg)
            q.drawRect(0, 0, w4, h4)
            q.end()
            if len(cache) > 40:
                cache.clear()
            cache[k2] = img
        return img

    def _draw_overlay(self, p, img, a, W, H) -> None:
        if a <= 0.01:
            return
        p.setOpacity(min(1.0, a))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, W, H), img)
        p.setOpacity(1.0)

    def _storm_tex(self) -> QImage:
        """Soft blizzard smoke, painted once and tiled (it scrolls down the mountain)."""
        if getattr(self, "_stex", None) is None:
            n = 256
            img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            q = QPainter(img)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            rnd = _rxr.Random(9)
            q.setPen(Qt.PenStyle.NoPen)
            for _ in range(70):
                x, y, r = rnd.uniform(0, n), rnd.uniform(0, n), rnd.uniform(18, 60)
                for ox in (-n, 0, n):
                    for oy in (-n, 0, n):
                        rg = QRadialGradient(QPointF(x + ox, y + oy), r)
                        rg.setColorAt(0, QColor(235, 244, 252, rnd.randint(50, 110)))
                        rg.setColorAt(1, QColor(235, 244, 252, 0))
                        q.setBrush(rg)
                        q.drawEllipse(QPointF(x + ox, y + oy), r, r)
            q.end()
            self._stex = img
        return self._stex

    def _paint_storm(self, p, W, H) -> None:
        g = self.game
        sy = g.storm_y()
        me = g.me
        if sy <= 0:
            # the storm forming on the peak: a warning glow on the top edge when you are close
            return
        _, fy = self.w2s(0, sy)
        if fy <= 0 and not g.in_storm(me.y):
            return
        t = g.t
        k = self.ppm()
        top = 0.0
        bot = min(float(H), fy)
        # the wall: a wavy front, dense white just behind it
        path = QPainterPath()
        path.moveTo(0, top)
        path.lineTo(W, top)
        steps = 64
        for i in range(steps, -1, -1):
            x = W * i / steps
            wx, _ = self.s2w(x, 0)
            wob = (_rxm.sin(wx / 9.0 + t * 0.9) * 1.1 + _rxm.sin(wx / 3.7 - t * 1.7) * 0.35) * k
            path.lineTo(x, min(float(H) + k * 3, fy + wob))
        path.closeSubpath()
        p.save()
        p.setClipPath(path)
        p.fillRect(QRectF(0, top, W, bot + k * 3), QColor(200, 222, 240, 120))
        tex = self._storm_tex()
        tw = tex.width()
        for layer, (spd, al, sc) in enumerate(((60, 0.9, 1.6), (130, 0.7, 1.0))):
            ox = (-(t * spd * 0.6) - self.cam[0] * k) % (tw * sc)
            oy = ((t * spd) - self.cam[1] * k) % (tw * sc)
            p.setOpacity(al)
            y = oy - tw * sc
            while y < bot + k * 3:
                x = ox - tw * sc
                while x < W:
                    p.drawImage(QRectF(x, y, tw * sc, tw * sc), tex)
                    x += tw * sc
                y += tw * sc
        p.setOpacity(1.0)
        grd = QLinearGradient(0, fy - k * 10, 0, fy)
        grd.setColorAt(0, QColor(240, 248, 255, 0))
        grd.setColorAt(1, QColor(240, 248, 255, 200))
        p.fillRect(QRectF(0, fy - k * 10, W, k * 12), grd)
        p.restore()
        # ice shards blown down the mountain
        shards = self.__dict__.setdefault("_shards", [])
        inside = g.in_storm(me.y)
        want = 140 if inside else 70
        rnd = self.prnd
        while len(shards) < want:
            shards.append([rnd.uniform(-W * 0.2, W), rnd.uniform(-H, H), rnd.uniform(0.6, 1.5)])
        del shards[want:]
        dt = 1 / 60
        age = max(0.0, t - RX_STORM_START)
        wind = 1.0 + min(2.0, age / 300.0)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for sh in shards:
            sh[0] += S(260) * sh[2] * wind * dt
            sh[1] += S(520) * sh[2] * wind * dt
            limit = H if inside else bot
            if sh[1] > limit or sh[0] > W:
                sh[0] = rnd.uniform(-W * 0.3, W)
                sh[1] = rnd.uniform(-S(60), max(0.0, min(limit, float(H))) * 0.3) if limit > 0 else -S(40)
            if not inside and sh[1] > bot:
                continue
            L = S(18) * sh[2]
            p.setPen(QPen(QColor(210, 238, 255, 200), max(1.0, S(1.6) * sh[2])))
            p.drawLine(QPointF(sh[0], sh[1]), QPointF(sh[0] - L * 0.45, sh[1] - L))
            p.setPen(QPen(QColor(255, 255, 255, 240), max(1.0, S(2.2) * sh[2])))
            p.drawPoint(QPointF(sh[0], sh[1]))
        if inside:
            img = self._overlay("storm", W, H, [(0, QColor(225, 238, 250, 90)), (0.5, QColor(225, 238, 250, 170)),
                                                (1, QColor(235, 245, 255, 235))], rad=0.7)
            self._draw_overlay(p, img, 0.6, W, H)
            if g.storm_hit > 0:
                p.fillRect(self.rect(), QColor(120, 200, 255, int(70 * g.storm_hit / 0.12)))

    def _paint_pad(self, p, pad, k) -> None:
        g = self.game
        sx, sy = self.w2s(pad["x"], pad["y"])
        on, left = g.world.pad_open(pad, g.t)
        col = QColor("#4ADE80") if on else QColor("#8B95A8")
        p.setPen(Qt.PenStyle.NoPen)
        if on:
            pulse = 0.5 + 0.5 * _rxm.sin(g.t * 4)
            p.setBrush(alpha(col, 0.12 + 0.08 * pulse))
            p.drawEllipse(QPointF(sx, sy), k * 6, k * 6)
        p.setPen(QPen(col, max(2.0, k * 0.2), Qt.PenStyle.DashLine))
        p.setBrush(alpha(col, 0.15))
        p.drawEllipse(QPointF(sx, sy), k * 3, k * 3)
        if g.pad_on is pad and g.pad_hold > 0:
            p.setPen(QPen(QColor("#4ADE80"), max(3.0, k * 0.35), cap=Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(sx - k * 3, sy - k * 3, k * 6, k * 6), 90 * 16, -int(360 * 16 * g.pad_hold / 12.0))
        rx_text(p, tr("PAD {n}").format(n=pad["name"]) + ("  " + tr("OPEN") if on else "  " + rx_fmt_time(left)),
                sx, sy + k * 3.2, 10, col.name(), True, "c", S(200))

    def _paint_fire(self, p, f, k) -> None:
        g = self.game
        sx, sy = self.w2s(f["x"], f["y"])
        p.setPen(Qt.PenStyle.NoPen)
        for q in range(7):
            a = q / 7 * 6.283
            p.setBrush(QColor("#6A6A6A"))
            p.drawEllipse(QPointF(sx + _rxm.cos(a) * k * 0.55, sy + _rxm.sin(a) * k * 0.55), k * 0.18, k * 0.18)
        if f["until"] > g.t:
            fl = 0.8 + 0.2 * _rxm.sin(g.t * 13)
            rg = QRadialGradient(QPointF(sx, sy), k * 2.2)
            rg.setColorAt(0, QColor(255, 200, 80, 140))
            rg.setColorAt(1, QColor(255, 120, 40, 0))
            p.setBrush(rg)
            p.drawEllipse(QPointF(sx, sy), k * 2.2, k * 2.2)
            p.setBrush(QColor("#FF8A2A"))
            p.drawEllipse(QPointF(sx, sy), k * 0.38 * fl, k * 0.45 * fl)
            p.setBrush(QColor("#FFE08A"))
            p.drawEllipse(QPointF(sx, sy + k * 0.05), k * 0.18 * fl, k * 0.22 * fl)
        else:
            p.setBrush(QColor("#4A3B30"))
            p.drawEllipse(QPointF(sx, sy), k * 0.3, k * 0.3)

    def _cone(self, x, y, face, cone, reach):
        """The lit area of a beam: rays that stop on walls and rocks (world points)."""
        pts = [(x, y)]
        a0 = face - _rxm.radians(cone / 2)
        steps = max(6, int(cone / 5))
        w = self.game.world
        for i in range(steps + 1):
            a = a0 + _rxm.radians(cone) * i / steps
            ex, ey = x + _rxm.cos(a) * reach, y + _rxm.sin(a) * reach
            t = w.ray(x + _rxm.cos(a) * 0.5, y + _rxm.sin(a) * 0.5, ex, ey)
            pts.append((x + (ex - x) * t, y + (ey - y) * t))
        return pts

    def _paint_night(self, p, W, H, n) -> None:
        """Night is dark: you see a few metres around you, what your light hits, fires, pads, muzzle flashes, and
        everyone carrying a light."""
        g = self.game
        me = g.me
        sw, sh = max(1, W // 4), max(1, H // 4)
        if getattr(self, "_night_img", None) is None or self._night_img.width() != sw or self._night_img.height() != sh:
            self._night_img = QImage(sw, sh, QImage.Format.Format_ARGB32_Premultiplied)
        img = self._night_img
        img.fill(QColor(3, 5, 12, int(246 * n)))
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        q.setPen(Qt.PenStyle.NoPen)
        k = self.ppm() / 4
        lights = [(me.x, me.y, 6.5 * me.sight_bonus(), 0.62)]
        for f in g.world.fires:
            if f["until"] > g.t:
                lights.append((f["x"], f["y"], 10.0, 1.0))
        for pad in g.world.pads:
            if g.world.pad_open(pad, g.t)[0]:
                lights.append((pad["x"], pad["y"], 8.0, 0.9))
        for fl in g.flashes:
            lights.append((fl[0], fl[1], 4.0 if fl[3] else 9.0, 0.9))
        for bm in g.booms:
            if bm[2] < 0.5:
                lights.append((bm[0], bm[1], 16.0, 1.0 - bm[2] * 2))
        x0, y0 = self.s2w(-S(200), -S(200))
        x1, y1 = self.s2w(W + S(200), H + S(200))
        for lx, ly, lr, la in lights:
            if not (x0 - lr < lx < x1 + lr and y0 - lr < ly < y1 + lr):
                continue
            sx, sy = self.w2s(lx, ly)
            rg = QRadialGradient(QPointF(sx / 4, sy / 4), lr * k)
            rg.setColorAt(0, QColor(0, 0, 0, int(255 * la)))
            rg.setColorAt(0.6, QColor(0, 0, 0, int(150 * la)))
            rg.setColorAt(1, QColor(0, 0, 0, 0))
            q.setBrush(rg)
            q.drawEllipse(QPointF(sx / 4, sy / 4), lr * k, lr * k)
        # beams: yours, and the bots' you can see
        beams = []
        if me.lit():
            beams.append(me)
        beams += [bt for bt in g.bots if bt.alive and bt.lit() and bt.dropping <= 0 and not getattr(bt, "in_plane", False)
                  and x0 - 30 < bt.x < x1 + 30 and y0 - 30 < bt.y < y1 + 30
                  and (bt.inside is None or bt.inside == me.inside)][:4]
        for a in beams:
            cone, reach = a.light()
            pts = self._cone(a.x, a.y, a.face, cone, reach)
            poly = QPolygonF([QPointF(*[c / 4 for c in self.w2s(px_, py_)]) for px_, py_ in pts])
            sx, sy = self.w2s(a.x, a.y)
            rg = QRadialGradient(QPointF(sx / 4, sy / 4), reach * k)
            rg.setColorAt(0, QColor(0, 0, 0, 250))
            rg.setColorAt(0.55, QColor(0, 0, 0, 200))
            rg.setColorAt(1, QColor(0, 0, 0, 0))
            q.setBrush(rg)
            q.drawPolygon(poly)
        q.end()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, W, H), img)
        # a warm glow inside the beams
        p.setPen(Qt.PenStyle.NoPen)
        for a in beams:
            cone, reach = a.light()
            pts = self._cone(a.x, a.y, a.face, cone, reach * 0.9)
            poly = QPolygonF([QPointF(*self.w2s(px_, py_)) for px_, py_ in pts])
            sx, sy = self.w2s(a.x, a.y)
            rg = QRadialGradient(QPointF(sx, sy), reach * self.ppm())
            rg.setColorAt(0, QColor(255, 236, 190, int(60 * n)))
            rg.setColorAt(1, QColor(255, 236, 190, 0))
            p.setBrush(rg)
            p.drawPolygon(poly)

    # HUD
    def _paint_hud(self, p, W, H) -> None:
        g = self.game
        me = g.me
        k = self.ppm()
        # ? and ! over the bots
        for bt in g.bots:
            if bt.fade < 0.3 or not bt.alive:
                continue
            sx, sy = self.w2s(bt.x, bt.y)
            sy -= k * 1.3
            if bt.state == "fight" and bt.seen_t < 2.5 and bt.target is me:
                if int(g.t * 6) % 2 == 0:
                    rx_text(p, "!", sx, sy - S(20), 20, "#FF4A4A", True, "c", S(30))
            elif bt.sus > 0.03 and bt.state != "fight":
                r = QRectF(sx - S(8), sy - S(20), S(16), S(20))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 140))
                p.drawRoundedRect(r, S(3), S(3))
                p.save()
                p.setClipRect(QRectF(r.left(), r.bottom() - r.height() * bt.sus, r.width(), r.height() * bt.sus))
                p.setBrush(QColor(RX_ACC) if bt.sus < 0.7 else QColor("#FF7A3A"))
                p.drawRoundedRect(r, S(3), S(3))
                p.restore()
                rx_text(p, "?", sx, sy - S(20), 12, "#FFFFFF", True, "c", S(20), S(20))
        # where hits came from: red marks around you
        sx0, sy0 = self.w2s(me.x, me.y)
        for ang, t0 in self.hurt_dirs:
            a = max(0.0, 1.0 - (g.t - t0) / 1.6)
            p.setPen(QPen(QColor(255, 60, 50, int(230 * a)), S(5), cap=Qt.PenCapStyle.FlatCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rr_ = S(70)
            p.drawArc(QRectF(sx0 - rr_, sy0 - rr_, 2 * rr_, 2 * rr_), int(-_rxm.degrees(ang) * 16 - 18 * 16), 36 * 16)
        if not self.inv_open and not self.map_open:
            self._paint_prompt(p, W, H)
        self._paint_compass(p, W, H)
        # events (top left), newest at the bottom
        y = S(14)
        for text, col, t in g.events[-5:]:
            a = min(1.0, (4.0 - (g.t - t)) / 0.6)
            p.setOpacity(max(0.0, a))
            fw = QFontMetrics(font(10.5, QFont.Weight.Bold)).horizontalAdvance(text) + S(26)
            r = QRectF(S(14), y, fw, S(24))
            rx_panel(p, r, 0.7)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawRect(QRectF(r.left(), r.top(), S(3), r.height()))
            rx_text(p, text, S(26), y + S(1), 10.5, col, True, "l", fw)
            p.setOpacity(1.0)
            y += S(28)
        self._paint_vitals(p, W, H)
        # bottom-centre: hotbar and the safe pocket
        sz, gap = S(56), S(6)
        bx = W / 2 - (RX_HOT * sz + (RX_HOT - 1) * gap + S(10) + sz) / 2
        for i in range(RX_HOT):
            rr_ = QRectF(bx + i * (sz + gap), H - sz - S(16), sz, sz)
            rx_slot(p, rr_, me.hot[i], i == me.sel, str(i + 1))
        pr_ = QRectF(bx + RX_HOT * (sz + gap) + S(10), H - sz - S(16), sz, sz)
        rx_pocket_slot(p, pr_, me.pocket, me.pocket_locked, False)
        if me.pocket is not None and not me.pocket_locked:
            rx_label(p, tr("not locked"), pr_.center().x(), pr_.top() - S(16), "#FF8A8A", 7.5, "c", S(90))
        st = me.hot[me.sel]
        if st is not None:
            it = rx_item(st[0])
            rx_text(p, tr(it["name"]), W / 2, H - sz - S(40), 10.5, rx_tier_col(it["tier"]).name(), True, "c", S(300))
        self._paint_weapon(p, W, H)
        # top-right: minimap (only with a map) and the pads
        y = S(12)
        hm = self.has_map()
        if hm:
            self._paint_minimap(p, QRectF(W - S(194), S(12), S(180), S(180)))
            y = S(198)
        else:
            r = QRectF(W - S(194), y, S(180), S(40))
            rx_panel(p, r, 0.7)
            rx_label(p, tr("no map"), r.left() + S(10), r.top() + S(3), "#8B95A8", 8)
            rx_text(p, tr("Buy or find a Trail Map"), r.left() + S(10), r.top() + S(18), 9, RX_DIM, False, "l", S(170))
            y += S(46)
        for pad in g.world.pads:
            on, lft = g.world.pad_open(pad, g.t)
            rr_ = QRectF(W - S(194), y, S(180), S(22))
            rx_panel(p, rr_, 0.7)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#4ADE80") if on else QColor("#5A6270"))
            p.drawRect(QRectF(rr_.left(), rr_.top(), S(3), rr_.height()))
            label = tr("PAD {n}").format(n=pad["name"]) + " · " + {"A": tr("bottom left"), "B": tr("bottom right"),
                                                                    "C": tr("bottom")}.get(pad["name"], "")
            rx_text(p, label, rr_.left() + S(10), y + S(1), 9, "#C9D1DE", True, "l", S(120))
            right = (tr("OPEN") if on else rx_fmt_time(lft))
            if hm:
                right += "  " + f"{int(_rxm.hypot(pad['x'] - me.x, pad['y'] - me.y))} m"
            rx_text(p, right, rr_.right() - S(8), y + S(1), 9, "#4ADE80" if on else "#8B95A8", True, "r", S(110))
            y += S(25)
        # crosshair (stops at walls and rocks: you can't shoot through them)
        if not self.inv_open and not self.map_open and self.phase == "raid":
            self._paint_cross(p)

    def _paint_prompt(self, p, W, H) -> None:
        g, me = self.game, self.game.me
        hint = ""
        pad = g.pad_near(me.x, me.y)
        if self.searching is not None:
            c, t = self.searching
            tot = c["search"] * me.fx.get("search", 1.0)
            hint = tr("Searching…")
            sx, sy = self.w2s(me.x, me.y)
            p.setPen(QPen(QColor(RX_ACC), S(3.5), cap=Qt.PenCapStyle.FlatCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(sx - S(24), sy - S(24), S(48), S(48)), 90 * 16, -int(360 * 16 * t / tot))
        elif pad is not None:
            on, left = g.world.pad_open(pad, g.t)
            if on:
                hint = tr("Hold E to extract  {s}").format(s=f"{max(0.0, 12 - g.pad_hold):.1f} s") if g.pad_hold > 0 else \
                    tr("Hold E for 12 s to extract (bots will hear it)")
            else:
                hint = tr("Pad closed: opens in {t}").format(t=rx_fmt_time(left))
        else:
            f = g.fire_near(me.x, me.y)
            c = g.cont_near(me.x, me.y)
            if f is not None:
                hint = tr("E  Light the fire (firewood or 30 R$)") if f["until"] <= g.t else \
                    tr("Fire: {s} s of warmth left").format(s=int(f["until"] - g.t))
            elif c is not None:
                names = {"crate": tr("crate"), "cabinet": tr("cabinet"), "bag": tr("bag"), "vault": tr("vault"),
                         "body": c.get("name", tr("body")), "drop": tr("dropped items"), "ammo_box": tr("ammo crate"),
                         "med_box": tr("med crate"), "case": tr("case"),
                         "ground": tr(rx_item(c["items"][0][0])["name"]) if c["items"] else tr("item")}
                hint = (tr("E  Open {c}") if c["open"] else tr("E  Search {c}")).format(c=names.get(c["kind"], tr("crate")))
                if c["kind"] == "ground" and not c["open"]:
                    hint = tr("E  Pick up {c}").format(c=names["ground"])
            elif g.fishing is not None:
                hint = tr("A bite! Click!") if g.fishing["state"] == "bite" else tr("Waiting for a bite… (moving cancels)")
            else:
                st = me.hot[me.sel]
                if st is not None and rx_item(st[0])["kind"] == "rod" and g.world.water_near(me.x, me.y):
                    hint = tr("Click to cast")
        if hint:
            fw = max(S(200), QFontMetrics(font(11, QFont.Weight.Bold)).horizontalAdvance(hint) + S(36))
            r = QRectF(W / 2 - fw / 2, H * 0.64, fw, S(30))
            rx_panel(p, r, 0.82)
            rx_text(p, hint, W / 2, r.top() + S(3), 11, "#FFFFFF", True, "c", fw)
        if g.fishing is not None and g.fishing["state"] == "bite" and int(g.t * 8) % 2 == 0:
            rx_text(p, "!", W / 2, H / 2 - S(90), 40, "#4DA3FF", True, "c", S(60))
        if me.using is not None:
            st, lft, tot = me.using
            rx_bar(p, QRectF(W / 2 - S(80), H * 0.64 + S(36), S(160), S(4)), 1 - lft / tot, "#4ADE80")

    def _paint_compass(self, p, W, H) -> None:
        g, me = self.game, self.game.me
        cw, ch = S(440), S(26)
        r = QRectF(W / 2 - cw / 2, S(12), cw, ch)
        rx_panel(p, r, 0.7)
        head = (_rxm.degrees(me.face) + 90) % 360           # 0 = north (up the mountain)
        span = 150.0
        p.save()
        p.setClipRect(r)
        for d in range(0, 360, 15):
            off = ((d - head + 540) % 360) - 180
            if abs(off) > span / 2:
                continue
            x = r.center().x() + off / span * cw
            big = d % 45 == 0
            p.setPen(QPen(QColor(255, 255, 255, 140 if big else 60), 1))
            p.drawLine(QPointF(x, r.bottom() - (S(8) if big else S(4))), QPointF(x, r.bottom() - 1))
            if big:
                lab = {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}[d]
                rx_text(p, lab, x, r.top() + S(1), 9 if len(lab) == 1 else 8, RX_ACC if d == 0 else RX_TXT, True, "c", S(30), S(16))
        if self.has_map():
            for pad in g.world.pads:
                b = (_rxm.degrees(_rxm.atan2(pad["y"] - me.y, pad["x"] - me.x)) + 90) % 360
                off = ((b - head + 540) % 360) - 180
                if abs(off) <= span / 2:
                    x = r.center().x() + off / span * cw
                    on = g.world.pad_open(pad, g.t)[0]
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#4ADE80") if on else QColor("#8B95A8"))
                    p.drawPolygon(QPolygonF([QPointF(x, r.bottom() - S(2)), QPointF(x - S(4), r.bottom() - S(9)),
                                             QPointF(x + S(4), r.bottom() - S(9))]))
                    rx_text(p, pad["name"], x, r.bottom() - S(24), 7.5, "#4ADE80" if on else "#8B95A8", True, "c", S(20), S(14))
        p.restore()
        p.setPen(QPen(QColor(RX_ACC), S(1.5)))
        p.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.top() + S(5)))
        # biome, clock, light and the storm under it
        b = rx_biome_at(me.y)
        tod = g.tod()
        if tod < RX_DAY:
            light = tr("night in {t}").format(t=rx_fmt_time(RX_DAY - tod))
        else:
            light = tr("dawn in {t}").format(t=rx_fmt_time(RX_DAY + RX_NIGHT - tod))
        sy = g.storm_y()
        if sy < 0:
            st_txt, st_col = tr("storm forms in {t}").format(t=rx_fmt_time(RX_STORM_START - g.t)), "#8B95A8"
        elif g.in_storm(me.y):
            st_txt, st_col = tr("IN THE STORM: GO DOWN"), "#7FD4FF"
        else:
            gap = me.y - sy
            st_txt = tr("storm {m} m above you").format(m=int(gap))
            st_col = "#FF7A6A" if gap < 60 else RX_ACC if gap < 160 else "#8B95A8"
        y = r.bottom() + S(4)
        rx_label(p, tr(RX_BIOMES[b]["name"]), r.left(), y, RX_BIOMES[b]["col"], 8, "l", S(160))
        rx_text(p, rx_fmt_time(g.t), r.center().x(), y - S(2), 11, "#FFFFFF", True, "c", S(80))
        rx_text(p, light, r.center().x() - S(46), y - S(1), 8.5, "#9FB2D0" if g.night() > 0.5 else "#E0C888", False, "r", S(120))
        rx_text(p, st_txt, r.right(), y - S(1), 8.5, st_col, True, "r", S(170))
        if g.in_storm(me.y) and int(g.t * 3) % 2 == 0:
            rx_text(p, tr("THE STORM IS ON YOU: HEAD DOWN THE MOUNTAIN"), W / 2, S(66), 13, "#FFFFFF", True, "c", S(600))

    def _paint_vitals(self, p, W, H) -> None:
        me = self.game.me
        r = QRectF(S(14), H - S(104), S(270), S(90))
        rx_panel(p, r, 0.74)
        x, w = r.left() + S(12), r.width() - S(24)
        rx_label(p, tr("health"), x, r.top() + S(5), RX_DIM, 7.5)
        hc = "#E25555" if me.hp > 30 else "#FF3B3B"
        rx_text(p, f"{int(_rxm.ceil(me.hp))}", r.right() - S(12), r.top() + S(1), 13, "#FFFFFF", True, "r", S(60))
        rx_bar(p, QRectF(x, r.top() + S(24), w, S(9)), me.hp / 100, hc, ticks=10)
        if me.shield > 0:
            rx_bar(p, QRectF(x, r.top() + S(35), w, S(3)), me.shield / 100, "#4DA3FF", QColor(0, 0, 0, 0))
        wcol = "#FFA726" if me.warm > 40 else "#7FD4FF"
        rx_label(p, tr("warmth"), x, r.top() + S(42), RX_DIM, 7.5)
        status = []
        if me.wet > 0:
            status.append(tr("WET"))
        if me.inside is not None:
            status.append(tr("INSIDE"))
        if self.crouch:
            status.append(tr("CROUCHED"))
        if me.lit():
            status.append(tr("LIGHT ON"))
        rx_label(p, "  ".join(status), r.right() - S(12), r.top() + S(42), "#7FD4FF", 7.5, "r", S(200))
        rx_bar(p, QRectF(x, r.top() + S(60), w, S(6)), me.warm / me.warm_max, wcol)
        rx_bar(p, QRectF(x, r.top() + S(72), w, S(3)), me.stam / 100, "#C9B26A")

    def _paint_weapon(self, p, W, H) -> None:
        me = self.game.me
        r = QRectF(W - S(234), H - S(88), S(220), S(74))
        st = me.hot[me.sel]
        if st is None:
            return
        it = rx_item(st[0])
        kind = it["kind"]
        if kind not in ("gun", "throw", "light"):
            return
        rx_panel(p, r, 0.74)
        rx_text(p, tr(it["name"]).upper(), r.left() + S(12), r.top() + S(4), 9.5, rx_tier_col(it["tier"]).name(), True, "l", S(200))
        if kind == "gun":
            col = "#FF5A5F" if st[2] <= rx_mag(st) * 0.25 else "#FFFFFF"
            rx_text(p, f"{st[2]}", r.left() + S(12), r.top() + S(22), 24, col, True, "l", S(90), S(40))
            rx_text(p, f"/ {me.count('ammo')}", r.left() + S(76), r.top() + S(36), 11, "#8B95A8", True, "l", S(100))
            rx_label(p, tr("auto") if it["auto"] else tr("semi"), r.right() - S(12), r.top() + S(6), RX_DIM, 7.5, "r", S(60))
            for i, m in enumerate(rx_mods(st)):
                q = QRectF(r.right() - S(12) - (i + 1) * S(30), r.bottom() - S(30), S(26), S(22))
                p.setPen(QPen(rx_tier_col(rx_item(m)["tier"]), 1))
                p.setBrush(QColor(20, 24, 30, 220))
                p.drawRect(q)
                rx_item_icon(p, m, q.adjusted(S(2), S(1), -S(2), -S(1)))
            if me.reload > 0:
                rx_label(p, tr("reloading"), r.right() - S(12), r.top() + S(22), RX_ACC, 8, "r", S(100))
            if me.light() is not None:
                rx_label(p, tr("light on · F") if me.light_on else tr("light · F"), r.left() + S(12), r.bottom() - S(15),
                         "#FFE08A" if me.light_on else RX_DIM, 7, "l", S(120))
        elif kind == "throw":
            rx_text(p, f"×{st[1]}", r.left() + S(12), r.top() + S(22), 22, "#FFFFFF", True, "l", S(80), S(38))
            rx_text(p, tr("Click to throw at the crosshair (20 m max)"), r.left() + S(64), r.top() + S(34), 8.5, RX_DIM, False,
                    "l", S(150))
        else:
            rx_text(p, tr("ON") if me.light_on else tr("OFF"), r.left() + S(12), r.top() + S(22), 20, "#FFE08A" if me.light_on else "#8B95A8",
                    True, "l", S(80), S(36))
            rx_text(p, tr("F or click: on / off. Bots see the beam."), r.left() + S(64), r.top() + S(32), 8.5, RX_DIM, False, "l", S(150))

    def _paint_cross(self, p) -> None:
        g = self.game
        me = g.me
        mx, my = self.mouse.x(), self.mouse.y()
        gun = me.gun()
        wx, wy = self.s2w(mx, my)
        blocked = None
        st = me.hot[me.sel]
        if gun is not None:
            it = rx_item(gun[0])
            d = _rxm.hypot(wx - me.x, wy - me.y)
            rng = it["range"]
            if d > 0.01:
                ex, ey = me.x + (wx - me.x) / d * min(d, rng), me.y + (wy - me.y) / d * min(d, rng)
                t = g.world.ray(me.x, me.y, ex, ey)
                if t < 0.999:
                    blocked = self.w2s(me.x + (ex - me.x) * t, me.y + (ey - me.y) * t)
                elif d > rng:
                    blocked = self.w2s(ex, ey)
            spread = g.spread_of(me, gun, self.rmb)
            rad = max(S(5), _rxm.tan(_rxm.radians(spread / 2)) * min(d, rng) * self.ppm())
            if "m_laser" in rx_mods(gun):                     # the laser runs right to your crosshair
                self._laser(p, me.x, me.y, me.face, rng, 1.0, (me.x + (wx - me.x) * min(1.0, rng / max(d, 0.01)),
                                                               me.y + (wy - me.y) * min(1.0, rng / max(d, 0.01))))
        else:
            rad = S(5)
            if st is not None and rx_item(st[0])["kind"] == "throw":
                d = _rxm.hypot(wx - me.x, wy - me.y)
                reach = rx_item("frag")["throw"]
                if d > reach:
                    blocked = self.w2s(me.x + (wx - me.x) / d * reach, me.y + (wy - me.y) / d * reach)
                p.setPen(QPen(QColor(255, 255, 255, 70), S(1), Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                cx, cy = (blocked if blocked is not None else (mx, my))
                p.drawEllipse(QPointF(cx, cy), rx_item("frag")["radius"] * self.ppm(), rx_item("frag")["radius"] * self.ppm())
        col = QColor(RX_ACC)
        if blocked is not None:
            bx, by = blocked
            p.setPen(QPen(QColor(255, 90, 95, 110), S(1.2), Qt.PenStyle.DashLine))
            p.drawLine(QPointF(bx, by), QPointF(mx, my))
            p.setPen(QPen(QColor("#FF5A5F"), S(2.2)))
            s_ = S(6)
            p.drawLine(QPointF(bx - s_, by - s_), QPointF(bx + s_, by + s_))
            p.drawLine(QPointF(bx + s_, by - s_), QPointF(bx - s_, by + s_))
            col = QColor(255, 255, 255, 90)
        # four ticks that open with your spread, and a dot
        p.setPen(QPen(QColor(0, 0, 0, 140), S(3.2)))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p.drawLine(QPointF(mx + dx * (rad + S(2)), my + dy * (rad + S(2))), QPointF(mx + dx * (rad + S(9)), my + dy * (rad + S(9))))
        p.setPen(QPen(col, S(1.6)))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p.drawLine(QPointF(mx + dx * (rad + S(2)), my + dy * (rad + S(2))), QPointF(mx + dx * (rad + S(9)), my + dy * (rad + S(9))))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(mx, my), S(1.6), S(1.6))
        if me.reload > 0 and gun is not None:
            p.setPen(QPen(QColor(RX_ACC), S(2.5)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            tot = rx_item(gun[0])["reload"] * me.fx.get("reload", 1.0) * rx_gun_fx(gun, "reload")
            p.drawArc(QRectF(mx - rad - S(13), my - rad - S(13), 2 * rad + S(26), 2 * rad + S(26)), 90 * 16,
                      -int(360 * 16 * (1 - me.reload / tot)))

    def _paint_minimap(self, p, r: QRectF) -> None:
        g = self.game
        me = g.me
        rx_panel(p, r, 0.85)
        inner = r.adjusted(S(4), S(4), -S(4), -S(4))
        span = 130.0                    # metres shown
        sc = inner.width() / span
        p.save()
        p.setClipRect(inner)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        ox, oy = inner.center().x() - me.x * sc, inner.center().y() - me.y * sc
        mp = self.map_img.pixmap()
        if mp is not None:
            p.drawPixmap(QRectF(ox, oy, RX_W * sc, RX_H * sc), mp, QRectF(0, 0, mp.width(), mp.height()))
        else:
            p.drawPixmap(QRectF(ox, oy, RX_W * sc, RX_H * sc), self.over_pm, QRectF(0, 0, RX_GW, RX_GH))
        self._paint_fog(p, ox, oy, sc, inner)
        self._paint_storm_map(p, ox, oy, sc, inner)
        for pad in g.world.pads:
            on = g.world.pad_open(pad, g.t)[0]
            px_, py_ = ox + pad["x"] * sc, oy + pad["y"] * sc
            px_ = max(inner.left() + S(5), min(inner.right() - S(5), px_))
            py_ = max(inner.top() + S(5), min(inner.bottom() - S(5), py_))
            p.setPen(QPen(QColor("#4ADE80") if on else QColor("#8B95A8"), S(1.6)))
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawRect(QRectF(px_ - S(4), py_ - S(4), S(8), S(8)))
        if me.fx.get("sense"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FFC94A"))
            for c in g.world.cont:
                if not c["open"] and (c["x"] - me.x) ** 2 + (c["y"] - me.y) ** 2 < 625:
                    p.drawEllipse(QPointF(ox + c["x"] * sc, oy + c["y"] * sc), S(2), S(2))
        cx, cy = inner.center().x(), inner.center().y()
        p.setPen(QPen(QColor(0, 0, 0, 160), 1))
        p.setBrush(QColor("#E9F6FF"))
        p.drawPolygon(QPolygonF([QPointF(cx + _rxm.cos(me.face) * S(7), cy + _rxm.sin(me.face) * S(7)),
                                 QPointF(cx + _rxm.cos(me.face + 2.5) * S(5), cy + _rxm.sin(me.face + 2.5) * S(5)),
                                 QPointF(cx + _rxm.cos(me.face - 2.5) * S(5), cy + _rxm.sin(me.face - 2.5) * S(5))]))
        p.restore()
        rx_label(p, "N", inner.center().x(), inner.top() - S(2), RX_ACC, 8, "c", S(20))

    def _fog_img(self) -> QImage:
        g = self.game
        W5, H5 = RX_GW // 5 + 1, RX_GH // 5 + 1
        now = time.perf_counter()
        if getattr(self, "_fog", None) is None or now - self._fog_t > 0.5:
            img = QImage(W5, H5, QImage.Format.Format_ARGB32)
            img.fill(QColor(8, 10, 14, 150))
            dark = QColor(8, 10, 14, 150).rgba()
            clear = QColor(0, 0, 0, 0).rgba()
            rv = g.reveal
            for j in range(H5):
                row = j * W5
                for i in range(W5):
                    img.setPixel(i, j, clear if rv[row + i] else dark)
            self._fog = img
            self._fog_t = now
        return self._fog

    def _paint_fog(self, p, ox, oy, sc, clip: QRectF) -> None:
        """Fog of war: what you have not walked near stays dark on the map (soft edges)."""
        img = self._fog_img()
        p.save()
        p.setClipRect(clip)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(ox, oy, img.width() * 10.0 * sc, img.height() * 10.0 * sc), img)
        p.restore()

    def _paint_storm_map(self, p, ox, oy, sc, clip) -> None:
        sy = self.game.storm_y()
        if sy <= 0:
            return
        p.save()
        p.setClipRect(clip)
        r = QRectF(ox, oy, RX_W * sc, sy * sc)
        p.fillRect(r, QColor(200, 225, 245, 150))
        p.setPen(QPen(QColor("#7FD4FF"), S(2)))
        p.drawLine(QPointF(ox, oy + sy * sc), QPointF(ox + RX_W * sc, oy + sy * sc))
        p.restore()

    def _paint_inv(self, p, W, H) -> None:
        g = self.game
        me = g.me
        p.fillRect(self.rect(), QColor(5, 7, 10, 120))
        r = self._panel_rect()
        rx_panel(p, r, 0.94, S(16))
        rx_text(p, tr("BACKPACK"), r.left() + S(20), r.top() + S(14), 14, "#FFC94A", True)
        rx_text(p, tr("Drag to move · right click: quick move · drag outside to drop · the raid keeps going"),
                r.left() + S(20), r.bottom() - S(30), 10, "#8B95A8", False, "l", int(r.width() - S(40)))
        slots = self._inv_slots()
        labels = {"body": tr("Body"), "head": tr("Head"), "cloak": tr("Cloak"), "feet": tr("Feet")}
        x0 = slots[0][0].left()
        rx_text(p, tr("WEARING"), x0, slots[0][0].top() - S(18), 9.5, "#8B95A8", True)
        rx_text(p, tr("HOTBAR (1 2 3)"), x0, slots[4][0].top() - S(18), 9.5, "#8B95A8", True)
        rx_text(p, tr("BAG"), slots[7][0].left(), slots[7][0].top() - S(18), 9.5, "#8B95A8", True)
        ms = [q for q, ref in slots if ref[0] == "mod"]
        gun = self._mod_gun()
        bagb = [q for q, ref in slots if ref == ("inv", RX_INV - 1)][0]
        if ms:
            rx_text(p, tr("ATTACHMENTS · {g}").format(g=tr(rx_item(gun[0])["name"]).upper()), ms[0].left(), ms[0].top() - S(18), 9.5,
                    RX_ACC, True, "l", S(300))
            rx_text(p, tr("drag one on or off"), ms[-1].right() + S(10), ms[0].top() + S(20), 9, RX_DIM, False, "l", S(120))
        else:
            rx_text(p, tr("Hold a gun (1 2 3) to see its attachments"), bagb.left() - 2 * (bagb.width() + S(8)),
                    bagb.bottom() + S(30), 9.5, RX_DIM, False, "l", S(260))
        if self.cont_open is not None:
            c = self.cont_open
            nm = c.get("name") or {"crate": tr("Crate"), "cabinet": tr("Cabinet"), "bag": tr("Bag"), "vault": tr("Vault"),
                                   "drop": tr("On the ground"), "body": tr("Body"), "ammo_box": tr("Ammo crate"),
                                   "med_box": tr("Med crate"), "case": tr("Case"), "ground": tr("On the ground")}.get(c["kind"], tr("Crate"))
            cs = [s for s in slots if s[1][0] == "cont"]
            rx_text(p, nm.upper(), cs[0][0].left(), cs[0][0].top() - S(18), 9.5, "#FFC94A", True)
        hover = self._inv_hit(self.mouse)
        for rr_, ref in slots:
            st = self._get(ref)
            if self.drag == ref:
                st = None
            if ref[0] == "pocket":
                rx_pocket_slot(p, rr_, st, me.pocket_locked, ref == hover)
                continue
            rx_slot(p, rr_, st, ref == hover, labels.get(ref[1], "") if ref[0] == "gear" else "")
        pr = [q for q, ref in slots if ref[0] == "pocket"][0]
        rx_text(p, tr("SAFE POCKET"), pr.left(), pr.top() - S(21), 9.5, "#FFC94A", True)
        lr = self._lock_rect()
        if me.pocket_locked:
            rx_text(p, tr("LOCKED: kept even if you die"), lr.left(), lr.top() + S(4), 10.5, "#FFC94A", True, "l", S(260))
            rx_text(p, tr("It can't be moved, used or swapped now."), lr.left(), lr.top() + S(24), 9.5, "#C9D1DE", False, "l", S(260))
        else:
            armed = getattr(self, "_lock_armed", 0) > time.perf_counter()
            p.setPen(QPen(QColor("#FFC94A"), S(1.5)))
            p.setBrush(QColor(255, 201, 74, 90 if armed else 30))
            p.drawRoundedRect(lr, S(10), S(10))
            rx_text(p, tr("CLICK AGAIN TO LOCK") if armed else tr("LOCK IT IN"), lr.center().x(), lr.top() + S(4), 11, "#FFC94A",
                    True, "c", int(lr.width()))
            rx_text(p, tr("not locked: lost if you die"), lr.center().x(), lr.top() + S(24), 9, "#FF8A8A", False, "c",
                    int(lr.width()))
        # stats
        y = pr.bottom() + S(14)
        rx_text(p, tr("Protection {p}%   Insulation {i}   Speed ×{s}").format(
            p=int(me.prot() * 100), i=int(me.ins()), s=f"{me.speed_mult():.2f}"), x0, y, 10.5, "#C9D1DE", False, "l", S(400))
        val = sum(rx_value(s) for s in me.all_stacks())
        rx_text(p, tr("Carrying {v} R$").format(v=f"{val:,}"), x0, y + S(20), 11, "#7CE08A", True, "l", S(300))
        if hover is not None and self._get(hover) is not None and self.drag is None:
            self._paint_tip(p, self._get(hover))
        if self.drag is not None:
            st = self._get(self.drag)
            if st is not None:
                rr_ = QRectF(self.mouse.x() - S(29), self.mouse.y() - S(29), S(58), S(58))
                p.setOpacity(0.85)
                rx_slot(p, rr_, st, True)
                p.setOpacity(1.0)

    def _paint_tip(self, p, st) -> None:
        it = rx_item(st[0])
        lines = [rx_tier_name(it["tier"])]
        k = it["kind"]
        if k == "gun":
            lines.append(tr("{d} dmg · {r} rpm · range {g} m").format(d=it["dmg"] * it["pellets"], r=it["rpm"], g=it["range"]))
            lines.append(tr("Spread {s}° · recoil {c}").format(s=it["spread"], c=it["recoil"]))
        elif k in ("body", "head"):
            lines.append(tr("Protection {p}% · insulation {i}").format(p=it.get("prot", 0), i=it.get("ins", 0)))
            if it.get("spd", 1.0) < 1.0:
                lines.append(tr("Speed ×{s}").format(s=it["spd"]))
            if it.get("sight"):
                lines.append(tr("See {s}% further in weather").format(s=it["sight"]))
        elif k == "cloak":
            lines.append(tr("Much harder to spot on matching ground"))
        elif k == "feet":
            lines += rx_boot_lines(it)
        elif k in ("heal", "shield", "warm"):
            lines.append(tr("+{a} · {u} s to use").format(a=it["amount"], u=it["use"]))
        elif k == "rod":
            lines.append(tr("Stand next to water and click to cast"))
        elif k == "wood":
            lines.append(tr("Lights a campfire"))
        lines.append(tr("Sells for {v} R$").format(v=rx_value(st)))
        w = S(250)
        h = S(30) + S(18) * len(lines)
        x = min(self.width() - w - S(10), self.mouse.x() + S(16))
        y = min(self.height() - h - S(10), self.mouse.y() + S(16))
        rx_panel(p, QRectF(x, y, w, h), 0.96, S(10), rx_tier_col(it["tier"]).name())
        rx_text(p, tr(it["name"]), x + S(12), y + S(6), 12, rx_tier_col(it["tier"]).name(), True, "l", w)
        for i, ln in enumerate(lines):
            rx_text(p, ln, x + S(12), y + S(28) + i * S(18), 10, "#C9D1DE", False, "l", w - S(20))

    def _grid_ref(self, x, y) -> str:
        col = "ABCDEF"[max(0, min(5, int(x // 30)))]
        row = int((RX_H - y) // 30) + 1
        return f"{col}{row}"

    def _paint_map(self, p, W, H) -> None:
        g = self.game
        me = g.me
        p.fillRect(self.rect(), QColor(6, 8, 11, 236))
        mp = self.map_img.pixmap()
        src_pm = mp if mp is not None else self.over_pm
        src_r = QRectF(0, 0, src_pm.width(), src_pm.height())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # the whole mountain as a strip on the left
        top = S(56)
        sh = H - top - S(24)
        sc = sh / RX_H
        sw = RX_W * sc
        strip = QRectF(S(24), top, sw, sh)
        p.drawPixmap(strip, src_pm, src_r)
        self._paint_fog(p, strip.left(), strip.top(), sc, strip)
        self._paint_storm_map(p, strip.left(), strip.top(), sc, strip)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(strip)
        for b in range(RX_NB):
            y = strip.top() + rx_biome_top(b) * sc
            rx_label(p, tr(RX_BIOMES[b]["name"]), strip.right() + S(8), y + RX_BH * sc / 2 - S(8), RX_BIOMES[b]["col"], 7.5, "l", S(130))
            rx_text(p, "★" * RX_BIOMES[b]["danger"], strip.right() + S(8), y + RX_BH * sc / 2 + S(6), 7, "#FF8A6A", False, "l", S(80))
        span_h = getattr(self, "map_span", 300.0)
        big = QRectF(strip.right() + S(150), top, W - strip.right() - S(150) - S(250), H - top - S(24))
        cy = max(span_h / 2, min(RX_H - span_h / 2, me.y))
        # the window shown on the strip
        p.setPen(QPen(QColor(RX_ACC), S(1.5)))
        p.drawRect(QRectF(strip.left(), strip.top() + (cy - span_h / 2) * sc, sw, span_h * sc))
        sc2 = big.height() / span_h
        if RX_W * sc2 > big.width():
            sc2 = big.width() / RX_W
            span_h = big.height() / sc2
            cy = max(span_h / 2, min(RX_H - span_h / 2, me.y))
        ox = big.center().x() - RX_W / 2 * sc2
        oy = big.center().y() - cy * sc2
        p.save()
        p.setClipRect(big)
        p.fillRect(big, QColor("#15181F"))
        p.drawPixmap(QRectF(ox, oy, RX_W * sc2, RX_H * sc2), src_pm, src_r)
        self._paint_fog(p, ox, oy, sc2, big)
        self._paint_storm_map(p, ox, oy, sc2, big)
        # grid labels
        for i in range(7):
            x = ox + i * 30 * sc2
            if i < 6:
                rx_label(p, "ABCDEF"[i], x + 15 * sc2, big.top() + S(4), "#FFFFFF", 8, "c", S(20))
        yy = 0.0
        while yy <= RX_H:
            sy = oy + yy * sc2
            if big.top() + S(14) < sy < big.bottom() - S(4):
                rx_text(p, str(int((RX_H - yy) // 30)), big.left() + S(4), sy - S(14), 7.5, "#C9D1DE", True, "l", S(30))
            yy += 30.0
        # buildings: names of what is in them
        for bd in g.world.bld:
            bx, by = ox + (bd.x + bd.w / 2) * sc2, oy + (bd.y + bd.h / 2) * sc2
            if big.top() < by < big.bottom() and sc2 > 2.2:
                name = {"cabin": tr("Cabin"), "barn": tr("Barn"), "radar": tr("Radar station")}.get(bd.kind, "")
                rx_text(p, name, bx, by + bd.h / 2 * sc2 + S(1), 7.5, "#E4E8EE", True, "c", S(100))
        for pad in g.world.pads:
            on, lft = g.world.pad_open(pad, g.t)
            px_, py_ = ox + pad["x"] * sc2, oy + pad["y"] * sc2
            p.setPen(QPen(QColor("#4ADE80") if on else QColor("#C9D1DE"), S(2)))
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawEllipse(QPointF(px_, py_), S(9), S(9))
            p.drawLine(QPointF(px_ - S(5), py_), QPointF(px_ + S(5), py_))
            p.drawLine(QPointF(px_, py_ - S(5)), QPointF(px_, py_ + S(5)))
            rx_panel(p, QRectF(px_ + S(12), py_ - S(11), S(110), S(22)), 0.8)
            rx_text(p, tr("PAD {n}").format(n=pad["name"]) + "  " + (tr("OPEN") if on else rx_fmt_time(lft)), px_ + S(18),
                    py_ - S(10), 8.5, "#4ADE80" if on else "#FFFFFF", True, "l", S(110))
        # you, and which way you face
        mx_, my_ = ox + me.x * sc2, oy + me.y * sc2
        p.setPen(QPen(QColor(0, 0, 0, 180), S(1)))
        p.setBrush(QColor("#E9F6FF"))
        p.drawPolygon(QPolygonF([QPointF(mx_ + _rxm.cos(me.face) * S(11), my_ + _rxm.sin(me.face) * S(11)),
                                 QPointF(mx_ + _rxm.cos(me.face + 2.5) * S(7), my_ + _rxm.sin(me.face + 2.5) * S(7)),
                                 QPointF(mx_ + _rxm.cos(me.face - 2.5) * S(7), my_ + _rxm.sin(me.face - 2.5) * S(7))]))
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(big)
        # header and legend
        rx_label(p, tr("map"), S(24), S(16), RX_ACC, 12, "l", S(200))
        rx_text(p, tr("You are in {g} · {b}").format(g=self._grid_ref(me.x, me.y), b=tr(RX_BIOMES[rx_biome_at(me.y)]["name"])),
                S(100), S(14), 11, "#E4E8EE", True, "l", S(500))
        rx_text(p, tr("M to close · wheel to zoom"), W - S(24), S(16), 9.5, RX_DIM, False, "r", S(300))
        lg = QRectF(W - S(234), top, S(210), S(240))
        rx_panel(p, lg, 0.85)
        rx_label(p, tr("legend"), lg.left() + S(12), lg.top() + S(8), RX_DIM, 8)
        rows = [("#E9F6FF", tr("You")), ("#4ADE80", tr("Extraction pad, open")), ("#C9D1DE", tr("Extraction pad, closed")),
                ("#BFDDF2", tr("The storm")), ("#0C0E12", tr("Not explored yet")), ("#7B4136", tr("Building")),
                ("#2E4A27", tr("Trees")), ("#D6C4A0", tr("Track"))]
        for i, (c, t) in enumerate(rows):
            y = lg.top() + S(32) + i * S(24)
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.setBrush(QColor(c))
            p.drawRect(QRectF(lg.left() + S(12), y + S(3), S(14), S(12)))
            rx_text(p, t, lg.left() + S(34), y, 9.5, "#C9D1DE", False, "l", S(170))
        # scale bar
        L = 50 * sc2
        sb = QPointF(big.left() + S(16), big.bottom() - S(18))
        p.setPen(QPen(QColor("#FFFFFF"), S(2)))
        p.drawLine(sb, QPointF(sb.x() + L, sb.y()))
        p.drawLine(sb, QPointF(sb.x(), sb.y() - S(5)))
        p.drawLine(QPointF(sb.x() + L, sb.y()), QPointF(sb.x() + L, sb.y() - S(5)))
        rx_text(p, "50 m", sb.x() + L + S(6), sb.y() - S(10), 8.5, "#FFFFFF", True, "l", S(60))
        if mp is None:
            rx_text(p, tr("Drawing the detailed map…"), big.center().x(), big.bottom() - S(30), 10, RX_ACC, True, "c", S(300))

    def _end_btn(self) -> QRectF:
        return QRectF(self.width() / 2 - S(130), self.height() / 2 + S(150), S(260), S(46))

    def _paint_end(self, p, W, H) -> None:
        g = self.game
        p.fillRect(self.rect(), QColor(5, 7, 10, 200))
        ok = g.done == "extract"
        r = QRectF(W / 2 - S(300), H / 2 - S(200), S(600), S(410))
        rx_panel(p, r, 0.96, S(18), "#4ADE80" if ok else "#FF5A5F")
        title = tr("EXTRACTED") if ok else (tr("CAUGHT BY THE STORM") if g.done == "storm" else tr("KILLED IN ACTION"))
        rx_text(p, title, W / 2, r.top() + S(18), 26, "#4ADE80" if ok else "#FF5A5F", True, "c", S(560), S(44))
        sub = tr("{t} in the raid · {k} kills · {o} containers").format(t=rx_fmt_time(g.t), k=g.kills, o=g.opened)
        if not ok and g.me.killer:
            sub += " · " + tr("killed by {n}").format(n=g.me.killer)
        rx_text(p, sub, W / 2, r.top() + S(64), 11.5, "#C9D1DE", False, "c", S(560))
        y = r.top() + S(100)
        if ok:
            res = self.result
            if res is None:
                rx_text(p, tr("Checking your haul with the server…"), W / 2, y, 13, "#FFC94A", True, "c", S(560))
            else:
                for line, col in res:
                    rx_text(p, line, W / 2, y, 13, col, True, "c", S(560))
                    y += S(26)
            y += S(10)
            stacks = g.haul()
            for i, st in enumerate(stacks[:12]):
                rr_ = QRectF(r.left() + S(36) + (i % 6) * S(90), y + (i // 6) * S(70), S(80), S(62))
                rx_slot(p, rr_, st)
        else:
            rx_text(p, tr("Everything you carried is lost."), W / 2, y, 14, "#FF8A8A", True, "c", S(560))
            if self.result:
                for line, col in self.result:
                    y += S(28)
                    rx_text(p, line, W / 2, y, 12, col, False, "c", S(560))
        b = self._end_btn()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFC94A"))
        p.drawRoundedRect(b, S(23), S(23))
        rx_text(p, tr("Back to the stash"), b.center().x(), b.top() + S(10), 14, "#0B0E14", True, "c", S(250))
