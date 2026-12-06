"""Ruben Royale bots. No Qt.

A bot plays through exactly the same door as a person: it pushes inputs into the match a tick ahead, only cards in
its hand, only with the Rubium it has, only on legal tiles. It never reads the other side's hand, next card or
Rubium. It sees a new enemy unit only after a reaction delay, guesses the enemy's Rubium from the cards it saw
played, and remembers which of the enemy's cards it has seen and when, to guess what is coming back.

How strong it is comes from one number, skill s from 0 to 1 (smoothly from the player's trophies), and that
number only changes how it decides: how fast it notices, how well it chooses (a softmax whose temperature drops
with skill), how precisely it places, whether it tracks the enemy cycle, holds a counter, leaks Rubium, wastes a
spell, over-commits, panics when behind... A mistake rate falls with skill but never reaches zero.
"""
from __future__ import annotations

import math
import random

from .cards import CARDS, START_LEVEL, body_cost
from .sim import BRIDGES, H, RUB, TOWER, TROOP, BUILDING, TPS, W, mirror_y

try:
    from .matrix_data import MATRIX               # card a defending against card b: Rubium gained (+) or lost (-)
except Exception:  # noqa: BLE001
    MATRIX = {}

TOKEN_PARENT = {"golem_shard": "golden_golem", "cloudlet": "cloud_whale", "bat": "geode_witch",
                "key_brawler": "battering_key", "star_sprite": "comet_shower",
                "gift_imp": "gift_drop"}

ARCHETYPES = {
    #           wincon pool                               patience  aggression  push Rubium  avg cost
    "beatdown": dict(win=("golden_golem", "vault_giant", "cloud_whale", "winter_yeti", "moon_colossus"),
                     patience=0.8, aggro=0.45, push=8.5, avg=(3.8, 4.6), lane="weak"),
    "cycle": dict(win=("sled_courier", "battering_key", "storm_riders", "burrow_banker"),
                  patience=0.3, aggro=0.75, push=4.5, avg=(2.6, 3.3), lane="weak"),
    "control": dict(win=("burrow_banker", "conduit_mortar", "sled_courier", "vault_giant"),
                    patience=0.7, aggro=0.4, push=6.0, avg=(3.3, 4.0), lane="counter"),
    "siege": dict(win=("conduit_mortar", "star_ballista"),
                  patience=0.6, aggro=0.55, push=6.5, avg=(3.0, 3.8), lane="near"),
    "bait": dict(win=("gift_drop", "comet_shower", "burrow_banker"),
                 patience=0.4, aggro=0.7, push=4.0, avg=(2.8, 3.5), lane="weak"),
    "air": dict(win=("cloud_whale", "sled_courier", "vault_giant"),
                patience=0.7, aggro=0.5, push=7.5, avg=(3.5, 4.3), lane="weak"),
    "split": dict(win=("storm_riders", "sled_courier", "battering_key", "burrow_banker"),
                  patience=0.4, aggro=0.7, push=5.0, avg=(3.0, 3.8), lane="split"),
    "spell": dict(win=("burrow_banker", "conduit_mortar", "gift_drop"),
                  patience=0.6, aggro=0.5, push=5.5, avg=(3.0, 3.9), lane="weak"),
}

BOT_NAMES = [
    "Coinsworth", "Vault Viv", "Keymaster K", "Ruby Rae", "Gilded Gus", "Sir Ledger", "Lady Sparks", "Tin Tom",
    "Frosty Fen", "Moth Queen", "Brass Bianca", "Lantern Leo", "Copper Cleo", "Jackpot Jo", "Crystal Kai",
    "Nova Nell", "Forge Fritz", "Storm Sasha", "Comet Coco", "Rune Rory", "Penny Pike", "Royal Rolo",
    "Duke Dosh", "Baron Bolt", "Marquis Mint", "Count Crown", "Captain Clink", "Ember Eli", "Gale Gina",
    "Quartz Quinn", "Velvet Vic", "Ribbon Rex", "Twinkle Tess", "Prism Pia", "Shard Shay", "Gleam Gio",
    "Hazel Hex", "Iggy Ingot", "Jett Jewel", "Lumi Lark", "Nico Nugget", "Opal Ozzy", "Pip Plinko",
    "Rico Rubium", "Sunny Sovereign", "Tilly Token", "Ula Umbra", "Wren Wager", "Yara Yeti", "Zed Zap",
]
EMOTES = 8
from . import emotes as EM
TAUNTS_TOWER = (7, 10, 1)        # 15.2.8: Nice try! / Crown me! / GG! (a cheeky one, mid-battle)
TAUNTS = (7, 2, 3, 10, 1)        # Nice try! / Oops! / Wow! / Crown me! / GG!


# How strong each skill really plays, measured (tools/rr/calibrate.py, neighbouring skills head to head, 14.0):
# rating(s) ~ 115 s^2 + 299 s. Bots are spread so that their strength climbs evenly with trophies.
_SK_A, _SK_B = 115.0, 299.0


# 14.0.2: easy for the first 250 trophies, then a steep climb: 250-500 is a big step up, and every arena after it asks more
SKILL_CURVE = ((0, 0.02), (250, 0.07), (500, 0.24), (1000, 0.38), (1500, 0.48), (2000, 0.57), (2500, 0.65), (3000, 0.73),
               (3500, 0.80), (4000, 0.87), (4500, 0.94), (5000, 1.0))


def skill_of(trophies: float) -> float:
    """The bot's skill for a player's trophies (see SKILL_CURVE: straight lines between the points)."""
    t = max(0.0, min(5000.0, float(trophies)))
    for (t0, s0), (t1, s1) in zip(SKILL_CURVE, SKILL_CURVE[1:]):
        if t <= t1:
            return max(0.02, min(1.0, s0 + (s1 - s0) * (t - t0) / max(1.0, t1 - t0)))
    return 1.0


def gauss(rng: random.Random, sigma: float) -> float:
    return rng.gauss(0.0, sigma)


