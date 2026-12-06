"""Ruben Royale: the menus (Battle, Cards, Decks, Trophy Road, Social, Shop, Help) and the link that runs a battle
from the server's start to its result. Rubenium's helpers come in through bind()."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import art, econ
from .cards import ARENAS, CARDS, CARD_IDS, RARITY_COLOUR, RARITY_NAME, START_LEVEL, level_mult

R = None


def bind(mod) -> None:
    global R
    R = mod


def tr(_text: str, **kw) -> str:
    return R.tr(_text, **kw)


def S(v: float) -> int:
    return R.S(v)


def fr() -> bool:
    return R.tr("Leave") != "Leave"


def cname(cid: str) -> str:
    c = CARDS.get(cid)
    if c is None:
        return cid
    return c["fr" if fr() else "en"]


def rar_name(r: str) -> str:
    return RARITY_NAME[r][1 if fr() else 0]


def fmt_time(s: int) -> str:
    s = int(max(0, s))
    if s >= 3600:
        return f"{s // 3600} h {s % 3600 // 60:02d}"
    if s >= 60:
        return f"{s // 60} min {s % 60:02d}"
    return f"{s} s"


# ------------------------------------------------------------------------------------------------ state
def state(ctx) -> dict:
    return getattr(ctx, "rr", None) or {}


def stamp(ctx) -> None:
    """15.2.2: the moment the countdowns in ctx.rr were true; the chest timers run from it, so a page rebuild never
    restarts them."""
    ctx.rr_t0 = time.monotonic()


def auto_unlock(ctx) -> None:
    """15.2.2: chests open one at a time on their own: when none is counting down, the next waiting one starts at once."""
    try:
        chs = [c for c in (state(ctx).get("chests") or []) if isinstance(c, dict)]
        if any(c.get("left") is not None and int(c["left"]) > 0 for c in chs):
            return
        wait = sorted((c for c in chs if c.get("left") is None), key=lambda c: int(c.get("slot") or 0))
        if not wait or time.monotonic() - getattr(ctx, "rr_au", 0.0) < 6.0:
            return
        ctx.rr_au = time.monotonic()
        call(ctx, "rb_rr_chest_unlock", {"cid_": wait[0]["id"]})
    except Exception:  # noqa: BLE001
        pass


def _sig(d):
    """The state without its running clocks: a refresh that only moves the clocks needs no redraw."""
    if not isinstance(d, dict):
        return d
    o = {k: v for k, v in d.items() if k not in ("free_in", "crown_in", "chests")}
    o["_free"] = int(d.get("free_in") or 0) <= 0
    o["_crown"] = int(d.get("crown_in") or 0) <= 0
    o["_chests"] = [({k: v for k, v in c.items() if k != "left"}, c.get("left") is None,
                     c.get("left") is not None and int(c["left"]) <= 0) if isinstance(c, dict) else c
                    for c in (d.get("chests") or [])]
    return o


def load(ctx, then=None) -> None:
    """Fetch everything from the server (rb_rr_me) and redraw Ruben Royale if it is showing."""
    if getattr(ctx, "rr_loading", False):
        return
    if getattr(ctx, "rr_test", None) is not None:            # admin test mode: the sandbox is the truth, nothing is fetched
        if then is not None:
            then()
        return
    ctx.rr_loading = True

    def back(ok, d):
        ctx.rr_loading = False
        if ok and isinstance(d, dict):
            old = getattr(ctx, "rr", None)
            ctx.rr = d
            stamp(ctx)
            auto_unlock(ctx)
            ctx.rr_missing = False
            if _sig(old) != _sig(d):
                refresh(ctx)
            if then is not None:
                then()
        elif not ok and "server" in str(d).lower():
            ctx.rr_missing = True
            refresh(ctx)
    ctx.econ.call("rb_rr_me", {}, back, hold=True)


def refresh(ctx) -> None:
    try:
        if ctx.window.showing("games") and getattr(ctx, "games_sub", None) == "royale" and not getattr(ctx, "rr_hold", False):
            ctx.reload_page("games")
    except Exception:  # noqa: BLE001
        pass


def apply_state(ctx, d) -> None:
    if isinstance(d, dict):
        st = d.get("state") if "state" in d else (d if "trophies" in d else None)
        if isinstance(st, dict):
            ctx.rr = st
            stamp(ctx)
            auto_unlock(ctx)
            refresh(ctx)


def call(ctx, fn: str, args: dict, done=None, once: bool = False) -> None:
    def back(ok, d):
        if ok:
            apply_state(ctx, d)
        else:
            ctx.toast(tr(str(d)), "warn")
        if done is not None:
            done(ok, d)
    ctx.econ.call(fn, args, back, once=once, hold=False)


def my_level(ctx, cid: str):
    c = (state(ctx).get("cards") or {}).get(cid)
    return int(c["l"]) if c else None


def deck_of(ctx, i: int = None) -> list:
    st = state(ctx)
    decks = st.get("decks") or []
    if i is None:
        i = int(st.get("deck_sel") or 0)
    if 0 <= i < len(decks) and isinstance(decks[i], list):
        return list(decks[i])
    return [c for c in CARD_IDS if CARDS[c]["arena"] == 1]


# ------------------------------------------------------------------------------------------------ painted pieces
class ArenaHero(QWidget):
    """The top of the Battle tab: your arena, alive, with your trophies and the way to the next arena."""

    def __init__(self, ctx, width: int) -> None:
        super().__init__()
        self.ctx = ctx
        self.setFixedSize(width, S(210))
        self.t = 0.0
        self._tm = QTimer(self)
        self._tm.setInterval(50)
        self._tm.timeout.connect(self._tick)
        self.amb = None
        self.bg = None

    def _tick(self) -> None:
        self.t += 0.05
        if self.amb is not None:
            self.amb.step(0.05)
        self.update()

    def showEvent(self, _e) -> None:
        self._tm.start()

    def hideEvent(self, _e) -> None:
        self._tm.stop()

    def paintEvent(self, _e) -> None:
        st = state(self.ctx)
        tro = int(st.get("trophies") or 0)
        n = max(1, min(10, tro // 500 + 1))
        a = ARENAS[n - 1]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(r, S(18), S(18))
        p.save()
        p.setClipPath(clip)
        art.paint_arena_card(p, r, n, self.t, False, max(1.0, self.devicePixelRatioF()), wide=True)
        fade = QLinearGradient(r.topLeft(), r.bottomLeft())
        fade.setColorAt(0, QColor(8, 6, 14, 40))
        fade.setColorAt(0.5, QColor(8, 6, 14, 170))
        fade.setColorAt(1, QColor(8, 6, 14, 60))
        p.fillRect(r, fade)
        p.restore()
        p.setPen(QPen(art.a_(QColor(a["accent"]), 0.6), S(1.5)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, S(18), S(18))
        # the words
        p.setFont(R.font(10, R.QFont.Weight.Black, 1.4))
        p.setPen(QColor(a["accent"]))
        p.drawText(QRectF(r.left(), r.top() + S(40), r.width(), S(18)), int(Qt.AlignmentFlag.AlignCenter),
                   tr("ARENA {n}", n=n))
        p.setFont(R.font(22, R.QFont.Weight.Black))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(r.left(), r.top() + S(58), r.width(), S(32)), int(Qt.AlignmentFlag.AlignCenter), a["fr" if fr() else "en"])
        # trophies and the bar to the next arena
        p.setFont(R.font(18, R.QFont.Weight.Black))
        p.setPen(QColor("#FFD34D"))
        placed = int(st.get("placed") or 0)
        txt = "🏆 " + str(tro)
        p.drawText(QRectF(r.left(), r.top() + S(96), r.width(), S(30)), int(Qt.AlignmentFlag.AlignCenter), txt)
        lo, hi = (n - 1) * 500, min(5000, n * 500)
        f = (tro - lo) / max(1, hi - lo) if n < 10 else tro / 5000.0
        bar = QRectF(r.left() + r.width() * 0.2, r.top() + S(134), r.width() * 0.6, S(10))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(bar, S(5), S(5))
        g = QLinearGradient(bar.topLeft(), bar.topRight())
        g.setColorAt(0, QColor("#FFB84A"))
        g.setColorAt(1, QColor("#FFD34D"))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * max(0.0, min(1.0, f)), bar.height()), S(5), S(5))
        p.setFont(R.font(9.5, R.QFont.Weight.DemiBold))
        p.setPen(QColor(230, 230, 236))
        if n < 10:
            sub = tr("{n} trophies to Arena {a}: {name}", n=hi - tro, a=n + 1, name=econ.arena_name(n + 1, fr()))
        else:
            sub = tr("The last arena. 5 000 trophies is the top")
        p.drawText(QRectF(r.left(), r.top() + S(150), r.width(), S(20)), int(Qt.AlignmentFlag.AlignCenter), sub)
        p.setFont(R.font(9, R.QFont.Weight.Normal))
        p.setPen(QColor(200, 200, 212))
        p.drawText(QRectF(r.left() + S(14), r.bottom() - S(28), r.width() - S(28), S(18)),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   tr("Best {b}  ·  King level {k}", b=int(st.get("best") or 0), k=int(st.get("king") or 1)))


class BattleButton(QWidget):
    """15.0: the big gold BATTLE button, like the real thing: crossed swords, a shine that sweeps across it now and
    then, and a press that pushes it down."""
    clicked = pyqtSignal()

    def __init__(self, text: str, width: int, height: int = 64, sub: str = "") -> None:
        super().__init__()
        self.text, self.sub = text, sub
        self.setFixedSize(width, S(height))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._down = False
        self._hover = False
        self._h0 = 0.0
        self._t0 = time.monotonic()
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)

    def _tick(self) -> None:
        if self._hover and time.monotonic() - self._h0 < 1.0:
            self.update()                                   # 15.2.2: the shine runs 1 s; no endless repaint under the pointer

    def showEvent(self, _e) -> None:
        self._tm.start()

    def hideEvent(self, _e) -> None:
        self._tm.stop()

    def enterEvent(self, _e) -> None:
        self._hover = True
        self._h0 = time.monotonic()
        self.update()

    def leaveEvent(self, _e) -> None:
        self._hover = False
        self._down = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._down = True
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if self._down and self.rect().contains(e.position().toPoint()):
            self._down = False
            self.update()
            R.sfx.play("pick")
            self.clicked.emit()
        self._down = False
        self.update()

    def click(self) -> None:
        self.clicked.emit()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(S(2), S(2), -S(2), -S(6))
        push = S(3) if self._down else 0
        rad = S(16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#A8650C"))                              # the thick bottom edge
        p.drawRoundedRect(r.translated(0, S(4)), rad, rad)
        face = r.translated(0, push)
        g = QLinearGradient(face.topLeft(), face.bottomLeft())
        top = QColor("#FFE27A") if self._hover else QColor("#FFD84D")
        g.setColorAt(0, top)
        g.setColorAt(0.55, QColor("#FFB52E"))
        g.setColorAt(1, QColor("#F09A16"))
        p.setPen(QPen(QColor("#7A4A08"), S(1.5)))
        p.setBrush(g)
        p.drawRoundedRect(face, rad, rad)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 70))
        p.drawRoundedRect(QRectF(face.left() + S(6), face.top() + S(4), face.width() - S(12), face.height() * 0.38), rad * 0.7, rad * 0.7)
        ph = time.monotonic() - self._h0                           # one shine sweeps across when the pointer arrives
        if self._hover and ph < 1.0:
            x = face.left() - face.width() * 0.3 + face.width() * 1.6 * ph
            sh = QLinearGradient(QPointF(x - S(40), 0), QPointF(x + S(40), 0))
            sh.setColorAt(0, QColor(255, 255, 255, 0))
            sh.setColorAt(0.5, QColor(255, 255, 255, 110))
            sh.setColorAt(1, QColor(255, 255, 255, 0))
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(face, rad, rad)
            p.setClipPath(clip)
            p.fillRect(face, sh)
            p.restore()
        f = R.font(17 if self.height() > S(56) else 14, R.QFont.Weight.Black, 1.2)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(self.text)
        icon = S(30)
        total = icon + S(12) + tw
        x0 = face.center().x() - total / 2
        cy = face.center().y() - (S(6) if self.sub else 0)
        self._swords(p, QRectF(x0, cy - icon / 2, icon, icon))
        p.setPen(QColor(110, 60, 0, 160))
        p.drawText(QRectF(x0 + icon + S(12), cy - S(20) + S(2), tw + S(4), S(40)), int(Qt.AlignmentFlag.AlignVCenter), self.text)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x0 + icon + S(12), cy - S(20), tw + S(4), S(40)), int(Qt.AlignmentFlag.AlignVCenter), self.text)
        if self.sub:
            p.setFont(R.font(9.5, R.QFont.Weight.Bold))
            p.setPen(QColor(110, 60, 0))
            p.drawText(QRectF(face.left(), cy + S(14), face.width(), S(18)), int(Qt.AlignmentFlag.AlignCenter), self.sub)

    @staticmethod
    def _swords(p, r: QRectF) -> None:
        p.save()
        p.translate(r.center())
        for ang in (-45, 45):
            p.save()
            p.rotate(ang)
            L = r.width() * 0.62
            p.setPen(QPen(QColor(90, 50, 0), S(1.2)))
            p.setBrush(QColor("#F4F6FA"))
            blade = QPainterPath()
            blade.moveTo(-S(2.2), L * 0.45)
            blade.lineTo(-S(2.2), -L * 0.55)
            blade.lineTo(0, -L * 0.72)
            blade.lineTo(S(2.2), -L * 0.55)
            blade.lineTo(S(2.2), L * 0.45)
            blade.closeSubpath()
            p.drawPath(blade)
            p.setBrush(QColor("#8A4B12"))
            p.drawRoundedRect(QRectF(-S(6), L * 0.42, S(12), S(3.5)), S(1.5), S(1.5))
            p.drawRoundedRect(QRectF(-S(1.8), L * 0.48, S(3.6), S(8)), S(1.5), S(1.5))
            p.restore()
        p.restore()


class CardStrip(QWidget):
    """A row of cards (a deck, a reward), painted; optionally clickable."""
    clicked = pyqtSignal(int)

    def __init__(self, cids, width: int, levels=None, per_row: int = 8, show_cost: bool = True, dim=None, glow=None,
                 small: bool = False) -> None:
        super().__init__()
        self.cids = list(cids)
        self.levels = levels or {}
        self.per = per_row
        self.dim = dim or set()
        self.glow = glow or set()
        self.small = small
        cw = (width - S(6) * (per_row - 1)) / per_row
        self.cw = cw
        rows = max(1, math.ceil(len(self.cids) / per_row))
        self.setFixedSize(width, int(rows * cw * 1.25 + (rows - 1) * S(6)) + 2)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def rect_of(self, i: int) -> QRectF:
        return QRectF((i % self.per) * (self.cw + S(6)), (i // self.per) * (self.cw * 1.25 + S(6)), self.cw, self.cw * 1.25)

    def mousePressEvent(self, e) -> None:
        for i in range(len(self.cids)):
            if self.rect_of(i).contains(e.position()):
                self.clicked.emit(i)
                return

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        dev = max(1.0, self.devicePixelRatioF())
        for i, c in enumerate(self.cids):
            r = self.rect_of(i)
            if c is None:
                p.setPen(QPen(QColor(255, 255, 255, 50), 1, Qt.PenStyle.DashLine))
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(r, S(8), S(8))
                continue
            art.paint_card(p, r, c, self.levels.get(c), None, False, 0.6 if c in self.dim else 0.0, c in self.glow, fr(),
                           self.small or self.cw < S(56), dev)


class ChestRow(QWidget):
    """The 4 chest slots, the free chest and the crown chest."""

    def __init__(self, ctx, width: int) -> None:
        super().__init__()
        self.ctx = ctx
        self.setFixedSize(width, S(196))
        self.t = 0.0
        self._tm = QTimer(self)
        self._tm.setInterval(250)
        self._tm.timeout.connect(self._tick)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.boxes = []
        self.t0 = time.monotonic()
        self._sig = None

    def _shown(self) -> tuple:
        """What the countdowns read right now: the row is only repainted when this changes."""
        st = state(self.ctx)
        out = [self._text(c.get("left")) for c in (st.get("chests") or []) if isinstance(c, dict)]
        out += [self._text(st.get("free_in")), self._text(st.get("crown_in"))]
        return tuple(out)

    def _text(self, base):
        v = self._left(base)
        if v is None:
            return None
        return v // 60 if v >= 3600 else v

    def _tick(self) -> None:
        self.t += 0.25
        sig = self._shown()
        if sig != self._sig:
            self._sig = sig
            self.update()

    def showEvent(self, _e) -> None:
        self._tm.start()

    def hideEvent(self, _e) -> None:
        self._tm.stop()

    def _left(self, base) -> int:
        if base is None:
            return None
        t0 = getattr(self.ctx, "rr_t0", None) or self.t0       # the clock of the last server answer
        return max(0, int(base - (time.monotonic() - t0)))

    def mousePressEvent(self, e) -> None:
        st = state(self.ctx)
        for kind, data, r in self.boxes:
            if not r.contains(e.position()):
                continue
            if kind == "slot":
                if data is None:
                    return
                left = self._left(data.get("left"))
                if data.get("left") is None:
                    if any(c.get("left") is not None and self._left(c.get("left")) > 0 for c in st.get("chests") or []):
                        k = econ.keys_to_open(econ.CHESTS[data["kind"]][2] * 3600)
                        self.ctx.window.confirm(tr("Another chest is unlocking. Open this one now for {k} keys?", k=k),
                                                lambda d=data: open_chest(self.ctx, d["id"], True), yes=tr("Open for {k} 🔑", k=k))
                        return
                    call(self.ctx, "rb_rr_chest_unlock", {"cid_": data["id"]})
                    R.sfx.play("on")
                elif left > 0:
                    k = econ.keys_to_open(left)
                    self.ctx.window.confirm(tr("Open it now for {k} Rubenium keys?", k=k),
                                            lambda d=data: open_chest(self.ctx, d["id"], True), yes=tr("Open for {k} 🔑", k=k))
                else:
                    open_chest(self.ctx, data["id"], False)
            elif kind == "free":
                if self._left(st.get("free_in")) <= 0:
                    bonus(self.ctx, "free")
            elif kind == "crown":
                if int(st.get("crowns_n") or 0) >= 10 and self._left(st.get("crown_in")) <= 0:
                    bonus(self.ctx, "crown")
            return

    def paintEvent(self, _e) -> None:
        """15.2.2: four big slots in a row, then the free chest and the crown chest as two wide bars under them."""
        st = state(self.ctx)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, gap = self.width(), S(8)
        sw = (w - gap * 3) / 4
        self.boxes = []
        slots = {int(c["slot"]): c for c in (st.get("chests") or []) if isinstance(c, dict)}
        for i in range(4):
            r = QRectF(i * (sw + gap), S(2), sw, S(122))
            c = slots.get(i)
            self.boxes.append(("slot", c, r))
            if c is None:
                R.paint_surface(p, r, S(14), 0.03, 0.0)
                p.setPen(QPen(QColor(255, 255, 255, 40), 1, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(S(6), S(6), -S(6), -S(6)), S(10), S(10))
                p.setPen(QColor(150, 150, 165))
                p.setFont(R.font(9))
                p.drawText(r.adjusted(S(10), 0, -S(10), 0), int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                           tr("Empty slot\nwin a battle"))
                continue
            kind = c["kind"]
            left = self._left(c.get("left"))
            running = c.get("left") is not None and left > 0
            ready = c.get("left") is not None and left <= 0
            col = QColor(econ.CHEST_COL.get(kind, "#FFFFFF"))
            R.paint_surface(p, r, S(14), 0.06, 0.0, edge=art.a_(col, 0.85 if ready else (0.5 if running else 0.25)),
                            tint=col, tint_a=0.18 if ready else 0.06)
            paint_chest(p, QPointF(r.center().x(), r.top() + S(40)), S(24), kind, self.t if ready else 0.0)
            p.setFont(R.font(9, R.QFont.Weight.Bold))
            p.setPen(QColor("#FFFFFF"))
            nm = econ.CHESTS[kind][1 if fr() else 0]
            p.drawText(QRectF(r.left() + S(4), r.top() + S(70), r.width() - S(8), S(16)), int(Qt.AlignmentFlag.AlignCenter), nm)
            p.setFont(R.font(10, R.QFont.Weight.Bold))
            if ready:
                p.setPen(QColor("#7CF29A"))
                sub = tr("Open!")
            elif running:
                p.setPen(QColor("#FFD34D"))
                sub = fmt_time(left)
            else:
                p.setPen(QColor(190, 190, 205))
                sub = tr("Waiting") + " · " + fmt_time(econ.CHESTS[kind][2] * 3600)
            p.drawText(QRectF(r.left() + S(4), r.top() + S(88), r.width() - S(8), S(18)), int(Qt.AlignmentFlag.AlignCenter), sub)
            if running:
                tot = max(1.0, econ.CHESTS[kind][2] * 3600.0)
                bar = QRectF(r.left() + S(12), r.bottom() - S(12), r.width() - S(24), S(4))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 30))
                p.drawRoundedRect(bar, S(2), S(2))
                p.setBrush(col)
                p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * max(0.0, min(1.0, 1.0 - left / tot)), bar.height()), S(2), S(2))
        # the two bonus chests: wide bars, the chest on the left, its name and what it waits for on the right
        bw = (w - gap) / 2
        top = S(2) + S(122) + gap
        n = int(st.get("crowns_n") or 0)
        for j, (key, name, left) in enumerate((("free", tr("Free chest"), self._left(st.get("free_in"))),
                                              ("crown", tr("Crown chest"), self._left(st.get("crown_in"))))):
            r = QRectF(j * (bw + gap), top, bw, S(58))
            self.boxes.append((key, None, r))
            if key == "free":
                ready = left is not None and left <= 0
                txt = tr("Open!") if ready else tr("Next in {t}", t=fmt_time(left or 0))
            else:
                ready = n >= 10 and (left or 0) <= 0
                txt = tr("Open!") if ready else ("👑 " + str(n) + "/10 " + tr("crowns")
                                                 if (left or 0) <= 0 else tr("Next in {t}", t=fmt_time(left)))
            col = QColor(econ.CHEST_COL[key])
            R.paint_surface(p, r, S(14), 0.05, 0.0, edge=art.a_(col, 0.85 if ready else 0.3), tint=col, tint_a=0.14 if ready else 0.04)
            paint_chest(p, QPointF(r.left() + S(34), r.center().y() + S(2)), S(15), key, self.t if ready else 0.0)
            p.setFont(R.font(10.5, R.QFont.Weight.Bold))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(r.left() + S(66), r.top() + S(9), r.width() - S(74), S(20)),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)
            p.setFont(R.font(9.5, R.QFont.Weight.DemiBold))
            p.setPen(QColor("#7CF29A") if ready else QColor("#FFD34D"))
            p.drawText(QRectF(r.left() + S(66), r.top() + S(30), r.width() - S(74), S(20)),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), txt)


def paint_chest(p, c: QPointF, size: float, kind: str, wob: float = 0.0) -> None:
    col = QColor(econ.CHEST_COL.get(kind, "#C9D3DE"))
    p.save()
    p.translate(c)
    if wob:
        p.rotate(math.sin(wob * 6) * 4)
    w, h = size * 1.6, size * 1.1
    g = QRadialGradient(QPointF(0, 0), size * 1.6)
    g.setColorAt(0, art.a_(col, 0.35 if wob else 0.12))
    g.setColorAt(1, art.a_(col, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), size * 1.6, size * 1.6)
    body = QRectF(-w / 2, -h * 0.15, w, h * 0.75)
    lid = QRectF(-w / 2, -h * 0.6, w, h * 0.55)
    wood = QColor("#7A4C2A") if kind not in ("frost", "royal", "mythic", "magic") else art.mx(col, QColor("#1A1626"), 0.55)
    p.setPen(QPen(QColor(20, 14, 24), max(1.0, size * 0.06)))
    p.setBrush(wood)
    p.drawRoundedRect(body, size * 0.12, size * 0.12)
    p.setBrush(art.mx(wood, QColor("#FFFFFF"), 0.12))
    p.drawChord(QRectF(lid.left(), lid.top(), lid.width(), lid.height() * 1.5), 0, 180 * 16)
    p.setBrush(col)
    p.drawRect(QRectF(-w / 2, -h * 0.17, w, h * 0.12))
    p.drawRect(QRectF(-w * 0.08, -h * 0.55, w * 0.16, h * 1.15))
    p.setBrush(QColor("#1B1722"))
    p.drawRoundedRect(QRectF(-w * 0.07, -h * 0.13, w * 0.14, h * 0.16), size * 0.04, size * 0.04)
    if kind in ("magic", "mythic", "royal", "frost"):
        art._emblem(p, {"magic": "star", "mythic": "core", "royal": "coin", "frost": "snow"}[kind], 0, -h * 0.35, size * 0.18)
    p.restore()


# ------------------------------------------------------------------------------------------------ rewards
class RewardView(QWidget):
    """What came out of a chest: a short reveal, one card stack at a time, then the whole list."""

    def __init__(self, got: dict, width: int) -> None:
        super().__init__()
        self.got = got or {}
        self.cards = [c for c in (self.got.get("cards") or []) if isinstance(c, dict)]
        self.t0 = time.monotonic()
        self.setFixedSize(width, S(150) + S(96) * max(1, math.ceil(len(self.cards) / 5)))
        self._tm = QTimer(self)
        self._tm.setInterval(33)
        self._tm.timeout.connect(self.update)
        self._tm.start()
        self.played = set()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = time.monotonic() - self.t0
        w = self.width()
        kind = self.got.get("kind", "silver")
        paint_chest(p, QPointF(w / 2, S(50)), S(34), kind, t if t < 1.0 else 0.0)
        p.setFont(R.font(12, R.QFont.Weight.Black))
        p.setPen(QColor("#FFD34D"))
        p.drawText(QRectF(0, S(92), w, S(24)), int(Qt.AlignmentFlag.AlignCenter),
                   tr("+{n} gold", n=int(self.got.get("gold") or 0)) if t > 0.4 else "")
        dev = max(1.0, self.devicePixelRatioF())
        cw = (w - S(8) * 4) / 5
        for i, c in enumerate(self.cards):
            appear = 0.6 + i * 0.35
            if t < appear:
                continue
            if i not in self.played:
                self.played.add(i)
                R.sfx.play({"C": "card", "R": "rare", "E": "epic", "L": "legend", "M": "legend"}.get(c.get("rar"), "card"))
            k = min(1.0, (t - appear) / 0.25)
            r = QRectF((i % 5) * (cw + S(8)), S(122) + (i // 5) * S(96), cw, S(86))
            p.setOpacity(k)
            cc = QRectF(r.left() + (r.width() - S(56)) / 2, r.top(), S(56), S(70))
            art.paint_card(p, cc, c["cid"], None, None, False, 0.0, c.get("rar") in ("E", "L", "M"), fr(), True, dev)
            p.setFont(R.font(10, R.QFont.Weight.Black))
            p.setPen(QColor(RARITY_COLOUR.get(c.get("rar"), "#FFFFFF")))
            p.drawText(QRectF(r.left(), r.top() + S(70), r.width(), S(16)), int(Qt.AlignmentFlag.AlignCenter),
                       ("✨ " + tr("NEW") + "  " if c.get("new") else "") + "x" + str(c.get("n")))
            p.setOpacity(1.0)


class Overlay(QWidget):
    """A card in the middle of Rubenium over a dark backdrop (rewards, battle results). A click outside, or the
    button, closes it."""

    def __init__(self, host, body: QWidget, button: str = "") -> None:
        super().__init__(host)
        self.body = body
        self.setGeometry(host.rect())
        lay = R.vbox(self, 0)
        lay.addStretch(1)
        row = R.hbox(spacing=0)
        row.addStretch(1)
        self.card = QWidget()
        cl = R.vbox(self.card, 12, (S(22), S(18), S(22), S(18)))
        cl.addWidget(body)
        if button:
            b = R.Button(button, "primary", 42)
            b.clicked.connect(self.close_me)
            cl.addWidget(b)
        row.addWidget(self.card)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)
        self.show()
        self.raise_()

    def close_me(self) -> None:
        self.hide()
        self.deleteLater()

    def mousePressEvent(self, e) -> None:
        if not self.card.geometry().contains(e.position().toPoint()):
            self.close_me()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 150))
        r = QRectF(self.card.geometry()).adjusted(-2, -2, 2, 2)
        p.setPen(QPen(QColor(255, 211, 77, 120), S(1.5)))
        p.setBrush(QColor(16, 13, 24, 248))
        p.drawRoundedRect(r, S(20), S(20))


def show_reward(ctx, got: dict, title: str = "") -> None:
    """A reward card over the menu (a chest, a quest, the road)."""
    if not isinstance(got, dict) or not got:
        return
    w = min(S(520), ctx.window.page_w())
    body = QWidget()
    lay = R.vbox(body, 8)
    if title:
        lay.addWidget(R.Label(title, 16, "#FFFFFF", bold=True, align=Qt.AlignmentFlag.AlignCenter))
    chest = got.get("chest") if isinstance(got.get("chest"), dict) else (got if "cards" in got and "kind" in got else None)
    if chest is not None:
        lay.addWidget(RewardView(chest, w - S(40)))
    extra = []
    if got.get("gold") and chest is not got:
        extra.append(tr("+{n} gold", n=got["gold"]))
    if got.get("wild"):
        extra.append(tr("+1 {r} Wild Card", r=rar_name(got["wild"])))
    if chest is None:
        for c in got.get("cards") or []:
            extra.append(f"{cname(c.get('cid'))} x{c.get('n')}")
    if extra:
        lay.addWidget(R.Label("   ".join(extra), 12, "#FFD34D", bold=True, align=Qt.AlignmentFlag.AlignCenter, wrap_w=w - S(40)))
    try:
        Overlay(ctx.window, body, tr("Collect"))
    except Exception:  # noqa: BLE001
        ctx.toast("  ".join(extra) or tr("Got it"), "ok")


def open_chest(ctx, cid_, keys: bool) -> None:
    def done(ok, d):
        if ok and isinstance(d, dict):
            show_reward(ctx, d.get("got") or {}, tr("Chest opened"))
            if d.get("keys"):
                ctx.toast(tr("-{k} keys", k=d["keys"]), "ok")
    call(ctx, "rb_rr_chest_open", {"cid_": cid_, "keys_ok": bool(keys)}, done)


def bonus(ctx, which: str) -> None:
    call(ctx, "rb_rr_bonus", {"which": which}, lambda ok, d: show_reward(ctx, (d or {}).get("got") or {}, tr("Chest opened")) if ok else None)


# ------------------------------------------------------------------------------------------------ the collection
class CardGrid(QWidget):
    """Every card: yours with their level and progress, the rest as locked silhouettes (with the arena they come
    with)."""
    picked = pyqtSignal(str)

    def __init__(self, ctx, cids, width: int, per: int = 5, mark=None) -> None:
        super().__init__()
        self.ctx = ctx
        self.cids = list(cids)
        self.per = per
        self.mark = mark or set()
        self.cw = (width - S(8) * (per - 1)) / per
        rows = max(1, math.ceil(len(self.cids) / per))
        self.ch = self.cw * 1.25 + S(24)
        self.setFixedSize(width, int(rows * (self.ch + S(8))))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def rect_of(self, i: int) -> QRectF:
        return QRectF((i % self.per) * (self.cw + S(8)), (i // self.per) * (self.ch + S(8)), self.cw, self.cw * 1.25)

    def mousePressEvent(self, e) -> None:
        for i, c in enumerate(self.cids):
            if self.rect_of(i).adjusted(0, 0, 0, S(24)).contains(e.position()):
                R.sfx.play("pick")
                self.picked.emit(c)
                return

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dev = max(1.0, self.devicePixelRatioF())
        cards = state(self.ctx).get("cards") or {}
        for i, cid in enumerate(self.cids):
            r = self.rect_of(i)
            mine = cards.get(cid)
            locked = mine is None
            lv = int(mine["l"]) if mine else None
            art.paint_card(p, r, cid, lv, None, locked, 0.0, cid in self.mark, fr(), self.cw < S(70), dev)
            if locked:
                p.setFont(R.font(8.5, R.QFont.Weight.DemiBold))
                p.setPen(QColor(170, 165, 185))
                a = CARDS[cid]["arena"]
                txt = tr("Arena {n}", n=a)
                p.drawText(QRectF(r.left(), r.bottom() + S(2), r.width(), S(18)), int(Qt.AlignmentFlag.AlignCenter), txt)
                continue
            if mine.get("new"):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#FF4F64"))
                p.drawRoundedRect(QRectF(r.right() - S(30), r.top() - S(4), S(32), S(14)), S(7), S(7))
                p.setFont(R.font(7.5, R.QFont.Weight.Black))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(QRectF(r.right() - S(30), r.top() - S(4), S(32), S(14)), int(Qt.AlignmentFlag.AlignCenter), tr("NEW"))
            nxt = econ.next_upgrade(cid, lv)
            bar = QRectF(r.left() + S(2), r.bottom() + S(5), r.width() - S(4), S(12))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(bar, S(6), S(6))
            if nxt is None:
                p.setBrush(QColor(RARITY_COLOUR[CARDS[cid]["rar"]]))
                p.drawRoundedRect(bar, S(6), S(6))
                txt = tr("MAX")
            else:
                need = nxt[0]
                have = int(mine.get("c") or 0)
                f = min(1.0, have / max(1, need))
                p.setBrush(QColor("#7CF29A") if have >= need else QColor("#3D8BFF"))
                p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * f, bar.height()), S(6), S(6))
                txt = f"{have}/{need}"
                if have >= need and int(state(self.ctx).get("gold") or 0) >= nxt[1]:   # 14.0.2: ready: a badge you can't miss
                    badge = QRectF(r.center().x() - S(20), r.top() - S(4), S(40), S(16))
                    p.setBrush(QColor("#2FBF5B"))
                    p.drawRoundedRect(badge, S(8), S(8))
                    p.setFont(R.font(7.5, R.QFont.Weight.Black))
                    p.setPen(QColor("#FFFFFF"))
                    p.drawText(badge, int(Qt.AlignmentFlag.AlignCenter), "▲ " + tr("UP"))
                    p.setPen(Qt.PenStyle.NoPen)
            p.setFont(R.font(8, R.QFont.Weight.Bold))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(bar, int(Qt.AlignmentFlag.AlignCenter), txt)


def matchups(cid: str):
    """(good against, weak against): from the duel table the bots also use."""
    try:
        from .matrix_data import MATRIX
    except Exception:  # noqa: BLE001
        return [], []
    row = MATRIX.get(cid) or {}
    good = sorted((k for k in row if k != cid and CARDS.get(k, {}).get("kind") != "spell"), key=lambda k: -row[k])[:4]
    weak = []
    for k, r2 in MATRIX.items():
        if k == cid or CARDS.get(k, {}).get("kind") == "spell":
            continue
        v = r2.get(cid)
        if v is not None:
            weak.append((v, k))
    weak.sort(key=lambda q: -q[0])
    return [g for g in good if row[g] > 0.5], [k for v, k in weak[:4] if v > 0.5]


class CardInfo(QWidget):
    """One card, big: what it does, every number at your level and the next, its counters, the upgrade."""

    def __init__(self, ctx, cid: str, width: int, on_back) -> None:
        super().__init__()
        self.ctx = ctx
        c = CARDS[cid]
        sp = c["spec"]
        lay = R.vbox(self, 10)
        top = R.hbox(spacing=8)
        back = R.IconButton("back", 32, tip=tr("Back"))
        back.clicked.connect(on_back)
        top.addWidget(back)
        top.addWidget(R.Label(cname(cid), 17, "#FFFFFF", bold=True), 1)
        top.addWidget(R.Label(rar_name(c["rar"]), 11, RARITY_COLOUR[c["rar"]], bold=True).fit())
        lay.addLayout(top)
        mine = (state(ctx).get("cards") or {}).get(cid)
        lv = int(mine["l"]) if mine else START_LEVEL[c["rar"]]
        row = R.hbox(spacing=14)
        big = CardStrip([cid], S(130), {cid: lv if mine else None}, per_row=1)
        row.addWidget(big)
        from .preview import CardPreview
        row.addWidget(CardPreview(cid, width - S(144), S(200), tr))
        lay.addLayout(row)
        # 14.0.2: the upgrade comes first, right under the card: no scrolling to find it
        if mine:
            lay.addWidget(UpgradeBox(ctx, cid, mine, lv, width))
        else:
            lay.addWidget(R.Label("🔒  " + tr("Arena {n}", n=c["arena"]), 12, "#FF9AA6", bold=True))
        kind = {"troop": tr("Troop"), "spell": tr("Spell"), "building": tr("Building")}[c["kind"]]
        lay.addWidget(R.Label(tr("{k} · costs {n} Rubium · Arena {a}", k=kind, n=c["cost"], a=c["arena"]), 10.5, "#FFD34D",
                              wrap_w=width))
        lay.addWidget(R.Label(c["ffr"] if fr() else c["fen"], 11, R.TEXT_DIM, wrap_w=width))
        if fold(ctx, lay, "card_stats", tr("Stats"), width, tr("level {n}", n=lv)):
            lay.addWidget(StatTable(cid, lv, width))
        good, weak = matchups(cid)
        if sp.get("tgt") == "b" or c["kind"] in ("spell",) and ("summon" in sp or "shower" in sp):
            good = []                                     # it doesn't defend: only who stops it matters
        attacker_only = sp.get("tgt") == "b" or "summon" in sp or "shower" in sp
        tips = special_lines(cid)
        if (good or weak or tips) and fold(ctx, lay, "card_how", tr("How to play it"), width,
                                           tr("good and weak against, tips")):
            if good or weak:
                if not attacker_only:
                    lay.addWidget(R.heading(tr("Good against")))
                    lay.addWidget(CardStrip(good, width, per_row=6, small=True) if good else R.Label("—", 10, R.TEXT_FAINT))
                lay.addWidget(R.heading(tr("Weak against")))
                lay.addWidget(CardStrip(weak, width, per_row=6, small=True) if weak else R.Label("—", 10, R.TEXT_FAINT))
            if tips:
                lay.addWidget(R.heading(tr("What makes it special")))
                for t in tips:
                    lay.addWidget(R.Label("•  " + t, 10.5, R.TEXT, wrap_w=width))
        if mine and mine.get("new"):
            mine["new"] = False                          # 15.2.2: cleared here at once, so the red dot goes with it
            ctx.econ.call("rb_rr_seen", {"cids": [cid]}, lambda ok, d: None)
        lay.addStretch(1)


class UpgradeBox(QWidget):
    """14.0.2: the card's level, what the next one costs (with bars for copies and gold) and the Upgrade button, together."""

    def __init__(self, ctx, cid: str, mine: dict, lv: int, width: int) -> None:
        super().__init__()
        self.setFixedWidth(width)
        c = CARDS[cid]
        st = state(ctx)
        lay = R.vbox(self, 6, margins=(S(14), S(10), S(10), S(10)))
        nxt = econ.next_upgrade(cid, lv)
        if nxt is None:
            lay.addWidget(R.Label(tr("Level {n}: the highest level.", n=lv), 12, "#7CF29A", bold=True))
            return
        copies, gold, xp = nxt
        have, my_gold = int(mine.get("c") or 0), int(st.get("gold") or 0)
        ok = have >= copies and my_gold >= gold
        row = R.hbox(spacing=10)
        col = R.vbox(spacing=4)
        col.addWidget(R.Label(tr("Level {a} → {b}", a=lv, b=lv + 1), 12, "#FFFFFF", bold=True))
        bars = R.hbox(spacing=10)
        bw = max(S(110), min(S(200), (width - S(200)) // 2))
        bars.addWidget(_Bar(tr("Copies"), have, copies, "#5DC8FF", bw))
        bars.addWidget(_Bar(tr("Gold"), my_gold, gold, "#FFD34D", bw))
        bars.addStretch(1)
        col.addLayout(bars)
        row.addLayout(col, 1)
        up = R.Button(tr("Upgrade") if ok else (tr("Need {n} more copies", n=copies - have) if have < copies
                                                 else tr("Need {n} more gold", n=gold - my_gold)), "primary" if ok else "ghost", 44)
        up.setEnabled(ok)
        up.setToolTip(tr("It gives {x} King XP.", x=xp))

        def go() -> None:
            def done(ok2, d):
                if ok2:
                    R.sfx.play("levelup")
                    ctx.toast(tr("{c} is now level {n}!", c=cname(cid), n=lv + 1), "ok")
            call(ctx, "rb_rr_upgrade", {"card": cid}, done)
        up.clicked.connect(go)
        row.addWidget(up)
        lay.addLayout(row)
        wild = int((st.get("wild") or {}).get(c["rar"], 0)) if c["rar"] in ("C", "R", "E", "L") else 0
        if wild > 0 and have < copies:
            wb = R.Button(tr("Use a Wild Card ({n} left)", n=wild), "ghost", 32)
            wb.clicked.connect(lambda: call(ctx, "rb_rr_wild", {"card": cid, "n": 1}))
            lay.addWidget(wb)
        self.ok = ok

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        R.paint_surface(p, r, S(12), 0.05, 0.0)
        if getattr(self, "ok", False):
            p.setPen(QPen(QColor("#7CF29A"), S(1.4)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, S(12), S(12))


class _Bar(QWidget):
    """A small labelled progress bar: Copies 12/20."""

    def __init__(self, label: str, have: int, need: int, colour: str, width: int) -> None:
        super().__init__()
        self.label, self.have, self.need, self.colour = label, have, need, colour
        self.setFixedSize(width, S(30))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(R.font(9, R.QFont.Weight.Bold))
        done = self.have >= self.need
        p.setPen(QColor("#7CF29A") if done else QColor(200, 200, 212))
        p.drawText(QRectF(0, 0, self.width(), S(14)), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   f"{self.label}  {self.have:,}/{self.need:,}".replace(",", " "))
        bar = QRectF(0, S(17), self.width(), S(9))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 28))
        p.drawRoundedRect(bar, S(4.5), S(4.5))
        f = max(0.0, min(1.0, self.have / max(1, self.need)))
        if f > 0:
            p.setBrush(QColor("#7CF29A" if done else self.colour))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), max(S(9), bar.width() * f), bar.height()), S(4.5), S(4.5))


