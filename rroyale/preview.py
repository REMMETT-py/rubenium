"""A card in action: a tiny looping battle (the real rules) on a corner of its arena, against still training
dummies that can't hit back. Mythics use their ability in it."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import art
from .cards import CARDS
from .sim import BUILDING, RUB_MAX, TROOP, Match

VIEW = (3.5, 16.5, 15.5, 28.5)          # x0, y0, x1, y1 in tiles: our half, below the river


class CardPreview(QWidget):
    def __init__(self, cid: str, w: int, h: int, label_fn=None) -> None:
        super().__init__()
        self.cid = cid
        self.setFixedSize(w, h)
        self.label_fn = label_fn or (lambda s: s)
        self.m = None
        self.fx = []
        self.t = 0.0
        self.age = 0
        self.floor = None
        self.flash = {}
        self._tm = QTimer(self)
        self._tm.setInterval(50)
        self._tm.timeout.connect(self._tick)
        self.note = ""
        self._reset()

    def showEvent(self, _e) -> None:
        self._tm.start()

    def hideEvent(self, _e) -> None:
        self._tm.stop()

    # -- the little scene
    def _dummy(self, uid: str, x: float, y: float, fly: bool = False):
        m = self.m
        e = m._spawn_token(1, uid, x, y, 1.0, dep=0)
        e.spd = 0.0
        e.dmg = 0.0
        e.hp = e.hpmax = e.hpmax * 6
        e.fly = fly or e.fly
        return e

    def _reset(self) -> None:
        cid = self.cid
        c = CARDS[cid]
        sp = c["spec"]
        filler = [x for x in ("key_knight", "coin_archers", "spark_arrows", "pocket_bomber", "vault_giant", "crystal_sharpshooter",
                              "ember_orb", "gilded_brute") if x != cid]
        deck = [cid] + filler[:7]
        self.m = m = Match(7, [deck, list(filler[:7]) + ["tin_soldiers"]], events=True, record=False)
        for e in m.ents:                                   # no towers in a preview
            e.alive = False
            e.hp = 0
        m.ents = []
        for tm in m.teams:
            tm.king = None
            tm.towers = []
        m.teams[0].rub = RUB_MAX
        self.age = 0
        self.note = ""
        tg = sp.get("tgt", "g")
        if c["kind"] == "spell":
            for i, (ox, oy) in enumerate(((0, 0), (-0.8, 0.4), (0.8, 0.4), (-0.4, -0.6), (0.5, -0.7))):
                self._dummy("key_brawler" if i == 0 else "star_sprite", 12 + ox, 22.5 + oy)
                if i:
                    m.ents[-1].hp = m.ents[-1].hpmax = 70.0
            if "summon" in sp or "shower" in sp:
                self._dummy("key_brawler", 12, 21.0)
            self.cast = 12
        elif tg == "b" or sp.get("ram"):
            b = m._new(1, BUILDING, "coin_cannon", "coin_cannon", 13.5, 22.5, CARDS["coin_cannon"]["spec"], 6.0)
            b.dmg = 0.0
            b.decay = 0.0
            self.cast = 0
            self._place_card(5.0 if sp.get("ram") else 8.0, 22.5)
        else:
            self._dummy("key_brawler", 12.5, 21.5)
            self._dummy("star_sprite", 12.0, 23.0)
            self._dummy("key_brawler", 13.2, 23.8)
            if tg in ("ga", "a"):
                self._dummy("cloudlet", 11.6, 22.2, True)
            self.cast = 0
            rng = float(sp.get("rng", 1))
            if "heal" in sp:                               # a hurt friend to look after
                f = m._spawn_token(0, "key_brawler", 9.6, 22.5, 1.0, dep=0)
                f.spd = 0.0
                f.dmg = 0.0
                f.hp = f.hpmax * 0.35
            if c["kind"] == "building":                    # a building can't walk: put it just in range of the dummies
                self._place_card(max(5.0, min(8.5, 11.6 - rng)), 22.5)
            elif "charge" in sp or "dash" in sp:           # room to build up speed
                self._place_card(5.0, 22.5)
            else:                                          # close enough that even the slow ones arrive quickly
                self._place_card(max(4.5, min(9.0, 10.3 - rng)), 22.5)

    def _place_card(self, x: float, y: float) -> None:
        m = self.m
        c = CARDS[self.cid]
        if c["spec"].get("burrow"):
            m._deploy(0, self.cid, 10.5, 22.5, False)
            return
        m._deploy(0, self.cid, x, y, False)

    def _tick(self) -> None:
        m = self.m
        self.t += 0.05
        self.age += 1
        if self.cast and self.age == self.cast:
            m._deploy(0, self.cid, 12.0, 25.5 if "roll" in CARDS[self.cid]["spec"] else 22.5, False)
        abil = CARDS[self.cid]["spec"].get("ability")
        if abil and self.age in (60, 61, 62):
            m.teams[0].rub = RUB_MAX
            if m._ability(0):
                self.note = self.label_fn("Ability!")
        for e in m.ents:                                   # no towers to walk to here: let our side see the dummies
            if e.team == 0 and e.sight < 14.0:
                e.sight = 14.0
            if e.team == 0 and "pump" in e.spec and e.pump_t > 40 and self.age < 60:
                e.pump_t = 40                              # show the first Rubium quickly
        
        m.step()
        for ev in m.events or ():
            k = ev[0]
            if k == "hit":
                self.flash[ev[1]] = self.t
            elif k in ("boom",):
                self.fx.append(("ring", ev[1], ev[2], ev[3], self.t, QColor("#FFB347")))
            elif k == "spell":
                sp = CARDS[ev[2]]["spec"]
                self.fx.append(("ring", ev[3], ev[4], float(sp.get("rad", 2.0)), self.t, QColor(art.SPELL_COL.get(ev[2], "#FFFFFF"))))
            elif k == "zap":
                a = next((e for e in m.ents if e.id == ev[1]), None)
                b = next((e for e in m.ents if e.id == ev[2]), None)
                if a and b:
                    self.fx.append(("zap", a.x, a.y, (b.x, b.y), self.t, QColor("#9FE7FF")))
            elif k == "pump":
                e = next((x for x in m.ents if x.id == ev[1]), None)
                if e:
                    self.fx.append(("ring", e.x, e.y, 1.6, self.t, QColor("#FF4FD8")))
                    self.note = self.label_fn("+1 Rubium")
            elif k == "ability":
                e = next((x for x in m.ents if x.id == ev[3]), None)
                if e:
                    self.fx.append(("ring", e.x, e.y, 3.0, self.t, QColor("#FF3D6E")))
        foes = [e for e in m.ents if e.alive and e.team == 1]
        if self.age > 170 or (not foes and self.age > 40):
            self._reset()
        self.update()

    def _xy(self, x: float, y: float):
        """A 12-tile wide window on the scene, as tall as the widget allows, centred on row 22.5."""
        s = self.width() / 12.0
        x0 = 3.5
        y0 = 22.5 - self.height() / s / 2
        return (x - x0) * s, (y - y0) * s, s

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(r, 14, 14)
        p.setClipPath(clip)
        dev = max(1.0, self.devicePixelRatioF())
        _, _, ts = self._xy(0, 0)
        n = max(1, min(10, CARDS[self.cid]["arena"]))
        key = (n, round(ts, 2), dev)
        if self.floor is None or self.floor[0] != key:
            self.floor = (key, art.arena_floor(n, 18 * ts, 32 * ts, ts, dev))
        fx0, fy0, _ = self._xy(0, 0)
        p.drawPixmap(QPointF(fx0, fy0), self.floor[1])
        p.fillRect(r, QColor(8, 6, 16, 70 if n >= 6 else 30))      # calmer floor: the units are what matters here
        m = self.m
        items = sorted((e for e in m.ents if e.alive), key=lambda e: (e.fly, e.y))
        for e in items:
            sx, sy, _ = self._xy(e.x, e.y)
            rel = 0 if e.team == 0 else 1
            if e.burrow > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(90, 70, 50, 170))
                p.drawEllipse(QPointF(sx, sy), ts * 0.35, ts * 0.22)
                continue
            px = art.unit_px(e.uid, ts) if e.kind == TROOP else int(ts * 2.2)
            pm, wh = art.sprite(e.uid, rel, px, dev, building=e.kind == BUILDING)
            pw = pm.width() / pm.devicePixelRatio()
            lift = ts * 0.6 if e.fly else 0.0
            if e.air_t > 0 and e.air_land is not None:
                f = 1.0 - e.air_t / float(e.air_land[2] or 1)
                lift = math.sin(f * math.pi) * ts * 1.2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawEllipse(QPointF(sx, sy + px * 0.32), px * 0.36, px * 0.14)
            if e.team == 1:
                p.setOpacity(0.75)
            if e.invis > 0:
                p.setOpacity(0.3)
            if e.dep > 0:
                p.setOpacity(0.55)
            p.drawPixmap(QPointF(sx - pw / 2, sy - pw / 2 - lift), pm)
            if self.t - self.flash.get(e.id, -9) < 0.12:
                p.setOpacity(0.5)
                p.drawPixmap(QPointF(sx - pw / 2, sy - pw / 2 - lift), wh)
            p.setOpacity(1.0)
            if e.stun > 0:
                p.setBrush(QColor(170, 225, 255, 90))
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.45, px * 0.45)
            if e.shield > 0:
                p.setPen(QPen(QColor(220, 220, 255, 180), max(1.0, ts * 0.08)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.5, px * 0.5)
                p.setPen(Qt.PenStyle.NoPen)
            if "ramp" in e.spec and e.attacking and e.target is not None and e.target.alive:
                tx, ty, _ = self._xy(e.target.x, e.target.y)
                p.setPen(QPen(QColor(255, 120, 50), max(1.5, ts * 0.15)))
                p.drawLine(QPointF(sx, sy - lift), QPointF(tx, ty))
                p.setPen(Qt.PenStyle.NoPen)
        for pr in m.projs:
            sx, sy, _ = self._xy(pr.x, pr.y)
            g = QRadialGradient(QPointF(sx, sy), ts * 0.3)
            g.setColorAt(0, QColor(255, 255, 255))
            g.setColorAt(1, QColor(255, 220, 140, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(sx, sy), ts * 0.3, ts * 0.3)
        for z in m.zones:
            if z["k"] in ("dot", "pull", "shower"):
                sx, sy, _ = self._xy(z["x"], z["y"])
                col = QColor(art.SPELL_COL.get(z["cid"], "#FFFFFF"))
                p.setPen(QPen(art.a_(col, 0.7), max(1.0, ts * 0.08)))
                p.setBrush(art.a_(col, 0.18))
                p.drawEllipse(QPointF(sx, sy), z["rad"] * ts, z["rad"] * ts)
            elif z["k"] == "roll":
                sx, sy, _ = self._xy(z["x"], z["y"])
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#6E4FA8"))
                p.drawRoundedRect(QRectF(sx - 1.8 * ts, sy - 0.45 * ts, 3.6 * ts, 0.9 * ts), 0.4 * ts, 0.4 * ts)
        keep = []
        for f in self.fx:
            k = (self.t - f[4]) / 0.5
            if k >= 1:
                continue
            keep.append(f)
            sx, sy, _ = self._xy(f[1], f[2])
            if f[0] == "ring":
                rr = f[3] * ts * (0.4 + 0.6 * k)
                p.setPen(QPen(art.a_(f[5], 0.8 * (1 - k)), max(1.0, ts * 0.1)))
                p.setBrush(art.a_(f[5], 0.2 * (1 - k)))
                p.drawEllipse(QPointF(sx, sy), rr, rr)
            else:
                ex, ey, _ = self._xy(*f[3])
                p.setPen(QPen(art.a_(f[5], 1 - k), max(1.5, ts * 0.1)))
                p.drawLine(QPointF(sx, sy), QPointF(ex, ey))
        self.fx = keep
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 14, 14)
        f = QPainter.font(p)
        f.setPixelSize(max(9, int(ts * 0.55)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(r.adjusted(8, 4, -8, -4), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop),
                   self.label_fn("Preview") + ("  ·  " + self.note if self.note else ""))