# ---------------------------------------------------------------------------- the deck a bot brings
def build_deck(pool, archetype: str, rng: random.Random, skill: float, avoid=()) -> list:
    """A sensible deck from the cards unlocked at this arena: a win condition (from the archetype when it can),
    one or two spells, air defence, splash, a building when the archetype wants one, in the archetype's cost
    range. Better bots pick tighter, more synergistic decks."""
    pool = [c for c in pool if c in CARDS]
    a = ARCHETYPES.get(archetype, ARCHETYPES["beatdown"])
    best, best_sc = None, -1e9
    tries = 6 + int(skill * 18)
    for _ in range(tries):
        deck = []
        wins = [c for c in a["win"] if c in pool]
        if not wins:
            wins = [c for c in pool if "wincon" in CARDS[c]["tags"]]
        if wins:
            deck.append(rng.choice(wins))
        if archetype in ("split", "bait") and len(wins) > 1 and rng.random() < 0.7:
            w2 = rng.choice([w for w in wins if w not in deck])
            deck.append(w2)
        spells = [c for c in pool if CARDS[c]["kind"] == "spell" and "wincon" not in CARDS[c]["tags"]]
        small = [c for c in spells if "spell_small" in CARDS[c]["tags"]]
        big = [c for c in spells if c not in small]
        if small:
            deck.append(rng.choice(small))
        n_sp = 2 if archetype == "spell" else (1 if rng.random() < 0.35 else 2)
        if n_sp >= 2 and big:
            c = rng.choice(big)
            if c not in deck:
                deck.append(c)
        if archetype == "spell" and big:
            c = rng.choice(big)
            if c not in deck:
                deck.append(c)
        if archetype in ("control", "siege", "cycle") or rng.random() < 0.35:
            blds = [c for c in pool if "building_def" in CARDS[c]["tags"] and c not in deck]
            if blds:
                deck.append(rng.choice(blds))
        need_air = [c for c in pool if CARDS[c]["kind"] == "troop" and CARDS[c]["spec"].get("tgt") == "ga" and c not in deck]
        rng.shuffle(need_air)
        if archetype == "air":                       # an air deck: mostly things that fly
            flyers = [c for c in need_air if CARDS[c]["spec"].get("fly")]
            deck += flyers[:3]
            need_air = [c for c in need_air if c not in deck]
        deck += need_air[:2]
        splash = [c for c in pool if "splash" in CARDS[c]["tags"] and CARDS[c]["kind"] != "spell" and c not in deck]
        if splash and not any("splash" in CARDS[c]["tags"] for c in deck):
            deck.append(rng.choice(splash))
        rest = [c for c in pool if c not in deck and CARDS[c]["kind"] != "spell"]
        rng.shuffle(rest)
        lo, hi = a["avg"]
        while len(deck) < 8 and rest:
            c = rest.pop()
            if CARDS[c]["rar"] == "M" and any(CARDS[d]["rar"] == "M" for d in deck):
                continue
            if "wincon" in CARDS[c]["tags"] and sum(1 for d in deck if "wincon" in CARDS[d]["tags"]) >= 2:
                continue
            deck.append(c)
        if len(deck) < 8:
            extra = [c for c in pool if c not in deck]
            rng.shuffle(extra)
            deck += extra[:8 - len(deck)]
        deck = deck[:8]
        while sum(1 for c in deck if CARDS[c]["rar"] == "M") > 1:
            for i, c in enumerate(deck):
                if CARDS[c]["rar"] == "M":
                    alt = [x for x in pool if x not in deck and CARDS[x]["rar"] != "M"]
                    if alt:
                        deck[i] = rng.choice(alt)
                    break
        if len(set(deck)) != 8:
            continue
        sc = deck_score(deck, lo, hi)
        if tuple(sorted(deck)) in avoid:
            sc -= 50
        sc += gauss(rng, 0.6 * (1.0 - skill) + 0.05)
        if sc > best_sc:
            best, best_sc = deck, sc
    if best is None:
        best = list(pool[:8])
    return best


def deck_score(deck, lo: float, hi: float) -> float:
    cs = [CARDS[c] for c in deck]
    avg = sum(c["cost"] for c in cs) / 8.0
    sc = 0.0
    if avg < lo:
        sc -= (lo - avg) * 3
    if avg > hi:
        sc -= (avg - hi) * 3
    tags = [set(c["tags"]) for c in cs]
    sc += 3 if any("wincon" in t for t in tags) else -6
    sc += 2 if any(c["kind"] == "spell" and "wincon" not in c["tags"] for c in cs) else -4
    air = sum(1 for c in cs if c["kind"] != "spell" and c["spec"].get("tgt") == "ga")
    sc += min(air, 3) * 1.2 - (5 if air == 0 else 0)
    sc += 1.5 if any("splash" in t for t in tags) else -2
    sc += 1 if any("swarm" in t or "cycle" in t for t in tags) else 0
    if MATRIX:                                   # synergy: the deck answers many cards well
        cover = 0.0
        for b in MATRIX:
            cover += max(MATRIX.get(a, {}).get(b, 0.0) for a in deck)
        sc += cover / max(1, len(MATRIX)) * 1.5
    return sc


def en_rub_low(bot) -> bool:
    return bot.guess_enemy_rub() < 5.0