def special_lines(cid: str) -> list:
    sp = CARDS[cid]["spec"]
    out = []
    if sp.get("tgt") == "b":
        out.append(tr("Only goes for buildings and towers: troops can hit it freely."))
    if sp.get("fly"):
        out.append(tr("Flies: only troops that hit the air, towers and spells can touch it."))
    if sp.get("jump_river"):
        out.append(tr("Jumps over the river instead of using a bridge."))
    if sp.get("burrow"):
        out.append(tr("Can be placed anywhere on the arena: it digs there from your King Tower."))
    if sp.get("kamikaze"):
        out.append(tr("Throws itself at its target and is gone."))
    if "charge" in sp:
        out.append(tr("After running {d} tiles it charges: double damage on the next hit.", d=sp["charge"][0]))
    if "shield" in sp:
        out.append(tr("Has a shield that takes one whole hit before its health goes down."))
    if "spawn" in sp:
        out.append(tr("Makes {n} {u} every {s} s.", n=sp["spawn"][1], u=unit_name_tr(sp["spawn"][0]), s=sp["spawn"][2]))
    if "death_spawn" in sp:
        out.append(tr("Leaves {n} {u} when it falls.", n=sp["death_spawn"][1], u=unit_name_tr(sp["death_spawn"][0])))
    if "death_dmg" in sp:
        out.append(tr("Explodes when it falls."))
    if "ramp" in sp:
        out.append(tr("Its beam gets stronger the longer it holds the same target: answer it with a stun or many small troops."))
    if "slow_hit" in sp:
        out.append(tr("Each hit slows the target for a moment."))
    if "stun_hit" in sp or "stun" in sp:
        out.append(tr("Stuns: it resets charges and beams."))
    if "freeze" in sp or "freeze_hit" in sp:
        out.append(tr("Freezes everything it touches: nothing moves or attacks."))
    if "pump" in sp:
        out.append(tr("Gives you 1 Rubium every {s} s while it stands.", s=sp["pump"]))
    if "heal" in sp:
        out.append(tr("Heals the troops around it."))
    if "dash" in sp:
        out.append(tr("Dashes at targets a few tiles away and can't be hurt while dashing."))
    if "leap" in sp:
        out.append(tr("Leaps at targets 3.5 to 5 tiles away and lands with a crash."))
    if "pierce" in sp:
        out.append(tr("Its rune stone rolls through every ground troop in a line and knocks them back."))
    if "minrng" in sp:
        out.append(tr("Can't hit anything closer than {d} tiles.", d=sp["minrng"]))
    if "tower_pct" in sp and CARDS[cid]["kind"] != "spell":
        out.append(tr("Does less damage to Crown Towers."))
    if sp.get("ability"):
        out.append(tr("Mythic: press Q (or its button) in battle to use its ability. It costs {c} Rubium and comes back after {s} s.",
                      c=sp["ability"][1], s=int(sp["ability"][2])))
    if CARDS[cid]["kind"] == "spell" and float(sp.get("tower_pct", 1)) < 1 and sp.get("dmg", 0):
        out.append(tr("Crown Towers only take {p} % of its damage.", p=int(float(sp["tower_pct"]) * 100)))
    if CARDS[cid]["kind"] == "building":
        out.append(tr("Lasts {s} s, losing health as it goes.", s=sp.get("life", 30)))
    return out


