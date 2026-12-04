"""A card in action, the way Clash Royale shows it: a real little battle (the real rules, real towers, the battle
screen's own drawing) zoomed on the spot where the card does its job, looping. 14.0.2: rebuilt on the battle view, so
units walk, attack, shoot, splash and die exactly as in a battle, with health bars and damage numbers."""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen

from . import view as V
from .cards import CARDS, RARITY_COLOUR
from .sim import RUB_MAX, Match

FILL = ["key_knight", "coin_archers", "spark_arrows", "pocket_bomber", "vault_giant", "crystal_sharpshooter", "ember_orb",
        "gilded_brute", "ribbon_imps", "frost_moths", "spear_sprites", "coin_cannon"]
LOOP = 10 * 20                         # ticks before it starts again, at most


def _deck(first: str) -> list:
    out = [first] + [c for c in FILL if c != first]
    return out[:8]


class Scene:
    """What happens in the little battle for one card: who comes, where the card lands, when."""

    def __init__(self, cid: str) -> None:
        self.cid = cid
        c = CARDS[cid]
        sp = c["spec"]
        tags = set(c.get("tags") or ())
        self.kind = c["kind"]
        self.foes = []                 # (tick, cid, x, y)
        self.play_t, self.play_xy = 6, (14.5, 21.5)
        self.cam = (13.0, 19.0)
        if c["kind"] == "spell":
            if "summon" in sp or "shower" in sp:
                self.foes = [(0, "key_knight", 14.5, 17.5)]
                self.play_t, self.play_xy = 14, (14.5, 20.5)
            else:
                foe = "ribbon_imps" if "spell_small" in tags or sp.get("rad", 2) < 2.6 else "coin_archers"
                self.foes = [(0, foe, 14.5, 17.5), (0, "key_knight", 14.5, 16.5)]
                self.play_t, self.play_xy = 22, None            # cast on the group when it is in the middle
                if "roll" in sp:
                    self.play_t, self.play_xy = 22, (14.5, 22.5)
            self.cam = (13.0, 19.5)
        elif sp.get("tgt") == "b" or "wincon" in tags or "siege" in tags:
            self.play_t, self.play_xy = 2, (14.5, 10.5 if "siege" not in tags else 13.5)   # straight at their tower
            self.cam = (13.0, 9.5)
        elif c["kind"] == "building":
            foe = "vault_giant" if "building_def" in tags else "key_knight"
            self.foes = [(0, foe, 14.5, 16.5)]
            self.play_t, self.play_xy = 2, (12.5, 21.5)
            self.cam = (12.5, 19.5)
        else:
            if sp.get("tgt") == "a" or ("antiair" in tags and sp.get("tgt") != "g"):
                foe = "frost_moths"
            elif "splash" in tags:
                foe = "ribbon_imps"
            elif "tank" in tags or "minitank" in tags:
                foe = "gilded_brute"
            else:
                foe = "key_knight"
            self.foes = [(0, foe, 14.5, 16.5)]
            if "heal" in sp:
                self.foes = [(0, "gilded_brute", 14.5, 16.5)]
                self.foes_mine = [(0, "key_knight", 14.5, 20.5)]
            self.play_t, self.play_xy = 10, (14.5, 22.5)
            self.cam = (13.0, 19.5)
        self.ability_t = self.play_t + 50 if sp.get("ability") else None

    def mine(self) -> list:
        return getattr(self, "foes_mine", [])