# ---------------------------------------------------------------------------- the bot
class Bot:
    """One bot in one match."""

    def __init__(self, team: int, skill: float, deck, seed: int, archetype: str = "beatdown",
                 nerves: float = None, name: str = "") -> None:
        self.team = team
        self.s = max(0.0, min(1.0, float(skill)))
        self.rng = random.Random(seed)
        self.deck = list(deck)
        self.arch = archetype
        self.A = ARCHETYPES.get(archetype, ARCHETYPES["beatdown"])
        r = self.rng
        s = self.s
        self.name = name
        # personality for this match (never the same bot twice)
        self.nerves = nerves if nerves is not None else r.uniform(0.0, 1.0)
        self.aggro = max(0.05, min(0.95, self.A["aggro"] + r.uniform(-0.15, 0.15)))
        self.patience = max(0.05, min(0.95, self.A["patience"] + r.uniform(-0.15, 0.15)))
        self.lane_pref = r.choice((0, 1))
        self.push_rub = self.A["push"] + r.uniform(-0.8, 0.8)
        # the skill knobs
        self.react = 24 - 18 * s                       # ticks: 1.2 s .. 0.3 s
        self.think_every = 9 - 6 * s                   # 0.45 s .. 0.15 s
        self.sigma = 1.9 * (1 - s) ** 1.1 + 0.1        # tiles of placement error
        self.temp = 0.05 + 1.6 * (1 - s) ** 1.3        # choice temperature
        self.wrong_lane = 0.12 * (1 - s) ** 2
        self.silly = 0.06 * (1 - s) ** 1.5 + 0.002     # never zero
        self.leak_guard = 0.15 + 0.85 * s
        self.spell_min = 0.55 + 0.75 * s               # value needed for a spell, times its cost
        self.track = r.random() < max(0.0, min(1.0, (s - 0.3) / 0.6))
        self.hold = r.random() < max(0.0, min(1.0, (s - 0.45) / 0.5))
        self.overcommit = 0.28 * (1 - s) + 0.02
        self.est_err = 2.2 * (1 - s)
        self.pocket = s >= 0.45
        self.p_naive = 0.9 * (1 - s) ** 2.0                  # a beginner's impulse instead of a plan
        self.impulse = r.uniform(3.0, 10.0)                   # a beginner plays once it has about this much
        self.look_p = max(0.0, min(1.0, (s - 0.2) / 0.8)) ** 0.8   # how often it imagines the fight before answering
        self.look_k = 1 + int(round(5 * s))                  # how many answers it compares
        self.look_h = int(60 + 90 * s)                        # how far ahead (ticks)
        self.job = None
        self.budget = 2                                       # rollouts a tick (headless: as many as needed)
        # state
        self.next_think = 0
        self.first_play = int(TPS * r.uniform(1.2, 5.0))
        self.opener = r.random()
        self.seen = {}                                 # enemy entity id -> tick the bot noticed it
        self.enemy_cards = {}                          # card -> list of ticks it was played
        self.enemy_plays = []                          # [(tick, card)]
        self.enemy_rub = 5.0
        self.enemy_rub_tick = 0
        self.last_def = {}                             # lane -> tick of our last defence there
        self.lost_exchanges = {0: 0, 1: 0}
        self.push_lane = None
        self.push_tick = -9999
        self.tilt = 0.0
        self.towers_lost = 0
        self.plays = []
        self.emoted = 0
        # 15.2.8: about 1 opponent bot in 5 is a bit toxic: it taunts when it takes a tower and teases more often
        # (its own random stream, so its plays are exactly what they would be otherwise). Never the admin autoplay.
        self.trng = random.Random((seed or 0) * 7919 + 17)
        self.toxic = team == 1 and self.trng.random() < 0.2
        # 15.4: how chatty this bot is. Some never emote, most answer you, a few talk a lot. Own random stream again.
        roll = self.trng.random()
        self.chat = "never" if roll < 0.22 else ("rare" if roll < 0.55 else ("chatty" if roll < 0.85 else "spam"))
        if self.toxic and self.chat == "never":
            self.chat = "rare"
        self.answered = 0
        self.heard = -1                                 # tick of the last player emote this bot already saw
        self.reply_at = -1
        self.reply_to = None
        self.crowns_seen = 0
        self.pending = 0                               # Rubium promised to an input not yet applied
        self.counted_plays = 0
        self.log = []                                  # 14.0.2: the admin autoplay's debug: the last plays and why
        self.last_why = None

    # -- frame: the bot always thinks as if it played at the bottom
    def fy(self, y: float) -> float:
        return mirror_y(y, self.team)

    def to_world(self, x: float, y: float):
        return x, mirror_y(y, self.team)

    # -- perception
    def _observe(self, m) -> None:
        en = m.teams[1 - self.team]
        # new enemy plays become known after the reaction delay
        for tick, cid in en.cards_played[self.counted_plays:]:
            seen_at = tick + int(self.react)
            if m.tick < seen_at:
                break
            self.counted_plays += 1
            self.enemy_plays.append((tick, cid))
            self.enemy_cards.setdefault(cid, []).append(tick)
            self.enemy_rub -= CARDS[cid]["cost"]
        # the enemy's Rubium, from its plays and the clock (with an error that shrinks with skill)
        el = m.tick - self.enemy_rub_tick
        if el > 0:
            self.enemy_rub = min(10.0, self.enemy_rub + el * m.rate() / RUB)
            self.enemy_rub_tick = m.tick
        self.enemy_rub = max(0.0, self.enemy_rub)
        my = m.teams[self.team]
        lost = sum(1 for tw in my.towers if not tw.alive)
        if lost > self.towers_lost:
            self.towers_lost = lost
            self.tilt = min(1.0, self.tilt + 0.5 * (1.2 - self.s) * (0.5 + self.nerves))
        self.tilt *= 0.9995

    def visible(self, m, e) -> bool:
        if e.team == self.team or e.kind == TOWER:
            return True
        if e.burrow > 0 or e.invis > 0:
            return False
        t = self.seen.get(e.id)
        if t is None:
            jitter = self.rng.uniform(0.7, 1.3)
            t = e.born + int(self.react * jitter)
            self.seen[e.id] = t
        return m.tick >= t

    def guess_enemy_rub(self) -> float:
        return max(0.0, min(10.0, self.enemy_rub + gauss(self.rng, self.est_err * 0.5)))

    def enemy_has(self, cid: str) -> bool:
        """Can the enemy play this card soon? A card played in their last 3 plays is still at the back."""
        if cid not in self.enemy_cards:
            return True
        last = [c for _t, c in self.enemy_plays[-3:]]
        return cid not in last

    def enemy_big_spell_ready(self) -> bool:
        for cid in self.enemy_cards:
            if CARDS[cid]["kind"] == "spell" and self.enemy_has(cid):
                return True
        return not self.track

    # -- the loop
    # -- 15.4: talking back
    def _chat(self, m) -> None:
        """Answer the player's emotes in a way that fits (never every time; some bots never talk at all)."""
        if self.team != 1 or self.chat == "never" or getattr(m, "testmode", False):
            return
        le = getattr(m, "last_emote", {}).get(1 - self.team)
        if le and le[0] != self.heard:
            self.heard = le[0]
            chance = {"rare": 0.35, "chatty": 0.8, "spam": 1.0}[self.chat]
            if self.answered < 6 and self.trng.random() < chance:
                self.reply_at = m.tick + int(TPS * self.trng.uniform(0.8, 2.8))
                self.reply_to = EM.TONE[le[1] % EM.N]
        if self.reply_at >= 0 and m.tick >= self.reply_at:
            tone = self.reply_to or "chill"
            self.reply_at = -1
            if tone == "toxic":
                pool = EM.by_tone("toxic") if self.toxic or self.chat == "spam" else [2, 6, 15, 19]
            elif tone == "cool":
                pool = EM.by_tone("cool") + [3] if self.chat != "rare" else [3, 1, 12]
            else:
                pool = [4, 1, 13, 12, 16, 0, 5] if not self.toxic else [1, 4, 7]
            self.answered += 1
            m.push_input((m.tick + 1, self.team, "e", self.trng.choice(pool), "", 0, 0))
            return
        if self.chat == "spam" and self.emoted < 6 and m.tick > 300 and self.trng.random() < 0.004:
            self.emoted += 1
            m.push_input((m.tick + 1, self.team, "e", self.trng.choice(EM.by_tone("cool") + EM.by_tone("chill")), "", 0, 0))

    def update(self, m) -> None:
        if m.over:
            return
        self._observe(m)
        self._chat(m)
        if self.job is not None:
            act = self._work(m)
            if act is None:
                return
            self.job = None
            if act == "wait":
                self.next_think = m.tick + int(8 + 10 * self.rng.random())
                return
            return self._send(m, act)
        if m.tick < self.next_think:
            return
        jit = self.rng.uniform(0.7, 1.4)
        self.next_think = m.tick + max(2, int(self.think_every * jit))
        my = m.teams[self.team]
        rub = my.rub / RUB - self.pending
        if self.pending and m.tick > self.pending_tick + 2:
            self.pending = 0
        if m.ability_ready(self.team) is not None:
            if self._ability(m):
                m.push_input((m.tick + 1, self.team, "a", 0, "", 0, 0))
                return
        if m.tick < self.first_play:
            return
        if self.toxic:
            cr = my.crowns
            if cr > self.crowns_seen and self.emoted < 8:          # it just took one of your towers
                self.emoted += 1
                m.push_input((m.tick + 1, self.team, "e", self.trng.choice(TAUNTS_TOWER), "", 0, 0))
            self.crowns_seen = cr
            if m.tick > 200 and self.emoted < 7 and self.trng.random() < 0.006:
                self.emoted += 1
                m.push_input((m.tick + 1, self.team, "e", self.trng.choice(TAUNTS), "", 0, 0))
        act = self.decide(m, rub)
        if act is None or act == "job":
            if not self.toxic and self.chat != "never" and act is None and self.rng.random() < 0.0015 * (0.5 + self.nerves) and self.emoted < 4 and m.tick > 200:
                self.emoted += 1
                m.push_input((m.tick + 1, self.team, "e", self.rng.randrange(EMOTES), "", 0, 0))
            if act == "job":
                act = self._work(m)
                if act is not None:
                    self.job = None
                    if act != "wait":
                        self._send(m, act)
                    else:
                        self.next_think = m.tick + int(8 + 10 * self.rng.random())
            return
        self._send(m, act)

    def _send(self, m, act) -> None:
        slot, cid, x, y = act
        my = m.teams[self.team]
        if my.hand[slot] != cid:                         # the hand moved on while it was thinking
            if cid not in my.hand:
                return
            slot = my.hand.index(cid)
        wx, wy = self.to_world(x, y)
        if CARDS[cid]["kind"] != "spell":                 # troops and buildings land on a tile centre, like a person's
            wx, wy = math.floor(wx) + 0.5, math.floor(wy) + 0.5

        def q(v):
            return int(round(v * 4)) / 4.0
        wx, wy = q(wx), q(wy)                              # checked exactly as it will be sent
        if m.can_play(self.team, slot, cid, wx, wy):
            wx, wy = self._fix(m, slot, cid, wx, wy)
            if wx is None:
                return
            wx, wy = q(wx), q(wy)
            if m.can_play(self.team, slot, cid, wx, wy):
                return
        m.push_input((m.tick + 1, self.team, "p", slot, cid, int(round(wx * 4)), int(round(wy * 4))))
        self.pending = m.surge_cost(self.team, cid)
        self.pending_tick = m.tick
        self.plays.append((m.tick, cid))
        why = getattr(self, "last_why", None)
        self.log.append((m.tick, cid, round(wx, 1), round(wy, 1), why[0] if why else ("?",)))
        del self.log[:-8]

    def debug_lines(self, m) -> list:
        """14.0.2: what the bot sees and why it played what it played (the admin autoplay overlay)."""
        my = m.teams[self.team]
        out = ["skill %.2f  ·  %s  ·  think %d t  ·  react %d t" % (self.s, self.arch, int(self.think_every), int(self.react)),
               "rubium %.1f  ·  their rubium ~%.1f  ·  pending %.1f" % (my.rub / RUB, self.guess_enemy_rub(), self.pending)]
        try:
            th = self.threats(m)
            out.append("threat L %.1f (mine %.1f)  ·  R %.1f (mine %.1f)" % (th[0]["value"], th[0]["mine"], th[1]["value"], th[1]["mine"]))
        except Exception:  # noqa: BLE001
            pass
        if self.job is not None:
            out.append("thinking: comparing %d answers" % len(self.job.get("opts") or []))
        lw = self.last_why
        if lw:
            why, sc, top = lw
            out.append("last choice: %s%s" % (" ".join(str(w) for w in why), "  (score %.2f)" % sc if sc is not None else ""))
            if top:
                out.append("options: " + "  ".join("%s %.2f" % (c, v) for v, c in top))
        for t, cid, x, y, why in reversed(self.log[-5:]):
            out.append("%5.1fs  %s @ %.1f,%.1f  [%s]" % (t / TPS, cid, x, y, " ".join(str(w) for w in why)))
        return out

    def _fix(self, m, slot, cid, x, y):
        """Nudge an illegal spot to the nearest legal tile."""
        for rad in (0.5, 1.0, 1.5, 2.0, 3.0, 4.0):
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                nx, ny = x + dx * rad, y + dy * rad * (1 if self.team == 0 else -1)
                if not m.can_play(self.team, slot, cid, nx, ny):
                    return nx, ny
        return None, None

    # -- what to do
    def decide(self, m, rub: float):
        my = m.teams[self.team]
        hand = list(my.hand)
        r = self.rng
        s = self.s
        if r.random() < self.silly and rub >= 4:                       # a plain mistake, now and then
            slot = r.randrange(4)
            cid = hand[slot]
            if m.surge_cost(self.team, cid) <= rub:
                return slot, cid, r.uniform(1, 17), r.uniform(18, 30)
        threats = self.threats(m)
        if r.random() < self.p_naive:
            return self.naive(m, hand, rub, threats)
        late = m.tick >= 2400
        best = None
        cands = []
        # 1) defence
        for lane in (0, 1):
            th = threats[lane]
            if th["value"] <= 0.01:
                continue
            need = th["value"] - th["mine"] * 0.85 - th["cover"]
            urgency = th["lead_y"]
            ready = urgency >= 13.0 - 2.5 * (1 - self.patience) or th["siege"]
            if s < 0.35:
                ready = ready or urgency >= 9
            if need <= 0.4 or not ready:
                continue
            if m.tick - self.last_def.get(lane, -999) < 6 and need < 3:
                continue
            for slot, cid in enumerate(hand):
                cost = m.surge_cost(self.team, cid)
                if cost > rub:
                    continue
                sc = self.counter_score(cid, th)
                if sc is None:
                    continue
                sc -= 0.18 * cost
                if "wincon" in CARDS[cid]["tags"] and CARDS[cid]["kind"] != "building":
                    sc -= 0.6 * (1 - th["urgent"])
                sc += min(3.0, need) * 0.3
                if th["urgent"]:
                    sc += 1.0
                pos = self.defend_spot(m, cid, th)
                if pos is None:
                    continue
                cands.append((sc + 1.0, slot, cid, pos, ("def", lane)))
        # 2) spells for value or to finish a tower
        for slot, cid in enumerate(hand):
            c = CARDS[cid]
            if c["kind"] != "spell" or "summon" in c["spec"] or "shower" in c["spec"]:
                continue
            cost = m.surge_cost(self.team, cid)
            if cost > rub:
                continue
            v, pos = self.spell_value(m, cid, late)
            if pos is None:
                continue
            if v >= self.spell_min * max(1, c["cost"]):
                cands.append((1.2 + (v - c["cost"]) * 0.5, slot, cid, pos, ("spell", None)))
        # 3) offence
        push = self.offence(m, hand, rub, threats, late)
        cands += push
        # 3b) a pump or a spawner at the back while nothing is happening
        calm = threats[0]["value"] + threats[1]["value"] < 1.0
        for slot, cid in enumerate(hand):
            sp = CARDS[cid]["spec"]
            if CARDS[cid]["kind"] == "building" and ("pump" in sp or "spawn" in sp) and calm:
                cost = m.surge_cost(self.team, cid)
                if rub >= cost + (2.0 if "pump" in sp else 1.0) and (rub >= 7 or "pump" in sp and en_rub_low(self)):
                    lane = self.weak_lane(m)
                    cands.append((0.7 + (0.4 if "pump" in sp and self.s > 0.5 else 0.0), slot, cid,
                                  (8.5 if lane == 0 else 9.5, 30.0 if "pump" in sp else 21.5), ("build", lane)))
        # 4) don't leak Rubium
        if rub >= 9.4 and r.random() < self.leak_guard and not cands:
            cheap = sorted(((m.surge_cost(self.team, c), i, c) for i, c in enumerate(hand)
                            if CARDS[c]["kind"] != "spell"), key=lambda q: q[0])
            if cheap:
                cost, slot, cid = cheap[0]
                lane = self.weak_lane(m)
                bx = BRIDGES[lane]
                if CARDS[cid]["kind"] == "building":
                    pos = (9.0 + (1 if lane else -1) * 0.5, 22.5)
                elif "wincon" in CARDS[cid]["tags"] and "tank" in CARDS[cid]["tags"]:
                    pos = (bx + (1 if lane else -1) * 0.5, 30.5)
                else:
                    pos = (bx + (2.0 if lane == 0 else -2.0), 28.5)
                cands.append((0.4, slot, cid, pos, ("cycle", lane)))
        if not cands:
            return None
        # choose: softmax over scores, colder for better bots
        cands.sort(key=lambda q: -q[0])
        fights = [c for c in cands if c[4][0] in ("def", "spell")]
        if fights and r.random() < self.look_p:
            return self._start_job(m, cands, fights)
        top = cands[:6]
        mx = top[0][0]
        ws = [math.exp((c[0] - mx) / max(0.02, self.temp)) for c in top]
        tot = sum(ws)
        pick = r.random() * tot
        acc = 0.0
        ch = top[0]
        for w, c in zip(ws, top):
            acc += w
            if pick <= acc:
                ch = c
                break
        sc, slot, cid, pos, why = ch
        self.last_why = (why, sc, [(round(t[0], 2), t[2]) for t in top[:3]])
        if sc < 0.15 and why[0] != "cycle":
            return None
        if self.hold and why[0] == "off":
            reserve = self.reserve_cost(hand, cid)
            if rub - m.surge_cost(self.team, cid) < reserve and not late and rub < 9.5:
                return None
        x, y = pos
        if why[0] == "def":
            self.last_def[why[1]] = m.tick
        if why[0] == "off":
            self.push_lane = why[1]
            self.push_tick = m.tick
        # human hands: a placement error, sometimes the wrong lane
        if CARDS[cid]["kind"] != "spell" or s < 0.7:
            x += gauss(r, self.sigma)
            y += gauss(r, self.sigma * 0.8)
        else:
            x += gauss(r, self.sigma * 0.5)
            y += gauss(r, self.sigma * 0.5)
        if r.random() < self.wrong_lane and CARDS[cid]["kind"] != "spell":
            x = W - x
        x = min(W - 0.5, max(0.5, x))
        y = min(H - 0.5, max(0.5, y))
        return slot, cid, x, y

    def naive(self, m, hand, rub, threats):
        """How a beginner plays: when it has 'enough' Rubium it plays a random card, at the bridge or behind a
        tower, or straight at whatever is attacking; spells go at whatever it sees."""
        r = self.rng
        if rub < self.impulse:
            return None
        self.impulse = r.uniform(3.0, 10.0)
        opts = [(i, c) for i, c in enumerate(hand) if m.surge_cost(self.team, c) <= rub]
        if not opts:
            return None
        slot, cid = r.choice(opts)
        c = CARDS[cid]
        lane = r.choice((0, 1))
        th = threats[0] if threats[0]["value"] >= threats[1]["value"] else threats[1]
        if c["kind"] == "spell":
            units = [e for e in m.ents if e.alive and e.team != self.team and e.kind != TOWER and self.visible(m, e)]
            if units and r.random() < 0.7:
                e = r.choice(units)
                return slot, cid, e.x + gauss(r, 1.0), self.fy(e.y) + gauss(r, 1.0)
            tw = self.target_tower(m, lane)
            if tw is None:
                return None
            if "summon" in c["spec"] or "shower" in c["spec"] or r.random() < 0.5:
                return slot, cid, tw.x + gauss(r, 1.5), self.fy(tw.y) + gauss(r, 1.5)
            return None
        if th["lead"] is not None and th["lead_y"] > 16 and r.random() < 0.6:
            e = th["lead"]
            return slot, cid, min(17.5, max(0.5, e.x + gauss(r, 2.0))), min(31.0, max(17.6, self.fy(e.y) + gauss(r, 2.0)))
        bx = BRIDGES[lane]
        if r.random() < 0.55:
            return slot, cid, bx + gauss(r, 1.2), 18.0 + abs(gauss(r, 1.5))
        return slot, cid, bx + gauss(r, 1.5), 27.5 + gauss(r, 1.5)

    # -- imagining the fight (the better bots)
    def _start_job(self, m, cands, fights):
        """Compare the best few answers (and doing nothing) by running a private copy of the board a few seconds
        ahead. The work is spread over the next ticks, like a person taking a moment to think."""
        opts = []
        seen = set()
        for c in fights[:self.look_k]:
            sc, slot, cid, pos, why = c
            key = (cid, round(pos[0]), round(pos[1]))
            if key in seen:
                continue
            seen.add(key)
            opts.append((slot, cid, pos, why))
            if CARDS[cid]["kind"] != "spell" and len(opts) < self.look_k + 2 and self.s > 0.6:
                x, y = pos                                   # the same card a bit further back
                opts.append((slot, cid, (x, min(30.5, y + 2.5)), why))
        offs = [c for c in cands if c[4][0] not in ("def", "spell")]
        self.job = dict(base=m.fork(), opts=opts, res=[], i=-1, best_off=offs[0] if offs else None,
                        snap=self._snap(m), started=m.tick)
        return "job"

    def _snap(self, m):
        return {e.id: (e.hp + e.shield) for e in m.ents if e.alive}

    def _work(self, m):
        j = self.job
        n = 99 if self.budget <= 0 else self.budget
        while n > 0 and j["i"] < len(j["opts"]):
            n -= 1
            if j["i"] < 0:
                j["res"].append(self._rollout(j, None))
            else:
                j["res"].append(self._rollout(j, j["opts"][j["i"]]))
            j["i"] += 1
        if j["i"] < len(j["opts"]):
            return None
        base = j["res"][0]
        best, bi = base + 0.35, -1                        # an answer must beat waiting by a margin
        for i, v in enumerate(j["res"][1:]):
            if v > best:
                best, bi = v, i
        if bi < 0:
            if j["best_off"] is not None and j["best_off"][0] > 0.5:
                sc, slot, cid, pos, why = j["best_off"]
                return self._finish(m, slot, cid, pos, why)
            return "wait"
        slot, cid, pos, why = j["opts"][bi]
        return self._finish(m, slot, cid, pos, why)

    def _finish(self, m, slot, cid, pos, why):
        my = m.teams[self.team]
        if cid not in my.hand or m.surge_cost(self.team, cid) * RUB > my.rub:
            return "wait"
        x, y = pos
        sig = self.sigma * (0.5 if CARDS[cid]["kind"] == "spell" else 1.0)
        x = min(W - 0.5, max(0.5, x + gauss(self.rng, sig)))
        y = min(H - 0.5, max(0.5, y + gauss(self.rng, sig * 0.8)))
        if why[0] == "def":
            self.last_def[why[1]] = m.tick
        if why[0] == "off":
            self.push_lane, self.push_tick = why[1], m.tick
        self.last_why = (why, None, [])
        return my.hand.index(cid), cid, x, y

    def _rollout(self, j, opt) -> float:
        f = j["base"].fork()
        first_new = f.next_id
        cost = 0
        if opt is not None:
            slot, cid, (x, y), _why = opt
            wx, wy = self.to_world(x, y)
            if f.can_play(self.team, slot, cid, wx, wy):
                return -99.0
            f.push_input((f.tick, self.team, "p", slot, cid, int(round(wx * 4)), int(round(wy * 4))))
            cost = CARDS[cid]["cost"]
        f.run_to(f.tick + self.look_h)
        snap = j["snap"]
        score = 0.0
        alive = {e.id: e for e in f.ents if e.alive}
        for e in j["base"].ents:
            if not e.alive:
                continue
            h0 = snap.get(e.id)
            if h0 is None:
                continue
            now = alive.get(e.id)
            h1 = (now.hp + now.shield) if now is not None else 0.0
            if e.kind == TOWER:
                d = (h0 - h1) / 250.0 + (4.0 if now is None else 0.0)
            else:
                d = body_cost(e.uid) * max(0.0, min(1.0, (h0 - h1) / max(1.0, e.hpmax)))
            score += d if e.team != self.team else -d
        for e in f.ents:                                      # what the new units lost
            if e.id >= first_new and e.team == self.team and e.kind != TOWER:
                score -= body_cost(e.uid) * max(0.0, min(1.0, 1.0 - (e.hp + e.shield) / max(1.0, e.hpmax + e.shield)))
        for e in j["base"].ents:
            if not e.alive and False:
                pass
        dead_new = sum(1 for e in f.ents if e.id >= first_new and e.team == self.team and not e.alive)
        score -= 0.12 * cost + 0.0 * dead_new
        if f.over:
            score += 30.0 if f.winner == self.team else -30.0
        return score

    # -- reading the board
    def threats(self, m):
        out = {}
        for lane in (0, 1):
            out[lane] = dict(value=0.0, mine=0.0, cover=0.0, units=[], lead=None, lead_y=-99.0, air=0.0,
                             ground=0.0, swarm=0, tank=0.0, bld=0.0, urgent=0.0, siege=False, cx=0.0, cy=0.0)
        for e in m.ents:
            if not e.alive or e.kind == TOWER:
                continue
            if e.team == self.team:
                fy = self.fy(e.y)
                if e.kind == TROOP and fy > 14.0:
                    lane = 0 if e.x < 9 else 1
                    out[lane]["mine"] += body_cost(e.uid) * (e.hp / e.hpmax)
                continue
            if not self.visible(m, e):
                continue
            fy = self.fy(e.y)
            siege = e.kind == BUILDING and e.spec.get("rng", 0) >= 9
            if fy < 10.5 and not siege and not (e.fly and fy > 8):
                continue
            if e.kind == BUILDING and not siege:
                continue
            lane = 0 if e.x < 9 else 1
            th = out[lane]
            v = body_cost(e.uid) * (e.hp + e.shield) / max(1.0, e.hpmax)
            th["value"] += v
            th["units"].append(e)
            th["cx"] += e.x * v
            th["cy"] += fy * v
            if e.fly:
                th["air"] += v
            else:
                th["ground"] += v
            if e.hpmax < 400 * e.mult:
                th["swarm"] += 1
            if e.hpmax > 2000 * e.mult:
                th["tank"] += v
            if e.tgt == 4:
                th["bld"] += v
            if siege:
                th["siege"] = True
            if fy > th["lead_y"]:
                th["lead_y"], th["lead"] = fy, e
        my = m.teams[self.team]
        for lane in (0, 1):
            th = out[lane]
            if th["value"] > 0:
                th["cx"] /= th["value"]
                th["cy"] /= th["value"]
            for tw in my.towers:
                if tw.alive and tw.uid == "princess" and tw.lane == lane:
                    th["cover"] = 1.6 * tw.hp / tw.hpmax
            if th["lead_y"] > 19.5:
                th["urgent"] = 1.0
            elif th["lead_y"] > 16.5:
                th["urgent"] = 0.5
        return out

    def weak_lane(self, m) -> int:
        en = m.teams[1 - self.team]
        hp = {0: 0.0, 1: 0.0}
        for tw in en.towers:
            if tw.uid == "princess":
                hp[tw.lane] = tw.hp / tw.hpmax if tw.alive else -1.0
        if self.A["lane"] == "split":
            return self.lane_pref if self.rng.random() < 0.5 else 1 - self.lane_pref
        if hp[0] < 0 or hp[1] < 0:
            return 0 if hp[0] < 0 else 1                  # through the hole to the king... or the other side
        if abs(hp[0] - hp[1]) < 0.08:
            return self.lane_pref
        return 0 if hp[0] < hp[1] else 1

    # -- how well a card answers a threat
    def counter_score(self, cid: str, th) -> float:
        c = CARDS[cid]
        sp = c["spec"]
        kind = c["kind"]
        if kind == "spell":
            if "summon" in sp or "shower" in sp:
                return None
            n_in = 0
            v_in = 0.0
            rad = float(sp.get("rad", 2.0))
            for u in th["units"]:
                if (u.x - th["cx"]) ** 2 + (self.fy(u.y) - th["cy"]) ** 2 <= (rad + 0.5) ** 2:
                    hp = u.hp + u.shield
                    dmg = float(sp.get("dmg", 0)) + float(sp.get("dot", (0, 0))[0]) * float(sp.get("dot", (0, 0))[1])
                    kill = min(1.0, dmg * u.mult / max(1.0, hp))
                    v_in += body_cost(u.uid) * kill
                    n_in += 1
            if "freeze" in sp or "pull" in sp or "roll" in sp or "stun" in sp:
                v_in += 0.5 * n_in
            return v_in - c["cost"] * 0.5 if v_in > 0 else None
        if MATRIX and cid in MATRIX:
            row = MATRIX[cid]
            tot, wsum = 0.0, 0.0
            for u in th["units"]:
                k = TOKEN_PARENT.get(u.uid, u.uid)
                v = body_cost(u.uid)
                tot += row.get(k, 0.0) * v
                wsum += v
            mval = tot / wsum if wsum else 0.0
        else:
            mval = 0.0
        # rules that always hold
        tg = sp.get("tgt", "g")
        if kind != "building" or "spawn" in sp or sp.get("dmg", 0) > 0 or "ramp" in sp:
            pass
        else:
            return None                                 # a pump does not defend
        hit_air = tg in ("ga", "a")
        hit = th["ground"] * (1.0 if tg != "a" else 0.0) + th["air"] * (1.0 if hit_air else 0.0)
        if tg == "b":
            hit = th["value"] * 0.25                     # only tanks the hits
        if th["value"] > 0 and hit / th["value"] < 0.35:
            return None
        dps = float(sp.get("dmg", 0)) * int(sp.get("n", 1)) / max(0.3, float(sp.get("hit", 1.0)))
        if "ramp" in sp:
            dps = float(sp["ramp"][2]) / 0.4 * 0.6
        hp = float(sp.get("hp", 0)) * int(sp.get("n", 1)) + float(sp.get("shield", 0)) * int(sp.get("n", 1))
        h = 0.0
        h += min(2.5, dps / 180.0) * (hit / max(0.5, th["value"]))
        h += min(2.0, hp / 1500.0) * 0.6
        if th["swarm"] >= 3 and float(sp.get("spl", 0)) > 0:
            h += 1.6
        if th["swarm"] >= 3 and float(sp.get("spl", 0)) == 0 and int(sp.get("n", 1)) == 1 and hp < 1200:
            h -= 1.0
        if th["tank"] > 0 and (dps > 350 or "ramp" in sp or int(sp.get("n", 1)) >= 3):
            h += 1.3
        if th["bld"] > 0 and kind == "building":
            h += 1.2                                    # pulls the tower-hunters
        if th["air"] > th["ground"] and not hit_air:
            return None
        if kind == "building" and th["bld"] <= 0 and th["swarm"] < 2 and "ramp" not in sp:
            h -= 0.4
        return h + mval * 0.9

    def defend_spot(self, m, cid: str, th):
        c = CARDS[cid]
        sp = c["spec"]
        lead = th["lead"]
        if lead is None:
            return None
        lx, ly = lead.x, self.fy(lead.y)
        lane = 0 if lx < 9 else 1
        tx = 3.5 if lane == 0 else 14.5
        kind = c["kind"]
        if kind == "spell":
            # aim where the group will be when it lands
            lead_t = 0.6 if float(sp.get("travel", 0)) > 0 else 0.1
            v = lead.spd * TPS * lead_t if lead.spd else 0.0
            return th["cx"], min(31.0, th["cy"] + v * 0.8)
        if kind == "building":
            if th["bld"] > 0 or th["tank"] > 0:
                return (8.5 if lane == 0 else 9.5), 22.5      # the centre: pulls them into both towers and the king
            return (tx + (2.5 if lane == 0 else -2.5)), 22.5
        ranged = float(sp.get("rng", 1.0)) >= 3.5
        swarm = int(sp.get("n", 1)) >= 3
        if lead.tgt == 4 and not ranged:                    # tower-hunters ignore troops: hit it from behind
            return lx, max(18.0, ly)
        if ranged:
            # behind the tower, out of reach
            return (tx + (1.5 if lane == 0 else -1.5)), 28.0 if ly < 22 else 29.5
        if swarm and th["tank"] > 0 and float(lead.spec.get("spl", 0)) == 0:
            return lx, max(18.0, min(30.0, ly + 1.0))       # surround the big one
        if ly < 17.5:                                       # still on the bridge: meet it as it lands
            return lx, 19.5
        return lx, min(30.5, ly + 2.0)                      # just in front of it

    def spell_value(self, m, cid: str, late: bool):
        c = CARDS[cid]
        sp = c["spec"]
        rad = float(sp.get("rad", 2.0))
        dmg = float(sp.get("dmg", 0)) + (float(sp["dot"][0]) * float(sp["dot"][1]) if "dot" in sp else 0.0)
        tp = float(sp.get("tower_pct", 0.3))
        best_v, best_p = 0.0, None
        en = m.teams[1 - self.team]
        towers = [tw for tw in en.towers if tw.alive]
        mult = 1.0
        # clusters: around each visible enemy
        units = [e for e in m.ents if e.alive and e.team != self.team and e.kind != TOWER and self.visible(m, e)]
        if sp.get("roll"):
            for e in units:
                if e.fly:
                    continue
                v = 0.0
                for o in units:
                    if not o.fly and abs(o.x - e.x) < 1.8 and self.fy(e.y) - 0.5 <= self.fy(o.y) <= self.fy(e.y) + 10:
                        v += body_cost(o.uid) * min(1.0, dmg * e.mult / max(1.0, o.hp + o.shield))
                if v > best_v:
                    best_v, best_p = v, (e.x, min(30.0, self.fy(e.y) + 0.8))
            return best_v, best_p
        for e in units:
            cx, cy = e.x, self.fy(e.y)
            v = 0.0
            for o in units:
                if sp.get("ground_only") and o.fly:
                    continue
                if (o.x - cx) ** 2 + (self.fy(o.y) - cy) ** 2 <= (rad + 0.3) ** 2:
                    mult = o.mult
                    k = min(1.0, dmg * mult / max(1.0, o.hp + o.shield))
                    v += body_cost(o.uid) * (k if k >= 0.999 else k * 0.6)
                    if "freeze" in sp:
                        v += 0.6
            if "freeze" in sp or "stun" in sp or "pull" in sp:
                mates = sum(1 for o in m.ents if o.alive and o.team == self.team and o.kind == TROOP
                            and (o.x - cx) ** 2 + (self.fy(o.y) - cy) ** 2 <= (rad + 2.0) ** 2)
                v += 0.9 * mates                         # it lets our own troops hit freely
            tw_v = 0.0
            for tw in towers:
                if (tw.x - cx) ** 2 + (self.fy(tw.y) - cy) ** 2 <= (rad + tw.r * 0.5) ** 2:
                    tw_v += dmg * tp * mult / 300.0
                    if tw.hp <= dmg * tp * mult:
                        tw_v += 6.0
            v += tw_v
            if v > best_v:
                best_v, best_p = v, (cx, cy)
        # tower chip and finishing blows
        for tw in towers:
            if sp.get("summon") or sp.get("shower") or sp.get("pull"):
                continue
            td = dmg * tp * mult
            if td <= 0:
                continue
            v = td / 260.0
            if tw.hp <= td:
                v += 8.0                                       # it finishes the tower
            elif late and m.teams[0].crowns == m.teams[1].crowns and m.time_left() < 25:
                v += 2.5
            if v > best_v:
                best_v, best_p = v, (tw.x, self.fy(tw.y))
        return best_v, best_p

    # -- attacking
    def offence(self, m, hand, rub, threats, late):
        out = []
        s = self.s
        en_rub = self.guess_enemy_rub() if s > 0.2 else 5.0
        lane = self.weak_lane(m)
        if self.A["lane"] == "split" and self.push_lane is not None and m.tick - self.push_tick < 160:
            lane = 1 - self.push_lane
        bx = BRIDGES[lane]
        ally = [e for e in m.ents if e.alive and e.team == self.team and e.kind == TROOP]
        ahead = [e for e in ally if self.fy(e.y) < 20.5]                # ours, on the way to their side
        push_val = sum(body_cost(e.uid) * e.hp / e.hpmax for e in ahead)
        tank = None
        for e in ally:
            if e.big and e.tgt == 4 and self.fy(e.y) > 15:
                tank = e
        my_threat = max(threats[0]["value"] - threats[0]["mine"], threats[1]["value"] - threats[1]["mine"])
        want = self.push_rub - (2.0 if late else 0.0) - self.tilt * 2.0 - (1.5 if en_rub < 3.5 and s > 0.4 else 0.0)
        for slot, cid in enumerate(hand):
            c = CARDS[cid]
            cost = m.surge_cost(self.team, cid)
            if cost > rub:
                continue
            tags = c["tags"]
            sp = c["spec"]
            sc = None
            pos = None
            if "wincon" in tags:
                if my_threat > 3.5 and not late:
                    continue
                if rub < min(9.8, want + cost * 0.4) and not (push_val > 3 and rub >= cost + 1):
                    continue
                sc = 1.0 + self.aggro + (0.8 if push_val > 3 else 0.0) + (0.6 if en_rub < 4 and self.track else 0.0)
                if self.track:
                    # their best answer is out of their cycle: go
                    sc += 0.3 * sum(1 for e_c in self.enemy_cards if not self.enemy_has(e_c))
                if c["kind"] == "spell":
                    if "summon" in sp:                       # throw it on the tower
                        tw = self.target_tower(m, lane)
                        if tw is None:
                            continue
                        pos = (tw.x + (1.2 if lane == 0 else -1.2), self.fy(tw.y) + 1.5)
                    elif "shower" in sp:
                        tw = self.target_tower(m, lane)
                        if tw is None:
                            continue
                        pos = (tw.x, self.fy(tw.y) + 1.0)
                        sc += 0.4 if rub >= 7 else -0.4
                elif sp.get("burrow"):
                    tw = self.target_tower(m, lane)
                    if tw is None:
                        continue
                    pos = (tw.x + (1.3 if tw.x < 9 else -1.3), self.fy(tw.y) + 0.4)
                elif c["kind"] == "building":                # siege at the bridge
                    pos = (bx + (0.5 if lane == 0 else -0.5), 17.5 + (0.5 if self.rng.random() < 0.5 else 1.5))
                    sc += 0.2
                elif "tank" in tags or float(sp.get("spd", 1.0)) <= 0.8:
                    pos = (bx + (1.0 if lane == 0 else -1.0), 30.5)   # at the back: builds a push
                    if late:
                        pos = (bx, 21.5)
                else:
                    pos = (bx, 17.5)                               # fast: straight at the bridge
                    if self.pocket and lane in m.pockets(self.team):
                        pos = (bx, 13.5)                            # in the hole their tower left
            elif tank is not None and c["kind"] == "troop" and self.fy(tank.y) < 26 and "wincon" not in tags:
                # support behind the tank
                rngd = float(sp.get("rng", 1.0))
                if rngd >= 3.5 or "splash" in tags or "antiair" in tags:
                    sc = 0.9 + self.aggro * 0.5
                    pos = (tank.x, min(30.0, self.fy(tank.y) + 2.0))
            elif push_val > 3.0 and c["kind"] == "troop" and "wincon" not in tags and rub >= cost + 2 and s > 0.35:
                lead = min(ahead, key=lambda e: self.fy(e.y)) if ahead else None
                if lead is not None and 15 < self.fy(lead.y) < 20:
                    sc = 0.6 + self.aggro * 0.4
                    pos = (lead.x, min(30.0, self.fy(lead.y) + 1.5))
            if sc is not None and pos is not None:
                if self.rng.random() < self.overcommit and rub >= 8:
                    sc += 0.5
                out.append((sc, slot, cid, pos, ("off", lane)))
        return out

    def target_tower(self, m, lane: int):
        en = m.teams[1 - self.team]
        for tw in en.towers:
            if tw.alive and tw.uid == "princess" and tw.lane == lane:
                return tw
        for tw in en.towers:
            if tw.alive and tw.uid == "king":
                return tw
        return None

    def reserve_cost(self, hand, playing: str) -> float:
        """Keep enough for an answer to their win condition while it is in their cycle."""
        if not self.track:
            return 0.0
        theirs = [c for c in self.enemy_cards if "wincon" in CARDS[c]["tags"] and self.enemy_has(c)]
        if not theirs:
            return 0.0
        answers = [CARDS[c]["cost"] for c in hand if c != playing and CARDS[c]["kind"] != "spell"]
        return min(answers) if answers else 0.0

    def _ability(self, m) -> bool:
        e = m.ability_ready(self.team)
        if e is None:
            return False
        name = e.spec["ability"][0]
        if self.rng.random() > 0.25 + 0.6 * self.s:
            return False
        near = [o for o in m.ents if o.alive and o.team != self.team and o.kind != TOWER
                and (o.x - e.x) ** 2 + (o.y - e.y) ** 2 < 9.0]
        if name == "prism":
            return len(near) >= 2 or e.hp < e.hpmax * 0.55
        if name == "cloak":
            return e.attacking and (e.hp < e.hpmax * 0.8 or (e.target is not None and e.target.kind == TOWER))
        if name == "overcharge":
            mates = [o for o in m.ents if o.alive and o.team == self.team and o.kind == TROOP
                     and (o.x - e.x) ** 2 + (o.y - e.y) ** 2 < 16.0]
            return len(mates) >= 3 and any(o.attacking for o in mates)
        if name == "phase":
            return e.target is not None and e.target.alive and e.target.hp > e.dmg * 2
        return False


