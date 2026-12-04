"""Ruben Royale: the battle screen (a QWidget). The match runs on a fixed 20-step clock, the screen draws at up to
40 frames a second in between (smoothed between two steps). Rubenium's helpers come in through bind()."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainterPath, QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import art
from .cards import ARENAS, CARDS, RARITY_COLOUR
from .sim import (BUILDING, DT, H, OT_TICKS, REG_TICKS, RUB, RUB_MAX, SURGE_FULL, TOWER, TPS, TROOP, W, Match,
                  mirror_y)

R = None                      # the Rubenium module (S, tr, font, sfx, GameGfx, ui...)


def bind(mod) -> None:
    global R
    R = mod


def tr(_text: str, **kw) -> str:
    return R.tr(_text, **kw) if R is not None else (_text.format(**kw) if kw else _text)


def fr() -> bool:
    try:
        return R.tr("Leave") != "Leave"
    except Exception:  # noqa: BLE001
        return False


def sfx(name: str) -> None:
    try:
        R.sfx.play(name)
    except Exception:  # noqa: BLE001
        pass


EMOTE_TEXT = ["Good game!", "Well played!", "Oops!", "Wow!", "Thanks!", "Hello!", "Hmm…", "Nice try!",
              "Here comes the Giant!", "Not my towers!", "Crown me!", "That was close!"]
EMOTE_ICON = ["👑", "👏", "😅", "😮", "🙏", "👋", "🤔", "😏", "💪", "🏰", "✨", "😰"]   # the last 4 unlock at 1 000 / 2 000 / 3 000 / 4 000 best trophies


class Fx:
    """A short-lived effect: a ring, a burst, a number, a beam (drawn by the view)."""
    __slots__ = ("kind", "x", "y", "x2", "y2", "t0", "dur", "col", "val", "r")

    def __init__(self, kind, x, y, t0, dur, col=None, val=None, r=1.0, x2=0.0, y2=0.0):
        self.kind, self.x, self.y, self.t0, self.dur, self.col, self.val, self.r = kind, x, y, t0, dur, col, val, r
        self.x2, self.y2 = x2, y2


class RoyaleView(QWidget):
    """The match screen. mode: 'bot', 'practice', 'tutorial', 'pvp', 'friendly', 'replay', 'spectate'."""
    finished = pyqtSignal(dict)
    quit_req = pyqtSignal()

    def __init__(self, cfg: dict) -> None:
        super().__init__()
        self.cfg = cfg
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(R.S(560) if R else 560, R.S(520) if R else 520)
        self.mode = cfg.get("mode", "bot")
        self.me = int(cfg.get("me", 0))
        self.arena = int(cfg.get("arena", 1))
        self.names = list(cfg.get("names", ("You", "Bot")))
        self.trophies = list(cfg.get("trophies", (0, 0)))
        self.m = Match(int(cfg["seed"]), cfg["decks"], levels=cfg.get("levels"), king_lvls=cfg.get("king_lvls", (9, 9)),
                       cap=int(cfg.get("cap", 12)), names=tuple(self.names))
        self.bot = cfg.get("bot")
        self.net = cfg.get("net")
        self.script = cfg.get("script")              # the tutorial's director
        self.replay_log = list(cfg.get("log") or [])
        if self.mode in ("replay", "spectate"):
            for inp in self.replay_log:
                self.m.push_input(inp)
        self.speed = 1.0
        self.paused = False
        self.coach = None
        if cfg.get("coach") and self.mode in ("bot", "practice"):
            from . import coach as _coach
            _coach.bind(tr)
            self.coach = _coach.Coach(self.me)
        self.guide = False                     # the step-by-step tour of the battle screen (? or H)
        self.guide_i = 0
        self.guide_btn = QRectF()
        self.spots = []                         # (rect, key) of each part of the screen, from the last frame
        self.guide_pulse = bool(cfg.get("guide_pulse", False))
        self.sel = -1
        self.drag = False
        self.mouse = QPointF(-1, -1)
        self.ghost = None                            # (cid, x, y, legal)
        self.pending = []                            # [(tick, cid)] my plays not applied yet
        self.fx = []
        self.nums = []
        self.banner = None                           # (text, sub, colour, t0, dur)
        self.emotes = []                             # (team, i, t0)
        self.emote_open = False
        self.shake = 0.0
        self.flash = {}                              # entity id -> time of the last hit
        self.lunge = {}                              # entity id -> (time, dx, dy)
        self.seen_ids = set()
        self.T = 0.0
        self._acc = 0.0
        self._last = time.perf_counter()
        self.done = False
        self.result_sent = False
        self.end_t = None
        self.stats = {"spells": [], "leak_marks": 0, "tower_hits": 0}
        self.ts = 10.0
        self.ox = self.oy = 0.0
        self.floor = None
        self.floor_key = None
        self.zone_pm = None
        self.zone_key = None
        self.amb = art.Ambient(self.arena, lite=bool(getattr(R.GameGfx, "lite", False)) if R else False)
        self.show_dmg = bool(cfg.get("dmg_numbers", True))
        self.shake_on = bool(cfg.get("shake", True))
        self.hint = cfg.get("hint", "")
        self.countdown = 0.0 if self.mode in ("replay", "spectate") else 3.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(R.GameGfx.FRAME_MS if R else 25)
        self.timer.timeout.connect(self._frame)
        self.timer.start()
        self.hand_rects = []
        self.ability_rect = QRectF()
        self.emote_rects = []
        self.emote_btn = QRectF()
        self.speed_rects = []
        self.wait_msg = ""
        self.last_tick_t = time.perf_counter()
        self.leaks = 0
        self.leak_on = False
        self._pend_cards = []
        self.feed = []
        art.set_colourblind(bool(cfg.get("colourblind", False)))

    # ------------------------------------------------------------------ frame loop
    def _frame(self) -> None:
        now = time.perf_counter()
        dt = min(0.25, now - self._last)
        self._last = now
        self.T += dt
        self.amb.step(dt)
        if self.countdown > 0:
            self.countdown -= dt
            if self.countdown <= 0:
                self.countdown = 0.0
                self.set_banner(tr("Fight!"), "", "#FFD34D", 1.2)
                sfx("gun")
            self.update()
            return
        local_pause = self.guide and self.mode in ("practice", "tutorial", "drill")
        if not self.paused and not local_pause and not self.m.over:
            self._acc += dt * self.speed
            steps = 0
            while self._acc >= DT and steps < 12:
                if self.net is not None and not self.net.ready_to(self.m.tick):
                    self.wait_msg = tr("Waiting for your opponent…")
                    self._acc = min(self._acc, DT)
                    break
                self.wait_msg = ""
                self._acc -= DT
                self._step()
                steps += 1
        if self.m.over and self.end_t is None:
            self.end_t = self.T
            self._ended()
        self.update()

    def _step(self) -> None:
        m = self.m
        if self.bot is not None:
            try:
                self.bot.update(m)
            except Exception:  # noqa: BLE001  (safety net: a bot error never stops the battle; the bot just waits)
                self._bot_errors = getattr(self, "_bot_errors", 0) + 1
                if self._bot_errors == 1 and R is not None:
                    R.log.exception("Ruben Royale bot")
        if self.script is not None:
            self.script.update(self, m)
        if self.net is not None:
            self.net.pull(m)
        m.step()
        self.last_tick_t = time.perf_counter()
        self.pending = [p for p in self.pending if p[0] > m.tick]
        for ev in m.events or ():
            self._event(ev)
            if self.coach is not None:
                self.coach.event(m, ev)
        if self.coach is not None and not self.guide:
            self.coach.update(self, m)
        tm = m.teams[self.me]
        if tm.rub >= RUB_MAX and m.tick > 40:
            if not self.leak_on:
                self.leaks += 1
                self.leak_on = True
        else:
            self.leak_on = False
        if self.net is not None:
            self.net.after_step(m)

    def _event(self, ev) -> None:
        k = ev[0]
        T = self.T
        if k == "hit":
            self.flash[ev[1]] = T
            if self.show_dmg and ev[2] >= 40:
                e = self._ent(ev[1])
                if e is not None:
                    self.nums.append([e.x, e.y, int(ev[2]), T, e.team])
                    if len(self.nums) > 40:
                        del self.nums[:10]
            e = self._ent(ev[1])
            if e is not None and e.kind == TOWER:
                self.stats["tower_hits"] += 1
        elif k == "death":
            _i, uid, x, y, team = ev[1], ev[2], ev[3], ev[4], ev[5]
            self._burst(x, y, QColor("#FFFFFF"), 8, 0.6)
        elif k == "boom":
            self.fx.append(Fx("ring", ev[1], ev[2], T, 0.45, QColor("#FFB347"), r=ev[3]))
        elif k == "spell":
            team, cid, x, y = ev[1], ev[2], ev[3], ev[4]
            col = QColor(art.SPELL_COL.get(cid, "#FFFFFF"))
            sp = CARDS[cid]["spec"]
            self.fx.append(Fx("spell", x, y, T, 0.7, col, cid, r=float(sp.get("rad", 2.0))))
            if team == self.me:
                n = 0
                for e in self.m.ents:
                    if e.alive and e.team != team and (e.x - x) ** 2 + (e.y - y) ** 2 <= float(sp.get("rad", 2)) ** 2:
                        n += 1
                self.stats["spells"].append((cid, n))
            if self.shake_on and float(sp.get("dmg", 0)) >= 600:
                self.shake = 0.5
            sfx("drop")
        elif k == "zap":
            a, b = self._ent(ev[1]), self._ent(ev[2])
            if a is not None and b is not None:
                self.fx.append(Fx("zap", a.x, a.y, T, 0.18, QColor("#9FE7FF"), x2=b.x, y2=b.y))
        elif k == "swing":
            a, b = self._ent(ev[1]), self._ent(ev[2])
            if a is not None and b is not None:
                dx, dy = b.x - a.x, b.y - a.y
                d = math.hypot(dx, dy) or 1.0
                self.lunge[a.id] = (T, dx / d, dy / d)
        elif k == "tower":
            team, kind = ev[1], ev[2]
            if self.shake_on:
                self.shake = 1.0
            tw = None
            for t in self.m.teams[team].towers:
                if not t.alive and t.uid == kind:
                    tw = t
            if tw is not None:
                self._burst(tw.x, tw.y, QColor("#FFD34D"), 30, 1.4)
            mine = team == self.me
            self.feed.append((self.T, 1 - team, "text", "🏰 " + (tr("You took a tower!") if not mine else tr("{n} took one of your towers", n=self.names[1 - team]))))
            self.set_banner(tr("Tower down!") if not mine else tr("You lost a tower"), "",
                            "#FFD34D" if not mine else "#FF6B78", 1.6)
            sfx("gun")
        elif k == "wake":
            if ev[1] == self.me:
                self.set_banner(tr("Your King Tower woke up"), "", "#8FC2FF", 1.2)
        elif k == "overtime":
            self.feed.append((self.T, self.me, "text", "⏱ " + tr("Overtime: the first tower to fall wins")))
            self.set_banner(tr("Overtime!"), tr("The first tower to fall wins"), "#FF7A2E", 2.2)
            sfx("beep")
        elif k == "surge":
            self.feed.append((self.T, ev[1], "text", "⚡ " + (tr("Your Rubium Surge is ready") if ev[1] == self.me else
                                                            tr("{n}'s Rubium Surge is ready", n=self.names[ev[1]]))))
            if ev[1] == self.me:
                self.set_banner(tr("Rubium Surge ready"), tr("Your next card costs 2 less"), "#FF4FD8", 1.8)
                sfx("rare")
        elif k == "ability":
            e = self._ent(ev[3])
            if e is not None:
                self.fx.append(Fx("ring", e.x, e.y, T, 0.8, QColor("#FF4FA3"), r=3.0))
        elif k == "emote":
            self.emotes.append((ev[1], ev[2], T))
        elif k == "pump":
            e = self._ent(ev[1])
            if e is not None and e.team == self.me:
                self.nums.append([e.x, e.y, "+1", T, e.team])
        elif k == "play":
            team, cid, x, y = ev[1], ev[2], ev[3], ev[4]
            self.feed.append((self.T, team, "card", cid))
            if team != self.me:
                self.fx.append(Fx("drop", x, y, T, 0.5, art.team_col(1)))
            sfx("card")
        elif k == "shield":
            e = self._ent(ev[1])
            if e is not None:
                self.fx.append(Fx("ring", e.x, e.y, T, 0.35, QColor("#C9B8FF"), r=0.8))

    def _ent(self, i: int):
        for e in self.m.ents:
            if e.id == i:
                return e
        return None

    def _burst(self, x, y, col, n, size) -> None:
        if getattr(R.GameGfx, "lite", False):
            n //= 2
        for _ in range(n):
            a = random.random() * 6.283
            sp = random.uniform(0.5, 2.5) * size
            self.fx.append(Fx("spark", x, y, self.T, random.uniform(0.35, 0.8), col, (math.cos(a) * sp, math.sin(a) * sp)))
        if len(self.fx) > 260:
            del self.fx[:len(self.fx) - 260]

    def set_banner(self, text: str, sub: str, col: str, dur: float) -> None:
        self.banner = (text, sub, QColor(col), self.T, dur)

    def _ended(self) -> None:
        m = self.m
        w = m.winner
        won = w == self.me
        if self.mode not in ("replay", "spectate"):
            sfx("bigwin" if won else ("lose" if w in (0, 1) else "off"))
        self.set_banner(tr("Victory!") if won else (tr("Draw") if w == 2 else tr("Defeat")),
                        tr("{a} to {b}", a=m.teams[self.me].crowns, b=m.teams[1 - self.me].crowns),
                        "#FFD34D" if won else ("#C9C4D6" if w == 2 else "#FF6B78"), 99)
        if not self.result_sent:
            self.result_sent = True
            QTimer.singleShot(1600, self._emit_result)

    def _emit_result(self) -> None:
        try:
            if self.isVisible() or self.parent() is not None:
                self.finished.emit(self.result())
        except RuntimeError:                       # the battle was closed in the meantime
            pass

    def result(self) -> dict:
        m = self.m
        me, op = m.teams[self.me], m.teams[1 - self.me]
        tips = []
        if self.leaks >= 2 or me.leaked >= 3 * RUB:
            tips.append(tr("You sat on full Rubium for {n} s: play a card before the bar is full.", n=int(me.leaked / max(1, 1) / TPS)))
        weak = [s for s in self.stats["spells"] if s[1] <= 1 and CARDS[s[0]]["spec"].get("dmg", 0) > 0]
        if weak:
            tips.append(tr("{n} of your spells hit one troop or none: wait for a group.", n=len(weak)))
        if me.lost_value > me.kills_value + 6:
            tips.append(tr("You lost {a} Rubium of troops and took {b}: answer with cheaper counters.",
                           a=int(me.lost_value), b=int(me.kills_value)))
        lost_lanes = [tw.lane for tw in me.towers if not tw.alive and tw.uid == "princess"]
        if lost_lanes:
            tips.append(tr("Your left tower fell: keep one card ready for that lane.") if lost_lanes[0] == 0 else
                        tr("Your right tower fell: keep one card ready for that lane."))
        if me.played < 15 and m.tick > 2400:
            tips.append(tr("Only {n} cards played: keep the Rubium moving.", n=me.played))
        if not tips:
            tips.append(tr("Clean game: you traded well and kept your Rubium moving."))
        return {"winner": m.winner, "me": self.me, "crowns": (me.crowns, op.crowns), "ticks": m.tick,
                "reason": m.end_reason, "log": list(m.log), "hash": m.state_hash(), "played": me.played,
                "spent": me.spent, "leaked": int(me.leaked / RUB), "kills": round(me.kills_value, 1),
                "lost": round(me.lost_value, 1), "tips": tips, "towers": 3 - sum(1 for t in op.towers if t.alive),
                "three": me.crowns >= 3, "cards": [c for _t, c in me.cards_played], "seed": m.seed,
                "mode": self.mode, "hp_low": (m.lowest_tower(self.me), m.lowest_tower(1 - self.me))}

    # ------------------------------------------------------------------ geometry
    def resizeEvent(self, _e) -> None:
        self._layout()

    def _layout(self) -> None:
        w, h = self.width(), self.height()
        hand_h = 5.6
        ts = min((h - 8) / (32 + hand_h), w * 0.62 / 18)
        self.ts = max(6.0, ts)
        aw, ah = 18 * self.ts, 32 * self.ts
        self.ox = (w - aw) / 2
        self.oy = max(4.0, (h - ah - hand_h * self.ts) / 2)
        self.floor = None
        self.zone_pm = None

    def to_screen(self, x: float, y: float):
        if self.me == 1:
            x, y = W - x, H - y
        return self.ox + x * self.ts, self.oy + y * self.ts

    def to_world(self, sx: float, sy: float):
        x, y = (sx - self.ox) / self.ts, (sy - self.oy) / self.ts
        if self.me == 1:
            x, y = W - x, H - y
        return x, y

    def arena_rect(self) -> QRectF:
        return QRectF(self.ox, self.oy, 18 * self.ts, 32 * self.ts)

    # ------------------------------------------------------------------ input
    def can_input(self) -> bool:
        return self.mode not in ("replay", "spectate") and not self.m.over and self.countdown <= 0

    def mousePressEvent(self, e) -> None:
        self.setFocus()
        pos = e.position()
        self.mouse = pos
        if self.guide:                                  # a click goes to the next part (right-click: back)
            if e.button() == Qt.MouseButton.RightButton:
                self.guide_i = max(0, self.guide_i - 1)
            else:
                self._guide_next()
            self.update()
            return
        if self.guide_btn.contains(pos):
            self.open_guide()
            self.guide_pulse = False
            self.sel = -1
            self.update()
            return
        if self.mode in ("replay", "spectate"):
            for i, rr in enumerate(self.speed_rects):
                if rr.contains(pos):
                    self._replay_button(i)
            return
        if not self.can_input():
            return
        if self.emote_open:
            for i, rr in enumerate(self.emote_rects):
                if rr.contains(pos):
                    self._emote(i)
            self.emote_open = False
            return
        if self.emote_btn.contains(pos):
            self.emote_open = True
            return
        if self.ability_rect.contains(pos):
            self._ability()
            return
        for i, rr in enumerate(self.hand_rects):
            if rr.contains(pos):
                if self.sel == i:
                    self.sel = -1
                else:
                    self.sel = i
                    self.drag = True
                    sfx("pick")
                self._ghost()
                return
        if self.sel >= 0 and self.arena_rect().contains(pos):
            self._try_play()
        elif e.button() == Qt.MouseButton.RightButton:
            self.sel = -1

    def mouseMoveEvent(self, e) -> None:
        self.mouse = e.position()
        if self.sel >= 0:
            self._ghost()

    def mouseReleaseEvent(self, e) -> None:
        self.mouse = e.position()
        if self.drag and self.sel >= 0 and self.arena_rect().contains(self.mouse):
            self._try_play()
        self.drag = False

    def keyPressEvent(self, e) -> None:
        k = e.key()
        if k in (Qt.Key.Key_H, Qt.Key.Key_F1, Qt.Key.Key_Question):
            if self.guide:
                self.guide = False
            else:
                self.open_guide()
            self.guide_pulse = False
            self.update()
            return
        if self.guide:
            if k == Qt.Key.Key_Escape:
                self.guide = False
            elif k in (Qt.Key.Key_Left, Qt.Key.Key_Backspace):
                self.guide_i = max(0, self.guide_i - 1)
            elif k in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Right):
                self._guide_next()
            self.update()
            return
        if self.cfg.get("test") and self.mode not in ("replay", "spectate", "pvp") and not self.m.over:
            if k == Qt.Key.Key_F5:                          # admin test mode only: never in a real battle
                self.m._end(self.me, "test")
                return
            if k == Qt.Key.Key_F6:
                self.m._end(1 - self.me, "test")
                return
            if k == Qt.Key.Key_F7:
                self.m.teams[self.me].rub = RUB_MAX
                return
            if k == Qt.Key.Key_F8:
                self.speed = 1.0 if self.speed > 1.0 else 4.0
                return
        if k == Qt.Key.Key_Escape:
            if self.sel >= 0 or self.emote_open:
                self.sel = -1
                self.emote_open = False
                return
            self.quit_req.emit()
            return
        if self.mode in ("replay", "spectate"):
            if k == Qt.Key.Key_Space:
                self.paused = not self.paused
            return
        if not self.can_input():
            return
        if Qt.Key.Key_1 <= k <= Qt.Key.Key_4:
            i = k - Qt.Key.Key_1
            self.sel = -1 if self.sel == i else i
            self._ghost()
            sfx("pick")
        elif k == Qt.Key.Key_Q:
            self._ability()
        elif k == Qt.Key.Key_E:
            self.emote_open = not self.emote_open
        elif k == Qt.Key.Key_P and self.mode in ("practice", "tutorial"):
            self.paused = not self.paused

    def _ghost(self) -> None:
        if self.sel < 0 or not self.arena_rect().contains(self.mouse):
            self.ghost = None
            return
        m = self.m
        cid = m.teams[self.me].hand[self.sel]
        x, y = self.to_world(self.mouse.x(), self.mouse.y())
        if CARDS[cid]["kind"] != "spell":
            x, y = math.floor(x) + 0.5, math.floor(y) + 0.5
        legal = m.legal_spot(self.me, cid, x, y)
        self.ghost = (cid, x, y, legal)

    def rub_now(self) -> float:
        tm = self.m.teams[self.me]
        spent = sum(c for _t, c in self.pending)
        frac = min(1.0, (time.perf_counter() - self.last_tick_t) / DT) if not self.m.over else 0.0
        r = (tm.rub + (self.m.rate() * frac if tm.rub < RUB_MAX else 0)) / RUB - spent
        return max(0.0, min(10.0, r))

    def _try_play(self) -> None:
        self._ghost()
        if self.ghost is None:
            return
        cid, x, y, legal = self.ghost
        m = self.m
        if not legal:
            self.set_banner(tr("You can't place it there"), "", "#FF6B78", 0.8)
            sfx("off")
            return
        cost = m.surge_cost(self.me, cid)
        if cost > self.rub_now() + 1e-6:
            self.set_banner(tr("Not enough Rubium"), "", "#FF6B78", 0.8)
            sfx("off")
            return
        if any(c == cid for _t, c in self.pending_cards()):
            return
        slot = self.sel
        inp = (m.tick + (self.net.delay if self.net is not None else 1), self.me, "p", slot, cid,
               int(round(x * 4)), int(round(y * 4)))
        if self.net is not None:
            self.net.send(inp)
        m.push_input(inp)
        self.pending.append((inp[0], cost))
        self._pend_cards.append((inp[0], cid))
        self.sel = -1
        self.ghost = None
        self.fx.append(Fx("drop", x, y, self.T, 0.5, art.team_col(0)))
        if self.script is not None:
            self.script.played(self, cid, x, y)

    def pending_cards(self):
        self._pend_cards = [p for p in self._pend_cards if p[0] > self.m.tick]
        return self._pend_cards

    def _ability(self) -> None:
        m = self.m
        if m.ability_ready(self.me) is None:
            return
        inp = (m.tick + (self.net.delay if self.net is not None else 1), self.me, "a", 0, "", 0, 0)
        if self.net is not None:
            self.net.send(inp)
        m.push_input(inp)
        sfx("epic")

    def _emote(self, i: int) -> None:
        m = self.m
        if sum(1 for t, _i, t0 in self.emotes if t == self.me and self.T - t0 < 3.0):
            return
        inp = (m.tick + (self.net.delay if self.net is not None else 1), self.me, "e", i, "", 0, 0)
        if self.net is not None:
            self.net.send(inp)
        m.push_input(inp)

    def _replay_button(self, i: int) -> None:
        if i == 0:
            self.paused = not self.paused
        elif i in (1, 2, 3):
            self.speed = (1.0, 2.0, 4.0)[i - 1]
        elif i == 4:
            self._seek(max(0, self.m.tick - 10 * TPS))
        elif i == 5:
            self._seek(self.m.tick + 10 * TPS)

    def _seek(self, tick: int) -> None:
        """Replays: jump by re-running the match from the start (a few ms)."""
        c = self.cfg
        m = Match(int(c["seed"]), c["decks"], levels=c.get("levels"), king_lvls=c.get("king_lvls", (9, 9)),
                  cap=int(c.get("cap", 12)), names=tuple(self.names), events=False)
        for inp in self.replay_log:
            m.push_input(inp)
        m.run_to(tick)
        m.want_events = True
        m.events = []
        self.m = m
        self.fx.clear()
        self.nums.clear()
        self.end_t = None if not m.over else self.end_t

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _e) -> None:
        if R is not None:
            R.GameGfx.paint(self, self._paint, "tc")
        else:
            self._paint(self)

    def _paint(self, _w) -> None:
        try:
            self._paint_all()
        except Exception:  # noqa: BLE001  (safety net: one bad frame is skipped, the battle goes on)
            self._paint_errors = getattr(self, "_paint_errors", 0) + 1
            if self._paint_errors == 1 and R is not None:
                R.log.exception("Ruben Royale frame")

    def _paint_all(self) -> None:
        self.spots = []
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dev = max(1.0, min(3.0, self.devicePixelRatioF()))
        w, h = self.width(), self.height()
        if self.floor is None or self.floor_key != (self.arena, round(self.ts, 2), dev):
            self.floor = art.arena_floor(self.arena, 18 * self.ts, 32 * self.ts, self.ts, dev)
            self.floor_key = (self.arena, round(self.ts, 2), dev)
        a = ARENAS[self.arena - 1]
        bg = QLinearGradient(QPointF(0, 0), QPointF(0, h))
        bg.setColorAt(0, QColor(12, 10, 20))
        bg.setColorAt(1, art.mx(QColor(a["ground"][1]), QColor(8, 6, 14), 0.82))
        p.fillRect(QRectF(0, 0, w, h), bg)
        sx = sy = 0.0
        if self.shake > 0 and self.shake_on:
            sx = math.sin(self.T * 70) * self.ts * 0.15 * self.shake
            sy = math.cos(self.T * 63) * self.ts * 0.15 * self.shake
            self.shake = max(0.0, self.shake - 0.06)
        p.save()
        p.translate(sx, sy)
        ar = self.arena_rect()
        # the board (rotated for the top player so they always defend at the bottom)
        if self.me == 1:
            p.save()
            p.translate(ar.center())
            p.rotate(180)
            p.translate(-ar.center())
            p.drawPixmap(QPointF(self.ox, self.oy), self.floor)
            p.restore()
        else:
            p.drawPixmap(QPointF(self.ox, self.oy), self.floor)
        p.save()
        p.setClipRect(ar)
        p.translate(self.ox, self.oy)
        self.amb.draw(p, ar.width(), ar.height(), self.ts)
        p.restore()
        if self.sel >= 0 and self.can_input():
            self._paint_zones(p, dev)
        alpha = 0.0 if self.m.over or self.paused else min(1.0, self._acc / DT)
        self._paint_zones_fx(p)
        self._paint_world(p, alpha, dev)
        self._paint_fx(p)
        if self.ghost is not None and self.can_input():
            self._paint_ghost(p, dev)
        p.restore()
        self._paint_hud(p, dev)
        self._paint_side(p, dev)
        self._paint_place_hint(p)
        if self.coach is not None and not self.guide:
            self.coach.paint(self, p)
        self._paint_banner(p)
        if self.countdown > 0:
            self._paint_count(p)
        if self.wait_msg:
            self._center_text(p, self.wait_msg, ar.center().y() - self.ts * 4, 16, "#FFFFFF")
        if self.paused and self.mode in ("practice", "tutorial"):
            self._center_text(p, tr("Paused (P to carry on)"), ar.center().y(), 18, "#FFFFFF")
        if self.script is not None and not self.guide:
            self.script.paint(self, p)
        if self.guide:
            self._paint_guide(p)
        p.end()

    GUIDE = {
        "timer": ("Clock", "Time left. In the last minute Rubium comes twice as fast; in overtime, three times as fast."),
        "hand": ("Your hand", "Click a card (or press 1-4), then click on your half, or drag it there. The gem is its Rubium cost."),
        "next": ("Next", "The card that joins your hand after your next play."),
        "rub": ("Rubium", "Fills by itself up to 10. Don't sit at 10: what fills past it is lost."),
        "surge": ("Rubium Surge", "Destroy 14 Rubium of enemy troops to fill it: your next card then costs 2 less. Once per battle."),
        "emote": ("Emotes", "Say something to your opponent (or press E)."),
        "ability": ("Mythic ability", "Your Mythic's power (Q). It costs Rubium and recharges."),
        "op": ("Your opponent", "Name, trophies, crowns taken and the health of each of their towers."),
        "me": ("You", "Your crowns and your towers' health. The King sleeps until he is hit or loses a tower."),
        "seen": ("Their deck so far", "Every card they have played. Dim cards were played in their last 4 moves: they can't be in "
                 "their hand yet, so attack when their answer is out."),
        "feed": ("Battle feed", "Everything that happened, newest first: who played what, and for how much Rubium."),
        "card": ("Picked card", "The card you are holding: its numbers, what it beats and what beats it."),
        "cycle": ("Your cycle", "Your 8 cards in order: your hand, then the ones waiting. A card you play goes to the back."),
        "arena": ("Reading the battle", "Their Rubium, counted from what they played (attack when they are low), and the lane bars: "
                  "whose troops are worth more in each lane."),
        "keys": ("Controls", "1-4 pick a card · Q ability · E emotes · H this guide · Esc leave."),
    }

    def _paint_guide_btn(self, p, r: QRectF) -> None:
        if self.mode in ("replay", "spectate"):
            self.guide_btn = QRectF()
            return
        self.guide_btn = r
        ts = self.ts
        if self.guide_pulse:
            k = 0.5 + 0.5 * math.sin(self.T * 5)
            g = QRadialGradient(r.center(), r.width())
            g.setColorAt(0, QColor(255, 211, 77, int(160 * k)))
            g.setColorAt(1, QColor(255, 211, 77, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(r.center(), r.width(), r.width())
        p.setPen(QPen(QColor(255, 211, 77, 220), max(1.5, ts * 0.08)))
        p.setBrush(QColor(10, 8, 16, 200))
        p.drawEllipse(r)
        p.setFont(self._f(ts * 0.7))
        p.setPen(QColor("#FFD34D"))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), "?")

    GUIDE_ORDER = ("hand", "rub", "next", "timer", "op", "me", "seen", "feed", "card", "cycle", "arena", "surge",
                   "ability", "emote", "keys")

    def open_guide(self) -> None:
        self.guide = True
        self.guide_i = 0
        self.sel = -1

    def _guide_steps(self) -> list:
        have = {key: r for r, key in self.spots if r.width() > 4}
        return [(key, have[key]) for key in self.GUIDE_ORDER if key in have]

    def _guide_next(self) -> None:
        self.guide_i += 1
        if self.guide_i >= len(self._guide_steps()):
            self.guide = False
            self.guide_i = 0

    def _paint_guide(self, p) -> None:
        """One part of the screen at a time: lit up, everything else dimmed, what it is for, and the way on."""
        steps = self._guide_steps()
        if not steps:
            return
        i = max(0, min(self.guide_i, len(steps) - 1))
        key, r = steps[i]
        title, text = self.GUIDE[key]
        ts = self.ts
        W, H = float(self.width()), float(self.height())
        hole = r.adjusted(-ts * 0.2, -ts * 0.2, ts * 0.2, ts * 0.2)
        p.save()
        shade = QPainterPath()
        shade.addRect(QRectF(0, 0, W, H))
        cut = QPainterPath()
        cut.addRoundedRect(hole, ts * 0.4, ts * 0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 4, 12, 185))
        p.drawPath(shade.subtracted(cut))
        k = 0.5 + 0.5 * math.sin(self.T * 4)
        p.setPen(QPen(QColor(255, 211, 77, int(170 + 80 * k)), max(2.0, ts * 0.12)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(hole, ts * 0.4, ts * 0.4)
        # the card with the words: beside the part, on the side with more room, always fully on screen
        bw = min(ts * 13.0, W * 0.42)
        p.setFont(self._f(ts * 0.5, False))
        fm = p.fontMetrics()
        body_h = fm.boundingRect(QRectF(0, 0, bw - ts * 0.8, 4000).toRect(), int(Qt.TextFlag.TextWordWrap), tr(text)).height()
        bh = body_h + ts * 2.6
        g = ts * 0.5
        room = {"right": W - hole.right(), "left": hole.left(), "below": H - hole.bottom(), "above": hole.top()}
        if room["right"] >= bw + 2 * g or room["left"] >= bw + 2 * g:
            x = hole.right() + g if room["right"] >= room["left"] else hole.left() - g - bw
            y = hole.center().y() - bh / 2
        else:
            x = hole.center().x() - bw / 2
            y = hole.bottom() + g if room["below"] >= room["above"] else hole.top() - g - bh
        x = max(g, min(W - bw - g, x))
        y = max(g, min(H - bh - g, y))
        box = QRectF(x, y, bw, bh)
        p.setPen(QPen(QColor(255, 211, 77, 220), 1.5))
        p.setBrush(QColor(22, 17, 34, 250))
        p.drawRoundedRect(box, ts * 0.4, ts * 0.4)
        p.setFont(self._f(ts * 0.42))
        p.setPen(QColor(255, 211, 77, 200))
        p.drawText(QRectF(box.left() + ts * 0.4, box.top() + ts * 0.25, bw - ts * 0.8, ts * 0.6),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), tr("{a} of {b}", a=i + 1, b=len(steps)))
        p.setFont(self._f(ts * 0.62))
        p.setPen(QColor("#FFD34D"))
        p.drawText(QRectF(box.left() + ts * 0.4, box.top() + ts * 0.8, bw - ts * 0.8, ts * 0.8),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), tr(title))
        p.setFont(self._f(ts * 0.5, False))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(box.left() + ts * 0.4, box.top() + ts * 1.65, bw - ts * 0.8, body_h + ts * 0.2),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), tr(text))
        last = i == len(steps) - 1
        p.setFont(self._f(ts * 0.4, False))
        p.setPen(QColor(200, 195, 220))
        foot = tr("Click or Space: got it, start!") if last else tr("Click or Space: next  ·  right-click: back  ·  Esc: close")
        p.drawText(QRectF(box.left() + ts * 0.4, box.bottom() - ts * 0.75, bw - ts * 0.8, ts * 0.6),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), foot)
        if self.mode not in ("practice", "tutorial", "drill"):
            p.setFont(self._f(ts * 0.42))
            p.setPen(QColor("#FF9AA6"))
            p.drawText(QRectF(0, H - ts * 0.8, W, ts * 0.6), int(Qt.AlignmentFlag.AlignCenter),
                       tr("The battle keeps going while the guide is open."))
        p.restore()

    def _f(self, px: float, bold: bool = True) -> QFont:
        f = QFont()
        f.setFamilies(list(getattr(R, "FONT_FAMILIES", ["Segoe UI"])))
        f.setPixelSize(max(7, int(px)))
        f.setBold(bold)
        return f

    def _center_text(self, p, text, y, px, col) -> None:
        p.save()
        p.setFont(self._f(self.ts * px / 16 * 1.0))
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text) + self.ts * 1.5
        r = QRectF(self.width() / 2 - tw / 2, y - self.ts * 0.9, tw, self.ts * 1.8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor(col))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)
        p.restore()

    def _paint_zones(self, p, dev) -> None:
        """While a card is picked: the tiles you can't use are shaded red."""
        m = self.m
        cid = m.teams[self.me].hand[self.sel]
        kind = CARDS[cid]["kind"]
        if kind == "spell" or CARDS[cid]["spec"].get("burrow"):
            return
        key = (tuple(m.pockets(self.me)), round(self.ts, 2), self.me, kind)
        if self.zone_pm is None or self.zone_key != key:
            from PyQt6.QtGui import QPixmap
            pm = QPixmap(int(18 * self.ts * dev) + 1, int(32 * self.ts * dev) + 1)
            pm.setDevicePixelRatio(dev)
            pm.fill(QColor(0, 0, 0, 0))
            q = QPainter(pm)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QColor(255, 60, 80, 70))
            for ty in range(32):
                for tx in range(18):
                    x, y = tx + 0.5, ty + 0.5
                    ly = mirror_y(y, self.me)
                    ok = ly >= 17.0
                    if not ok and 10.5 <= ly < 15.0:
                        ok = (0 if x < 9 else 1) in m.pockets(self.me)
                    if not ok:
                        sx, sy = (x - 0.5, y - 0.5) if self.me == 0 else (W - x - 0.5, H - y - 0.5)
                        q.drawRect(QRectF(sx * self.ts, sy * self.ts, self.ts, self.ts))
            q.end()
            self.zone_pm = pm
            self.zone_key = key
        p.drawPixmap(QPointF(self.ox, self.oy), self.zone_pm)
        p.setPen(QPen(QColor(255, 255, 255, 120), max(1.0, self.ts * 0.08), Qt.PenStyle.DashLine))
        y0 = self.to_screen(0, 17.0 if self.me == 0 else 15.0)[1]
        p.drawLine(QPointF(self.ox, y0), QPointF(self.ox + 18 * self.ts, y0))

    def _paint_ghost(self, p, dev) -> None:
        cid, x, y, legal = self.ghost
        c = CARDS[cid]
        sp = c["spec"]
        sx, sy = self.to_screen(x, y)
        ts = self.ts
        col = QColor(255, 255, 255) if legal else QColor(255, 80, 90)
        p.save()
        if c["kind"] == "spell":
            r = float(sp.get("rad", 2.0)) * ts
            if "roll" in sp:
                ln = float(sp["roll"][0]) * ts
                rr = QRectF(sx - 1.8 * ts, sy - ln, 3.6 * ts, ln)
                p.setPen(QPen(col, max(1.0, ts * 0.08), Qt.PenStyle.DashLine))
                p.setBrush(QColor(col.red(), col.green(), col.blue(), 40))
                p.drawRect(rr)
            else:
                p.setPen(QPen(col, max(1.0, ts * 0.08), Qt.PenStyle.DashLine))
                p.setBrush(QColor(col.red(), col.green(), col.blue(), 40))
                p.drawEllipse(QPointF(sx, sy), r, r)
        else:
            rng = float(sp.get("rng", 0))
            if rng >= 2.5:
                p.setPen(QPen(QColor(255, 255, 255, 70), max(1.0, ts * 0.05), Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(sx, sy), rng * ts, rng * ts)
            p.setOpacity(0.55)
            px = art.unit_px(cid, ts)
            pm, _w = art.sprite(cid, 0, px, dev, building=c["kind"] == "building")
            pw = pm.width() / pm.devicePixelRatio()
            p.drawPixmap(QPointF(sx - pw / 2, sy - pw / 2), pm)
            p.setOpacity(1.0)
            p.setPen(QPen(col, max(1.5, ts * 0.12)))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 50))
            p.drawRoundedRect(QRectF(sx - ts / 2, sy - ts / 2, ts, ts), ts * 0.15, ts * 0.15)
        if not legal:                                    # a clear "not here"
            p.setPen(QPen(QColor(255, 80, 90), max(2.0, ts * 0.16), cap=Qt.PenCapStyle.RoundCap))
            k = ts * 0.32
            p.drawLine(QPointF(sx - k, sy - k), QPointF(sx + k, sy + k))
            p.drawLine(QPointF(sx - k, sy + k), QPointF(sx + k, sy - k))
        p.restore()

    def _paint_place_hint(self, p) -> None:
        """While a card is held: one plain line saying what to do (and why a spot is refused)."""
        if self.sel < 0 or not self.can_input() or self.guide:
            return
        hand = self.m.teams[self.me].hand
        if self.sel >= len(hand):
            return
        cid = hand[self.sel]
        c = CARDS[cid]
        name = c["fr" if fr() else "en"]
        if self.ghost is not None and not self.ghost[3]:
            text = tr("Not here: troops and buildings go on your half (red is theirs)") if c["kind"] != "spell" \
                else tr("Not here")
            col = "#FF8A94"
        elif c["kind"] == "spell":
            text = tr("{c}: click anywhere on the arena to cast it  ·  right-click to cancel", c=name)
            col = "#FFE9A8"
        else:
            text = tr("{c}: click a spot on your half to place it  ·  right-click to cancel", c=name)
            col = "#FFE9A8"
        ar = self.arena_rect()
        ts = self.ts
        p.save()
        p.setFont(self._f(ts * 0.48))
        fm = p.fontMetrics()
        w = min(ar.width() - ts * 0.6, fm.horizontalAdvance(text) + ts * 1.2)
        box = QRectF(ar.center().x() - w / 2, ar.bottom() - ts * 1.0, w, ts * 0.92)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 8, 16, 215))
        p.drawRoundedRect(box, ts * 0.4, ts * 0.4)
        p.setPen(QColor(col))
        p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), fm.elidedText(text, Qt.TextElideMode.ElideRight, int(w - ts * 0.6)))
        p.restore()

    def _paint_zones_fx(self, p) -> None:
        ts = self.ts
        m = self.m
        for z in m.zones:
            k = z["k"]
            if k == "spell":
                f = (m.tick - z["t0"]) / max(1.0, z["land"] - z["t0"])
                if z["land"] - z["t0"] <= 1:
                    continue
                x = z["sx"] + (z["x"] - z["sx"]) * f
                y = z["sy"] + (z["y"] - z["sy"]) * f
                sx, sy = self.to_screen(x, y)
                arc = math.sin(f * math.pi) * ts * 3
                col = QColor(art.SPELL_COL.get(z["cid"], "#FFFFFF"))
                g = QRadialGradient(QPointF(sx, sy - arc), ts * 0.7)
                g.setColorAt(0, QColor(255, 255, 255))
                g.setColorAt(0.4, col)
                g.setColorAt(1, art.a_(col, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(sx, sy - arc), ts * 0.7, ts * 0.7)
                tx, ty = self.to_screen(z["x"], z["y"])
                p.setPen(QPen(art.a_(col, 0.5), max(1.0, ts * 0.06), Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                rad = float(CARDS[z["cid"]]["spec"].get("rad", 2.0)) * ts
                p.drawEllipse(QPointF(tx, ty), rad, rad)
            elif k in ("dot", "pull", "shower"):
                sx, sy = self.to_screen(z["x"], z["y"])
                rad = z["rad"] * ts
                col = QColor(art.SPELL_COL.get(z["cid"], "#FFFFFF"))
                g = QRadialGradient(QPointF(sx, sy), rad)
                g.setColorAt(0, art.a_(col, 0.35))
                g.setColorAt(1, art.a_(col, 0.08))
                p.setPen(QPen(art.a_(col, 0.6), max(1.0, ts * 0.06)))
                p.setBrush(g)
                p.drawEllipse(QPointF(sx, sy), rad, rad)
                if k == "pull":
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    for i in range(3):
                        rr = rad * (0.3 + 0.25 * i)
                        p.drawArc(QRectF(sx - rr, sy - rr, rr * 2, rr * 2), int((self.T * 400 + i * 120) * 16) % (360 * 16), 200 * 16)
                elif k == "dot":
                    rnd = random.Random(z["t0"])
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(art.a_(col, 0.8))
                    for _ in range(10):
                        a = rnd.random() * 6.28 + self.T * rnd.uniform(-1, 1)
                        rr = rnd.random() * rad
                        p.drawEllipse(QPointF(sx + math.cos(a) * rr, sy + math.sin(a) * rr), ts * 0.08, ts * 0.08)
            elif k == "roll":
                sx, sy = self.to_screen(z["x"], z["y"])
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#6E4FA8"))
                p.drawRoundedRect(QRectF(sx - 1.8 * ts, sy - 0.45 * ts, 3.6 * ts, 0.9 * ts), 0.4 * ts, 0.4 * ts)
                p.setBrush(QColor(232, 216, 255, 140))
                for i in range(5):
                    p.drawEllipse(QPointF(sx - 1.4 * ts + i * 0.7 * ts, sy + math.sin(self.T * 20 + i) * ts * 0.15), ts * 0.12, ts * 0.12)

    def _paint_world(self, p, alpha: float, dev) -> None:
        m = self.m
        ts = self.ts
        T = self.T
        items = []
        for e in m.ents:
            x = e.px + (e.x - e.px) * alpha
            y = e.py + (e.y - e.py) * alpha
            sx, sy = self.to_screen(x, y)
            items.append((sy + (1000 if e.fly else 0) + (0 if e.kind != TOWER else -0.5 * ts), e, sx, sy))
        items.sort(key=lambda q: q[0])
        aim = {}
        for e in m.ents:
            if e.kind == TOWER and e.alive and e.target is not None and e.target.alive:
                aim[e.id] = self.to_screen(e.target.x, e.target.y)
        for _k, e, sx, sy in items:
            rel = 0 if e.team == self.me else 1
            if e.kind == TOWER:
                if not e.alive:
                    art.draw_rubble(p, sx, sy, ts, e.uid == "king")
                    continue
                hitf = max(0.0, 1.0 - (T - self.flash.get(e.id, -9)) / 0.2)
                art.draw_tower(p, e.uid, sx, sy, ts, rel, self.arena, T, awake=e.wake, hit=hitf, aim=aim.get(e.id))
                self._bar(p, e, sx, sy - ts * (2.3 if e.uid == "king" else 1.9), ts * (2.8 if e.uid == "king" else 2.2), rel, True)
                continue
            if not e.alive:
                continue
            if e.invis > 0 and e.team != self.me:
                continue
            if e.burrow > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(90, 70, 50, 170))
                p.drawEllipse(QPointF(sx, sy), ts * 0.35, ts * 0.22)
                continue
            px = art.unit_px(e.uid, ts) if e.kind == TROOP else int(ts * 2.2)
            pm, wh = art.sprite(e.uid, rel, px, dev, building=e.kind == BUILDING)
            pw = pm.width() / pm.devicePixelRatio()
            lift = 0.0
            if e.fly:
                lift = ts * (0.6 + 0.12 * math.sin(T * 3 + e.id))
            if e.air_t > 0 and e.air_land is not None:
                tot = float(e.air_land[2]) or 1.0
                f = 1.0 - e.air_t / tot
                lift = math.sin(f * math.pi) * ts * 1.2
            # shadow
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawEllipse(QPointF(sx, sy + px * 0.32), px * 0.36, px * 0.14)
            # team ring
            col = art.team_col(rel)
            p.setBrush(Qt.BrushStyle.NoBrush)
            pen = QPen(art.a_(col, 0.75), max(1.0, ts * 0.07))
            if rel == 1:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            if e.kind == TROOP:
                p.drawEllipse(QPointF(sx, sy + px * 0.3), px * 0.3, px * 0.12)
            bob = 0.0
            if e.kind == TROOP and not e.attacking and e.dep <= 0 and e.stun <= 0:
                bob = abs(math.sin(T * 9 + e.id)) * ts * 0.08
            lx = ly = 0.0
            lu = self.lunge.get(e.id)
            if lu is not None and T - lu[0] < 0.18:
                k = math.sin((T - lu[0]) / 0.18 * math.pi) * ts * 0.25
                dx, dy = lu[1], lu[2]
                if self.me == 1:
                    dx, dy = -dx, -dy
                lx, ly = dx * k, dy * k
            dep = e.dep > 0 and e.kind != TOWER
            if dep:
                p.setOpacity(0.55)
            if e.invis > 0:
                p.setOpacity(0.3)
            p.drawPixmap(QPointF(sx - pw / 2 + lx, sy - pw / 2 - lift - bob + ly), pm)
            hf = T - self.flash.get(e.id, -9)
            if hf < 0.12:
                p.setOpacity(0.6 * (1 - hf / 0.12))
                p.drawPixmap(QPointF(sx - pw / 2 + lx, sy - pw / 2 - lift - bob + ly), wh)
            p.setOpacity(1.0)
            if e.surge:
                g = QRadialGradient(QPointF(sx, sy - lift), px * 0.7)
                g.setColorAt(0, QColor(255, 79, 216, 0))
                g.setColorAt(0.7, QColor(255, 79, 216, int(60 + 40 * math.sin(T * 6))))
                g.setColorAt(1, QColor(255, 79, 216, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.7, px * 0.7)
            if dep:
                f = 1.0 - e.dep / max(1.0, TPS * float(e.spec.get("dep", 1.0)))
                p.setPen(QPen(QColor(255, 255, 255, 200), max(1.5, ts * 0.09)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawArc(QRectF(sx - ts * 0.4, sy - ts * 0.4 - lift, ts * 0.8, ts * 0.8), 90 * 16, int(-360 * 16 * f))
            if e.stun > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(170, 225, 255, 90))
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.45, px * 0.45)
                for k in range(3):
                    a = T * 6 + k * 2.09
                    p.setBrush(QColor("#FFE34D"))
                    p.drawEllipse(QPointF(sx + math.cos(a) * px * 0.3, sy - px * 0.45 - lift + math.sin(a) * px * 0.08),
                                  ts * 0.07, ts * 0.07)
            elif e.slow_t > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(120, 190, 255, 60))
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.42, px * 0.42)
            if e.buff > 0:
                p.setPen(QPen(QColor(255, 79, 216, 160), max(1.0, ts * 0.06)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(sx, sy - lift), px * 0.5, px * 0.5)
            if "ramp" in e.spec and e.attacking and e.target is not None and e.target.alive:
                tx, ty = self.to_screen(e.target.x, e.target.y)
                st = 0 if e.ramp_t < 2 * TPS else (1 if e.ramp_t < 4 * TPS else 2)
                bc = [QColor(255, 200, 120), QColor(255, 140, 60), QColor(255, 60, 40)][st]
                p.setPen(QPen(bc, max(1.0, ts * (0.08 + 0.07 * st)), cap=Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(sx, sy - lift - px * 0.2), QPointF(tx, ty))
            if e.kind == BUILDING or e.hp < e.hpmax - 0.5 or e.shield > 0:
                self._bar(p, e, sx, sy - lift - px * 0.62, max(ts * 0.9, px * 0.6), rel, False)
            if e.charged:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 230, 120, 120))
                p.drawEllipse(QPointF(sx, sy - lift + px * 0.2), px * 0.35, px * 0.12)
        # projectiles
        for pr in m.projs:
            if not pr.alive:
                continue
            sx, sy = self.to_screen(pr.x, pr.y)
            col = art.team_col(0 if pr.team == self.me else 1)
            if pr.pierce:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#7A8494"))
                p.drawEllipse(QPointF(sx, sy), ts * 0.45, ts * 0.45)
                p.setBrush(QColor("#7CF2D6"))
                p.drawEllipse(QPointF(sx, sy), ts * 0.15, ts * 0.15)
                continue
            look = art.LOOK.get(pr.uid or "", None)
            if pr.uid in ("princess", "king"):
                c2 = QColor("#FFE9A8")
            elif look:
                c2 = QColor(look[3])
            else:
                c2 = QColor("#FFFFFF")
            if pr.spl > 0:
                g = QRadialGradient(QPointF(sx, sy), ts * 0.35)
                g.setColorAt(0, QColor(255, 255, 255))
                g.setColorAt(0.5, c2)
                g.setColorAt(1, art.a_(c2, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(sx, sy), ts * 0.35, ts * 0.35)
            else:
                dx, dy = pr.tx - pr.x, pr.ty - pr.y
                d = math.hypot(dx, dy) or 1.0
                if self.me == 1:
                    dx, dy = -dx, -dy
                p.setPen(QPen(c2, max(1.0, ts * 0.1), cap=Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(sx, sy), QPointF(sx - dx / d * ts * 0.45, sy - dy / d * ts * 0.45))
                p.setPen(QPen(art.a_(col, 0.6), max(1.0, ts * 0.05)))
                p.drawLine(QPointF(sx - dx / d * ts * 0.45, sy - dy / d * ts * 0.45),
                           QPointF(sx - dx / d * ts * 0.7, sy - dy / d * ts * 0.7))

    def _bar(self, p, e, cx, y, w, rel, tower) -> None:
        h = max(3.0, self.ts * (0.32 if tower else 0.18))
        r = QRectF(cx - w / 2, y, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), h / 2, h / 2)
        f = max(0.0, min(1.0, e.hp / e.hpmax))
        col = art.team_col(rel)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(r.left(), r.top(), r.width() * f, h), h / 2, h / 2)
        if e.shield > 0:
            p.setBrush(QColor(220, 220, 255))
            sf = min(1.0, e.shield / max(1.0, e.hpmax))
            p.drawRect(QRectF(r.left(), r.top() - h * 0.6, r.width() * sf, h * 0.45))
        if tower:
            p.setFont(self._f(h * 1.05))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(r.adjusted(0, -1, 0, 0), int(Qt.AlignmentFlag.AlignCenter), str(max(0, int(e.hp))))

    def _paint_fx(self, p) -> None:
        T = self.T
        ts = self.ts
        keep = []
        for f in self.fx:
            k = (T - f.t0) / f.dur
            if k >= 1.0:
                continue
            keep.append(f)
            sx, sy = self.to_screen(f.x, f.y)
            if f.kind == "ring":
                rr = f.r * ts * (0.3 + 0.7 * k)
                p.setPen(QPen(art.a_(f.col, 0.8 * (1 - k)), max(1.0, ts * 0.12 * (1 - k) + 1)))
                p.setBrush(art.a_(f.col, 0.18 * (1 - k)))
                p.drawEllipse(QPointF(sx, sy), rr, rr)
            elif f.kind == "spell":
                rr = f.r * ts * (0.5 + 0.5 * k)
                g = QRadialGradient(QPointF(sx, sy), rr)
                g.setColorAt(0, art.a_(QColor("#FFFFFF"), 0.7 * (1 - k)))
                g.setColorAt(0.4, art.a_(f.col, 0.55 * (1 - k)))
                g.setColorAt(1, art.a_(f.col, 0.0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(sx, sy), rr, rr)
                if f.val in ("lightning_ledger", "static_snap"):
                    p.setPen(QPen(art.a_(QColor("#FFFFFF"), 1 - k), max(1.5, ts * 0.12)))
                    for j in range(3):
                        a = j * 2.1 + f.t0
                        p.drawLine(QPointF(sx + math.cos(a) * rr * 0.6, sy - ts * 6), QPointF(sx + math.cos(a) * rr * 0.6, sy))
            elif f.kind == "zap":
                ex, ey = self.to_screen(f.x2, f.y2)
                p.setPen(QPen(art.a_(f.col, 1 - k), max(1.5, ts * 0.12), cap=Qt.PenCapStyle.RoundCap))
                mxx, myy = (sx + ex) / 2 + random.uniform(-1, 1) * ts * 0.4, (sy + ey) / 2 + random.uniform(-1, 1) * ts * 0.4
                p.drawPolyline(QPolygonF([QPointF(sx, sy), QPointF(mxx, myy), QPointF(ex, ey)]))
            elif f.kind == "spark":
                vx, vy = f.val
                if self.me == 1:
                    vx, vy = -vx, -vy
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(art.a_(f.col, 1 - k))
                p.drawEllipse(QPointF(sx + vx * ts * k, sy + vy * ts * k - ts * 0.6 * k), ts * 0.09 * (1 - k) + 1, ts * 0.09 * (1 - k) + 1)
            elif f.kind == "drop":
                rr = ts * (0.4 + 0.9 * k)
                p.setPen(QPen(art.a_(f.col, 0.9 * (1 - k)), max(1.0, ts * 0.1)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(sx, sy), rr, rr * 0.6)
        self.fx = keep
        # damage numbers
        keep = []
        p.setFont(self._f(ts * 0.55))
        for n in self.nums:
            k = (T - n[3]) / 0.8
            if k >= 1:
                continue
            keep.append(n)
            sx, sy = self.to_screen(n[0], n[1])
            p.setPen(art.a_(QColor("#FFFFFF") if n[4] != self.me else QColor("#FFB3B3"), 1 - k))
            p.drawText(QPointF(sx + ts * 0.2, sy - ts * (0.8 + 0.8 * k)), str(n[2]))
        self.nums = keep
        # emotes
        keep = []
        for team, i, t0 in self.emotes:
            k = (T - t0) / 2.4
            if k >= 1:
                continue
            keep.append((team, i, t0))
            mine = team == self.me
            kt = self.m.teams[team].king
            x, y = self.to_screen(kt.x, kt.y) if kt is not None else (self.width() / 2, self.height() / 2)
            y += (-ts * 3.2 if mine else ts * 2.5)
            r = QRectF(x - ts * 3.4, y - ts * 0.9, ts * 6.8, ts * 1.8)
            p.setOpacity(min(1.0, (1 - k) * 3))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawRoundedRect(r, ts * 0.6, ts * 0.6)
            p.setPen(QColor("#1B1722"))
            p.setFont(self._f(ts * 0.62))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), EMOTE_ICON[i % len(EMOTE_ICON)] + " " + tr(EMOTE_TEXT[i % len(EMOTE_TEXT)]))
            p.setOpacity(1.0)
        self.emotes = keep

    # ------------------------------------------------------------------ the HUD
    def _paint_hud(self, p, dev) -> None:
        m = self.m
        ts = self.ts
        ar = self.arena_rect()
        me, op = m.teams[self.me], m.teams[1 - self.me]
        # top: time and crowns
        top = QRectF(ar.right() - ts * 4.6, ar.top() + ts * 0.25, ts * 4.3, ts * 1.6)
        self.spots.append((top, "timer"))
        self._paint_guide_btn(p, QRectF(ar.right() - ts * 1.55, ar.top() + ts * 2.75, ts * 1.25, ts * 1.25))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 8, 16, 190))
        p.drawRoundedRect(top, ts * 0.5, ts * 0.5)
        tl = m.time_left()
        mm, ss = int(tl) // 60, int(tl) % 60
        p.setFont(self._f(ts * 0.78))
        rate = m.rate()
        p.setPen(QColor("#FFFFFF") if rate == 1 else (QColor("#FF9AE8") if rate == 2 else QColor("#FFD34D")))
        p.drawText(QRectF(top.left(), top.top(), top.width(), top.height() * 0.62), int(Qt.AlignmentFlag.AlignCenter),
                   f"{mm}:{ss:02d}")
        p.setFont(self._f(ts * 0.42))
        p.setPen(QColor(220, 220, 230))
        sub = tr("Overtime") if m.ot else (tr("2x Rubium") if rate == 2 else tr("Time left"))
        if rate == 3:
            sub = tr("3x Rubium")
        p.drawText(QRectF(top.left(), top.top() + top.height() * 0.55, top.width(), top.height() * 0.4),
                   int(Qt.AlignmentFlag.AlignCenter), sub)
        # crowns: theirs top-left, mine bottom-left of the board
        self._crowns(p, QPointF(ar.left() + ts * 0.6, ar.top() + ts * 0.6), op.crowns, 1)
        self._crowns(p, QPointF(ar.left() + ts * 0.6, ar.bottom() - ts * 1.6), me.crowns, 0)
        p.setFont(self._f(ts * 0.5))
        p.setPen(QColor(255, 255, 255, 220))
        p.drawText(QRectF(ar.left() + ts * 0.6, ar.top() + ts * 1.55, ts * 6.5, ts * 0.8),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.names[1 - self.me])
        if self.net is not None:
            p.setFont(self._f(ts * 0.42, False))
            ping = self.net.ping_ms()
            p.setPen(QColor("#7CF29A") if ping < 120 else (QColor("#F5C04A") if ping < 220 else QColor("#FF6B6B")))
            p.drawText(QRectF(ar.right() - ts * 4.6, ar.top() + ts * 1.9, ts * 4.3, ts * 0.7),
                       int(Qt.AlignmentFlag.AlignCenter), tr("ping {n} ms", n=int(ping)))
        # bottom: the hand
        hy = ar.bottom() + ts * 0.25
        panel = QRectF(ar.left() - ts * 0.2, hy, ar.width() + ts * 0.4, ts * 5.3)
        g = QLinearGradient(panel.topLeft(), panel.bottomLeft())
        g.setColorAt(0, QColor(30, 24, 46, 235))
        g.setColorAt(1, QColor(14, 11, 22, 240))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(g)
        p.drawRoundedRect(panel, ts * 0.5, ts * 0.5)
        if self.mode in ("replay", "spectate"):
            self._paint_replay_bar(p, panel)
            return
        rub = self.rub_now()
        x_hand = panel.left() + ts * 3.1
        self.spots.append((QRectF(x_hand - ts * 0.1, panel.top() + ts * 0.15, 4 * ts * 2.8 + 3 * ts * 0.25 + ts * 0.2, ts * 3.75), "hand"))
        self.spots.append((QRectF(panel.left() + ts * 0.3, panel.top() + ts * 0.2, ts * 2.5, ts * 3.4), "next"))
        self.spots.append((QRectF(x_hand - ts * 1.4, panel.top() + ts * 3.95, 4 * ts * 2.8 + 3 * ts * 0.25 + ts * 1.5, ts * 1.15), "rub"))
        self.spots.append((QRectF(panel.right() - ts * 2.3, panel.top() + ts * 0.2, ts * 2.0, ts * 2.4), "surge"))
        self.spots.append((QRectF(panel.left() + ts * 0.6, panel.top() + ts * 3.85, ts * 1.9, ts * 1.2), "emote"))
        cw, chh = ts * 2.8, ts * 3.45
        x0 = panel.left() + ts * 3.1
        self.hand_rects = []
        for i, cid in enumerate(me.hand):
            r = QRectF(x0 + i * (cw + ts * 0.25), panel.top() + ts * 0.3, cw, chh)
            if i == self.sel:
                r.translate(0, -ts * 0.4)
            self.hand_rects.append(r)
            cost = m.surge_cost(self.me, cid)
            afford = rub + 1e-6 >= cost
            pend = any(c == cid for _t, c in self.pending_cards())
            art.paint_card(p, r, cid, None, cost, False, 0.0 if afford and not pend else 0.6, i == self.sel, fr(), False, dev)
            if not afford:
                f = max(0.0, min(1.0, rub / max(1, cost)))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 79, 216, 70))
                p.drawRect(QRectF(r.left(), r.bottom() - r.height() * f, r.width(), r.height() * f))
            p.setFont(self._f(ts * 0.4, False))
            p.setPen(QColor(255, 255, 255, 120))
            p.drawText(QRectF(r.right() - ts * 0.8, r.top() + ts * 0.05, ts * 0.7, ts * 0.6),
                       int(Qt.AlignmentFlag.AlignCenter), str(i + 1))
        # the next card
        nr = QRectF(panel.left() + ts * 0.55, panel.top() + ts * 1.05, ts * 2.0, ts * 2.45)
        p.setFont(self._f(ts * 0.42))
        p.setPen(QColor(220, 220, 230))
        p.drawText(QRectF(nr.left() - ts * 0.3, panel.top() + ts * 0.25, nr.width() + ts * 0.6, ts * 0.8),
                   int(Qt.AlignmentFlag.AlignCenter), tr("Next"))
        if me.queue:
            art.paint_card(p, nr, me.queue[0], None, None, False, 0.25, False, fr(), True, dev)
        # the Rubium bar
        br = QRectF(x0, panel.top() + ts * 4.15, 4 * cw + 3 * ts * 0.25, ts * 0.75)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 180))
        p.drawRoundedRect(br.adjusted(-2, -2, 2, 2), br.height() / 2, br.height() / 2)
        f = rub / 10.0
        gg = QLinearGradient(br.topLeft(), br.topRight())
        gg.setColorAt(0, QColor("#C23CFF"))
        gg.setColorAt(1, QColor("#FF4FD8"))
        p.setBrush(gg)
        if f > 0:
            p.drawRoundedRect(QRectF(br.left(), br.top(), br.width() * f, br.height()), br.height() / 2, br.height() / 2)
        if rub >= 9.99:
            pul = 0.5 + 0.5 * math.sin(self.T * 8)
            p.setPen(QPen(QColor(255, 255, 255, int(120 + 120 * pul)), max(1.5, ts * 0.08)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(br.adjusted(-2, -2, 2, 2), br.height() / 2, br.height() / 2)
        p.setPen(QPen(QColor(0, 0, 0, 120), 1))
        for k in range(1, 10):
            x = br.left() + br.width() * k / 10
            p.drawLine(QPointF(x, br.top()), QPointF(x, br.bottom()))
        art.paint_gem(p, QPointF(br.left() - ts * 0.6, br.center().y()), ts * 0.75, str(int(rub)))
        # the Surge meter (a small ring)
        sc = QPointF(panel.right() - ts * 1.3, panel.top() + ts * 1.15)
        sv = 1.0 if me.surge_ready else (0.0 if me.surge_used else min(1.0, me.surge / SURGE_FULL))
        p.setPen(QPen(QColor(255, 255, 255, 40), max(2.0, ts * 0.18)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(sc, ts * 0.75, ts * 0.75)
        p.setPen(QPen(QColor("#FF4FD8") if not me.surge_used else QColor("#555"), max(2.0, ts * 0.18),
                      cap=Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(sc.x() - ts * 0.75, sc.y() - ts * 0.75, ts * 1.5, ts * 1.5), 90 * 16, int(-360 * 16 * sv))
        p.setFont(self._f(ts * 0.36))
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(QRectF(sc.x() - ts * 1.4, sc.y() + ts * 0.85, ts * 2.8, ts * 0.6), int(Qt.AlignmentFlag.AlignCenter),
                   tr("Surge") if not me.surge_used else tr("Used"))
        if me.surge_ready:
            g = QRadialGradient(sc, ts * 1.1)
            g.setColorAt(0, QColor(255, 79, 216, int(120 + 80 * math.sin(self.T * 5))))
            g.setColorAt(1, QColor(255, 79, 216, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(sc, ts * 1.1, ts * 1.1)
        # the Mythic ability
        self.ability_rect = QRectF()
        if me.mythic is not None:
            u = m.ability_unit(self.me)
            ab = QRectF(panel.right() - ts * 2.1, panel.top() + ts * 3.0, ts * 1.6, ts * 1.6)
            ready = m.ability_ready(self.me) is not None
            p.setPen(QPen(QColor(RARITY_COLOUR["M"]) if ready else QColor(90, 90, 100), max(1.5, ts * 0.1)))
            p.setBrush(QColor(255, 79, 163, 90) if ready else QColor(30, 30, 40, 200))
            p.drawEllipse(ab)
            nm, cost, cd = CARDS[me.mythic]["spec"]["ability"]
            if u is not None and u.ability_cd > 0:
                f = u.ability_cd / (float(cd) * TPS)
                p.setPen(QPen(QColor(255, 255, 255, 140), max(1.5, ts * 0.1)))
                p.drawArc(ab, 90 * 16, int(360 * 16 * f))
            p.setFont(self._f(ts * 0.34))
            p.setPen(QColor("#FFFFFF") if ready else QColor(140, 140, 150))
            p.drawText(ab, int(Qt.AlignmentFlag.AlignCenter), "Q")
            art.paint_gem(p, QPointF(ab.right() - ts * 0.15, ab.top() + ts * 0.2), ts * 0.32, str(cost), dim=not ready)
            if u is not None:
                self.ability_rect = ab
            self.spots.append((ab.adjusted(-ts * 0.15, -ts * 0.15, ts * 0.15, ts * 0.15), "ability"))
        # emote button
        self.emote_btn = QRectF(panel.left() + ts * 0.75, panel.top() + ts * 3.95, ts * 1.6, ts * 1.0)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(QColor(255, 255, 255, 20))
        p.drawRoundedRect(self.emote_btn, ts * 0.3, ts * 0.3)
        p.setFont(self._f(ts * 0.5))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(self.emote_btn, int(Qt.AlignmentFlag.AlignCenter), "💬")
        if self.emote_open:
            self.emote_rects = []
            ew, eh = ts * 4.3, ts * 1.1
            n_em = int(self.cfg.get("emotes", 8))
            rows = (n_em + 1) // 2
            for i in range(n_em):
                r = QRectF(panel.left() + ts * 0.4 + (i % 2) * (ew + ts * 0.2), panel.top() - ts * (0.25 + 1.25 * rows) + (i // 2) * (eh + ts * 0.15), ew, eh)
                self.emote_rects.append(r)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 235))
                p.drawRoundedRect(r, ts * 0.4, ts * 0.4)
                p.setPen(QColor("#1B1722"))
                p.setFont(self._f(ts * 0.48))
                p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), EMOTE_ICON[i] + " " + tr(EMOTE_TEXT[i]))

    def _crowns(self, p, at: QPointF, n: int, rel: int) -> None:
        ts = self.ts
        col = art.team_col(rel)
        for k in range(3):
            c = QPointF(at.x() + ts * 0.5 + k * ts * 0.95, at.y() + ts * 0.5)
            on = k < n
            pts = [QPointF(c.x() - ts * 0.4, c.y() + ts * 0.3), QPointF(c.x() - ts * 0.4, c.y() - ts * 0.3),
                   QPointF(c.x() - ts * 0.2, c.y() - ts * 0.05), QPointF(c.x(), c.y() - ts * 0.42),
                   QPointF(c.x() + ts * 0.2, c.y() - ts * 0.05), QPointF(c.x() + ts * 0.4, c.y() - ts * 0.3),
                   QPointF(c.x() + ts * 0.4, c.y() + ts * 0.3)]
            p.setPen(QPen(QColor(0, 0, 0, 160), 1))
            p.setBrush(QColor("#FFD34D") if on else QColor(60, 56, 70, 200))
            p.drawPolygon(QPolygonF(pts))
            if on:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(c.x(), c.y() + ts * 0.08), ts * 0.1, ts * 0.1)

    def _paint_replay_bar(self, p, panel: QRectF) -> None:
        ts = self.ts
        labels = ["❚❚" if not self.paused else "▶", "1x", "2x", "4x", "−10 s", "+10 s"]
        self.speed_rects = []
        bw = ts * 2.3
        x = panel.center().x() - (len(labels) * (bw + ts * 0.3)) / 2
        for i, lb in enumerate(labels):
            r = QRectF(x + i * (bw + ts * 0.3), panel.top() + ts * 0.9, bw, ts * 1.3)
            self.speed_rects.append(r)
            on = (i == 1 and self.speed == 1) or (i == 2 and self.speed == 2) or (i == 3 and self.speed == 4)
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.setBrush(QColor(255, 211, 77, 120) if on else QColor(255, 255, 255, 22))
            p.drawRoundedRect(r, ts * 0.4, ts * 0.4)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(self._f(ts * 0.55))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), lb)
        end = REG_TICKS + (OT_TICKS if self.m.ot else 0)
        f = min(1.0, self.m.tick / max(1, end))
        bar = QRectF(panel.left() + ts * 1.5, panel.top() + ts * 3.0, panel.width() - ts * 3, ts * 0.35)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
        p.setBrush(QColor("#FFD34D"))
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * f, bar.height()), bar.height() / 2, bar.height() / 2)
        p.setFont(self._f(ts * 0.45, False))
        p.setPen(QColor(220, 220, 230))
        what = tr("Replay") if self.mode == "replay" else tr("Watching live (20 s behind)")
        p.drawText(QRectF(panel.left(), panel.top() + ts * 3.5, panel.width(), ts * 1.0), int(Qt.AlignmentFlag.AlignCenter),
                   what + "  ·  " + tr("Space pauses"))

    def _paint_side(self, p, dev) -> None:
        """The two columns beside the arena, from its top to the bottom of the hand. Left: both players, the cards the
        opponent has shown, and the battle feed. Right: the card you are holding, your cycle, the arena and the keys."""
        ts = self.ts
        ar = self.arena_rect()
        room = ar.left() - ts * 0.9
        if room < ts * 6:
            return
        m = self.m
        lw = min(room, ts * 15)
        lx = ar.left() - ts * 0.5 - lw
        rx = ar.right() + ts * 0.5
        top, bottom = ar.top(), ar.bottom() + ts * 5.55
        me_t, op_t = m.teams[self.me], m.teams[1 - self.me]
        # -- the two players
        for k, team in enumerate((1 - self.me, self.me)):
            r = QRectF(lx, top if k == 0 else bottom - ts * 5.0, lw, ts * 5.0)
            self.spots.append((r, "op" if k == 0 else "me"))
            col = art.team_col(0 if team == self.me else 1)
            p.setPen(QPen(art.a_(col, 0.55), 1))
            p.setBrush(QColor(20, 16, 30, 210))
            p.drawRoundedRect(r, ts * 0.5, ts * 0.5)
            p.setFont(self._f(ts * 0.62))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(r.left() + ts * 0.5, r.top() + ts * 0.25, lw * 0.6, ts * 0.9), int(Qt.AlignmentFlag.AlignVCenter),
                       self.names[team])
            p.setFont(self._f(ts * 0.45))
            p.setPen(QColor(230, 210, 150))
            if self.trophies[team] is not None:
                p.drawText(QRectF(r.right() - lw * 0.4 - ts * 0.4, r.top() + ts * 0.25, lw * 0.4, ts * 0.9),
                           int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), "🏆 " + str(self.trophies[team]))
            tm = m.teams[team]
            self._crowns(p, QPointF(r.left() + ts * 0.3, r.top() + ts * 1.15), tm.crowns, 0 if team == self.me else 1)
            p.setFont(self._f(ts * 0.38, False))
            p.setPen(QColor(200, 200, 212))
            played = tr("{n} cards played  ·  {r} Rubium spent", n=tm.played, r=tm.spent)
            p.drawText(QRectF(r.left() + ts * 3.4, r.top() + ts * 1.2, lw - ts * 3.8, ts * 0.9), int(Qt.AlignmentFlag.AlignVCenter), played)
            y = r.top() + ts * 2.35
            for tw in tm.towers:
                if tw.uid == "king":
                    lab = tr("King") + ("" if tw.wake else "  💤")
                else:
                    mine_side = team == self.me
                    left = tw.lane == 0 if (mine_side == (self.me == 0)) else tw.lane == 1
                    lab = tr("Left") if left else tr("Right")
                f = max(0.0, tw.hp / tw.hpmax) if tw.alive else 0.0
                p.setPen(QColor(200, 200, 210))
                p.setFont(self._f(ts * 0.38, False))
                p.drawText(QRectF(r.left() + ts * 0.5, y, ts * 2.8, ts * 0.8), int(Qt.AlignmentFlag.AlignVCenter), lab)
                bar = QRectF(r.left() + ts * 3.4, y + ts * 0.24, lw - ts * 6.2, ts * 0.32)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 30))
                p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
                p.setBrush(col if tw.alive else QColor(90, 90, 90))
                p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * f, bar.height()), bar.height() / 2, bar.height() / 2)
                p.setPen(QColor("#FFFFFF") if tw.alive else QColor(140, 140, 150))
                p.drawText(QRectF(bar.right() + ts * 0.2, y, ts * 2.4, ts * 0.8), int(Qt.AlignmentFlag.AlignVCenter),
                           str(max(0, int(tw.hp))) if tw.alive else tr("Down"))
                y += ts * 0.85
        # -- the opponent's cards seen so far (fair: both players saw them played)
        seen = []
        for _t, c in op_t.cards_played:
            if c not in seen:
                seen.append(c)
        cw = (lw - ts * 1.2) / 4
        mid = QRectF(lx, top + ts * 5.4, lw, ts * 1.25 + 2 * (cw * 1.2 + ts * 0.2) + ts * 1.25)
        self._panel(p, mid, tr("Their deck so far ({n}/8)", n=len(seen)))
        self.spots.append((mid, "seen"))
        recent = [c for _t, c in op_t.cards_played[-4:]]
        for i in range(8):
            r = QRectF(mid.left() + ts * 0.4 + (i % 4) * (cw + ts * 0.13), mid.top() + ts * 1.1 + (i // 4) * (cw * 1.2 + ts * 0.2),
                       cw, cw * 1.2)
            if i < len(seen):
                art.paint_card(p, r, seen[i], None, None, False, 0.55 if seen[i] in recent else 0.0, False, fr(), cw < ts * 3, dev)
            else:
                p.setPen(QPen(QColor(255, 255, 255, 40), 1, Qt.PenStyle.DashLine))
                p.setBrush(QColor(255, 255, 255, 8))
                p.drawRoundedRect(r, ts * 0.25, ts * 0.25)
                p.setPen(QColor(255, 255, 255, 70))
                p.setFont(self._f(ts * 0.7))
                p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), "?")
        p.setFont(self._f(ts * 0.34, False))
        p.setPen(QColor(170, 170, 185))
        p.drawText(QRectF(mid.left() + ts * 0.35, mid.bottom() - ts * 1.15, mid.width() - ts * 0.6, ts * 1.05),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
                   tr("Dim: played in their last 4 moves, so not back in their hand yet."))
        # -- the battle feed fills the rest of the left column
        fd = QRectF(lx, mid.bottom() + ts * 0.4, lw, (bottom - ts * 5.4) - (mid.bottom() + ts * 0.4))
        if fd.height() > ts * 3:
            self._panel(p, fd, tr("Battle feed"))
            self.spots.append((fd, "feed"))
            rows = int((fd.height() - ts * 1.3) // (ts * 0.95))
            y = fd.top() + ts * 1.1
            for t0, team, kind, val in self.feed[-rows:][::-1]:
                age = self.T - t0
                mine = team == self.me
                col = art.team_col(0 if mine else 1)
                p.setOpacity(1.0 if age < 20 else 0.6)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(fd.left() + ts * 0.6, y + ts * 0.4), ts * 0.14, ts * 0.14)
                if kind == "card" and val in CARDS:
                    art.paint_card(p, QRectF(fd.left() + ts * 0.9, y, ts * 0.65, ts * 0.8), val, None, None, False, 0.0, False,
                                   fr(), True, dev)
                    txt = (tr("You") if mine else self.names[team]) + "  ·  " + CARDS[val]["fr" if fr() else "en"] + \
                        "  (" + str(CARDS[val]["cost"]) + ")"
                else:
                    txt = val
                p.setFont(self._f(ts * 0.38, kind != "card"))
                p.setPen(QColor(230, 230, 236) if kind == "card" else QColor("#FFD34D"))
                p.drawText(QRectF(fd.left() + ts * 1.75, y, fd.width() - ts * 2.0, ts * 0.8), int(Qt.AlignmentFlag.AlignVCenter), txt)
                p.setOpacity(1.0)
                y += ts * 0.95
            if not self.feed:
                p.setFont(self._f(ts * 0.38, False))
                p.setPen(QColor(160, 160, 175))
                p.drawText(fd.adjusted(ts * 0.5, ts * 1.2, -ts * 0.5, 0), int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
                           tr("Every card played, tower taken and Surge shows here."))
        # -- right column
        if self.width() - rx < ts * 6:
            return
        rw = min(self.width() - rx - ts * 0.4, ts * 15)
        # the card you are holding (or the next one in your hand)
        hold = me_t.hand[self.sel] if 0 <= self.sel < 4 else None
        ci = QRectF(rx, top, rw, ts * 10.2)
        self._card_panel(p, ci, hold, dev)
        self.spots.append((ci, "card"))
        # your cycle: the order cards come back in
        cy = QRectF(rx, ci.bottom() + ts * 0.4, rw, ts * 4.6)
        self._panel(p, cy, tr("Your cycle"))
        self.spots.append((cy, "cycle"))
        order = list(me_t.hand) + list(me_t.queue)
        ccw = (rw - ts * 1.2) / 8
        for i, c in enumerate(order):
            r = QRectF(cy.left() + ts * 0.4 + i * (ccw + ts * 0.06), cy.top() + ts * 1.15, ccw, ccw * 1.25)
            art.paint_card(p, r, c, None, None, False, 0.0 if i < 4 else 0.45, i == self.sel, fr(), True, dev)
        p.setFont(self._f(ts * 0.34, False))
        p.setPen(QColor(170, 170, 185))
        p.drawText(QRectF(cy.left() + ts * 0.4, cy.top() + ts * 1.25 + ccw * 1.25, cy.width() - ts * 0.8, ts * 1.6),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
                   tr("Your hand, then the 4 waiting in order: a card you play goes to the end."))
        # the arena, the level cap and a tip (fills the middle)
        ctl_h = ts * 4.6
        ai = QRectF(rx, cy.bottom() + ts * 0.4, rw, (bottom - ctl_h - ts * 0.4) - (cy.bottom() + ts * 0.4))
        if ai.height() > ts * 3:
            a = ARENAS[self.arena - 1]
            self._panel(p, ai, tr("Arena {n}", n=self.arena))
            self.spots.append((ai, "arena"))
            p.setFont(self._f(ts * 0.52))
            p.setPen(QColor(a["accent"]))
            p.drawText(QRectF(ai.left() + ts * 0.4, ai.top() + ts * 1.0, ai.width() - ts * 0.6, ts * 0.9),
                       int(Qt.AlignmentFlag.AlignVCenter), a["fr" if fr() else "en"])
            p.setFont(self._f(ts * 0.37, False))
            p.setPen(QColor(200, 200, 212))
            lines = [tr("Cards and towers play at level {n} at most here, for both sides.", n=m.cap)]
            rate = m.rate()
            lines.append(tr("Rubium now: x{n}", n=rate) + ("  ·  " + tr("the last minute") if rate == 2 and not m.ot else "") +
                         ("  ·  " + tr("overtime: the first tower wins") if m.ot else ""))
            y = ai.top() + ts * 2.0
            # what a sharp player keeps count of: their Rubium (from what they played) and who has more on each lane
            est = self._their_rubium()
            p.setFont(self._f(ts * 0.4))
            p.setPen(QColor("#FF9AE8"))
            p.drawText(QRectF(ai.left() + ts * 0.4, y, ai.width() - ts * 0.8, ts * 0.8), int(Qt.AlignmentFlag.AlignVCenter),
                       tr("Their Rubium, counted from their plays: about {n}", n=int(est)))
            y += ts * 0.95
            gb = QRectF(ai.left() + ts * 0.4, y, ai.width() - ts * 0.8, ts * 0.3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(gb, gb.height() / 2, gb.height() / 2)
            p.setBrush(QColor("#FF4FD8"))
            p.drawRoundedRect(QRectF(gb.left(), gb.top(), gb.width() * est / 10.0, gb.height()), gb.height() / 2, gb.height() / 2)
            y += ts * 0.7
            for lane in (0, 1):
                mine, theirs = self._lane_value(lane)
                lab = tr("Left lane") if (lane == 0) == (self.me == 0) else tr("Right lane")
                p.setFont(self._f(ts * 0.36, False))
                p.setPen(QColor(210, 210, 222))
                p.drawText(QRectF(ai.left() + ts * 0.4, y, ts * 3.2, ts * 0.7), int(Qt.AlignmentFlag.AlignVCenter), lab)
                tot = max(1.0, mine + theirs)
                bar = QRectF(ai.left() + ts * 3.6, y + ts * 0.2, ai.width() - ts * 4.0, ts * 0.32)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(art.team_col(1))
                p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
                p.setBrush(art.team_col(0))
                if mine + theirs > 0.05:
                    p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * mine / tot, bar.height()), bar.height() / 2, bar.height() / 2)
                else:
                    p.setBrush(QColor(80, 80, 90))
                    p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
                y += ts * 0.8
            p.setFont(self._f(ts * 0.33, False))
            p.setPen(QColor(160, 160, 175))
            p.drawText(QRectF(ai.left() + ts * 0.4, y, ai.width() - ts * 0.8, ts * 0.7), int(Qt.AlignmentFlag.AlignVCenter),
                       tr("Lane bars: your troops (blue) against theirs, by what they are worth."))
            y += ts * 0.9
            p.setFont(self._f(ts * 0.37, False))
            p.setPen(QColor(200, 200, 212))
            if self.hint:
                lines.append("💡 " + self.hint)
            for ln in lines:
                h = ts * (1.5 if len(ln) > 60 else 0.9)
                if y + h > ai.bottom() - ts * 0.2:
                    break
                p.drawText(QRectF(ai.left() + ts * 0.4, y, ai.width() - ts * 0.8, h),
                           int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), ln)
                y += h + ts * 0.25
        # the keys
        kr = QRectF(rx, bottom - ctl_h, rw, ctl_h)
        self._panel(p, kr, tr("Controls"))
        self.spots.append((kr, "keys"))
        lines = [tr("1-4 or click: pick a card  ·  click or drag onto your side"), tr("Q: your Mythic's ability  ·  E: emotes"),
                 tr("Right-click: drop the card  ·  Esc: leave")]
        p.setFont(self._f(ts * 0.36, False))
        p.setPen(QColor(210, 210, 222))
        for i, ln in enumerate(lines):
            p.drawText(QRectF(kr.left() + ts * 0.4, kr.top() + ts * (1.05 + i * 0.95), kr.width() - ts * 0.6, ts * 0.9),
                       int(Qt.AlignmentFlag.AlignVCenter), ln)

    def _their_rubium(self) -> float:
        """What a careful player would count: 5 at the start, plus what filled since, minus what they played."""
        m = self.m
        t = m.tick
        regen = min(t, 2400) + 2 * max(0, min(t, 3600) - 2400) + (2 * max(0, min(t, 4800) - 3600) + 3 * max(0, t - 4800) if m.ot else 0)
        op = m.teams[1 - self.me]
        last = 0
        for tk, c in op.cards_played:
            last = tk
        est = 5.0 + regen / RUB - op.spent
        # nobody goes above 10: once they sat at 10, the count starts again from there
        return max(0.0, min(10.0, est if last == 0 else min(10.0, est)))

    def _lane_value(self, lane: int):
        from .cards import body_cost
        mine = theirs = 0.0
        for e in self.m.ents:
            if not e.alive or e.kind == TOWER or (0 if e.x < 9 else 1) != lane:
                continue
            v = body_cost(e.uid) * max(0.0, e.hp) / max(1.0, e.hpmax)
            if e.team == self.me:
                mine += v
            else:
                theirs += v
        return mine, theirs

    def _card_panel(self, p, r: QRectF, cid, dev) -> None:
        """What the picked card does, in a glance: cost, role, numbers at its level here, what it beats."""
        ts = self.ts
        self._panel(p, r, tr("Picked card") if cid else tr("Pick a card to see what it does"))
        if cid is None:
            p.setFont(self._f(ts * 0.38, False))
            p.setPen(QColor(190, 190, 205))
            p.drawText(r.adjusted(ts * 0.45, ts * 1.3, -ts * 0.45, -ts * 0.3), int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
                       tr("Its numbers, what it targets and what it is good against show here, so you can plan before you place it."))
            return
        c = CARDS[cid]
        sp = c["spec"]
        cr = QRectF(r.left() + ts * 0.4, r.top() + ts * 1.15, ts * 3.2, ts * 4.0)
        lv = self.m.teams[self.me].levels.get(cid, 9)
        art.paint_card(p, cr, cid, lv, self.m.surge_cost(self.me, cid), False, 0.0, True, fr(), False, dev)
        x = cr.right() + ts * 0.4
        w = r.right() - x - ts * 0.3
        p.setFont(self._f(ts * 0.52))
        p.setPen(QColor(RARITY_COLOUR[c["rar"]]))
        p.drawText(QRectF(x, cr.top(), w, ts * 0.8), int(Qt.AlignmentFlag.AlignVCenter), c["fr" if fr() else "en"])
        from .cards import level_mult
        mlt = level_mult(lv)
        rows = []
        if c["kind"] == "spell":
            if sp.get("dmg"):
                rows.append(tr("Damage {n}  ·  towers {t}", n=int(sp["dmg"] * mlt), t=int(sp["dmg"] * mlt * float(sp.get("tower_pct", 0.3)))))
            if "dot" in sp:
                rows.append(tr("{n} a second for {s} s", n=int(sp["dot"][0] * mlt), s=sp["dot"][1]))
            rows.append(tr("Radius {r}", r=sp.get("rad", 2)))
            if "freeze" in sp:
                rows.append(tr("Freezes {s} s", s=sp["freeze"]))
            if "stun" in sp:
                rows.append(tr("Stuns {s} s", s=sp["stun"]))
        else:
            n = int(sp.get("n", 1))
            rows.append(tr("Health {h}", h=int(sp.get("hp", 0) * mlt)) + (f"  x{n}" if n > 1 else ""))
            if sp.get("dmg"):
                rows.append(tr("Damage {d} every {s} s", d=int(sp["dmg"] * mlt), s=sp.get("hit", 1.0)))
            tg = {"g": tr("ground"), "a": tr("air"), "ga": tr("air and ground"), "b": tr("buildings only")}[sp.get("tgt", "g")]
            rng = sp.get("rng", 1.0)
            rows.append(tr("Hits {t}", t=tg) + "  ·  " + (tr("melee") if rng < 2 else tr("range {r}", r=rng)))
            if c["kind"] == "troop":
                spd = sp.get("spd", 1.0)
                rows.append((tr("Flies") + "  ·  " if sp.get("fly") else "") +
                            (tr("Slow") if spd < 0.9 else (tr("Medium") if spd < 1.3 else (tr("Fast") if spd < 1.8 else tr("Very fast")))))
            else:
                rows.append(tr("Lasts {s} s", s=sp.get("life", 30)))
        p.setFont(self._f(ts * 0.37, False))
        p.setPen(QColor(225, 225, 232))
        for i, t in enumerate(rows[:5]):
            p.drawText(QRectF(x, cr.top() + ts * (0.95 + i * 0.66), w, ts * 0.66), int(Qt.AlignmentFlag.AlignVCenter), t)
        try:
            from .hub import matchups, special_lines
            good, weak = matchups(cid)
            tip = special_lines(cid)[:1]
        except Exception:  # noqa: BLE001
            good, weak, tip = [], [], []
        y = cr.bottom() + ts * 0.3
        p.setFont(self._f(ts * 0.36))
        if good:
            p.setPen(QColor("#7CF29A"))
            p.drawText(QRectF(r.left() + ts * 0.4, y, ts * 3.0, ts * 0.9), int(Qt.AlignmentFlag.AlignVCenter), tr("Beats"))
            for i, g in enumerate(good[:4]):
                art.paint_card(p, QRectF(r.left() + ts * (3.0 + i * 0.85), y, ts * 0.72, ts * 0.9), g, None, None, False, 0.0, False,
                               fr(), True, dev)
        if weak:
            xx = r.left() + ts * 6.6
            p.setPen(QColor("#FF8A96"))
            p.drawText(QRectF(xx, y, ts * 2.6, ts * 0.9), int(Qt.AlignmentFlag.AlignVCenter), tr("Fears"))
            for i, g in enumerate(weak[:3]):
                art.paint_card(p, QRectF(xx + ts * (2.2 + i * 0.85), y, ts * 0.72, ts * 0.9), g, None, None, False, 0.0, False,
                               fr(), True, dev)
        roles = {"wincon": tr("goes for towers"), "tank": tr("tank"), "minitank": tr("mini tank"), "swarm": tr("swarm"),
                 "splash": tr("splash"), "antiair": tr("hits air"), "support": tr("support"), "cycle": tr("cheap cycle card"),
                 "building_def": tr("defensive building"), "spawner": tr("spawner"), "siege": tr("siege"), "control": tr("control"),
                 "spell_small": tr("small spell"), "spell_mid": tr("medium spell"), "spell_big": tr("big spell"), "healer": tr("healer"),
                 "mythic": tr("Mythic ability")}
        role = ", ".join(roles[t] for t in c["tags"] if t in roles)
        y2 = y + (ts * 1.05 if good or weak else 0.0)
        p.setFont(self._f(ts * 0.36))
        p.setPen(QColor("#FFD34D"))
        if role:
            p.drawText(QRectF(r.left() + ts * 0.4, y2, r.width() - ts * 0.8, ts * 0.7), int(Qt.AlignmentFlag.AlignVCenter),
                       tr("Role: {r}", r=role))
            y2 += ts * 0.75
        p.setFont(self._f(ts * 0.35, False))
        p.setPen(QColor(200, 200, 214))
        txt = " ".join(tip[:1] + [c["ffr"] if fr() else c["fen"]])
        p.drawText(QRectF(r.left() + ts * 0.4, y2, r.width() - ts * 0.8, r.bottom() - y2 - ts * 0.2),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), txt)

    def _panel(self, p, r: QRectF, title: str) -> None:
        ts = self.ts
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(20, 16, 30, 175))
        p.drawRoundedRect(r, ts * 0.5, ts * 0.5)
        p.setFont(self._f(ts * 0.42))
        p.setPen(QColor("#FFD34D"))
        p.drawText(QRectF(r.left() + ts * 0.4, r.top() + ts * 0.2, r.width() - ts * 0.6, ts * 0.8),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), title)

    def _paint_banner(self, p) -> None:
        if self.banner is None:
            return
        text, sub, col, t0, dur = self.banner
        k = (self.T - t0) / dur
        if k >= 1:
            self.banner = None
            return
        ts = self.ts
        a = min(1.0, (self.T - t0) * 6) * (1.0 if k < 0.8 or dur > 50 else (1 - k) / 0.2)
        ar = self.arena_rect()
        r = QRectF(ar.left() - ts, ar.top() + ar.height() * 0.38, ar.width() + 2 * ts, ts * (3.0 if sub else 2.2))
        p.save()
        p.setOpacity(a)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, QColor(0, 0, 0, 0))
        g.setColorAt(0.2, QColor(10, 8, 16, 220))
        g.setColorAt(0.8, QColor(10, 8, 16, 220))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(r, g)
        p.setFont(self._f(ts * 1.15))
        p.setPen(col)
        p.drawText(QRectF(r.left(), r.top() + ts * 0.15, r.width(), ts * 1.7), int(Qt.AlignmentFlag.AlignCenter), text)
        if sub:
            p.setFont(self._f(ts * 0.55, False))
            p.setPen(QColor(230, 230, 236))
            p.drawText(QRectF(r.left(), r.top() + ts * 1.8, r.width(), ts * 1.0), int(Qt.AlignmentFlag.AlignCenter), sub)
        p.restore()

    def _paint_count(self, p) -> None:
        ts = self.ts
        n = int(math.ceil(self.countdown))
        k = self.countdown - math.floor(self.countdown)
        ar = self.arena_rect()
        p.save()
        p.setFont(self._f(ts * (2.5 + 1.2 * k)))
        p.setPen(QColor(255, 255, 255, int(255 * min(1.0, k * 2 + 0.2))))
        p.drawText(ar, int(Qt.AlignmentFlag.AlignCenter), str(n))
        p.setFont(self._f(ts * 0.6, False))
        p.setPen(QColor(230, 230, 236))
        p.drawText(QRectF(ar.left(), ar.center().y() + ts * 2.5, ar.width(), ts * 1.0), int(Qt.AlignmentFlag.AlignCenter),
                   tr("{a} against {b}", a=self.names[self.me], b=self.names[1 - self.me]))
        p.restore()

    def stop(self) -> None:
        self.timer.stop()