class PreviewView(V.RoyaleView):
    """The battle view, without the hand, the sides or any input: just the arena, zoomed on the scene, looping."""

    def __init__(self, cid: str, w: int, h: int, label_fn=None) -> None:
        self.cid = cid
        self.scene = Scene(cid)
        self.label_fn = label_fn or (lambda s: s)
        a = max(1, min(10, int(CARDS[cid]["arena"])))
        cfg = dict(mode="practice", seed=7, decks=[_deck(cid), _deck("key_knight")], arena=a, names=("", ""),
                   levels=[{}, {}], king_lvls=(9, 9), cap=9, dmg_numbers=False, shake=False, me=0)
        super().__init__(cfg)
        self.setMinimumSize(10, 10)
        self.setFixedSize(w, h)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(False)
        self.countdown = 0.0
        self.timer.setInterval(33)
        self.timer.stop()
        self.note = ""
        self._restart()

    # -- the loop
    def _restart(self) -> None:
        c = self.cfg
        lv = {x: 9 for x in c["decks"][0]}, {x: 9 for x in c["decks"][1]}
        self.m = Match(7, c["decks"], levels=list(lv), king_lvls=(9, 9), cap=9, names=("", ""), record=False)
        self.age = 0
        self.fx, self.nums, self.flash, self.lunge = [], [], {}, {}
        self.note = ""
        self.end_t = None
        self._done_at = None

    def _step(self) -> None:
        m = self.m
        sc = self.scene
        a = self.age
        for t, cid, x, y in sc.foes:
            if a == t:
                m._deploy(1, cid, x, y, False)
        for t, cid, x, y in sc.mine():
            if a == t:
                m._deploy(0, cid, x, y, False)
        if a == sc.play_t:
            xy = sc.play_xy
            if xy is None:                                  # a spell: on the middle of the group
                foes = [e for e in m.ents if e.alive and e.team == 1 and e.kind != "tower" and e.uid != "princess" and e.uid != "king"]
                foes = [e for e in foes if e.dep <= 0] or foes
                xy = (sum(e.x for e in foes) / len(foes), sum(e.y for e in foes) / len(foes)) if foes else (14.5, 19.5)
            m.teams[0].rub = RUB_MAX
            m._deploy(0, self.cid, xy[0], xy[1], False)
        if sc.ability_t is not None and a in (sc.ability_t, sc.ability_t + 1, sc.ability_t + 2):
            m.teams[0].rub = RUB_MAX
            try:
                if m._ability(0):
                    self.note = self.label_fn("Ability!")
            except Exception:  # noqa: BLE001
                pass
        m.teams[1].rub = 0
        quiet, V.sfx = V.sfx, (lambda _n: None)                 # previews make no sound
        try:
            m.step()
            for ev in m.events or ():
                self._event(ev)
        finally:
            V.sfx = quiet
        self.age += 1
        towers = {"princess", "king"}
        foes = [e for e in m.ents if e.alive and e.team == 1 and e.uid not in towers]
        mine = [e for e in m.ents if e.alive and e.team == 0 and e.uid not in towers]
        settled = a > sc.play_t + 20 and ((sc.foes and not foes) or not mine)
        if settled and self._done_at is None:
            self._done_at = self.age
        if self.age >= LOOP or m.over or (self._done_at is not None and self.age - self._done_at > 30):
            self._restart()

    def _frame(self) -> None:
        self.countdown = 0.0
        self.paused = False
        super()._frame()

    def _ended(self) -> None:
        self._restart()

    # -- the camera: about 10 tiles across, centred on the scene
    def _layout(self) -> None:
        w, h = self.width(), self.height()
        self.ts = max(4.0, min(w / 10.5, h / 8.5))        # about 8 tiles tall: the whole fight in view
        cx, cy = self.scene.cam
        half_w, half_h = w / self.ts / 2, h / self.ts / 2
        cx = max(half_w, min(18 - half_w, cx))
        cy = max(half_h, min(32 - half_h, cy))
        self.ox = w / 2 - cx * self.ts
        self.oy = h / 2 - cy * self.ts
        self.floor = None
        self.zone_pm = None

    def _paint_all(self) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dev = max(1.0, min(3.0, self.devicePixelRatioF()))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(r, 14, 14)
        p.setClipPath(clip)
        if self.floor is None or self.floor_key != (self.arena, round(self.ts, 2), dev):
            from . import art
            self.floor = art.arena_floor(self.arena, 18 * self.ts, 32 * self.ts, self.ts, dev)
            self.floor_key = (self.arena, round(self.ts, 2), dev)
        p.fillRect(r, QColor(12, 10, 20))
        p.drawPixmap(QPointF(self.ox, self.oy), self.floor)
        alpha = min(1.0, self._acc / V.DT) if not self.m.over else 0.0
        self._paint_zones_fx(p)
        self._paint_world(p, alpha, dev)
        self._paint_fx(p)
        p.setClipping(False)
        p.setPen(QPen(QColor(RARITY_COLOUR.get(CARDS[self.cid]["rar"], "#FFFFFF")).darker(110), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 14, 14)
        if self.note:
            f = p.font()
            f.setPixelSize(max(10, int(self.ts * 0.5)))
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#FF9AE8"))
            p.drawText(r.adjusted(10, 6, -10, -6), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop), self.note)
        p.end()

    # -- no input, no sound, no timer while hidden
    def mousePressEvent(self, e) -> None:
        e.ignore()

    def mouseMoveEvent(self, e) -> None:
        e.ignore()

    def mouseReleaseEvent(self, e) -> None:
        e.ignore()

    def keyPressEvent(self, e) -> None:
        e.ignore()

    def wheelEvent(self, e) -> None:
        e.ignore()

    def showEvent(self, e) -> None:
        self._last = __import__("time").perf_counter()
        self.timer.start()

    def hideEvent(self, e) -> None:
        self.timer.stop()


def CardPreview(cid: str, w: int, h: int, label_fn=None):
    return PreviewView(cid, w, h, label_fn)