def bot_levels(deck, trophies: int, skill: float, cap: int, rng: random.Random, mine: dict = None, king_me: int = None):
    """15.2.2: the bot's own card levels, never a copy of the player's. They come from the arena's cap, where the player
    sits in the arena, the bot's skill (a stronger bot has built its cards up more), a 'budget' of its own (some bots
    are richer than others) and its deck (Common cards are levelled most, then Rare; Epic, Legendary and Mythic cards
    and the 5-cost heavies are levelled least, as they cost the most copies). `mine` is accepted but unused.
    Returns (levels, king level)."""
    frac = (max(0, int(trophies)) % 500) / 500.0
    budget = rng.gauss(0.0, 0.45)                           # this bot's own luck with chests
    base = cap - 1.5 + 1.0 * frac + 1.6 * (skill - skill_of(trophies)) + 0.8 * (skill - 0.5) + budget
    rar_off = {"C": 0.45, "R": 0.15, "E": -0.25, "L": -0.6, "M": -0.8}
    lv = {}
    for c in deck:
        r = CARDS[c]["rar"]
        v = base + rar_off.get(r, 0.0) - (0.2 if CARDS[c]["cost"] >= 5 else 0.0) + rng.uniform(-0.5, 0.5)
        lv[c] = max(1, min(cap, max(int(round(v)), min(cap, START_LEVEL[r]))))
    king = max(1, min(cap, int(round(base + 0.3 + rng.uniform(-0.3, 0.3)))))
    return lv, king


