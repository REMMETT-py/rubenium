"""Ruben Royale: the match itself. No Qt, deterministic.

The same seed, the same two decks (with their levels) and the same list of inputs give exactly the same match on
every PC: only +, -, *, / and sqrt on floats (IEEE, correctly rounded everywhere), no sin/cos/pow, a seeded
Mersenne Twister, and lists walked in creation order. That is what makes online play (only inputs travel),
replays and spectating work.

Board: 18 tiles wide, 32 long. Team 0 lives at the bottom (y > 17), team 1 at the top (y < 15). The river is
y 15..17, crossed by two bridges centred on x 3.5 and 14.5, 3 tiles wide. 20 ticks a second.

An input is a tuple (tick, team, kind, a, b, qx, qy):
    kind "p": play the card b (an id) from hand slot a at (qx/4, qy/4)
    kind "a": use the team's Mythic ability (a, b, qx, qy unused)
    kind "e": an emote (a = emote number); it changes nothing in the match
"""
from __future__ import annotations

import math
import random
import zlib

from .cards import CARDS, TOWERS, body_cost, level_mult, unit_spec

TPS = 20
DT = 1.0 / TPS
W, H = 18.0, 32.0
RIVER_TOP, RIVER_BOT = 15.0, 17.0
BRIDGES = (3.5, 14.5)
BRIDGE_HALF = 1.5
REG_TICKS = 180 * TPS            # 3:00
DOUBLE_AT = 120 * TPS            # the last minute of regulation: 2x
OT_TICKS = 120 * TPS             # 2:00 of overtime
TRIPLE_AT = REG_TICKS + 60 * TPS
RUB = 56                         # one Rubium in regen units: 1 per 2.8 s at 1x (56 ticks)
RUB_MAX = 10 * RUB
RUB_START = 5 * RUB
SURGE_FULL = 14.0                # Rubium worth of enemy bodies to destroy for the Surge
SURGE_OFF = 2
DEPLOY_T = TPS                   # 1 s
RETARGET = 5                     # ticks between target looks while walking

TROOP, BUILDING, TOWER = 0, 1, 2
TG_GROUND, TG_AIR, TG_BLD = 1, 2, 4


def tgt_mask(t: str) -> int:
    return {"g": TG_GROUND, "a": TG_AIR, "ga": TG_GROUND | TG_AIR, "b": TG_BLD}[t]


def side_of(y: float) -> int:
    """0 bottom, 1 top, 2 river band."""
    if y >= RIVER_BOT:
        return 0
    if y <= RIVER_TOP:
        return 1
    return 2


class Ent:
    __slots__ = ("id", "team", "kind", "uid", "cid", "x", "y", "px", "py", "r", "mass", "fly", "hp", "hpmax",
                 "shield", "spd", "tgt", "dmg", "hit_t", "load_t", "rng", "sight", "spl", "spl_self", "proj",
                 "cd", "target", "locked", "dep", "stun", "slow_t", "slow_f", "decay", "spec", "mult",
                 "spawn_t", "lane", "charge_d", "charged", "ramp_t", "keyhits", "invis", "invuln", "buff",
                 "air_t", "air_from", "air_to", "air_land", "burrow", "last_team", "idle", "alive", "dead_quiet",
                 "next_look", "dash_cd", "leap_cd", "nexthit_x", "pump_t", "heal_t", "born", "surge", "attacking",
                 "spl_cnt", "tower_pct", "wake", "ability_cd", "big", "shield_t", "heal_acc", "detour", "detour_t", "melee")

    def __init__(self) -> None:
        self.melee = False
        self.target = None
        self.locked = False
        self.dep = 0
        self.stun = 0
        self.slow_t = 0
        self.slow_f = 1.0
        self.decay = 0.0
        self.shield = 0.0
        self.spawn_t = 0
        self.charge_d = 0.0
        self.charged = False
        self.ramp_t = 0
        self.keyhits = 0
        self.invis = 0
        self.invuln = 0
        self.buff = 0
        self.air_t = 0
        self.air_from = None
        self.air_to = None
        self.air_land = None
        self.burrow = 0
        self.last_team = -1
        self.idle = 0
        self.detour = 0.0                  # +1/-1: going round a blockage the other way for a while
        self.detour_t = 0
        self.alive = True
        self.dead_quiet = False
        self.next_look = 0
        self.dash_cd = 0
        self.leap_cd = 0
        self.nexthit_x = 1.0
        self.pump_t = 0
        self.heal_t = 0
        self.surge = False
        self.attacking = False
        self.tower_pct = 1.0
        self.wake = False
        self.ability_cd = 0
        self.big = False
        self.shield_t = 0
        self.heal_acc = 0.0
        self.spl_cnt = 0


class Proj:
    __slots__ = ("x", "y", "target", "tx", "ty", "spd", "dmg", "spl", "team", "mask", "src", "kind", "alive",
                 "freeze", "stun", "slow", "tower_pct", "pierce", "dx", "dy", "left", "hitset", "knock", "uid",
                 "kamikaze", "sx", "sy")

    def __init__(self) -> None:
        self.alive = True
        self.freeze = 0
        self.stun = 0
        self.slow = None
        self.tower_pct = 1.0
        self.pierce = None
        self.hitset = None
        self.knock = 0.0
        self.kamikaze = False


class Team:
    __slots__ = ("n", "deck", "levels", "king_lvl", "hand", "queue", "rub", "crowns", "towers", "king",
                 "surge", "surge_ready", "surge_used", "ability_cd", "mythic", "leaked", "spent", "played",
                 "kills_value", "lost_value", "cards_played", "name")

    def __init__(self, n: int) -> None:
        self.n = n
        self.rub = RUB_START
        self.crowns = 0
        self.towers = []
        self.king = None
        self.surge = 0.0
        self.surge_ready = False
        self.surge_used = False
        self.ability_cd = 0
        self.mythic = None
        self.leaked = 0
        self.spent = 0
        self.played = 0
        self.kills_value = 0.0
        self.lost_value = 0.0
        self.cards_played = []
        self.name = ""


def _sqrt(v: float) -> float:
    return math.sqrt(v) if v > 0.0 else 0.0


def mirror_y(y: float, team: int) -> float:
    """A y written from team 0's side, turned to the given team's side."""
    return y if team == 0 else H - y