def unit_name_tr(uid: str) -> str:
    from .cards import unit_name
    return unit_name(uid, fr())


class StatTable(QWidget):
    """The numbers at your level and at the next one."""

    def __init__(self, cid: str, lvl: int, width: int) -> None:
        super().__init__()
        self.cid, self.lvl = cid, lvl
        c = CARDS[cid]
        sp = c["spec"]
        rows = []
        m0, m1 = level_mult(lvl), level_mult(min(12, lvl + 1))
        if c["kind"] != "spell":
            rows.append((tr("Hit points"), int(sp.get("hp", 0) * m0), int(sp.get("hp", 0) * m1)))
            if sp.get("shield"):
                rows.append((tr("Shield"), int(sp["shield"] * m0), int(sp["shield"] * m1)))
            if sp.get("dmg"):
                rows.append((tr("Damage"), int(sp["dmg"] * m0), int(sp["dmg"] * m1)))
            if "ramp" in sp:
                rows.append((tr("Beam damage (3 stages)"), "/".join(str(int(v * m0)) for v in sp["ramp"]),
                             "/".join(str(int(v * m1)) for v in sp["ramp"])))
            if sp.get("dmg") or "ramp" in sp:
                rows.append((tr("Hit speed"), f"{sp.get('hit', 1.0):g} s", ""))
                rows.append((tr("Range"), tr("Melee") if sp.get("rng", 1) < 2 else f"{sp['rng']:g}", ""))
                rows.append((tr("Targets"), {"g": tr("Ground"), "a": tr("Air"), "ga": tr("Air and ground"),
                                             "b": tr("Buildings")}[sp.get("tgt", "g")], ""))
            if c["kind"] == "troop":
                spd = sp.get("spd", 1.0)
                rows.append((tr("Speed"), tr("Slow") if spd < 0.9 else (tr("Medium") if spd < 1.3 else (tr("Fast") if spd < 1.8 else tr("Very fast"))), ""))
                if sp.get("n", 1) > 1:
                    rows.append((tr("Count"), f"x{sp['n']}", ""))
            if sp.get("spl"):
                rows.append((tr("Splash radius"), f"{sp['spl']:g}", ""))
            if c["kind"] == "building":
                rows.append((tr("Lifetime"), f"{sp.get('life', 30)} s", ""))
        else:
            if sp.get("dmg"):
                rows.append((tr("Damage"), int(sp["dmg"] * m0), int(sp["dmg"] * m1)))
                rows.append((tr("Crown Tower damage"), int(sp["dmg"] * m0 * float(sp.get("tower_pct", 0.3))),
                             int(sp["dmg"] * m1 * float(sp.get("tower_pct", 0.3)))))
            if "dot" in sp:
                rows.append((tr("Damage a second"), int(sp["dot"][0] * m0), int(sp["dot"][0] * m1)))
                rows.append((tr("Duration"), f"{sp['dot'][1]:g} s", ""))
            rows.append((tr("Radius"), f"{sp.get('rad', 2):g}", ""))
            if "freeze" in sp:
                rows.append((tr("Freeze"), f"{sp['freeze']:g} s", ""))
            if "summon" in sp:
                rows.append((tr("Summons"), f"{sp['summon'][1]} x {unit_name_tr(sp['summon'][0])}", ""))
            if "shower" in sp:
                rows.append((tr("Summons"), f"{sp['shower'][1]} x {unit_name_tr(sp['shower'][0])}", ""))
        self.rows = rows
        self.setFixedSize(width, S(30) + S(24) * len(rows))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        R.paint_surface(p, r, S(12), 0.04, 0.0)
        p.setFont(R.font(9, R.QFont.Weight.Bold))
        p.setPen(QColor(200, 200, 212))
        w = r.width()
        p.drawText(QRectF(S(12), S(6), w * 0.5, S(18)), int(Qt.AlignmentFlag.AlignVCenter), tr("Stat"))
        p.drawText(QRectF(w * 0.5, S(6), w * 0.24, S(18)), int(Qt.AlignmentFlag.AlignVCenter), tr("Level {n}", n=self.lvl))
        if self.lvl < 12:
            p.drawText(QRectF(w * 0.74, S(6), w * 0.24, S(18)), int(Qt.AlignmentFlag.AlignVCenter), tr("Level {n}", n=self.lvl + 1))
        p.setFont(R.font(10))
        for i, (lab, a, b) in enumerate(self.rows):
            y = S(28) + i * S(24)
            if i % 2 == 0:
                p.fillRect(QRectF(S(4), y, w - S(8), S(24)), QColor(255, 255, 255, 10))
            p.setPen(QColor(220, 220, 230))
            p.drawText(QRectF(S(12), y, w * 0.5, S(24)), int(Qt.AlignmentFlag.AlignVCenter), lab)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(w * 0.5, y, w * 0.24, S(24)), int(Qt.AlignmentFlag.AlignVCenter), str(a))
            if b != "" and self.lvl < 12:
                p.setPen(QColor("#7CF29A"))
                p.drawText(QRectF(w * 0.74, y, w * 0.24, S(24)), int(Qt.AlignmentFlag.AlignVCenter), str(b))


