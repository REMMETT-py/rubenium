"""Ruben Royale: the guided first battle and the training camp drills. Local only: the director moves the story
on, spawns the enemy troops it needs and checks what the player did."""
from __future__ import annotations

import time

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPen

from .sim import RUB, TOWER, TPS

R = None


def tr(_text: str, **kw) -> str:
    from . import view
    return view.tr(_text, **kw)


TUT_DECK = ["key_knight", "vault_giant", "gilded_brute", "coin_archers", "spark_arrows", "coin_cannon", "pocket_bomber", "ember_orb"]
FOE_DECK = ["key_knight", "frost_moths", "ribbon_imps", "vault_giant", "coin_archers", "pocket_bomber", "spark_arrows", "gilded_brute"]


class Director:
    """Shared bits: one short line at the top of the arena, enemy spawns, the step machine. 15.0: a step can hold the
    battle still until the player does the one thing it asks (hold = True), with a hand showing the move."""
    key = ""

    def __init__(self) -> None:
        self.step = 0
        self.t_step = 0
        self.text = ""
        self.sub = ""
        self.arrow = None              # ("card", i) or ("tile", x, y)
        self.kills = 0
        self.spells_hit = 0
        self.played_cards = []
        self.ok = False
        self.hold = False              # the battle waits for the player
        self.want = None               # (card, x, y): the move a held step asks for
        self.callout = None            # ("rub" | "next" | "timer" | ..., text): a bubble on a part of the screen
        self.dots = 0                  # steps shown as dots under the line (0: none)
        self.t_text = 0.0

    def config(self, st) -> dict:
        return dict(mode="tutorial", seed=4242, decks=[list(TUT_DECK), list(FOE_DECK)], levels=[{c: 3 for c in TUT_DECK},
                    {c: 2 for c in FOE_DECK}], king_lvls=(3, 2), cap=3, me=0, arena=1,
                    names=(str(st.get("name") or tr("You")), tr("Training bot")), trophies=(None, None))

    def spawn(self, m, cid, x, y) -> None:
        m._deploy(1, cid, x, y, False)

    def go(self, n: int, m) -> None:
        self.step = n
        self.t_step = m.tick

    def say(self, view, text: str, sub: str = "") -> None:
        if text != self.text:
            self.t_text = view.T
        self.text, self.sub = text, sub

    def played(self, view, cid, x, y) -> None:
        self.played_cards.append(cid)
        if self.hold and self.want is not None and cid == self.want[0]:
            self.hold = False                                  # the move is in: the battle goes on
            self.want = None
            self.arrow = None

    def allow(self, view, cid, x, y):
        """None: fine. A text: refused, and why (only while a step holds the battle for one move)."""
        if not self.hold or self.want is None:
            return None
        c, tx, ty = self.want
        if cid != c:
            return tr("Play the glowing card")
        if tx is not None and math.hypot(x - tx, y - ty) > 3.2:
            return tr("Drop it on the glowing circle")
        return None

    def count_kills(self, m) -> None:
        for ev in m.events or ():
            if ev[0] == "death" and ev[5] == 1:
                self.kills += 1

    def paint(self, view, p) -> None:
        if getattr(view.m, "over", False):                    # the result screen gets the whole arena
            return
        ts = view.ts
        ar = view.arena_rect()
        T = view.T
        p.save()
        if self.text:                                          # one line (two at most) at the top of the arena
            f_main, f_sub = view._f(ts * 0.62), view._f(ts * 0.42, False)
            w = min(ar.width() - ts * 1.2, ts * 16.5)
            p.setFont(f_main)
            fm = p.fontMetrics()
            flags = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap)
            h_main = fm.boundingRect(QRectF(0, 0, w - ts * 1.0, 4000).toRect(), flags, self.text).height()
            h_sub = 0
            if self.sub:
                p.setFont(f_sub)
                h_sub = p.fontMetrics().boundingRect(QRectF(0, 0, w - ts * 1.0, 4000).toRect(), flags, self.sub).height()
            h = h_main + (h_sub + ts * 0.15 if self.sub else 0) + ts * (0.75 + (0.45 if self.dots else 0))
            pop = min(1.0, (T - self.t_text) / 0.25)
            scale = 0.92 + 0.08 * (1 - (1 - pop) ** 3)
            cx, top = ar.center().x(), view.to_screen(9, 8.2)[1] - h / 2      # between their towers and the river
            r = QRectF(cx - w / 2, top, w, h)
            p.translate(cx, top)
            p.scale(scale, scale)
            p.translate(-cx, -top)
            p.setOpacity(0.35 + 0.65 * pop)
            p.setPen(QPen(QColor(255, 211, 77, 220), max(1.5, ts * 0.09)))
            p.setBrush(QColor(14, 10, 24, 235))
            p.drawRoundedRect(r, ts * 0.6, ts * 0.6)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(f_main)
            p.drawText(QRectF(r.left() + ts * 0.5, r.top() + ts * 0.35, w - ts * 1.0, h_main + 2), flags, self.text)
            if self.sub:
                p.setPen(QColor(255, 226, 150))
                p.setFont(f_sub)
                p.drawText(QRectF(r.left() + ts * 0.5, r.top() + ts * 0.5 + h_main, w - ts * 1.0, h_sub + 2), flags, self.sub)
            if self.dots:
                n, cur = self.dots, self.dot_now()
                y = r.bottom() - ts * 0.38
                for k in range(n):
                    x = cx + (k - (n - 1) / 2) * ts * 0.42
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#FFD34D") if k < cur else (QColor(255, 255, 255, 200) if k == cur else QColor(255, 255, 255, 60)))
                    p.drawEllipse(QPointF(x, y), ts * (0.11 if k != cur else 0.14), ts * (0.11 if k != cur else 0.14))
            p.resetTransform()
            p.setOpacity(1.0)
        k = 0.5 + 0.5 * math.sin(T * 6)
        card_r = None
        if self.want is not None:                              # the card to play glows, the others step back
            try:
                slot = view.m.teams[view.me].hand.index(self.want[0])
            except ValueError:
                slot = None
            for i, cr in enumerate(view.hand_rects):
                if i != slot:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(0, 0, 0, 120))
                    p.drawRoundedRect(cr, ts * 0.25, ts * 0.25)
            if slot is not None and slot < len(view.hand_rects):
                card_r = view.hand_rects[slot]
                p.setPen(QPen(QColor(255, 211, 77, int(160 + 90 * k)), max(2.0, ts * 0.16)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(card_r.adjusted(-ts * 0.15, -ts * 0.15, ts * 0.15, ts * 0.15), ts * 0.3, ts * 0.3)
        tgt = None
        if self.want is not None and self.want[1] is not None:
            tgt = view.to_screen(self.want[1], self.want[2])
        elif self.arrow is not None and self.arrow[0] == "tile":
            tgt = view.to_screen(self.arrow[1], self.arrow[2])
        if tgt is not None:                                    # the glowing circle where it goes
            c = QPointF(*tgt)
            for rr, a in ((1.35 + 0.15 * k, 50), (1.0, 110)):
                p.setPen(QPen(QColor(255, 211, 77, 230), max(2.0, ts * 0.1), Qt.PenStyle.DashLine))
                p.setBrush(QColor(255, 211, 77, a // 3))
                p.drawEllipse(c, ts * rr, ts * rr)
        if card_r is not None and tgt is not None and view.sel < 0:     # a hand shows the move, again and again
            ph = (T * 0.75) % 1.0
            a0, a1 = card_r.center(), QPointF(*tgt)
            e = min(1.0, ph / 0.7)
            e = e * e * (3 - 2 * e)
            pos = QPointF(a0.x() + (a1.x() - a0.x()) * e, a0.y() + (a1.y() - a0.y()) * e)
            fade = 1.0 if ph < 0.8 else max(0.0, 1 - (ph - 0.8) / 0.2)
            p.setOpacity(fade)
            p.setPen(QPen(QColor(255, 255, 255, 120), max(1.5, ts * 0.07), Qt.PenStyle.DotLine))
            p.drawLine(a0, pos)
            self._paint_hand(p, pos, ts, ph > 0.7)
            p.setOpacity(1.0)
        if self.callout is not None:                           # a bubble pointing at one part of the screen
            key, txt = self.callout
            spot = next((r for r, kk in getattr(view, "spots", []) if kk == key), None)
            if spot is not None:
                p.setFont(view._f(ts * 0.42))
                fm = p.fontMetrics()
                bw = min(ts * 9, fm.horizontalAdvance(txt) + ts * 0.9)
                bh = fm.boundingRect(QRectF(0, 0, bw - ts * 0.6, 400).toRect(), int(Qt.TextFlag.TextWordWrap), txt).height() + ts * 0.5
                bx = max(ar.left() + ts * 0.2, min(spot.center().x() - bw / 2, ar.right() - bw - ts * 0.2))
                below = spot.center().y() < view.height() / 2
                if below:                                      # a part at the top: the bubble hangs under it
                    by = spot.bottom() + ts * (0.45 + 0.12 * k)
                else:                                          # at the bottom: above the cards, pointing down
                    top_of = min([spot.top()] + [r.top() for r in view.hand_rects])
                    by = top_of - bh - ts * (0.55 + 0.12 * k)
                b = QRectF(bx, by, bw, bh)
                p.setPen(QPen(QColor(255, 79, 216, int(170 + 80 * k)), max(2.0, ts * 0.12)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(spot.adjusted(-ts * 0.1, -ts * 0.1, ts * 0.1, ts * 0.1), ts * 0.3, ts * 0.3)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 79, 216))
                p.drawRoundedRect(b, ts * 0.3, ts * 0.3)
                from PyQt6.QtGui import QPolygonF
                tx = max(b.left() + ts * 0.4, min(spot.center().x(), b.right() - ts * 0.4))
                if below:
                    p.drawPolygon(QPolygonF([QPointF(tx - ts * 0.25, b.top() + 1), QPointF(tx + ts * 0.25, b.top() + 1),
                                             QPointF(tx, b.top() - ts * 0.3)]))
                else:
                    p.drawPolygon(QPolygonF([QPointF(tx - ts * 0.25, b.bottom() - 1), QPointF(tx + ts * 0.25, b.bottom() - 1),
                                             QPointF(tx, b.bottom() + ts * 0.3)]))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(b.adjusted(ts * 0.3, ts * 0.25, -ts * 0.3, -ts * 0.25),
                           int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), txt)
        if self.arrow is not None and self.arrow[0] == "card" and self.want is None and self.arrow[1] < len(view.hand_rects):
            cr = view.hand_rects[self.arrow[1]]
            p.setPen(QPen(QColor(255, 211, 77, int(150 + 100 * k)), max(2.0, ts * 0.15)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(cr.adjusted(-ts * 0.15, -ts * 0.15, ts * 0.15, ts * 0.15), ts * 0.3, ts * 0.3)
        p.restore()

    @staticmethod
    def _paint_hand(p, pos, ts, pressing: bool) -> None:
        """A pointing hand (a finger and a palm), pressed down at the end of the move."""
        from PyQt6.QtGui import QPainterPath
        s = ts * (0.55 if pressing else 0.62)
        x, y = pos.x(), pos.y()
        path = QPainterPath()
        path.addRoundedRect(QRectF(x - s * 0.28, y - s * 0.1, s * 0.56, s * 1.2), s * 0.28, s * 0.28)       # finger
        path.addRoundedRect(QRectF(x - s * 0.55, y + s * 0.75, s * 1.4, s * 1.05), s * 0.4, s * 0.4)        # palm
        p.setPen(QPen(QColor(40, 30, 60), max(1.5, ts * 0.07)))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(path.simplified())
        if pressing:
            p.setPen(QPen(QColor(255, 211, 77, 200), max(1.5, ts * 0.08)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), s * 0.7, s * 0.7)

    def dot_now(self) -> int:
        return 0

    def hand_index(self, m, cid):
        try:
            return m.teams[0].hand.index(cid)
        except ValueError:
            return None

    def passed(self, view) -> bool:
        return self.ok

    def verdict(self, view) -> str:
        return ""


class Tutorial(Director):
    """15.0: the first battle, hands on, like Clash Royale's. The battle waits while you make each move, a hand shows
    you how, and one short line says what to do: place a troop, defend, attack with a tank, use a spell, take a tower."""
    key = "tutorial"
    STEPS = 6

    def dot_now(self) -> int:
        return {0: 0, 1: 0, 2: 1, 3: 1, 4: 2, 5: 2, 6: 3, 7: 4, 8: 5}.get(self.step, 5)

    def update(self, view, m) -> None:
        self.dots = self.STEPS
        tm, foe = m.teams[0], m.teams[1]
        if m.tick == 0 and self.step == 0 and not self.played_cards:
            tm.hand = ["key_knight", "coin_archers", "vault_giant", "spark_arrows"]
            tm.queue = ["gilded_brute", "coin_cannon", "pocket_bomber", "ember_orb"]
        foe.rub = 0                                              # the training bot only plays what the lesson gives it
        for tw in tm.towers:                                     # you can't lose the lesson
            if tw.alive and tw.hp < tw.hpmax * 0.6:
                tw.hp = tw.hpmax * 0.6
        if self.step < 6:                                        # their towers hold until the attack, so the steps come in order
            for tw in foe.towers:
                if tw.alive and tw.hp < tw.hpmax * 0.5:
                    tw.hp = tw.hpmax * 0.5
        self.count_kills(m)
        el = m.tick - self.t_step
        s = self.step
        foes = [e for e in m.ents if e.alive and e.team == 1 and e.kind != TOWER]
        mine = [e for e in m.ents if e.alive and e.team == 0 and e.kind != TOWER]
        for e in mine:                                           # 15.2.7: a troop already on the field counts as played (never stuck)
            if getattr(e, "cid", None) and e.cid not in self.played_cards:
                self.played_cards.append(e.cid)
        if s in (0, 3, 4, 6) and el > 40 * TPS:                  # 15.2.7: a step never lasts forever
            self.hold = False
            self.want = None
            self.go({0: 1, 3: 4, 4: 5, 6: 7}[s], m)
            return
        if s == 0:                                               # 1. place a troop
            self.say(view, tr("Drag the Key Knight onto the glowing circle"))
            self.want = ("key_knight", 3.5, 21.5)
            tm.rub = max(tm.rub, 6 * RUB)
            self.hold = True
            self.callout = None
            if "key_knight" in self.played_cards:
                self.go(1, m)
        elif s == 1:                                             # it walks by itself
            self.say(view, tr("Troops walk to the enemy towers on their own"))
            self.want = None
            self.hold = False
            self.callout = ("timer", tr("3 minutes to take more towers than them"))
            if el > 6 * TPS:
                self.callout = None
                self.spawn(m, "gilded_brute", 3.5, 11.0)
                self.go(2, m)
        elif s == 2:                                             # 2. defend: they attack
            brute = [e for e in foes if e.cid == "gilded_brute"]
            self.say(view, tr("They attack! Watch your left side"))
            if brute and brute[0].y >= 15.0:
                self.go(3, m)
            elif not brute and el > 2 * TPS:
                self.go(4, m)
        elif s == 3:
            self.say(view, tr("Defend! Drop the Coin Archers behind your tower"))
            self.want = ("coin_archers", 3.5, 27.0)
            self.callout = ("rub", tr("Rubium: every card costs some. It refills by itself"))
            tm.rub = max(tm.rub, 4 * RUB)
            self.hold = "coin_archers" not in self.played_cards and "coin_archers" in tm.hand
            if not self.hold:
                self.want = None
                self.callout = None
                self.say(view, tr("Your tower and your Archers take it down together"))
                if not foes and el > 1:
                    self.go(4, m)
        elif s == 4:                                             # 3. attack with a tank
            if el < 1.2 * TPS:
                self.say(view, tr("Nice defence!"))
                return
            self.say(view, tr("Attack! Put the Vault Giant at the right bridge"), tr("It only hits towers and buildings"))
            self.want = ("vault_giant", 14.5, 17.5)
            tm.rub = max(tm.rub, 5 * RUB)
            self.hold = True
            if "vault_giant" in self.played_cards:
                self.hold = False
                self.want = None
                for tw in foe.towers:                           # a short lesson: their right tower is already hurt
                    if tw.alive and tw.uid == "princess" and getattr(tw, "lane", 0) == 1:
                        tw.hp = min(tw.hp, tw.hpmax * 0.5)
                self.go(5, m)
        elif s == 5:                                             # 4. a spell on a group
            giant = [e for e in mine if e.cid == "vault_giant"]
            self.say(view, tr("Your Giant walks to their tower"))
            if el == 2 * TPS:
                for k in range(2):
                    self.spawn(m, "ribbon_imps", 13.8 + k * 1.4, 9.0)
            imps = [e for e in foes if e.cid == "ribbon_imps"]
            if imps and giant and min(math.hypot(e.x - giant[0].x, e.y - giant[0].y) for e in imps) < 4.5:
                self.go(6, m)
            elif el > 12 * TPS:
                self.go(7, m)
        elif s == 6:
            imps = [e for e in foes if e.cid == "ribbon_imps"]
            if imps and "spark_arrows" not in self.played_cards:
                cx = sum(e.x for e in imps) / len(imps)
                cy = sum(e.y for e in imps) / len(imps)
                self.say(view, tr("A swarm! Drop Spark Arrows right on it"), tr("Spells go anywhere"))
                self.want = ("spark_arrows", cx, cy)
                tm.rub = max(tm.rub, 3 * RUB)
                self.hold = True
            else:
                self.hold = False
                self.want = None
                self.go(7, m)
        elif s == 7:                                             # 5. take the tower
            self.say(view, tr("Take the tower!"), tr("Send more troops behind your Giant"))
            self.want = None
            self.hold = False
            if tm.crowns >= 1:
                self.ok = True
                self.go(8, m)
                for tw in foe.towers:
                    view._burst(tw.x, tw.y, QColor("#FFD34D"), 26, 1.4)
            elif el > 45 * TPS:
                for tw in foe.towers:                           # it never drags on
                    if tw.alive and tw.uid == "princess" and getattr(tw, "lane", 0) == 1:
                        tw.hp = min(tw.hp, tw.hpmax * 0.08)
        elif s == 8:                                             # 6. done
            self.say(view, tr("Tower down! You won your first battle"))
            if el > int(2.2 * TPS):
                m._end(0, "tutorial")

    def auto_drive(self, view, m) -> None:
        """15.2.7: the admin autoplay plays the lesson itself: the one move a held step asks for, like a person would."""
        if not self.hold or self.want is None:
            self._ad_t = None
            return
        now = time.monotonic()
        if getattr(self, "_ad_t", None) is None:
            self._ad_t = now
        if now - self._ad_t < 1.6:                               # it looks at the screen for a moment first
            return
        self._ad_t = None
        cid, x, y = self.want
        tm = m.teams[0]
        if cid not in tm.hand:
            return
        slot = tm.hand.index(cid)
        wx, wy = float(x), float(y)
        if m.can_play(0, slot, cid, wx, wy):                       # a text: not legal right now
            return
        m.push_input((m.tick + 1, 0, "p", slot, cid, int(round(wx * 4)), int(round(wy * 4))))
        self.played(view, cid, wx, wy)

    def passed(self, view) -> bool:
        """Done unless you left it: winning early, or the clock running out, still counts."""
        m = view.m
        return self.ok or (m.over and getattr(m, "end_reason", "") != "left")

    def verdict(self, view) -> str:
        if not self.passed(view):
            return ""
        return "+ " + tr("Silver Chest") + "   + 200 " + tr("gold")


class Drill(Director):
    """One training camp drill."""

    def __init__(self, key: str) -> None:
        super().__init__()
        self.key = key
        self.tower_start = None
        self.dmg = 0.0

    def config(self, st) -> dict:
        c = super().config(st)
        c["mode"] = "drill"
        c["seed"] = 777
        if self.key == "spell":
            c["decks"][0] = ["spark_arrows", "ember_orb", "pocket_bomber", "coin_archers", "key_knight", "gilded_brute",
                             "vault_giant", "coin_cannon"]
        if self.key == "cycle":
            c["decks"][0] = ["sled_courier", "tin_soldiers", "frost_wisp", "ribbon_imps", "spark_arrows", "key_knight",
                             "coin_archers", "coin_cannon"]
        c["levels"] = [{x: 3 for x in c["decks"][0]}, {x: 3 for x in c["decks"][1]}]
        c["king_lvls"] = (3, 3)
        c["names"] = (c["names"][0], tr("Drill bot"))
        return c

    def update(self, view, m) -> None:
        m.teams[1].rub = 0
        self.count_kills(m)
        el = m.tick
        k = self.key
        if self.tower_start is None:
            self.tower_start = sum(t.hp for t in m.teams[1].towers)
        if k == "defend":
            self.text = tr("Stop the push on your right: keep that tower above half its health.")
            if el == 3 * TPS:
                self.spawn(m, "vault_giant", 14.5, 12.0)
            if el == 5 * TPS:
                self.spawn(m, "coin_archers", 14.5, 10.0)
            right = [t for t in m.teams[0].towers if t.uid == "princess" and t.lane == 1][0]
            foes = [e for e in m.ents if e.alive and e.team == 1 and e.kind != TOWER]
            self.sub = tr("Right tower: {p} %", p=int(100 * max(0, right.hp) / right.hpmax))
            if el > 8 * TPS and not foes:
                self.ok = right.alive and right.hp > right.hpmax * 0.5
                m._end(0 if self.ok else 1, "drill")
            elif el > 70 * TPS:
                m._end(1, "drill")
        elif k == "counter":
            self.text = tr("Defend the two knights on the left, then counter-push. Take a tower within 60 seconds.")
            if el == 3 * TPS:
                self.spawn(m, "key_knight", 3.0, 12.0)
                self.spawn(m, "key_knight", 4.0, 12.5)
            self.sub = tr("{s} s left", s=max(0, 60 - el // TPS))
            if m.teams[0].crowns >= 1:
                self.ok = True
                m._end(0, "drill")
            elif el > 60 * TPS:
                m._end(1, "drill")
        elif k == "spell":
            self.text = tr("Groups keep coming: catch at least 6 small troops with your spells.")
            if el % (6 * TPS) == 3 * TPS and el < 45 * TPS:
                lane = 3.5 if (el // (6 * TPS)) % 2 == 0 else 14.5
                for i in range(3):
                    self.spawn(m, "ribbon_imps" if i % 2 == 0 else "tin_soldiers", lane - 0.6 + i * 0.6, 13.0)
            for ev in m.events or ():
                if ev[0] == "spell" and ev[1] == 0:
                    self._spell_at = (m.tick, ev[3], ev[4])
                if ev[0] == "death" and ev[5] == 1 and getattr(self, "_spell_at", None) and m.tick - self._spell_at[0] <= 3:
                    self.spells_hit += 1
            self.sub = tr("Caught with spells: {n}/6", n=self.spells_hit)
            if self.spells_hit >= 6:
                self.ok = True
                m._end(0, "drill")
            elif el > 55 * TPS:
                m._end(1, "drill")
        elif k == "cycle":
            self.text = tr("Bring your Sled Courier back as fast as you can and do 1 500 damage to their towers in 60 seconds.")
            now = sum(max(0.0, t.hp) for t in m.teams[1].towers)
            self.dmg = self.tower_start - now
            self.sub = tr("Tower damage: {n}/1500", n=int(self.dmg))
            if m.tick == 1:
                tm = m.teams[0]
                order = ["tin_soldiers", "frost_wisp", "ribbon_imps", "key_knight", "spark_arrows", "coin_archers",
                         "coin_cannon", "sled_courier"]
                tm.hand, tm.queue = order[:4], order[4:]
            if self.dmg >= 1500:
                self.ok = True
                m._end(0, "drill")
            elif el > 60 * TPS:
                m._end(1, "drill")

    def verdict(self, view) -> str:
        if self.ok:
            return tr("Drill passed. Try it again faster, or move on to the next one.")
        return {"defend": tr("Your tower dropped too low. Try a cheaper defender earlier, right in the Giant's path, with damage behind it."),
                "counter": tr("No tower this time. Defend with as little Rubium as you can, then follow your survivors over the bridge."),
                "spell": tr("Wait until a whole group is in the circle before you cast."),
                "cycle": tr("Play your cheapest cards quickly to bring the Courier back, and send it at the bridge.")}.get(self.key, "")