# ---------------------------------------------------------------------------- picking a bot for a match
def pick_bot(trophies: int, pool, memory=(), seed: int = None, skill: float = None):
    """The archetype, deck, name and skill of the next bot, different from the recent ones (memory: a list of
    (archetype, sorted deck tuple, opener) the player met lately)."""
    rng = random.Random(seed)
    s = skill_of(trophies) if skill is None else skill
    recent = list(memory)[-10:]
    last6 = [r[0] for r in recent[-6:]]
    last_arch = recent[-1][0] if recent else None
    archs = [a for a in ARCHETYPES if a != last_arch and last6.count(a) < 2]
    usable = []
    for a in archs:
        wins = [c for c in ARCHETYPES[a]["win"] if c in pool]
        if wins:
            usable.append(a)
    if not usable:
        usable = [a for a in ARCHETYPES if any(c in pool for c in ARCHETYPES[a]["win"])] or ["beatdown"]
    arch = rng.choice(usable)
    avoid = {tuple(r[1]) for r in recent}
    deck = build_deck(pool, arch, rng, s, avoid=avoid)
    from .names import bot_name
    name = bot_name(random.Random(rng.randrange(1 << 30) ^ random.getrandbits(30)))   # 15.2.9: First Second, new every battle
    return dict(arch=arch, deck=deck, skill=s, name=name, seed=rng.randrange(1 << 30))