# ------------------------------------------------------------------------------------------------ small widgets
class QuestRow(QWidget):
    def __init__(self, ctx, i: int, q: dict, width: int) -> None:
        super().__init__()
        self.ctx, self.i, self.q = ctx, i, q
        self.setFixedSize(width, S(54))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, _e) -> None:
        q = self.q
        if not q.get("claimed") and int(q.get("got", 0)) >= int(q.get("n", 1)):
            call(self.ctx, "rb_rr_quest_claim", {"i": self.i},
                 lambda ok, d: show_reward(self.ctx, (d or {}).get("got") or {}, tr("Quest done")) if ok else None)

    def paintEvent(self, _e) -> None:
        q = self.q
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 2, 0, -2)
        done = int(q.get("got", 0)) >= int(q.get("n", 1))
        R.paint_surface(p, r, S(12), 0.05, 0.0, edge=QColor("#7CF29A") if done and not q.get("claimed") else None)
        meta = econ.QUESTS.get(q.get("k"), ("{n}", "{n}", 1, {}))
        txt = (meta[1] if fr() else meta[0]).format(n=q.get("n"))
        p.setFont(R.font(10.5, R.QFont.Weight.DemiBold))
        p.setPen(QColor("#FFFFFF") if not q.get("claimed") else QColor(140, 140, 150))
        p.drawText(QRectF(r.left() + S(12), r.top() + S(4), r.width() * 0.62, S(22)), int(Qt.AlignmentFlag.AlignVCenter), txt)
        rw = meta[3]
        rtxt = "🪙 " + str(rw.get("gold", 0)) + ("  +" + tr("Wild Card") if rw.get("wild") else "")
        p.setFont(R.font(9.5))
        p.setPen(QColor("#FFD34D"))
        p.drawText(QRectF(r.left() + S(12), r.top() + S(26), r.width() * 0.6, S(20)), int(Qt.AlignmentFlag.AlignVCenter), rtxt)
        bar = QRectF(r.right() - S(150), r.top() + S(18), S(110), S(12))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(bar, S(6), S(6))
        f = min(1.0, int(q.get("got", 0)) / max(1, int(q.get("n", 1))))
        p.setBrush(QColor("#7CF29A") if done else QColor("#3D8BFF"))
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * f, bar.height()), S(6), S(6))
        p.setFont(R.font(8.5, R.QFont.Weight.Bold))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(bar, int(Qt.AlignmentFlag.AlignCenter), f"{min(int(q.get('got', 0)), int(q.get('n', 1)))}/{q.get('n')}")
        p.setFont(R.font(9.5, R.QFont.Weight.Black))
        p.setPen(QColor("#7CF29A") if done and not q.get("claimed") else QColor(150, 150, 160))
        p.drawText(QRectF(r.right() - S(36), r.top(), S(32), r.height()), int(Qt.AlignmentFlag.AlignCenter),
                   "✓" if q.get("claimed") else ("🎁" if done else ""))