class Match:
    """One match. Call step() 20 times a second (or as fast as you like headless)."""

    def __init__(self, seed: int, decks, levels=None, king_lvls=(9, 9), cap: int = 12, names=("", ""),
                 record: bool = True, events: bool = True) -> None:
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.tick = 0
        self.ents = []
        self.projs = []
        self.zones = []          # spells in flight and lasting areas
        self.inputs = {}         # tick -> list of inputs
        self.log = []            # every input applied, in order (the replay)
        self.events = [] if events else None
        self.want_events = events
        self.record = record
        self.over = False
        self.winner = -1         # 0, 1, or 2 for a draw
        self.end_reason = ""
        self.next_id = 1
        self.cap = int(cap)
        self.ot = False
        self.rejected = 0
        self.teams = [Team(0), Team(1)]
        self.stats = {"hits": 0}
        for t in (0, 1):
            tm = self.teams[t]
            tm.name = names[t] if names else ""
            tm.deck = list(decks[t])
            lv = dict((levels[t] if levels else {}) or {})
            tm.levels = {c: max(1, min(self.cap, int(lv.get(c, 9)))) for c in tm.deck}
            tm.king_lvl = max(1, min(self.cap, int(king_lvls[t])))
            order = list(tm.deck)
            self.rng.shuffle(order)
            tm.hand = order[:4]
            tm.queue = order[4:]
            for c in tm.deck:
                if CARDS[c]["rar"] == "M":
                    tm.mythic = c
            self._towers(t)

    # ------------------------------------------------------------------ setup
    def _towers(self, t: int) -> None:
        tm = self.teams[t]
        m = level_mult(tm.king_lvl)
        for kind, x, y in (("princess", 3.5, 25.5), ("princess", 14.5, 25.5), ("king", 9.0, 29.0)):
            sp = TOWERS[kind]
            e = self._new(t, TOWER, kind, kind, x, mirror_y(y, t), sp, m)
            e.lane = 0 if x < 9 else (1 if kind == "princess" else 2)
            e.cd = 0
            if kind == "king":
                tm.king = e
                e.wake = False
            else:
                e.wake = True
            tm.towers.append(e)

    def _new(self, team, kind, uid, cid, x, y, sp, mult) -> Ent:
        e = Ent()
        e.id = self.next_id
        self.next_id += 1
        e.team, e.kind, e.uid, e.cid = team, kind, uid, cid
        e.x = e.px = float(x)
        e.y = e.py = float(y)
        e.spec = sp
        e.mult = mult
        e.r = float(sp.get("rad", 0.5))
        e.mass = float(sp.get("mass", 1000.0 if kind != TROOP else 4.0))
        e.fly = bool(sp.get("fly", False))
        e.hpmax = e.hp = float(sp.get("hp", 100)) * mult
        e.shield = float(sp.get("shield", 0)) * mult
        e.spd = float(sp.get("spd", 0.0)) / TPS
        e.tgt = tgt_mask(sp.get("tgt", "g"))
        e.dmg = float(sp.get("dmg", 0)) * mult
        e.hit_t = float(sp.get("hit", 1.0)) * TPS
        e.load_t = float(sp.get("load", sp.get("hit", 1.0) * 0.5)) * TPS
        e.rng = float(sp.get("rng", 1.0))
        e.melee = kind == TROOP and e.rng < 2.0 and float(sp.get("proj", 0.0)) <= 0     # 15.2.6: melee reaches half as far
        if e.melee:
            e.rng *= 0.5
        e.sight = max(float(sp.get("sight", 5.5)), e.rng + 0.5)
        e.spl = float(sp.get("spl", 0.0))
        e.spl_self = bool(sp.get("spl_self", False))
        e.proj = float(sp.get("proj", 0.0)) / TPS
        e.cd = 0.0
        e.tower_pct = float(sp.get("tower_pct", 1.0)) if kind == TROOP else 1.0
        e.lane = 0 if x < 9 else 1
        e.born = self.tick
        e.big = e.mass >= 12
        if kind == BUILDING:
            life = float(sp.get("life", 30))
            e.decay = e.hpmax / (life * TPS)
        if "spawn" in sp:
            e.spawn_t = int(float(sp["spawn"][3]) * TPS)
        if "pump" in sp:
            e.pump_t = int(float(sp["pump"]) * TPS)
        self.ents.append(e)
        return e

    # ------------------------------------------------------------------ inputs
    def push_input(self, inp) -> None:
        """Queue an input for its tick (it must not be in the past)."""
        tk = int(inp[0])
        if tk < self.tick:
            tk = self.tick
            inp = (tk,) + tuple(inp[1:])
        self.inputs.setdefault(tk, []).append(tuple(inp))

    def surge_cost(self, team: int, cid: str) -> int:
        c = CARDS[cid]["cost"]
        tm = self.teams[team]
        if tm.surge_ready and not tm.surge_used:
            c = max(0, c - SURGE_OFF)
        return c

    def pockets(self, team: int):
        """The enemy lanes whose princess tower is down (0 left, 1 right)."""
        out = []
        for tw in self.teams[1 - team].towers:
            if tw.uid == "princess" and not tw.alive:
                out.append(tw.lane)
        return out

    def legal_spot(self, team: int, cid: str, x: float, y: float) -> bool:
        """May this card be placed here? (x, y in tiles; troops and buildings snap to a tile centre first)."""
        c = CARDS.get(cid)
        if c is None:
            return False
        if not (0.0 <= x <= W and 0.0 <= y <= H):
            return False
        sp = c["spec"]
        if c["kind"] == "spell":
            return True
        x, y = math.floor(x) + 0.5, math.floor(y) + 0.5
        if x < 0.5 or x > W - 0.5 or y < 0.5 or y > H - 0.5:
            return False
        if sp.get("burrow"):
            if RIVER_TOP < y < RIVER_BOT and not any(abs(x - b) <= BRIDGE_HALF for b in BRIDGES):
                return False
        else:
            ly = mirror_y(y, team)            # in team 0's frame
            if ly < RIVER_BOT:
                ok = False
                if 10.5 <= ly < RIVER_TOP:
                    pk = self.pockets(team)
                    lane = 0 if x < 9 else 1
                    ok = lane in pk
                if not ok:
                    return False
        r = float(sp.get("rad", 0.5)) if c["kind"] == "building" else 0.25
        for e in self.ents:
            if not e.alive:
                continue
            if e.kind == TOWER or (c["kind"] == "building" and e.kind == BUILDING):
                dx, dy = e.x - x, e.y - y
                lim = e.r + r + (0.05 if c["kind"] == "building" else 0.0)
                if dx * dx + dy * dy < lim * lim:
                    return False
        return True

    def can_play(self, team: int, slot: int, cid: str, x: float, y: float) -> str:
        """'' if the play is legal right now, else the reason (in English, for the UI)."""
        if self.over:
            return "The match is over"
        tm = self.teams[team]
        if not (0 <= slot < 4) or tm.hand[slot] != cid:
            return "That card is not in your hand"
        if self.surge_cost(team, cid) * RUB > tm.rub:
            return "Not enough Rubium"
        if not self.legal_spot(team, cid, x, y):
            return "You can't place it there"
        return ""

    def _apply(self, inp) -> None:
        _tk, team, kind, a, b, qx, qy = inp
        team = int(team)
        if team not in (0, 1):
            self.rejected += 1
            return
        tm = self.teams[team]
        if kind == "e":
            if self.record:
                self.log.append(tuple(inp))
            self._ev(("emote", team, int(a)))
            self.last_emote = getattr(self, "last_emote", {})
            self.last_emote[team] = (self.tick, int(a))                  # 15.4: bots can answer it
            return
        if kind == "a":
            if self._ability(team):
                if self.record:
                    self.log.append(tuple(inp))
            else:
                self.rejected += 1
            return
        if kind != "p":
            self.rejected += 1
            return
        x, y = int(qx) / 4.0, int(qy) / 4.0
        cid = str(b)
        if self.can_play(team, int(a), cid, x, y):
            self.rejected += 1
            return
        if self.record:
            self.log.append(tuple(inp))
        cost = self.surge_cost(team, cid)
        surged = tm.surge_ready and not tm.surge_used and cost < CARDS[cid]["cost"]
        if surged:
            tm.surge_used = True
            tm.surge_ready = False
        tm.rub -= cost * RUB
        tm.spent += cost
        tm.played += 1
        tm.cards_played.append((self.tick, cid))
        slot = int(a)
        tm.hand[slot] = tm.queue.pop(0)
        tm.queue.append(cid)
        self._deploy(team, cid, x, y, surged)

    # ------------------------------------------------------------------ deploying
    def _deploy(self, team: int, cid: str, x: float, y: float, surged: bool) -> None:
        c = CARDS[cid]
        sp = c["spec"]
        m = level_mult(self.teams[team].levels.get(cid, 9))
        self._ev(("play", team, cid, x, y))
        if c["kind"] == "spell":
            king = self.teams[team].king
        kx, ky = (king.x, king.y) if c["kind"] == "spell" and king is not None else (9.0, mirror_y(29.0, team))
        if c["kind"] == "spell":
            travel = float(sp.get("travel", 0))
            if travel > 0:
                d = _sqrt((x - kx) ** 2 + (y - ky) ** 2)
                land = self.tick + max(1, int(math.ceil(d / travel * TPS)))
            else:
                land = self.tick + 1
            self.zones.append({"k": "spell", "cid": cid, "team": team, "x": x, "y": y, "land": land, "m": m,
                               "sx": kx, "sy": ky, "t0": self.tick, "surge": surged})
            return
        x, y = math.floor(x) + 0.5, math.floor(y) + 0.5
        if c["kind"] == "building":
            e = self._new(team, BUILDING, cid, cid, x, y, sp, m)
            e.dep = int(float(sp.get("dep", 1.0)) * TPS)
            e.surge = surged
            self._ev(("spawn", e.id))
            return
        n = int(sp.get("n", 1))
        offs = formation(n, sp.get("formation", ""), float(sp.get("rad", 0.5)))
        for i, (ox, oy) in enumerate(offs):
            ex = min(W - 0.4, max(0.4, x + ox))
            ey = min(H - 0.4, max(0.4, y + (oy if team == 0 else -oy)))
            if sp.get("burrow"):
                e = self._new(team, TROOP, cid, cid, kx, ky, sp, m)
                d = _sqrt((ex - kx) ** 2 + (ey - ky) ** 2)
                e.burrow = max(1, int(d / 3.2 * TPS))
                e.air_from = (kx, ky)
                e.air_to = (ex, ey)
                e.air_t = e.burrow
                e.dep = DEPLOY_T
            else:
                e = self._new(team, TROOP, cid, cid, ex, ey, sp, m)
                e.dep = int(float(sp.get("dep", 1.0)) * TPS)
            e.surge = surged
            if CARDS[cid]["rar"] == "M":
                self.teams[team].ability_cd = 0
            self._ev(("spawn", e.id))

    def _spawn_token(self, team: int, uid: str, x: float, y: float, mult: float, dep: int = 6) -> Ent:
        sp = unit_spec(uid)
        x, y = min(W - 0.4, max(0.4, x)), min(H - 0.4, max(0.4, y))
        if RIVER_TOP < y < RIVER_BOT and not sp.get("fly") and not sp.get("jump_river"):
            b = BRIDGES[0] if abs(x - BRIDGES[0]) < abs(x - BRIDGES[1]) else BRIDGES[1]
            lim = BRIDGE_HALF - 0.4
            x = min(b + lim, max(b - lim, x))                   # born on a bridge: never in the water
        e = self._new(team, TROOP, uid, uid, x, y, sp, mult)
        e.px, e.py = e.x, e.y
        e.dep = dep
        self._ev(("spawn", e.id))
        return e

    # ------------------------------------------------------------------ the step
    def step(self) -> None:
        if self.over:
            return
        if self.want_events:
            self.events = []
        # inputs of the same tick in a fixed order (team first), whatever order they arrived in: both PCs agree
        for inp in sorted(self.inputs.pop(self.tick, ()), key=lambda i: (int(i[1]), str(i[2]), int(i[3]), str(i[4]), int(i[5]), int(i[6]))):
            self._apply(inp)
        self._rubium()
        self._zones()
        ents = self.ents
        for e in ents:
            e.px, e.py = e.x, e.y
        for e in ents:
            if e.alive:
                self._unit(e)
        self._projectiles()
        self._collide()
        self._deaths()
        self.tick += 1
        self._clock()

    def run_to(self, tick: int) -> None:
        while self.tick < tick and not self.over:
            self.step()

    # ------------------------------------------------------------------ clock and Rubium
    def rate(self) -> int:
        if self.tick >= TRIPLE_AT:
            return 3
        if self.tick >= DOUBLE_AT:
            return 2
        return 1

    def time_left(self) -> float:
        end = REG_TICKS + OT_TICKS if self.ot else REG_TICKS
        return max(0, end - self.tick) / TPS

    def _rubium(self) -> None:
        r = self.rate()
        for tm in self.teams:
            if tm.rub >= RUB_MAX:
                tm.leaked += r
            tm.rub = min(RUB_MAX, tm.rub + r)

    def _clock(self) -> None:
        a, b = self.teams[0].crowns, self.teams[1].crowns
        if self.ot and a != b:
            return self._end(0 if a > b else 1, "overtime")
        if self.tick == REG_TICKS and not self.ot:
            if a != b:
                return self._end(0 if a > b else 1, "time")
            self.ot = True
            self._ev(("overtime",))
        if self.tick >= REG_TICKS + OT_TICKS or (not self.ot and self.tick > REG_TICKS):
            la, lb = self.lowest_tower(0), self.lowest_tower(1)
            if abs(la - lb) < 1e-9:
                return self._end(2, "draw")
            return self._end(0 if la > lb else 1, "tiebreak")

    def lowest_tower(self, team: int) -> float:
        lo = 1.0
        for tw in self.teams[team].towers:
            f = (tw.hp / tw.hpmax) if tw.alive else 0.0
            lo = min(lo, f)
        return lo

    def _end(self, winner: int, why: str) -> None:
        self.over = True
        self.winner = winner
        self.end_reason = why
        self._ev(("end", winner, why))

    def forfeit(self, team: int) -> None:
        """A player left: the other one wins with 3 crowns."""
        if self.over:
            return
        self.teams[1 - team].crowns = 3
        self._end(1 - team, "left")

    # ------------------------------------------------------------------ helpers
    def _ev(self, ev) -> None:
        if self.want_events:
            self.events.append(ev)

    def _can_target(self, e: Ent, o: Ent) -> bool:
        if not o.alive or o.team == e.team or o.invis > 0 or o.burrow > 0 or (o.dep > 0 and o.kind != TOWER) or (o.air_t > 0 and o.air_land is not None):
            return False
        if e.tgt & TG_BLD:
            return o.kind != TROOP
        if o.kind == TOWER and not e.tgt & TG_GROUND:
            return o.kind == TOWER and bool(e.tgt & TG_AIR) and False
        if o.fly:
            return bool(e.tgt & TG_AIR)
        return bool(e.tgt & TG_GROUND)

    def lane_tower(self, e: Ent):
        en = self.teams[1 - e.team]
        lane = 0 if e.x < 9 else 1
        best = None
        for tw in en.towers:
            if tw.alive and tw.uid == "princess" and tw.lane == lane:
                best = tw
        if best is None:
            if en.king is not None and en.king.alive:
                return en.king
            for tw in en.towers:
                if tw.alive:
                    return tw
        return best

    def _find(self, e: Ent):
        best, bd = None, 1e18
        sight = e.sight
        for o in self.ents:
            if o.team == e.team or not o.alive:
                continue
            if not self._can_target(e, o):
                continue
            dx, dy = o.x - e.x, o.y - e.y
            d = _sqrt(dx * dx + dy * dy) - o.r
            if d <= sight and d < bd:
                best, bd = o, d
        if best is None and e.kind == TROOP and (e.tgt & TG_GROUND or e.tgt & TG_BLD):
            best = self.lane_tower(e)
        elif best is None and e.kind == TROOP and e.tgt == TG_AIR:
            best = None
        return best

    def _in_range(self, e: Ent, t: Ent, extra: float = 0.0) -> bool:
        dx, dy = t.x - e.x, t.y - e.y
        lim = e.rng + e.r + t.r + extra
        return dx * dx + dy * dy <= lim * lim

    def _edge(self, e: Ent, t: Ent) -> float:
        dx, dy = t.x - e.x, t.y - e.y
        return _sqrt(dx * dx + dy * dy) - e.r - t.r

    def hurt(self, t: Ent, amt: float, team_from: int, src=None) -> None:
        if not t.alive or amt <= 0:
            return
        if t.invuln > 0 or t.burrow > 0 or (t.dep > 0 and t.kind != TOWER):   # 14.0.2: not on the field until it lands
            return
        if t.kind == TOWER and t.uid == "king" and not t.wake:
            t.wake = True
            self._ev(("wake", t.team))
        if t.shield > 0:
            t.shield -= amt
            if t.shield <= 0:
                t.shield = 0.0
                self._ev(("shield", t.id))
            self._ev(("hit", t.id, amt))
            return
        t.hp -= amt
        t.last_team = team_from
        self.stats["hits"] += 1
        self._ev(("hit", t.id, amt))

    def _splash(self, team: int, x: float, y: float, rad: float, dmg: float, mask: int, tower_pct: float,
                stun: int = 0, slow=None, freeze: int = 0, knock: float = 0.0, exclude=None, src=None) -> int:
        n = 0
        for o in self.ents:
            if o.team == team or not o.alive or o.burrow > 0 or o.invis > 0 or (o.dep > 0 and o.kind != TOWER):
                continue
            if o.fly and not mask & TG_AIR:
                continue
            if not o.fly and not mask & TG_GROUND and not mask & TG_BLD:
                continue
            if mask == TG_BLD and o.kind == TROOP:
                continue
            dx, dy = o.x - x, o.y - y
            lim = rad + o.r * 0.5
            if dx * dx + dy * dy > lim * lim:
                continue
            n += 1
            self.hurt(o, dmg * (tower_pct if o.kind == TOWER else 1.0), team, src)
            self._effects(o, stun, slow, freeze)
            if knock > 0 and o.kind == TROOP and o.mass <= 6 and not o.fly:
                d = _sqrt(dx * dx + dy * dy)
                if d < 1e-6:
                    dx, dy, d = 0.0, (-1.0 if team == 1 else 1.0) * -1.0, 1.0
                o.x += dx / d * knock
                o.y += dy / d * knock
        return n

    def _effects(self, o: Ent, stun: int, slow, freeze: int) -> None:
        s = max(stun, freeze)
        if s > 0:
            o.stun = max(o.stun, s)
            o.charged = False
            o.charge_d = 0.0
            o.ramp_t = 0
            if o.spec.get("charge_shot"):
                o.cd = max(o.cd, o.load_t)
            if o.kind == TOWER:
                o.cd = max(o.cd, o.load_t)
        if slow is not None:
            f, ticks = slow
            o.slow_f = min(o.slow_f, f) if o.slow_t > 0 else f
            o.slow_t = max(o.slow_t, ticks)

    # ------------------------------------------------------------------ one unit's tick
    def _unit(self, e: Ent) -> None:
        sp = e.spec
        if e.kind == BUILDING and e.dep <= 0:
            e.hp -= e.decay
        if e.invis > 0:
            e.invis -= 1
        if e.invuln > 0:
            e.invuln -= 1
        if e.buff > 0:
            e.buff -= 1
        if e.shield_t > 0:
            e.shield_t -= 1
            if e.shield_t == 0:
                e.shield = 0.0
        if e.slow_t > 0:
            e.slow_t -= 1
            if e.slow_t == 0:
                e.slow_f = 1.0
        if e.burrow > 0:                                      # travelling underground
            e.burrow -= 1
            fx, fy = e.air_from
            tx, ty = e.air_to
            f = 1.0 - e.burrow / float(e.air_t)
            e.x = fx + (tx - fx) * f
            e.y = fy + (ty - fy) * f
            if e.burrow == 0:
                e.x, e.y = tx, ty
                self._ev(("emerge", e.id))
            return
        if e.air_t > 0 and e.air_land is not None:              # a leap through the air
            e.air_t -= 1
            fx, fy = e.air_from
            tx, ty = e.air_to
            tot = float(e.air_land[2])
            f = 1.0 - e.air_t / tot
            e.x = fx + (tx - fx) * f
            e.y = fy + (ty - fy) * f
            if e.air_t == 0:
                dmg, rad = e.air_land[0], e.air_land[1]
                e.air_land = None
                if dmg > 0:
                    self._splash(e.team, e.x, e.y, rad, dmg, TG_GROUND, 1.0)
                    self._ev(("boom", e.x, e.y, rad))
                    e.cd = max(e.cd, e.load_t)
                self._ev(("land", e.id))
            return
        if e.dep > 0:
            e.dep -= 1
            if e.dep == 0:
                self._deployed(e)
            return
        if e.stun > 0:
            e.stun -= 1
            e.attacking = False
            return
        rate = e.slow_f if e.slow_t > 0 else 1.0
        if e.buff > 0:
            rate *= 1.35
        if e.ability_cd > 0:
            e.ability_cd -= 1
        if e.dash_cd > 0:
            e.dash_cd -= 1
        if e.leap_cd > 0:
            e.leap_cd -= 1
        # spawners and pumps
        if "spawn" in sp:
            e.spawn_t -= 1
            if e.spawn_t <= 0:
                uid, n, every, _first = sp["spawn"]
                e.spawn_t = int(float(every) * TPS)
                fw = -1.0 if e.team == 0 else 1.0
                for i in range(int(n)):
                    ox = (i - (int(n) - 1) / 2.0) * 0.7
                    self._spawn_token(e.team, uid, e.x + ox, e.y + fw * (e.r + 0.5), e.mult)
        if "pump" in sp:
            e.pump_t -= 1
            if e.pump_t <= 0:
                e.pump_t = int(float(sp["pump"]) * TPS)
                tm = self.teams[e.team]
                tm.rub = min(RUB_MAX, tm.rub + RUB)
                self._ev(("pump", e.id))
        if "heal" in sp:
            e.heal_t -= 1
            if e.heal_t <= 0:
                amt, rad, every = sp["heal"]
                e.heal_t = int(float(every) * TPS)
                for o in self.ents:
                    if o.alive and o.team == e.team and o.kind == TROOP and o is not e and o.hp < o.hpmax:
                        dx, dy = o.x - e.x, o.y - e.y
                        if dx * dx + dy * dy <= rad * rad:
                            o.hp = min(o.hpmax, o.hp + amt * e.mult)
                            self._ev(("heal", o.id))
        if e.kind == TOWER and not e.wake:
            return
        if e.dmg <= 0 and "ramp" not in sp:
            if e.kind == TROOP:
                self._walk(e, self.lane_tower(e), rate)
            return
        # the target
        t = e.target
        if t is not None and (not t.alive or t.invis > 0 or t.burrow > 0 or (t.air_t > 0 and t.air_land is not None)):
            t = None
        if t is not None and e.locked:
            if not self._in_range(e, t, (0.2 if e.melee else 0.6) if e.kind == TROOP else 0.05):
                t = None
            elif "minrng" in sp and self._edge(e, t) < float(sp["minrng"]):
                t = None
        if t is None or (not e.locked and self.tick >= e.next_look):
            nt = self._find(e)
            if e.kind != TROOP and nt is not None:
                if not self._in_range(e, nt) or ("minrng" in sp and self._edge(e, nt) < float(sp["minrng"])):
                    nt = self._find_in_range(e)
            if nt is not t:
                e.ramp_t = 0
                e.locked = False
            t = nt
            e.next_look = self.tick + RETARGET
        e.target = t
        if t is None:
            e.attacking = False
            if e.kind == TROOP:
                self._walk(e, None, rate)
            return
        # dash and leap (they take precedence over walking)
        if e.kind == TROOP and not e.locked:
            if "dash" in sp and e.dash_cd == 0:
                lo, hi = sp["dash"]
                d = self._edge(e, t)
                if lo <= d <= hi:
                    self._dash(e, t)
                    return
            if "leap" in sp and e.leap_cd == 0:
                lo, hi, ldmg, lrad = sp["leap"]
                d = self._edge(e, t)
                if lo <= d <= hi and not t.fly:
                    e.air_from = (e.x, e.y)
                    ux, uy = t.x - e.x, t.y - e.y
                    dd = _sqrt(ux * ux + uy * uy)
                    stop = max(0.0, dd - (t.r + e.r))
                    e.air_to = (e.x + ux / dd * stop, e.y + uy / dd * stop)
                    e.air_t = 16
                    e.air_land = (ldmg * e.mult, lrad, 16)
                    e.leap_cd = 3 * TPS
                    self._ev(("leap", e.id))
                    return
        inr = self._in_range(e, t)
        if inr and "minrng" in sp and self._edge(e, t) < float(sp["minrng"]):
            inr = False
        if not inr:
            e.attacking = False
            e.locked = False
            if e.kind == TROOP:
                self._walk(e, t, rate)
            return
        # attacking
        if not e.locked:
            e.locked = True
            e.cd = max(e.cd, e.load_t)
            e.ramp_t = 0
        e.attacking = True
        e.idle = 0
        e.ramp_t += 1
        if e.cd > 0:
            hr = rate * (1.6 if e.invis > 0 and sp.get("ability", ("",))[0] == "cloak" else 1.0)
            e.cd -= hr
            if e.cd > 0:
                return
        e.cd += e.hit_t
        if e.cd < 0:
            e.cd = e.hit_t * 0.5
        self._attack(e, t)

    def _find_in_range(self, e: Ent):
        best, bd = None, 1e18
        mr = float(e.spec.get("minrng", 0.0))
        for o in self.ents:
            if o.team == e.team or not o.alive or not self._can_target(e, o):
                continue
            if not self._in_range(e, o):
                continue
            d = self._edge(e, o)
            if d < mr:
                continue
            if d < bd:
                best, bd = o, d
        return best

    def _deployed(self, e: Ent) -> None:
        sp = e.spec
        self._ev(("ready", e.id))
        if "deploy_dmg" in sp:
            dmg, rad, stun = sp["deploy_dmg"]
            self._splash(e.team, e.x, e.y, rad, dmg * e.mult, TG_GROUND | (TG_AIR if stun else 0), 1.0,
                         stun=int(stun * TPS))
            self._ev(("boom", e.x, e.y, rad))
        if e.kind == TROOP and sp.get("ability") is not None:
            e.ability_cd = 0

    def _dash(self, e: Ent, t: Ent) -> None:
        ux, uy = t.x - e.x, t.y - e.y
        dd = _sqrt(ux * ux + uy * uy)
        stop = max(0.0, dd - (t.r + e.r) - 0.1)
        e.air_from = (e.x, e.y)
        e.air_to = (e.x + ux / dd * stop, e.y + uy / dd * stop)
        n = max(2, int(stop / 8.0 * TPS))
        e.air_t = n
        e.air_land = (0.0, 0.0, n)
        e.invuln = n + 2
        e.dash_cd = int(0.8 * TPS) + n
        e.nexthit_x = 1.6
        e.locked = True
        e.target = t
        e.cd = 1
        self._ev(("dash", e.id))

    # ------------------------------------------------------------------ attacks
    def _attack(self, e: Ent, t: Ent) -> None:
        sp = e.spec
        dmg = e.dmg * e.nexthit_x
        e.nexthit_x = 1.0
        if e.charged:
            dmg *= float(sp["charge"][1])
            e.charged = False
            e.charge_d = 0.0
            self._ev(("charge_hit", e.id))
        if "ramp" in sp:
            r = sp["ramp"]
            st = 0 if e.ramp_t < 2 * TPS else (1 if e.ramp_t < 4 * TPS else 2)
            dmg = float(r[st]) * e.mult
            self.hurt(t, dmg, e.team, e)
            self._ev(("beam", e.id, t.id, st))
            return
        if e.kind == TROOP and e.tower_pct != 1.0 and t.kind == TOWER:
            dmg *= e.tower_pct
        if sp.get("ram"):
            self.hurt(t, dmg, e.team, e)
            self._ev(("boom", t.x, t.y, 1.0))
            e.hp = 0
            e.dead_quiet = True
            return
        if sp.get("kamikaze"):
            p = self._proj(e, t, dmg)
            p.kamikaze = True
            p.freeze = int(float(sp.get("freeze_hit", 0)) * TPS)
            e.hp = 0
            e.dead_quiet = True
            return
        if "pierce" in sp:
            ln, wd, kn = sp["pierce"]
            p = Proj()
            p.x, p.y = e.x, e.y
            ux, uy = t.x - e.x, t.y - e.y
            dd = _sqrt(ux * ux + uy * uy) or 1.0
            p.dx, p.dy = ux / dd, uy / dd
            p.left = float(ln)
            p.spd = 5.0 / TPS
            p.dmg = dmg
            p.spl = float(wd)
            p.team = e.team
            p.mask = TG_GROUND
            p.pierce = True
            p.hitset = set()
            p.knock = float(kn)
            p.kind = e.uid
            p.target = None
            p.tx, p.ty = t.x, t.y
            p.src = e
            p.uid = e.uid
            self.projs.append(p)
            return
        if "keyshield" in sp:
            e.keyhits += 1
            if e.keyhits == 3:
                e.shield = float(sp["keyshield"]) * e.mult
                self._ev(("shield_up", e.id))
        if e.proj > 0:
            self._proj(e, t, dmg)
            return
        # melee or an instant zap
        targets = [t]
        if "chain" in sp:
            extra = []
            for o in self.ents:
                if o is t or not self._can_target(e, o) or not self._in_range(e, o):
                    continue
                extra.append((self._edge(e, o), o.id, o))
            extra.sort(key=lambda z: (z[0], z[1]))
            targets += [z[2] for z in extra[:int(sp["chain"]) - 1]]
        for tt in targets:
            if e.spl > 0:
                cx, cy = (e.x, e.y) if e.spl_self else (tt.x, tt.y)
                rad = e.spl + (e.r if e.spl_self else 0.0)
                self._splash(e.team, cx, cy, rad, dmg, e.tgt if e.tgt != TG_BLD else TG_GROUND, 1.0,
                             stun=int(float(sp.get("stun_hit", 0)) * TPS),
                             slow=self._slow(sp))
            else:
                self.hurt(tt, dmg, e.team, e)
                self._effects(tt, int(float(sp.get("stun_hit", 0)) * TPS), self._slow(sp), 0)
            if e.rng >= 2.0:
                self._ev(("zap", e.id, tt.id))
            else:
                self._ev(("swing", e.id, tt.id))

    def _slow(self, sp):
        if "slow_hit" in sp:
            f, s = sp["slow_hit"]
            return (float(f), int(float(s) * TPS))
        return None

    def _proj(self, e: Ent, t: Ent, dmg: float) -> Proj:
        sp = e.spec
        p = Proj()
        p.x, p.y = e.x, e.y
        p.sx, p.sy = e.x, e.y
        p.target = t
        p.tx, p.ty = t.x, t.y
        p.spd = e.proj if e.proj > 0 else 0.5
        p.dmg = dmg
        p.spl = e.spl
        p.team = e.team
        p.mask = e.tgt if e.tgt != TG_BLD else (TG_GROUND)
        p.src = e
        p.kind = e.uid
        p.uid = e.uid
        p.stun = int(float(sp.get("stun_hit", 0)) * TPS)
        p.slow = self._slow(sp)
        p.tower_pct = 1.0
        self.projs.append(p)
        self._ev(("shot", e.id, t.id))
        return p

    def _projectiles(self) -> None:
        keep = []
        for p in self.projs:
            if not p.alive:
                continue
            if p.pierce:
                step = p.spd
                p.x += p.dx * step
                p.y += p.dy * step
                p.left -= step
                for o in self.ents:
                    if o.team == p.team or not o.alive or o.fly or o.burrow > 0 or o.id in p.hitset or o.invis > 0 or (o.dep > 0 and o.kind != TOWER):
                        continue
                    dx, dy = o.x - p.x, o.y - p.y
                    lim = p.spl + o.r
                    if dx * dx + dy * dy <= lim * lim:
                        p.hitset.add(o.id)
                        self.hurt(o, p.dmg, p.team)
                        if o.kind == TROOP and o.mass <= 12:
                            o.x += p.dx * p.knock
                            o.y += p.dy * p.knock
                if p.left <= 0 or not (0 <= p.x <= W and 0 <= p.y <= H):
                    p.alive = False
                else:
                    keep.append(p)
                continue
            t = p.target
            if t is not None and t.alive and t.invis <= 0:
                p.tx, p.ty = t.x, t.y
            else:
                p.target = t = None
            dx, dy = p.tx - p.x, p.ty - p.y
            d = _sqrt(dx * dx + dy * dy)
            if d <= p.spd + (t.r * 0.5 if t is not None else 0.0):
                p.x, p.y = p.tx, p.ty
                p.alive = False
                if p.spl > 0:
                    self._splash(p.team, p.x, p.y, p.spl, p.dmg, p.mask, 1.0, stun=p.stun, slow=p.slow,
                                 freeze=p.freeze)
                    self._ev(("boom", p.x, p.y, p.spl))
                elif t is not None:
                    self.hurt(t, p.dmg, p.team, p.src)
                    self._effects(t, p.stun, p.slow, p.freeze)
                    self._ev(("impact", p.x, p.y, p.uid))
                continue
            p.x += dx / d * p.spd
            p.y += dy / d * p.spd
            keep.append(p)
        self.projs = keep

    # ------------------------------------------------------------------ walking
    def _walk(self, e: Ent, t, rate: float) -> None:
        if t is None:
            t = self.lane_tower(e)
            if t is None:
                return
        spd = e.spd * rate
        if e.charged:
            spd *= 2.0
        gx, gy = self._waypoint(e, t.x, t.y)
        dx, dy = gx - e.x, gy - e.y
        d = _sqrt(dx * dx + dy * dy)
        if d < 1e-6:
            return
        ux, uy = dx / d, dy / d
        if not e.fly:
            ux, uy = self._steer(e, ux, uy, t)
        step = min(spd, d) if (gx, gy) != (t.x, t.y) else spd
        e.x += ux * step
        e.y += uy * step
        if "charge" in e.spec:
            e.charge_d += step
            if not e.charged and e.charge_d >= float(e.spec["charge"][0]):
                e.charged = True
                self._ev(("charging", e.id))

    def _waypoint(self, e: Ent, tx: float, ty: float):
        if e.fly or e.spec.get("jump_river"):
            return tx, ty
        se, st = side_of(e.y), side_of(ty)
        if se == st and se != 2:
            return tx, ty
        if se == 2:                                    # on a bridge: carry on to the far side
            b = BRIDGES[0] if abs(e.x - BRIDGES[0]) < abs(e.x - BRIDGES[1]) else BRIDGES[1]
            if st == 2:
                return tx, ty
            ex = min(b + BRIDGE_HALF - e.r * 0.6, max(b - BRIDGE_HALF + e.r * 0.6, e.x))
            return ex, (RIVER_TOP - 0.6 if st == 1 else RIVER_BOT + 0.6) if abs(ty - e.y) > 1.2 else ty
        b = BRIDGES[0] if abs(e.x - BRIDGES[0]) + abs(BRIDGES[0] - tx) <= abs(e.x - BRIDGES[1]) + abs(BRIDGES[1] - tx) \
            else BRIDGES[1]
        edge = RIVER_BOT if se == 0 else RIVER_TOP
        out = 1.0 if se == 0 else -1.0
        lim = BRIDGE_HALF - e.r * 0.6
        if abs(e.x - b) <= lim and abs(e.y - edge) <= 1.4:
            return b + max(-lim, min(lim, e.x - b)) * 0.5, edge - out * 2.5
        return b, edge + out * 0.7

    def _steer(self, e: Ent, ux: float, uy: float, t: Ent):
        """Slide round towers and buildings in the way (never its own target)."""
        best, ba = None, 1e9
        for o in self.ents:
            if o.kind == TROOP or not o.alive or o is t or (o.kind == BUILDING and o.team == e.team):
                continue
            vx, vy = o.x - e.x, o.y - e.y
            along = vx * ux + vy * uy
            look = 1.2 + o.r + e.r
            if along <= 0 or along > look:
                continue
            perp = vx * uy - vy * ux
            if abs(perp) < o.r + e.r + 0.05 and along < ba:
                best, ba = (o, perp, along, look), along
        if best is None:
            return ux, uy
        o, perp, along, look = best
        if abs(perp) < 1e-6:
            sgn = 1.0 if (e.x <= o.x) == (e.id % 2 == 0) else -1.0
        else:
            sgn = 1.0 if perp > 0 else -1.0
        if e.detour_t > 0:                              # wedged before on this side: go round the other way
            sgn = e.detour
        elif e.idle >= TPS:
            e.detour, e.detour_t = -sgn, 4 * TPS
            sgn = e.detour
        # the tangent that moves us away from the obstacle's centre line
        tx, ty = -uy * sgn, ux * sgn
        k = 1.6 * (1.0 - along / look) + 0.35
        nx, ny = ux + tx * k, uy + ty * k
        n = _sqrt(nx * nx + ny * ny) or 1.0
        return nx / n, ny / n

    # ------------------------------------------------------------------ pushing apart
    def _collide(self) -> None:
        ground, air, statics = [], [], []
        for e in self.ents:
            if not e.alive:
                continue
            if e.kind != TROOP:
                statics.append(e)
            elif e.burrow > 0 or (e.air_t > 0 and e.air_land is not None):
                continue
            elif e.fly:
                air.append(e)
            else:
                ground.append(e)
        for grp in (ground, air):
            n = len(grp)
            if n < 2:
                continue
            cells = {}
            for e in grp:
                k = (int(e.x * 0.4), int(e.y * 0.4))
                cells.setdefault(k, []).append(e)
            for e in grp:
                cx, cy = int(e.x * 0.4), int(e.y * 0.4)
                for gx in (cx - 1, cx, cx + 1):
                    for gy in (cy - 1, cy, cy + 1):
                        for o in cells.get((gx, gy), ()):
                            if o.id <= e.id:
                                continue
                            if e.dep > 0 or o.dep > 0:
                                continue                      # 14.0.2: nothing pushes or is pushed until it has landed
                            dx, dy = o.x - e.x, o.y - e.y
                            lim = e.r + o.r
                            if e.team != o.team and RIVER_TOP - 0.8 < e.y < RIVER_BOT + 0.8 and RIVER_TOP - 0.8 < o.y < RIVER_BOT + 0.8:
                                lim *= 0.8                    # two big troops can always squeeze past on a bridge
                            dd = dx * dx + dy * dy
                            if dd >= lim * lim:
                                continue
                            d = _sqrt(dd)
                            if d < 1e-6:
                                dx, dy, d = (0.1 if e.id % 2 else -0.1), 0.05, 0.1118
                            ov = (lim - d) * (0.5 if grp is ground else 0.25)
                            me = 0.0 if e.dep > 0 and o.dep <= 0 else 1.0
                            mo = 0.0 if o.dep > 0 and e.dep <= 0 else 1.0
                            wa = e.mass if e.attacking else e.mass * 0.8
                            wb = o.mass if o.attacking else o.mass * 0.8
                            fa = wb / (wa + wb) if me and mo else (0.0 if not me else 1.0)
                            fb = 1.0 - fa
                            if not me and not mo:
                                fa = fb = 0.5
                            ux, uy = dx / d, dy / d
                            e.x -= ux * ov * 2 * fa
                            e.y -= uy * ov * 2 * fa
                            o.x += ux * ov * 2 * fb
                            o.y += uy * ov * 2 * fb
                            if e.team == o.team:
                                # queued behind a friend for a second: slip round its side instead of waiting forever
                                for u, sg in ((e, 1.0), (o, -1.0)):
                                    if u.idle > TPS and not u.attacking:
                                        k = ov * 0.8 * (1.0 if u.id % 2 else -1.0) * sg
                                        u.x += -uy * k
                                        u.y += ux * k
                            elif -0.3 < ux < 0.3 and grp is ground:
                                # head-on in a lane (two tanks on a bridge): step aside, each to its own right
                                lx = ov * (0.7 if e.team == 0 else -0.7)
                                e.x -= lx
                                o.x += lx
        for e in ground:
            for s in statics:
                if s.kind == BUILDING and s.team == e.team:
                    continue                                  # your own buildings never wall your troops in
                dx, dy = e.x - s.x, e.y - s.y
                lim = e.r + s.r
                dd = dx * dx + dy * dy
                if dd >= lim * lim:
                    continue
                d = _sqrt(dd)
                if d < 1e-6:
                    dx, dy, d = (1.0 if e.id % 2 else -1.0), 0.0, 1.0
                e.x = s.x + dx / d * lim
                e.y = s.y + dy / d * lim
            self._river(e)
        for e in ground + air:
            e.x = min(W - e.r * 0.5, max(e.r * 0.5, e.x))
            e.y = min(H - e.r * 0.5, max(e.r * 0.5, e.y))
            if e.detour_t > 0:
                e.detour_t -= 1
            moved = abs(e.x - e.px) + abs(e.y - e.py)
            if moved < 1e-3 and not e.attacking and e.dep <= 0 and e.stun <= 0:
                e.idle += 1
                if e.idle > 6 * TPS:                  # safety net: never seen in the soak tests, but never stuck for good
                    lane_x = BRIDGES[0] if e.x < 9 else BRIDGES[1]
                    e.x += 0.25 if e.x < lane_x else -0.25
                    e.y += -0.25 if e.team == 0 else 0.25
                    e.idle = 0
                    self.stats["unstuck"] = self.stats.get("unstuck", 0) + 1
            else:
                e.idle = 0

    def _river(self, e: Ent) -> None:
        if e.spec.get("jump_river") or e.fly:
            return
        if not (RIVER_TOP < e.y < RIVER_BOT):
            return
        for b in BRIDGES:
            if abs(e.x - b) <= BRIDGE_HALF or (abs(e.px - b) <= BRIDGE_HALF and RIVER_TOP < e.py < RIVER_BOT):
                lim = BRIDGE_HALF - e.r * 0.6
                e.x = min(b + lim, max(b - lim, e.x))
                return
        e.y = RIVER_BOT if e.py >= (RIVER_TOP + RIVER_BOT) / 2 else RIVER_TOP

    # ------------------------------------------------------------------ spells and lasting areas
    def _zones(self) -> None:
        keep = []
        for z in self.zones:
            k = z["k"]
            if k == "spell":
                if self.tick < z["land"]:
                    keep.append(z)
                    continue
                self._land(z, keep)
            elif k == "dot":
                self._dot(z)
                if self.tick < z["end"]:
                    keep.append(z)
            elif k == "pull":
                self._pull(z)
                if self.tick < z["end"]:
                    keep.append(z)
            elif k == "shower":
                self._shower(z)
                if self.tick < z["end"]:
                    keep.append(z)
            elif k == "roll":
                if self._roll(z):
                    keep.append(z)
        self.zones = keep

    def _land(self, z: dict, keep: list) -> None:
        c = CARDS[z["cid"]]
        sp = c["spec"]
        team, x, y, m = z["team"], z["x"], z["y"], z["m"]
        self._ev(("spell", team, z["cid"], x, y))
        rad = float(sp.get("rad", 2.0))
        mask = TG_GROUND if sp.get("ground_only") else (TG_GROUND | TG_AIR)
        tp = float(sp.get("tower_pct", 0.3))
        if sp.get("top3"):
            cand = []
            for o in self.ents:
                if o.team == team or not o.alive or o.burrow > 0 or o.invis > 0 or (o.dep > 0 and o.kind != TOWER):
                    continue
                dx, dy = o.x - x, o.y - y
                if dx * dx + dy * dy <= (rad + o.r * 0.5) ** 2:
                    cand.append((-o.hp, o.id, o))
            cand.sort(key=lambda q: (q[0], q[1]))
            for _h, _i, o in cand[:3]:
                self.hurt(o, float(sp["dmg"]) * m * (tp if o.kind == TOWER else 1.0), team)
                self._effects(o, int(float(sp.get("stun", 0)) * TPS), None, 0)
                self._ev(("bolt", o.x, o.y))
            return
        if "summon" in sp:
            uid, n = sp["summon"]
            dep = int(float(sp.get("summon_dep", 0.3)) * TPS)
            for i, (ox, oy) in enumerate(formation(int(n), "", 0.4)):
                self._spawn_token(team, uid, x + ox, y + oy, m, dep=dep)
            return
        if "shower" in sp:
            uid, n, dur = sp["shower"]
            keep.append({"k": "shower", "team": team, "x": x, "y": y, "rad": rad, "uid": uid, "left": int(n),
                         "every": max(1, int(float(dur) * TPS / int(n))), "next": self.tick, "m": m,
                         "end": self.tick + int(float(dur) * TPS) + 1, "cid": z["cid"], "t0": self.tick})
            return
        if "roll" in sp:
            ln, spd, kn = sp["roll"]
            dy = -1.0 if team == 0 else 1.0
            keep.append({"k": "roll", "team": team, "x": x, "y": y, "y0": y, "dy": dy, "left": float(ln),
                         "spd": float(spd) / TPS, "w": 3.6 / 2, "dmg": float(sp["dmg"]) * m, "tp": tp,
                         "kn": float(kn), "hit": set(), "cid": z["cid"], "t0": self.tick})
            return
        if "dot" in sp:
            dps, dur = sp["dot"]
            keep.append({"k": "dot", "team": team, "x": x, "y": y, "rad": rad, "dps": float(dps) * m, "tp": tp,
                         "end": self.tick + int(float(dur) * TPS), "slow": float(sp.get("slow", 1.0)),
                         "mask": mask, "bm": float(sp.get("bld_mult", 1.0)), "cid": z["cid"], "t0": self.tick,
                         "dur": int(float(dur) * TPS)})
            return
        if "pull" in sp:
            dur, spd = sp["pull"]
            dmg = float(sp.get("dmg", 0)) * m
            keep.append({"k": "pull", "team": team, "x": x, "y": y, "rad": rad, "spd": float(spd) / TPS,
                         "end": self.tick + int(float(dur) * TPS), "dmg": dmg / max(1, int(float(dur) * TPS)),
                         "cid": z["cid"], "t0": self.tick, "dur": int(float(dur) * TPS)})
            return
        dmg = float(sp.get("dmg", 0)) * m
        self._splash(team, x, y, rad, dmg, mask, tp, stun=int(float(sp.get("stun", 0)) * TPS),
                     freeze=int(float(sp.get("freeze", 0)) * TPS), knock=float(sp.get("knock", 0.0)))

    def _dot(self, z: dict) -> None:
        if (self.tick - z["t0"]) % 10 == 0:
            amt = z["dps"] * 0.5
            for o in self.ents:
                if o.team == z["team"] or not o.alive or o.burrow > 0 or (o.dep > 0 and o.kind != TOWER):
                    continue
                if o.fly and not z["mask"] & TG_AIR:
                    continue
                dx, dy = o.x - z["x"], o.y - z["y"]
                if dx * dx + dy * dy > (z["rad"] + o.r * 0.5) ** 2:
                    continue
                mul = z["tp"] if o.kind == TOWER else (z["bm"] if o.kind == BUILDING else 1.0)
                self.hurt(o, amt * mul, z["team"])
        if z["slow"] < 1.0:
            for o in self.ents:
                if o.team == z["team"] or not o.alive or o.kind == TOWER:
                    continue
                if o.fly and not z["mask"] & TG_AIR:
                    continue
                dx, dy = o.x - z["x"], o.y - z["y"]
                if dx * dx + dy * dy <= (z["rad"] + o.r * 0.5) ** 2:
                    self._effects(o, 0, (z["slow"], 3), 0)

    def _pull(self, z: dict) -> None:
        for o in self.ents:
            if o.team == z["team"] or not o.alive or o.kind != TROOP or o.burrow > 0 or o.dep > 0:
                continue
            dx, dy = z["x"] - o.x, z["y"] - o.y
            dd = dx * dx + dy * dy
            if dd > (z["rad"] + o.r * 0.5) ** 2:
                continue
            d = _sqrt(dd)
            if z["dmg"] > 0:
                self.hurt(o, z["dmg"], z["team"])
            if d > 0.3:
                s = min(d - 0.2, z["spd"] * (1.0 if o.mass < 12 else 0.6))
                o.x += dx / d * s
                o.y += dy / d * s

    def _shower(self, z: dict) -> None:
        if z["left"] > 0 and self.tick >= z["next"]:
            z["next"] = self.tick + z["every"]
            z["left"] -= 1
            for _ in range(8):
                rx = (self.rng.random() * 2 - 1) * z["rad"]
                ry = (self.rng.random() * 2 - 1) * z["rad"]
                if rx * rx + ry * ry <= z["rad"] * z["rad"]:
                    break
            sx, sy = z["x"] + rx, z["y"] + ry
            if RIVER_TOP < sy < RIVER_BOT:
                sy = RIVER_TOP - 0.3 if z["team"] == 0 else RIVER_BOT + 0.3
            ok = True
            for tw in self.teams[0].towers + self.teams[1].towers:
                if tw.alive and (tw.x - sx) ** 2 + (tw.y - sy) ** 2 < (tw.r + 0.4) ** 2:
                    ok = False
            if ok:
                self._spawn_token(z["team"], z["uid"], sx, sy, z["m"], dep=10)

    def _roll(self, z: dict) -> bool:
        y0 = z["y"]
        z["y"] += z["dy"] * z["spd"]
        z["left"] -= z["spd"]
        lo, hi = min(y0, z["y"]) - 0.9, max(y0, z["y"]) + 0.9
        for o in self.ents:
            if o.team == z["team"] or not o.alive or o.fly or o.burrow > 0 or o.id in z["hit"] or o.dep > 0:
                continue
            if abs(o.x - z["x"]) > z["w"] + o.r * 0.5 or not (lo <= o.y <= hi):
                continue
            z["hit"].add(o.id)
            self.hurt(o, z["dmg"] * (z["tp"] if o.kind == TOWER else 1.0), z["team"])
            if o.kind == TROOP and o.mass <= 12:
                o.y += z["dy"] * z["kn"]
        return z["left"] > 0 and 0 < z["y"] < H

    # ------------------------------------------------------------------ the Mythic abilities
    def ability_ready(self, team: int):
        """The Mythic unit that can use its ability now, or None."""
        tm = self.teams[team]
        if tm.mythic is None:
            return None
        sp = CARDS[tm.mythic]["spec"]
        name, cost, _cd = sp["ability"]
        if tm.rub < cost * RUB:
            return None
        for e in self.ents:
            if e.alive and e.team == team and e.uid == tm.mythic and e.dep <= 0 and e.burrow <= 0 and e.ability_cd <= 0:
                if name == "phase" and (e.target is None or not e.target.alive):
                    continue
                return e
        return None

    def ability_unit(self, team: int):
        tm = self.teams[team]
        if tm.mythic is None:
            return None
        for e in self.ents:
            if e.alive and e.team == team and e.uid == tm.mythic:
                return e
        return None

    def _ability(self, team: int) -> bool:
        e = self.ability_ready(team)
        if e is None:
            return False
        tm = self.teams[team]
        name, cost, cd = e.spec["ability"]
        tm.rub -= cost * RUB
        tm.spent += cost
        e.ability_cd = int(float(cd) * TPS)
        if name == "prism":
            e.shield = max(e.shield, 1200.0 * e.mult)
            e.shield_t = 6 * TPS
            self._splash(team, e.x, e.y, 3.0, 300.0 * e.mult, TG_GROUND | TG_AIR, 0.3)
            self._ev(("boom", e.x, e.y, 3.0))
        elif name == "cloak":
            e.invis = int(3.5 * TPS)
            e.target = None
            e.locked = False
        elif name == "overcharge":
            for o in self.ents:
                if o.alive and o.team == team and o.kind == TROOP:
                    dx, dy = o.x - e.x, o.y - e.y
                    if dx * dx + dy * dy <= 16.0:
                        o.buff = 5 * TPS
        elif name == "phase":
            t = e.target
            ux, uy = t.x - e.x, t.y - e.y
            d = _sqrt(ux * ux + uy * uy) or 1.0
            nx = t.x + ux / d * (t.r + e.r + 0.1)
            ny = t.y + uy / d * (t.r + e.r + 0.1)
            e.x = min(W - 0.5, max(0.5, nx))
            e.y = min(H - 0.5, max(0.5, ny))
            if not e.fly and RIVER_TOP < e.y < RIVER_BOT and not any(abs(e.x - b) <= BRIDGE_HALF for b in BRIDGES):
                e.y = RIVER_TOP - 0.3 if e.py < 16 else RIVER_BOT + 0.3
            e.invuln = TPS
            e.nexthit_x = 3.0
            e.cd = min(e.cd, 2)
        self._ev(("ability", team, name, e.id))
        return True

    # ------------------------------------------------------------------ deaths
    def _deaths(self) -> None:
        dead = [e for e in self.ents if e.alive and e.hp <= 0]
        if not dead:
            return
        for e in dead:
            e.alive = False
        for e in dead:
            sp = e.spec
            if e.kind == TOWER:
                other = self.teams[1 - e.team]
                if e.uid == "king":
                    other.crowns = 3
                    self._ev(("tower", e.team, "king"))
                    self._end(1 - e.team, "king")
                else:
                    other.crowns = min(3, other.crowns + 1)
                    tm = self.teams[e.team]
                    if tm.king is not None and not tm.king.wake:
                        tm.king.wake = True
                        self._ev(("wake", e.team))
                    self._ev(("tower", e.team, "princess", e.lane))
                continue
            if not e.dead_quiet and e.last_team >= 0 and e.last_team != e.team:
                v = body_cost(e.uid)
                tk = self.teams[e.last_team]
                tk.kills_value += v
                self.teams[e.team].lost_value += v
                if not tk.surge_used and not tk.surge_ready:
                    tk.surge += v
                    if tk.surge >= SURGE_FULL:
                        tk.surge_ready = True
                        self._ev(("surge", e.last_team))
            self._ev(("death", e.id, e.uid, e.x, e.y, e.team))
            if "death_dmg" in sp:
                dmg, rad = sp["death_dmg"]
                self._splash(e.team, e.x, e.y, rad, dmg * e.mult, TG_GROUND, 1.0)
                self._ev(("boom", e.x, e.y, rad))
            if "death_spawn" in sp:
                uid, n = sp["death_spawn"]
                for ox, oy in formation(int(n), "", 0.45):
                    self._spawn_token(e.team, uid, e.x + ox, e.y + oy, e.mult, dep=4)
        self.ents = [e for e in self.ents if e.alive or e.kind == TOWER]

    # ------------------------------------------------------------------ a private copy, for a bot thinking ahead
    def fork(self) -> "Match":
        """A copy of the board right now with no future inputs and no events: a bot runs it a few seconds ahead to
        see how a play would turn out (as a person imagines it). Nothing it does touches the real match."""
        n = Match.__new__(Match)
        n.seed = self.seed
        n.rng = random.Random()
        n.rng.setstate(self.rng.getstate())
        n.tick = self.tick
        n.inputs = {}
        n.log = []
        n.events = None
        n.want_events = False
        n.record = False
        n.over = self.over
        n.winner = self.winner
        n.end_reason = self.end_reason
        n.next_id = self.next_id
        n.cap = self.cap
        n.ot = self.ot
        n.rejected = 0
        n.stats = {"hits": 0}
        mp = {}
        ents = []
        for e in self.ents:
            c = Ent.__new__(Ent)
            for k in _ENT_SLOTS:
                setattr(c, k, getattr(e, k))
            mp[e.id] = c
            ents.append(c)
        for c in ents:
            if c.target is not None:
                c.target = mp.get(c.target.id)
        n.ents = ents
        projs = []
        for p in self.projs:
            q = Proj.__new__(Proj)
            for k in _PROJ_SLOTS:
                setattr(q, k, getattr(p, k, None))
            if q.target is not None:
                q.target = mp.get(q.target.id)
            if q.src is not None:
                q.src = mp.get(q.src.id)
            if q.hitset is not None:
                q.hitset = set(q.hitset)
            projs.append(q)
        n.projs = projs
        zs = []
        for z in self.zones:
            z2 = dict(z)
            if "hit" in z2:
                z2["hit"] = set(z2["hit"])
            zs.append(z2)
        n.zones = zs
        n.teams = []
        for t in self.teams:
            u = Team.__new__(Team)
            for k in Team.__slots__:
                setattr(u, k, getattr(t, k))
            u.hand = list(t.hand)
            u.queue = list(t.queue)
            u.towers = [mp[tw.id] for tw in t.towers]
            u.king = mp.get(t.king.id) if t.king is not None else None
            u.cards_played = list(t.cards_played)
            n.teams.append(u)
        return n

    # ------------------------------------------------------------------ for the netcode, tests and replays
    def state_hash(self) -> int:
        parts = [self.tick, self.teams[0].rub, self.teams[1].rub, self.teams[0].crowns, self.teams[1].crowns]
        for e in self.ents:
            if e.alive:
                parts += (e.id, int(e.x * 256), int(e.y * 256), int(e.hp))
        return zlib.crc32(repr(parts).encode())

    def troops(self, team: int = None):
        return [e for e in self.ents if e.alive and e.kind != TOWER and (team is None or e.team == team)]


_ENT_SLOTS = Ent.__slots__
_PROJ_SLOTS = Proj.__slots__


def formation(n: int, kind: str, rad: float):
    """Where the bodies of a card land, around the spot it was placed."""
    if n <= 1:
        return [(0.0, 0.0)]
    if kind == "row":
        return [((i - (n - 1) / 2.0) * 1.1, 0.0) for i in range(n)]
    if kind == "line":
        return [((i - (n - 1) / 2.0) * 1.0, 0.0) for i in range(n)]
    if kind == "tri":
        return [(0.0, -0.9), (-1.1, 0.6), (1.1, 0.6)][:n]
    if n == 2:
        return [(-0.55, 0.0), (0.55, 0.0)]
    if n == 3:
        return [(0.0, -0.5), (-0.55, 0.4), (0.55, 0.4)]
    pts = [(0.0, -0.75), (0.72, -0.23), (0.45, 0.62), (-0.45, 0.62), (-0.72, -0.23), (0.0, 0.0)]
    if n <= 6:
        return pts[:n]
    out = []
    for i in range(n):
        out.append((((i % 4) - 1.5) * 0.7, ((i // 4) - (n // 4) / 2.0) * 0.7))
    return out
