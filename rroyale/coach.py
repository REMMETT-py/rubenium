"""The coach: in your first battles (and in practice), one short tip at a time about what is happening right now,
so a battle reads as decisions instead of random card spam. Every tip is shown at most once or twice a battle,
never more than one every 9 seconds, and can be turned off in the Book tab's battle settings.
"""
from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPen

from .cards import CARDS
from .sim import RIVER_BOT, RIVER_TOP, RUB, RUB_MAX, TOWER, TPS

tr = None


def bind(fn) -> None:
    global tr
    tr = fn


class Coach:
    GAP = 9 * TPS            # at least this long between two tips
    SHOW = 5 * TPS           # how long a tip stays

    def __init__(self, me: int) -> None:
        self.me = me
        self.text = ""
        self.kind = "tip"
        self.shown_at = -10_000
        self.last_at = -10_000
        self.count = {}
        self.full_since = None
        self.plays = []           # ticks of my recent plays
        self.enemy_push = False
        self.defended = 0

    def _say(self, m, key: str, text: str, kind: str = "tip", most: int = 1) -> None:
        if self.count.get(key, 0) >= most or m.tick - self.last_at < self.GAP:
            return
        self.count[key] = self.count.get(key, 0) + 1
        self.text, self.kind = text, kind
        self.shown_at = self.last_at = m.tick

    def event(self, m, ev) -> None:
        if ev[0] == "play" and ev[1] == self.me:
            self.plays.append(m.tick)

    def update(self, view, m) -> None:
        if m.over or m.tick < 3 * TPS:
            return
        me, op = m.teams[self.me], m.teams[1 - self.me]
        my_side = (lambda y: y > RIVER_BOT) if self.me == 0 else (lambda y: y < RIVER_TOP)
        # 1. Rubium full
        if me.rub >= RUB_MAX:
            self.full_since = self.full_since if self.full_since is not None else m.tick
            if m.tick - self.full_since > 2 * TPS:
                self._say(m, "full", tr("Your Rubium is full: play a card, or what fills from now on is lost."), most=2)
        else:
            self.full_since = None
        # 2. they are attacking: enemy ground troops on my half
        foes = [e for e in m.ents if e.alive and e.team != self.me and e.kind != TOWER and my_side(e.y)]
        mine_near = [e for e in m.ents if e.alive and e.team == self.me and e.kind != TOWER and my_side(e.y)]
        if foes:
            if any(getattr(e, "cid", None) == "vault_giant" for e in foes):        # 15.2.6: no building yet to pull it away
                msg = tr("A Vault Giant only attacks buildings: it ignores your troops. Without a building to pull it "
                         "away, kill it with damage: Gilded Brute or Key Knight in front, Crystal Sharpshooter behind.")
                self._say(m, "vgiant", msg, "warn")
            if not self.enemy_push:
                self.enemy_push = True
                self.push_value = sum(CARDS.get(e.cid, {}).get("cost", 1) for e in foes if getattr(e, "cid", None) in CARDS)
            if not mine_near and me.rub >= 3 * RUB:
                left = (foes[0].x < 9) == (self.me == 0)
                msg = tr("They are attacking your left tower! Place a defender between your two towers: it pulls the "
                         "attacker into the fire of both.") if left else \
                    tr("They are attacking your right tower! Place a defender between your two towers: it pulls the "
                       "attacker into the fire of both.")
                self._say(m, "defend", msg, "warn", most=2)
        elif self.enemy_push:
            self.enemy_push = False                      # their push is over
            survivors = [e for e in m.ents if e.alive and e.team == self.me and e.kind != TOWER]
            if survivors:
                self._say(m, "counter", tr("Good defence! Your troops that survived keep walking: add one card behind them "
                                           "for a cheap counter-attack."), "good", most=2)
        # 3. spam: 3 cards in 5 seconds with nothing to answer
        self.plays = [t for t in self.plays if m.tick - t < 5 * TPS]
        if len(self.plays) >= 3 and not foes:
            self._say(m, "spam", tr("Easy! Three cards in a row with nothing to answer leaves you empty when they attack. "
                                    "Wait for their move, then answer it."), "warn")
        # 4. they are low: attack now
        try:
            theirs = view._their_rubium()
        except Exception:  # noqa: BLE001
            theirs = 5
        if theirs <= 2.5 and me.rub >= 6 * RUB and not foes:
            self._say(m, "low", tr("They have spent almost all their Rubium: this is a good moment to attack."), "good", most=2)
        # 5. double Rubium starts
        if m.tick == 2400 + 1:
            self._say(m, "double", tr("Last minute: Rubium fills twice as fast. Big pushes are possible now."), "tip")

    def paint(self, view, p) -> None:
        m = view.m
        if not self.text or m.tick - self.shown_at > self.SHOW:
            return
        ts = view.ts
        ar = view.arena_rect()
        age = (m.tick - self.shown_at) / float(TPS)
        a = min(1.0, age * 4) * min(1.0, (self.SHOW / TPS - age) * 2)
        col = {"warn": QColor("#FF9AA6"), "good": QColor("#7CF29A")}.get(self.kind, QColor("#FFE9A8"))
        p.save()
        p.setOpacity(max(0.0, a))
        f = view._f(ts * 0.46)
        p.setFont(f)
        w = min(ar.width() - ts * 1.0, ts * 15.5)
        inner = w - ts * 1.6
        th = p.fontMetrics().boundingRect(QRectF(0, 0, inner, 4000).toRect(), int(Qt.TextFlag.TextWordWrap), self.text).height()
        top = view.to_screen(9, 18.0 if view.me == 0 else 14.0)[1]
        box = QRectF(ar.center().x() - w / 2, top, w, th + ts * 0.7)
        p.setPen(QPen(col, max(1.5, ts * 0.07)))
        p.setBrush(QColor(14, 10, 22, 230))
        p.drawRoundedRect(box, ts * 0.4, ts * 0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(QRectF(box.left() + ts * 0.55, box.center().y() - ts * 0.15, ts * 0.3, ts * 0.3))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(box.left() + ts * 1.1, box.top() + ts * 0.35, inner, th + 2),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.text)
        p.restore()