class Tabs(QWidget):
    """The row of tabs at the top of Ruben Royale."""

    def __init__(self, ctx, items, cur: str, width: int, on_pick) -> None:
        super().__init__()
        self.items, self.cur, self.on_pick = items, cur, on_pick
        self.setFixedSize(width, S(40))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e) -> None:
        w = self.width() / len(self.items)
        i = int(e.position().x() // w)
        if 0 <= i < len(self.items):
            R.sfx.play("pick")
            self.on_pick(self.items[i][0])

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        R.paint_surface(p, r, S(12), 0.04, 0.0)
        w = r.width() / len(self.items)
        for i, (key, label, dot) in enumerate(self.items):
            cell = QRectF(r.left() + i * w + S(3), r.top() + S(3), w - S(6), r.height() - S(6))
            if key == self.cur:
                g = QLinearGradient(cell.topLeft(), cell.bottomLeft())
                g.setColorAt(0, QColor("#FFD34D"))
                g.setColorAt(1, QColor("#E8A51E"))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawRoundedRect(cell, S(9), S(9))
            p.setFont(R.font(9.5, R.QFont.Weight.Bold))
            p.setPen(QColor("#1B1406") if key == self.cur else QColor(220, 220, 230))
            p.drawText(cell, int(Qt.AlignmentFlag.AlignCenter), label)
            if dot:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#FF4F64"))
                p.drawEllipse(QPointF(cell.right() - S(8), cell.top() + S(7)), S(4), S(4))


class FoldHead(QWidget):
    """14.0.2: a dropdown's header: the less used parts of a page fold away. Closed again whenever you leave the page."""

    def __init__(self, ctx, key: str, title: str, summary: str, is_open: bool, width: int, hot: bool = False) -> None:
        super().__init__()
        self.ctx, self.key, self.title, self.summary, self.is_open, self.hot = ctx, key, title, summary, is_open, hot
        self._hover = False
        self.setFixedSize(width, S(36))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, _e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, _e) -> None:
        self._hover = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        R.sfx.play("pick")
        folds = getattr(self.ctx, "rr_folds", None)
        if not isinstance(folds, dict):
            folds = self.ctx.rr_folds = {}
        folds[self.key] = not self.is_open
        self.ctx.reload_page("games")

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        R.paint_surface(p, r, S(10), 0.07 if self._hover else 0.04, 0.0)
        if self.hot:
            p.setPen(QPen(QColor("#FFD34D"), S(1.2)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, S(10), S(10))
        cx, cy = r.left() + S(16), r.center().y()
        path = QPainterPath()
        k = S(4.5)
        if self.is_open:
            path.moveTo(cx - k, cy - k * 0.5)
            path.lineTo(cx + k, cy - k * 0.5)
            path.lineTo(cx, cy + k * 0.7)
        else:
            path.moveTo(cx - k * 0.5, cy - k)
            path.lineTo(cx - k * 0.5, cy + k)
            path.lineTo(cx + k * 0.7, cy)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFD34D"))
        p.drawPath(path)
        p.setFont(R.font(10.5, R.QFont.Weight.Bold))
        p.setPen(QColor(235, 235, 242))
        tr_ = r.adjusted(S(30), 0, -S(10), 0)
        p.drawText(tr_, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.title)
        if self.summary:
            tw = p.fontMetrics().horizontalAdvance(self.title)
            p.setFont(R.font(9.5))
            p.setPen(QColor("#FFD34D") if self.hot else QColor(170, 170, 185))
            sr = tr_.adjusted(tw + S(12), 0, 0, 0)
            p.drawText(sr, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                       p.fontMetrics().elidedText(self.summary, Qt.TextElideMode.ElideRight, int(sr.width())))


def fold(ctx, lay, key: str, title: str, width: int, summary: str = "", default: bool = False, hot: bool = False) -> bool:
    """14.0.2: adds a dropdown header; True when it is open (the caller then adds what is inside). Not saved: every
    dropdown is closed again (or back to its default) when you change tab, card or leave Ruben Royale."""
    folds = getattr(ctx, "rr_folds", None)
    is_open = bool(folds.get(key, default)) if isinstance(folds, dict) else default
    lay.addWidget(FoldHead(ctx, key, title, summary, is_open, width, hot))
    return is_open


def reset_folds(ctx) -> None:
    ctx.rr_folds = {}


class Curtain(QWidget):
    """14.0.2: Ruben Royale's doors. In: they are shut when you arrive, the crown and the name light up, then they swing
    open on the game. Out: they slam shut on the game and open on where you were going. Never takes a click."""

    def __init__(self, parent, entering: bool) -> None:
        super().__init__(parent)
        self.entering = entering
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(parent.rect())
        self.t0 = time.monotonic()
        self.dur = 1.25 if entering else 0.8
        self._tm = QTimer(self)
        self._tm.setInterval(16)
        self._tm.timeout.connect(self._step)
        self._tm.start()
        self.show()
        self.raise_()
        try:
            R.sfx.play("levelup" if entering else "off")
        except Exception:  # noqa: BLE001
            pass

    def _step(self) -> None:
        if time.monotonic() - self.t0 >= self.dur:
            self._tm.stop()
            self.hide()
            self.deleteLater()
            return
        try:
            self.setGeometry(self.parent().rect())
        except (RuntimeError, AttributeError):
            pass
        self.raise_()
        self.update()

    def _shut(self, t: float) -> float:
        """How shut the doors are, 0 (open) to 1 (shut), at t in 0..1."""
        if self.entering:
            if t < 0.45:
                return 1.0
            k = (t - 0.45) / 0.55
            return max(0.0, 1.0 - (k * k * (3 - 2 * k)))
        if t < 0.35:
            k = t / 0.35
            return k * k
        if t < 0.5:
            return 1.0
        k = (t - 0.5) / 0.5
        return max(0.0, 1.0 - k * k * (3 - 2 * k))

    def paintEvent(self, _e) -> None:
        t = max(0.0, min(1.0, (time.monotonic() - self.t0) / self.dur))
        shut = self._shut(t)
        if shut <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        half = w / 2 * shut
        for side in (0, 1):
            r = QRectF(0, 0, half, h) if side == 0 else QRectF(w - half, 0, half, h)
            g = QLinearGradient(r.topLeft(), r.topRight())
            dark, mid = QColor(26, 16, 44), QColor(58, 34, 92)
            g.setColorAt(0, dark if side == 0 else mid)
            g.setColorAt(1, mid if side == 0 else dark)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawRect(r)
            for k in range(1, 6):                              # gold studs and bands
                y = h * k / 6
                p.setBrush(QColor(255, 211, 77, 60))
                p.drawRect(QRectF(r.left(), y - S(2), r.width(), S(4)))
            edge = r.right() if side == 0 else r.left()
            eg = QLinearGradient(QPointF(edge - S(8), 0), QPointF(edge + S(8), 0))
            eg.setColorAt(0, QColor(255, 211, 77, 0))
            eg.setColorAt(0.5, QColor(255, 222, 120, 230))
            eg.setColorAt(1, QColor(255, 211, 77, 0))
            p.setBrush(eg)
            p.drawRect(QRectF(edge - S(8), 0, S(16), h))
        # the emblem on the seam: a crown and the name
        a = shut ** 4
        if a > 0.05:
            cx, cy = w / 2, h * 0.42
            pop = 1.0
            if self.entering:
                pop = min(1.0, t / 0.25)
                pop = 1.0 + 0.25 * math.sin(pop * math.pi) if pop < 1 else 1.0
            rad = S(46) * pop
            gl = QRadialGradient(QPointF(cx, cy), rad * 2.2)
            gl.setColorAt(0, QColor(255, 211, 77, int(150 * a)))
            gl.setColorAt(1, QColor(255, 211, 77, 0))
            p.setBrush(gl)
            p.drawEllipse(QPointF(cx, cy), rad * 2.2, rad * 2.2)
            crown = QPainterPath()
            cw = rad * 1.5
            crown.moveTo(cx - cw / 2, cy + rad * 0.45)
            crown.lineTo(cx - cw / 2, cy - rad * 0.25)
            crown.lineTo(cx - cw / 4, cy + rad * 0.05)
            crown.lineTo(cx, cy - rad * 0.55)
            crown.lineTo(cx + cw / 4, cy + rad * 0.05)
            crown.lineTo(cx + cw / 2, cy - rad * 0.25)
            crown.lineTo(cx + cw / 2, cy + rad * 0.45)
            crown.closeSubpath()
            cg = QLinearGradient(QPointF(cx, cy - rad), QPointF(cx, cy + rad))
            cg.setColorAt(0, QColor("#FFF1A8"))
            cg.setColorAt(1, QColor("#E8A51E"))
            p.setOpacity(a)
            p.setPen(QPen(QColor("#7A4A0A"), S(2)))
            p.setBrush(cg)
            p.drawPath(crown)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FF4FD8"))
            p.drawEllipse(QPointF(cx, cy + rad * 0.15), rad * 0.13, rad * 0.13)
            p.setFont(R.font(26 * min(1.0, pop), R.QFont.Weight.Black))
            p.setPen(QColor("#FFD34D"))
            p.drawText(QRectF(0, cy + rad * 0.8, w, S(48)), int(Qt.AlignmentFlag.AlignCenter), "RUBEN ROYALE")
            p.setOpacity(1.0)


def has_claimable(ctx) -> dict:
    st = state(ctx)
    out = {"battle": False, "cards": False, "road": False}
    for q in st.get("quests") or []:
        if not q.get("claimed") and int(q.get("got", 0)) >= int(q.get("n", 1)):
            out["battle"] = True
    for c in st.get("chests") or []:
        if c.get("left") is not None and int(c["left"]) <= 0:
            out["battle"] = True
    if int(st.get("free_in") or 1) <= 0:
        out["battle"] = True
    cards = st.get("cards") or {}
    gold = int(st.get("gold") or 0)
    for cid, m in cards.items():
        if m.get("new"):
            out["cards"] = True
        nx = econ.next_upgrade(cid, int(m["l"])) if cid in CARDS else None
        if nx and int(m.get("c") or 0) >= nx[0] and gold >= nx[1]:
            out["cards"] = True
    best = int(st.get("best") or 0)
    claimed = set(st.get("road") or [])
    for t, _rw in econ.road():
        if t <= best and t not in claimed:
            out["road"] = True
            break
    return out
