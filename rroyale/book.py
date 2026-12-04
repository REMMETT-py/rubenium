"""The Strategy Book (the Help tab): one page to start, then one page per arena, each opening when you reach that
arena. Parchment pages with a picture drawn on the arena itself, two cards shown live, and a page that turns.
English or French from the switch at the top, whatever language the app is in.
"""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QWidget

from . import art
from .book_pages import PAGES
from .cards import ARENAS, CARDS
from .preview import CardPreview

R = None
INK = "#3B2A16"
INK_DIM = "#6B5434"
INK_HEAD = "#7A2E12"


def bind(mod) -> None:
    global R
    R = mod


def S(v):
    return R.S(v)


def unlocked(st: dict, i: int) -> bool:
    a = PAGES[i]["arena"]
    if a <= 1:
        return True
    best = int(st.get("best") or st.get("trophies") or 0)
    return best >= ARENAS[a - 1]["at"]


def new_pages(ctx, st: dict) -> list:
    """Pages open but never read (for the red dot on the tab)."""
    seen = set(ctx.cfg.get("rr_book_seen") or [0])
    return [i for i in range(len(PAGES)) if unlocked(st, i) and i not in seen]


# ------------------------------------------------------------------------------------------------ the picture
class Diagram(QWidget):
    """A slice of the page's arena with towers, troops, arrows, circles and labels."""

    def __init__(self, page: dict, lang: str, width: int) -> None:
        super().__init__()
        self.page, self.lang = page, lang
        y0, y1 = page.get("window", (0, 32))
        self.y0, self.y1 = y0, y1
        self.ts = width / 18.0
        h = (y1 - y0) * self.ts
        if h > S(330):                                   # tall slices are drawn narrower, centred
            self.ts = S(330) / (y1 - y0)
        self.setFixedSize(width, int((y1 - y0) * self.ts))
        self.pm = None
        self.t0 = time.monotonic()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ts = self.ts
        bw = 18 * ts
        ox = (self.width() - bw) / 2
        oy = -self.y0 * ts
        n = max(1, self.page["arena"])
        dev = max(1.0, self.devicePixelRatioF())
        if self.pm is None:
            self.pm = art.arena_floor(n, bw, 32 * ts, ts, dev)
        clip = QRectF(ox, 0, bw, self.height())
        p.save()
        path_r = clip.adjusted(1, 1, -1, -1)
        p.setClipRect(path_r)
        p.drawPixmap(QPointF(ox, oy), self.pm)
        t = time.monotonic() - self.t0

        def xy(x, y):
            return QPointF(ox + x * ts, oy + y * ts)
        labels = []
        for st in self.page["diagram"]:
            k = st[0]
            if k == "zone":
                _, x, y, w, h, col = st
                c = QColor(col)
                p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 200), max(1.0, ts * 0.08), Qt.PenStyle.DashLine))
                p.setBrush(QColor(c.red(), c.green(), c.blue(), 45))
                p.drawRoundedRect(QRectF(xy(x, y), xy(x + w, y + h)), ts * 0.3, ts * 0.3)
        for st in self.page["diagram"]:
            k = st[0]
            if k == "tower":
                _, kind, x, y, team = st
                c = xy(x, y)
                art.draw_tower(p, kind, c.x(), c.y(), ts, team, n, t)
            elif k == "unit":
                _, uid, x, y, team = st
                c = xy(x, y)
                art.draw_unit(p, uid, c.x(), c.y(), art.unit_px(uid, ts), art.team_col(team), t * 3)
            elif k == "bld":
                _, uid, x, y, team = st
                c = xy(x, y)
                art.draw_building(p, uid, c.x(), c.y(), ts * 2.2, art.team_col(team), t)
            elif k == "ring":
                _, x, y, r, col = st
                pul = 0.75 + 0.25 * math.sin(t * 3)
                c = QColor(col)
                p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), int(230 * pul)), max(1.5, ts * 0.12)))
                p.setBrush(QColor(c.red(), c.green(), c.blue(), 40))
                p.drawEllipse(xy(x, y), r * ts, r * ts)
            elif k == "arrow":
                _, x1, y1, x2, y2, col = st
                self._arrow(p, xy(x1, y1), xy(x2, y2), QColor(col), ts, t)
            elif k == "label":
                labels.append(st)
        for _, x, y, en, frt in labels:                  # labels last, on top of everything
            text = frt if self.lang == "fr" else en
            f = QFont()
            f.setPixelSize(max(9, int(ts * 0.62)))
            f.setBold(True)
            p.setFont(f)
            fm = p.fontMetrics()
            w = fm.horizontalAdvance(text) + ts * 0.8
            c = xy(x, y)
            box = QRectF(c.x() - w / 2, c.y() - ts * 0.55, w, ts * 1.1)
            box.moveLeft(max(ox + 2, min(ox + bw - w - 2, box.left())))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(12, 9, 20, 215))
            p.drawRoundedRect(box, ts * 0.4, ts * 0.4)
            p.setPen(QColor("#FFF4D6"))
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)
        p.restore()
        p.setPen(QPen(QColor(INK), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(clip.adjusted(1, 1, -1, -1), S(6), S(6))

    @staticmethod
    def _arrow(p, a: QPointF, b: QPointF, col: QColor, ts: float, t: float) -> None:
        dx, dy = b.x() - a.x(), b.y() - a.y()
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        p.setPen(QPen(QColor(0, 0, 0, 120), max(2.0, ts * 0.28), cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(a, b)
        p.setPen(QPen(col, max(1.5, ts * 0.16), Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        pen = p.pen()
        pen.setDashOffset(-t * 6)
        p.setPen(pen)
        p.drawLine(a, QPointF(b.x() - ux * ts * 0.4, b.y() - uy * ts * 0.4))
        s = ts * 0.6
        tip = b
        left = QPointF(b.x() - ux * s - uy * s * 0.6, b.y() - uy * s + ux * s * 0.6)
        right = QPointF(b.x() - ux * s + uy * s * 0.6, b.y() - uy * s - ux * s * 0.6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawPolygon(QPolygonF([tip, left, right]))


# ------------------------------------------------------------------------------------------------ a page
class Paper(QWidget):
    """One page of the book: parchment, ink, a picture, sections and two live cards."""

    def __init__(self, book, index: int, lang: str, width: int, height: int = 0, measure: bool = False) -> None:
        super().__init__()
        self.book, self.index, self.lang = book, index, lang
        self.measure = measure                    # 14.0.2: only measuring the height: no live previews
        self.setFixedWidth(width)
        pg = PAGES[index]
        L = (lambda pair: pair[1] if lang == "fr" else pair[0])
        pad = S(26)
        inner = width - 2 * pad
        lay = R.vbox(self, 8, (pad, S(22), pad, S(26)))
        self.diagram = None
        self.previews = []
        if not unlocked(book.st, index):
            a = ARENAS[pg["arena"] - 1]
            lay.addWidget(R.Label(L(pg["chapter"]), 10.5, INK_DIM, wrap_w=inner))
            lay.addWidget(R.Label(L(pg["title"]), 19, INK_HEAD, bold=True, wrap_w=inner))
            lay.addSpacing(S(12))
            lock = ("This page opens when you reach Arena {n}: {name} ({t} trophies)." if lang != "fr" else
                    "Cette page s'ouvre quand tu atteins l'arène {n} : {name} ({t} trophées).")
            lay.addWidget(R.Label(lock.format(n=a["n"], name=a["fr" if lang == "fr" else "en"], t=a["at"]), 12.5, INK,
                                  bold=True, wrap_w=inner))
            lay.addWidget(R.Label(("Keep playing well: every arena opens a new strategy page." if lang != "fr"
                                   else "Continue à bien jouer : chaque arène ouvre une nouvelle page de stratégie."),
                                  11, INK_DIM, wrap_w=inner))
            self.locked = True
            lay.addStretch(1)
        else:
            self.locked = False
            lay.addWidget(R.Label(L(pg["chapter"]), 10.5, INK_DIM, wrap_w=inner))
            lay.addWidget(R.Label(L(pg["title"]), 20, INK_HEAD, bold=True, wrap_w=inner))
            lay.addWidget(R.Label(L(pg["intro"]), 12, INK, wrap_w=inner))
            lay.addSpacing(S(4))
            self.diagram = Diagram(pg, lang, inner)
            lay.addWidget(self.diagram)
            lay.addWidget(R.Label(L(pg["caption"]), 10.5, INK_DIM, wrap_w=inner))
            for head, body in pg["sections"]:
                lay.addSpacing(S(4))
                lay.addWidget(R.Label(L(head), 13.5, INK_HEAD, bold=True, wrap_w=inner))
                lay.addWidget(R.Label(L(body), 11.5, INK, wrap_w=inner))
            lay.addSpacing(S(6))
            lay.addWidget(R.Label("Cards in action" if lang != "fr" else "Les cartes en action", 13.5, INK_HEAD, bold=True))
            row = R.hbox(spacing=12)
            pw = int((inner - S(12)) / 2)
            for cid in pg["cards"]:
                col = R.vbox(spacing=4)
                if self.measure:
                    pv = QWidget()
                    pv.setFixedSize(pw, int(pw * 0.62))
                else:
                    pv = CardPreview(cid, pw, int(pw * 0.62), label_fn=lambda s: s)
                    self.previews.append(pv)
                col.addWidget(pv)
                c = CARDS[cid]
                col.addWidget(R.Label(c["fr" if lang == "fr" else "en"], 12, INK_HEAD, bold=True))
                col.addWidget(R.Label(c["ffr" if lang == "fr" else "fen"], 10.5, INK_DIM, wrap_w=pw))
                row.addLayout(col)
            lay.addLayout(row)
            lay.addStretch(1)
        self.adjustSize()
        self.natural = self.sizeHint().height()
        if height:
            self.setFixedHeight(max(height, self.natural))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0.0, QColor("#E9D7AE"))
        g.setColorAt(0.06, QColor("#F6EAC9"))
        g.setColorAt(0.94, QColor("#F6EAC9"))
        g.setColorAt(1.0, QColor("#E2CC9C"))
        p.setPen(QPen(QColor("#B8996A"), 1.5))
        p.setBrush(g)
        p.drawRoundedRect(r, S(10), S(10))
        p.setPen(QPen(QColor(122, 46, 18, 60), 1))
        p.drawRoundedRect(r.adjusted(S(10), S(10), -S(10), -S(10)), S(6), S(6))
        p.setPen(QColor(INK_DIM))
        f = QFont()
        f.setPixelSize(S(11))
        p.setFont(f)
        p.drawText(QRectF(r.left(), r.bottom() - S(22), r.width(), S(16)), int(Qt.AlignmentFlag.AlignCenter),
                   "— %d —" % (self.index + 1))


# ------------------------------------------------------------------------------------------------ the turning page
class Flip(QWidget):
    """The old page turning over the new one (from the right edge for next, from the left for back)."""

    def __init__(self, parent, old: QPixmap, new: QPixmap, forward: bool, done) -> None:
        super().__init__(parent)
        self.old, self.new, self.forward, self.done = old, new, forward, done
        self.t0 = time.monotonic()
        self.dur = 0.42
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._t = QTimer(self)
        self._t.setInterval(16)
        self._t.timeout.connect(self._tick)
        self._t.start()

    def _tick(self) -> None:
        if time.monotonic() - self.t0 >= self.dur:
            self._t.stop()
            self.hide()
            self.deleteLater()
            self.done()
            return
        self.update()

    def paintEvent(self, _e) -> None:
        k = min(1.0, (time.monotonic() - self.t0) / self.dur)
        k = 1 - (1 - k) ** 2
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        dpr = max(1.0, self.old.devicePixelRatio())
        p.drawPixmap(0, 0, self.new)
        edge = w * (1 - k) if self.forward else w * k          # where the turning page ends
        if self.forward:
            src = QRectF(0, 0, edge * dpr, self.old.height())
            p.drawPixmap(QRectF(0, 0, edge, self.old.height() / dpr), self.old, src)
        else:
            src = QRectF(edge * dpr, 0, (w - edge) * dpr, self.old.height())
            p.drawPixmap(QRectF(edge, 0, w - edge, self.old.height() / dpr), self.old, src)
        back = min(w * 0.18, w * 0.5 * math.sin(k * math.pi))  # the back of the lifted page, a lighter strip
        if back > 1:
            x0 = edge if self.forward else edge - back
            g = QLinearGradient(QPointF(x0, 0), QPointF(x0 + back, 0))
            if self.forward:
                g.setColorAt(0, QColor(250, 240, 215, 255))
                g.setColorAt(1, QColor(214, 192, 150, 255))
            else:
                g.setColorAt(0, QColor(214, 192, 150, 255))
                g.setColorAt(1, QColor(250, 240, 215, 255))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawRect(QRectF(x0, 0, back, h))
            sh = QLinearGradient(QPointF(edge, 0), QPointF(edge + (S(26) if self.forward else -S(26)), 0))
            sh.setColorAt(0, QColor(0, 0, 0, 90))
            sh.setColorAt(1, QColor(0, 0, 0, 0))
            p.setBrush(sh)
            if self.forward:
                p.drawRect(QRectF(edge + back, 0, S(26), h))
            else:
                p.drawRect(QRectF(edge - back - S(26), 0, S(26), h))


# ------------------------------------------------------------------------------------------------ the book
class StrategyBook(QWidget):
    _height_cache = {}

    def __init__(self, ctx, st: dict, width: int) -> None:
        super().__init__()
        self.ctx, self.st = ctx, st
        self.W = width
        self.setFixedWidth(width)
        self.lang = str(ctx.cfg.get("rr_book_lang") or ("fr" if _is_fr() else "en"))
        self.index = int(getattr(ctx, "rr_book_page", -1))
        if self.index < 0 or self.index >= len(PAGES):
            fresh = new_pages(ctx, st)
            self.index = fresh[0] if fresh else 0
        self.busy = False
        lay = R.vbox(self, 10, (0, 0, 0, 0))
        top = R.hbox(spacing=8)
        top.addWidget(R.Label(self._t("Strategy book", "Livre de stratégie"), 17, "#FFE9A8", bold=True), 1)
        self.b_en = R.Button("English", "primary" if self.lang == "en" else "ghost", 30)
        self.b_fr = R.Button("Français", "primary" if self.lang == "fr" else "ghost", 30)
        self.b_en.clicked.connect(lambda: self.set_lang("en"))
        self.b_fr.clicked.connect(lambda: self.set_lang("fr"))
        top.addWidget(self.b_en)
        top.addWidget(self.b_fr)
        lay.addLayout(top)
        self.sub = R.Label("", 10.5, R.TEXT_DIM, wrap_w=width)
        lay.addWidget(self.sub)
        self.pips = Pips(self, width)
        lay.addWidget(self.pips)
        nav = R.hbox(spacing=8)
        self.prev = R.Button("◀  " + self._t("Back", "Retour"), "ghost", 36)
        self.prev.clicked.connect(lambda: self.turn(self.index - 1))
        nav.addWidget(self.prev)
        self.where = R.Label("", 11.5, "#FFFFFF", bold=True, align=Qt.AlignmentFlag.AlignCenter)
        nav.addWidget(self.where, 1)
        self.next = R.Button(self._t("Next", "Suivante") + "  ▶", "primary", 36)
        self.next.clicked.connect(lambda: self.turn(self.index + 1))
        nav.addWidget(self.next)
        lay.addLayout(nav)
        self.holder = QWidget()
        self.holder.setFixedWidth(width)
        self.page_h = self._page_height()
        self.holder.setFixedHeight(self.page_h)
        lay.addWidget(self.holder)
        self.paper = None
        self._show(self.index)
        self.adjustSize()
        self.setFixedHeight(self.sizeHint().height())
        self._tick = QTimer(self)
        self._tick.setInterval(50)
        self._tick.timeout.connect(self._redraw)
        self._tick.start()

    def _t(self, en: str, frt: str) -> str:
        return frt if self.lang == "fr" else en

    def _page_height(self) -> int:
        """Every page has the same height (the tallest), so turning never jumps the screen."""
        key = (self.W, self.lang)
        h = StrategyBook._height_cache.get(key)
        if h is None:
            h = 0
            for i in range(len(PAGES)):
                st_all = {"best": 99999}
                fake = type("B", (), {"st": st_all})()
                pp = Paper(fake, i, self.lang, self.W, measure=True)
                h = max(h, pp.natural)
                for pv in pp.previews:
                    pv.timer.stop()
                pp.deleteLater()
            StrategyBook._height_cache[key] = h
        return h

    def _redraw(self) -> None:
        try:
            if self.paper is not None and self.paper.diagram is not None and self.isVisible():
                self.paper.diagram.update()
        except RuntimeError:
            self._tick.stop()

    def _show(self, i: int) -> None:
        if self.paper is not None:
            for pv in self.paper.previews:
                pv.timer.stop()
            self.paper.setParent(None)
            self.paper.deleteLater()
        self.index = i
        self.ctx.rr_book_page = i
        self.paper = Paper(self, i, self.lang, self.W, self.page_h)
        self.paper.setParent(self.holder)
        self.paper.move(0, 0)
        self.paper.show()
        if unlocked(self.st, i):
            seen = set(self.ctx.cfg.get("rr_book_seen") or [0])
            seen.add(i)
            self.ctx.cfg["rr_book_seen"] = sorted(seen)
        n_open = sum(1 for k in range(len(PAGES)) if unlocked(self.st, k))
        self.where.set_text(self._t("Page {a} of {b}", "Page {a} sur {b}").format(a=i + 1, b=len(PAGES)))
        self.sub.set_text(self._t("{n} of {m} pages open. A new page opens with each new arena.",
                                  "{n} pages ouvertes sur {m}. Chaque nouvelle arène ouvre une nouvelle page.")
                          .format(n=n_open, m=len(PAGES)))
        self.prev.setEnabled(i > 0)
        self.next.setEnabled(i < len(PAGES) - 1)
        self.pips.update()

    def turn(self, i: int) -> None:
        if i < 0 or i >= len(PAGES) or i == self.index:
            return
        fl = getattr(self, "flip", None)
        if fl is not None:                                   # a quick second click finishes the turn under way
            try:
                fl._t.stop()
                fl.hide()
                fl.deleteLater()
            except RuntimeError:
                pass
            self.flip = None
            self.busy = False
        forward = i > self.index
        old = self.paper.grab() if self.paper is not None else None
        self._show(i)
        R.sfx.play("pick")
        if old is None:
            return
        new = self.paper.grab()
        self.busy = True

        def done() -> None:
            self.busy = False
            self.flip = None
        fl = Flip(self.holder, old, new, forward, done)
        self.flip = fl
        fl.setGeometry(0, 0, self.W, self.page_h)
        fl.show()
        fl.raise_()

    def set_lang(self, lang: str) -> None:
        if lang == self.lang:
            return
        self.ctx.cfg["rr_book_lang"] = lang
        from . import hub
        hub.refresh(self.ctx)


def _is_fr() -> bool:
    try:
        from .hub import fr
        return bool(fr())
    except Exception:  # noqa: BLE001
        return False


class Pips(QWidget):
    """One mark per page: the arena's colour when open (a dot when unread), grey and locked when not. Click to go."""

    def __init__(self, book: StrategyBook, width: int) -> None:
        super().__init__()
        self.book = book
        self.setFixedSize(width, S(34))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _rects(self):
        n = len(PAGES)
        gap = S(5)
        w = (self.width() - gap * (n - 1)) / n
        return [QRectF(i * (w + gap), 0, w, self.height()) for i in range(n)]

    def mousePressEvent(self, e) -> None:
        for i, r in enumerate(self._rects()):
            if r.contains(e.position()):
                self.book.turn(i)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        seen = set(self.book.ctx.cfg.get("rr_book_seen") or [0])
        f = QFont()
        f.setPixelSize(S(11))
        f.setBold(True)
        p.setFont(f)
        for i, r in enumerate(self._rects()):
            a = PAGES[i]["arena"]
            open_ = unlocked(self.book.st, i)
            col = QColor(ARENAS[a - 1]["accent"]) if a >= 1 else QColor("#FFE9A8")
            cur = i == self.book.index
            p.setPen(QPen(QColor("#FFFFFF") if cur else QColor(255, 255, 255, 40), 2 if cur else 1))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 200 if open_ else 35))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), S(6), S(6))
            p.setPen(QColor("#1A1222") if open_ else QColor(255, 255, 255, 90))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), ("★" if a == 0 else str(a)) if open_ else "🔒")
            if open_ and i not in seen:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#FF4A5C"))
                p.drawEllipse(QPointF(r.right() - S(5), r.top() + S(5)), S(4), S(4))
