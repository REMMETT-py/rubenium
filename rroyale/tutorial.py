"""Ruben Royale: the guided first battle and the training camp drills. Local only: the director moves the story
on, spawns the enemy troops it needs and checks what the player did."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPen

from .sim import TOWER, TPS

R = None


def tr(_text: str, **kw) -> str:
    from . import view
    return view.tr(_text, **kw)


TUT_DECK = ["key_knight", "vault_giant", "gilded_brute", "coin_archers", "spark_arrows", "coin_cannon", "pocket_bomber", "ember_orb"]
FOE_DECK = ["key_knight", "frost_moths", "ribbon_imps", "vault_giant", "coin_archers", "pocket_bomber", "spark_arrows", "gilded_brute"]


class Director:
    """Shared bits: on-screen instructions with an arrow, enemy spawns, the step machine."""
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

    def config(self, st) -> dict:
        return dict(mode="tutorial", seed=4242, decks=[list(TUT_DECK), list(FOE_DECK)], levels=[{c: 3 for c in TUT_DECK},
                    {c: 2 for c in FOE_DECK}], king_lvls=(3, 2), cap=3, me=0, arena=1,
                    names=(str(st.get("name") or tr("You")), tr("Training bot")), trophies=(None, None))

    def spawn(self, m, cid, x, y) -> None:
        m._deploy(1, cid, x, y, False)

    def go(self, n: int, m) -> None:
        self.step = n
        self.t_step = m.tick

    def played(self, view, cid, x, y) -> None:
        self.played_cards.append(cid)

    def count_kills(self, m) -> None:
        for ev in m.events or ():
            if ev[0] == "death" and ev[5] == 1:
                self.kills += 1

    def paint(self, view, p) -> None:
        if not self.text or getattr(view.m, "over", False):      # 14.0.2: the result screen gets the whole arena
            return
        ts = view.ts
        ar = view.arena_rect()
        p.save()
        # the box fits its words: measured first, then placed on the enemy side just above the river (it grows upward)
        w = ar.width() - ts * 1.0
        inner = w - ts * 1.0
        f_main, f_sub = view._f(ts * 0.56), view._f(ts * 0.44, False)
        p.setFont(f_main)
        h_main = p.fontMetrics().boundingRect(QRectF(0, 0, inner, 4000).toRect(), int(Qt.TextFlag.TextWordWrap), self.text).height()
        h_sub = 0
        if self.sub:
            p.setFont(f_sub)
            h_sub = p.fontMetrics().boundingRect(QRectF(0, 0, inner, 4000).toRect(), int(Qt.TextFlag.TextWordWrap), self.sub).height()
        h = h_main + (h_sub + ts * 0.3 if self.sub else 0) + ts * 0.8
        bottom = view.to_screen(9, 14.6)[1]
        r = QRectF(ar.left() + ts * 0.5, max(ar.top() + ts * 0.3, bottom - h), w, h)
        p.setPen(QPen(QColor(255, 211, 77, 200), max(1.5, ts * 0.08)))
        p.setBrush(QColor(16, 12, 26, 240))
        p.drawRoundedRect(r, ts * 0.5, ts * 0.5)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(f_main)
        p.drawText(QRectF(r.left() + ts * 0.5, r.top() + ts * 0.4, inner, h_main + 2),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self.text)
        if self.sub:
            p.setPen(QColor(255, 230, 160))
            p.setFont(f_sub)
            p.drawText(QRectF(r.left() + ts * 0.5, r.top() + ts * 0.4 + h_main + ts * 0.3, inner, h_sub + 2),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.sub)
        a = self.arrow
        k = 0.5 + 0.5 * math.sin(view.T * 6)
        if a is not None:
            if a[0] == "card" and a[1] < len(view.hand_rects):
                cr = view.hand_rects[a[1]]
                p.setPen(QPen(QColor(255, 211, 77, int(150 + 100 * k)), max(2.0, ts * 0.15)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(cr.adjusted(-ts * 0.15, -ts * 0.15, ts * 0.15, ts * 0.15), ts * 0.3, ts * 0.3)
                tip = QPointF(cr.center().x(), cr.top() - ts * (0.4 + 0.4 * k))
            else:
                sx, sy = view.to_screen(a[1], a[2])
                p.setPen(QPen(QColor(255, 211, 77, int(150 + 100 * k)), max(2.0, ts * 0.12), Qt.PenStyle.DashLine))
                p.setBrush(QColor(255, 211, 77, 40))
                p.drawEllipse(QPointF(sx, sy), ts * 1.2, ts * 1.2)
                tip = QPointF(sx, sy - ts * (1.4 + 0.4 * k))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FFD34D"))
            from PyQt6.QtGui import QPolygonF
            p.drawPolygon(QPolygonF([tip, QPointF(tip.x() - ts * 0.45, tip.y() - ts * 0.7), QPointF(tip.x() + ts * 0.45, tip.y() - ts * 0.7)]))
        p.restore()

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
    """Nine short steps in one real battle: placing, Rubium, towers, lanes, counters, spells, buildings, double
    Rubium and the cycle, then take a tower."""
    key = "tutorial"

    def update(self, view, m) -> None:
        if m.tick == 0:
            view.open_guide()                                  # first, a tour of the screen, one part at a time (paused)
            tm = m.teams[0]
            tm.hand = ["key_knight", "vault_giant", "gilded_brute", "coin_archers"]
            tm.queue = ["spark_arrows", "coin_cannon", "pocket_bomber", "ember_orb"]
            m.teams[1].rub = 0
        m.teams[1].rub = 0                                       # the training bot only plays what the director gives it
        if self.step < 8:                                        # 14.0.2: its towers hold until the last step, so the
            for tw in m.teams[1].towers:                         # lessons always come in order (no surprise win at 5/9)
                if tw.alive and tw.hp < tw.hpmax * 0.45:
                    tw.hp = tw.hpmax * 0.45
        self.count_kills(m)
        el = m.tick - self.t_step
        s = self.step
        foes = [e for e in m.ents if e.alive and e.team == 1 and e.kind != TOWER]
        if s == 0:
            self.text = tr("1/9  Click the Key Knight (or press 1), then click on your half of the arena, in front of a tower.")
            self.sub = tr("Your half is the bottom. Troops walk to the enemy towers by themselves.")
            self.arrow = ("card", self.hand_index(m, "key_knight") or 0)
            if self.played_cards:
                self.go(1, m)
        elif s == 1:
            self.text = tr("2/9  Cards cost Rubium: the pink bar under your cards. It refills by itself, up to 10. "
                           "Wait for 5, then put the Vault Giant at the back, behind your King Tower.")
            self.sub = tr("A card you can't afford yet shows the bar filling over it.")
            i = self.hand_index(m, "vault_giant")
            self.arrow = ("card", i) if i is not None else None
            if "vault_giant" in self.played_cards:
                self.go(2, m)
        elif s == 2:
            self.text = tr("3/9  Towers shoot anything near them. Each Princess Tower you take is a crown; the King Tower is "
                           "3 crowns and the win. The King sleeps until he is hit or loses a Princess Tower.")
            self.sub = tr("Watch your Giant go for the nearest tower.")
            self.arrow = ("tile", 3.5, 6.5)
            if el > 8 * TPS:
                self.go(3, m)
                self.spawn(m, "key_knight", 3.5, 13.5)
        elif s == 3:
            self.text = tr("4/9  An enemy Key Knight is crossing the left bridge. Ground troops can only cross on the two "
                           "bridges. Drop the Gilded Brute in front of it.")
            self.sub = ""
            i = self.hand_index(m, "gilded_brute")
            self.arrow = ("card", i) if i is not None else ("tile", 3.5, 20.5)
            if not foes and el > 2 * TPS:
                self.go(4, m)
                for k in range(5):
                    self.spawn(m, "frost_moths", 14.5 + (k - 2) * 0.4, 12.5)
        elif s == 4:
            self.text = tr("5/9  Flying Frost Moths! Troops that only hit the ground can't touch them. Coin Archers hit the air: "
                           "put them behind your right tower.")
            self.sub = tr("Every card has counters. The card info (Cards tab) tells you what each one is good against.")
            i = self.hand_index(m, "coin_archers")
            self.arrow = ("card", i) if i is not None else ("tile", 14.5, 28.5)
            if not foes and el > 2 * TPS:
                self.go(5, m)
                for k in range(3):
                    self.spawn(m, "ribbon_imps", 8.0 + k * 0.6, 21.0)
        elif s == 5:
            self.text = tr("6/9  A bunch of imps in the middle. Spells go anywhere: drop Spark Arrows right on them.")
            self.sub = tr("Spells are best on a group, or to finish a tower.")
            i = self.hand_index(m, "spark_arrows")
            self.arrow = ("card", i) if i is not None else ("tile", 8.5, 21.0)
            if not foes and el > 2 * TPS:
                self.go(6, m)
                self.spawn(m, "vault_giant", 14.5, 13.0)
        elif s == 6:
            self.text = tr("7/9  Their Vault Giant only hits buildings. Put the Coin Cannon in the middle of your half: the Giant "
                           "turns to it, in range of both your towers.")
            self.sub = ""
            i = self.hand_index(m, "coin_cannon")
            self.arrow = ("card", i) if i is not None else ("tile", 9.5, 22.5)
            if not foes and el > 3 * TPS:
                self.go(7, m)
                if m.tick < 2350:
                    m.tick = 2350                                    # jump to the last minute for the lesson
        elif s == 7:
            self.text = tr("8/9  The last minute: Rubium fills twice as fast (the clock turns pink). If the crowns are equal "
                           "at the end, overtime starts: the first tower to fall wins.")
            self.sub = tr("Now play 3 cards in a row and watch 'Next': the card you play goes to the back of the line.")
            self.arrow = None
            if len(self.played_cards) >= 9 or el > 30 * TPS:
                self.go(8, m)
        elif s == 8:
            self.text = tr("9/9  Take a tower! Push with what you have. (The training bot stopped playing.)")
            self.sub = tr("Tip: a tank in front, damage behind it.")
            self.arrow = ("tile", 14.5, 6.5)
            if m.teams[0].crowns >= 1:
                self.ok = True
                self.text = tr("Tower down!")
                self.sub = ""
                self.arrow = None
                m._end(0, "tutorial")
            elif el > 75 * TPS:
                self.ok = True
                m._end(0 if m.teams[0].crowns >= m.teams[1].crowns else 1, "tutorial")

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
