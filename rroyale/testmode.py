"""Admin test mode for Ruben Royale: a sandbox with cheats and test buttons where NOTHING is saved.

While it is on, every Ruben Royale server call (rb_rr_*) is answered here, on a private copy of the player's state:
no trophies, chests, cards, quests, history, replays, live battles or stats reach the server. The Ruben Royale
settings kept on this PC (tutorial done, guide, book pages read...) are put back exactly as they were when it ends.
Other Rubenium calls go to the server as usual (Ruben Royale never makes one that writes).
"""
from __future__ import annotations

import copy
import time
import random
import uuid

from PyQt6.QtCore import QTimer

from . import econ
from .cards import ARENAS, CARDS, CARD_IDS, START_LEVEL, cards_unlocked

R = None


def bind(mod) -> None:
    global R
    R = mod


def _cfg_dict(ctx) -> dict:
    """Rubenium's settings as a plain dict (its Config object keeps them in .d)."""
    d = getattr(ctx.cfg, "d", None)
    return d if isinstance(d, dict) else ctx.cfg


def active(ctx) -> bool:
    return getattr(ctx, "rr_test", None) is not None


def enter(ctx) -> None:
    if not getattr(ctx.econ, "admin", False) or active(ctx):
        return
    from .screens import Battle
    q = getattr(ctx, "rr_queue", None)
    if q is not None and not getattr(q, "alive", False):
        ctx.rr_queue = q = None                          # 15.2.1: a finished queue no longer blocks test mode
    if Battle.busy(ctx) or q is not None:
        ctx.toast("Finish the battle you are in first", "warn")
        return
    ctx.rr_test = TestMode(ctx)
    if not getattr(R, "ADMIN_HIDE", False):
        ctx.toast("Ruben Royale test mode: a copy of your account. Admin > Dev > Ruben Royale > Revert all changes undoes it", "warn")


def leave(ctx) -> None:
    tm = getattr(ctx, "rr_test", None)
    if tm is None:
        return
    from .screens import Battle
    b = Battle.cur
    if b is not None:                                   # a test battle never reaches the real server
        b.sent = True
        b.mid = None
        b.close()
        Battle.cur = None
    tm.restore()
    ctx.rr_test = None
    ctx.toast("Test mode off: everything is back to normal", "ok")
    from . import hub
    hub.load(ctx)


class TestMode:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.real_call = ctx.econ.call
        d = _cfg_dict(ctx)
        self.cfg_keys = [k for k in list(d.keys()) if str(k).startswith("rr_")] + ["tutorials"]
        self.cfg_saved = {k: copy.deepcopy(d.get(k)) for k in self.cfg_keys if k in d}
        self.cfg_absent = {k for k in self.cfg_keys if k not in d}
        self.real_state = copy.deepcopy(getattr(ctx, "rr", None))
        self.saved_attrs = {k: getattr(ctx, k, None) for k in ("rr_book_page", "rr_tab", "rr_card")}
        base = copy.deepcopy(self.real_state) if isinstance(self.real_state, dict) else None
        if not base:
            from .selftest_data import sample_state
            base = sample_state()
        base["tut"] = True
        base.setdefault("cards", {})
        base.setdefault("chests", [])
        self.st = base
        self.next_win_delta = None
        self.matches = {}
        ctx.econ.call = self.call
        ctx.rr = self.st
        ctx.rr_t0 = time.monotonic()
        if hasattr(R, "QApplication"):
            try:
                R.QApplication.instance().aboutToQuit.connect(self.restore)      # closing Rubenium mid-test: same
            except Exception:  # noqa: BLE001
                pass

    # ---------------------------------------------------------------- putting everything back
    def restore(self) -> None:
        ctx = self.ctx
        if ctx.econ.call == self.call:
            ctx.econ.call = self.real_call
        d = _cfg_dict(ctx)
        for k in self.cfg_keys:
            if k in self.cfg_absent:
                d.pop(k, None)
            elif k in self.cfg_saved:
                d[k] = copy.deepcopy(self.cfg_saved[k])
        for k in [k for k in list(d.keys()) if str(k).startswith("rr_") and k not in self.cfg_keys]:
            d.pop(k, None)                                       # settings first made during the test
        try:
            ctx.cfg.save()
        except Exception:  # noqa: BLE001
            pass
        for k, v in self.saved_attrs.items():
            setattr(ctx, k, v)
        ctx.rr = self.real_state
        ctx.rr_t0 = time.monotonic()

    def revert(self) -> None:
        """15.2.2: undo every change made in test mode (cards, gold, trophies, chests, settings): back to the real account."""
        ctx = self.ctx
        d = _cfg_dict(ctx)
        for k in self.cfg_keys:
            if k in self.cfg_absent:
                d.pop(k, None)
            elif k in self.cfg_saved:
                d[k] = copy.deepcopy(self.cfg_saved[k])
        base = copy.deepcopy(self.real_state) if isinstance(self.real_state, dict) and self.real_state else None
        if not base:
            from .selftest_data import sample_state
            base = sample_state()
        base["tut"] = True
        base.setdefault("cards", {})
        base.setdefault("chests", [])
        self.st.clear()
        self.st.update(base)
        self.next_win_delta = None
        self.matches = {}
        ctx.rr = self.st
        ctx.rr_t0 = time.monotonic()
        self.state()

    # ---------------------------------------------------------------- the sandbox server
    def call(self, fn, args=None, done=None, once=False, hold=False, **_kw) -> None:
        if not str(fn).startswith("rb_rr_"):
            return self.real_call(fn, args, done, once=once, hold=hold)
        try:
            ok, ans = True, self.handle(str(fn), dict(args or {}))
        except ValueError as e:
            ok, ans = False, str(e)
        if done is not None:
            QTimer.singleShot(60, lambda: done(ok, ans))

    def state(self) -> dict:
        st = self.st
        st["arena"] = max(1, min(10, int(st.get("trophies") or 0) // 500 + 1))
        return st

    def handle(self, fn: str, a: dict):
        st = self.st
        if fn == "rb_rr_seen":
            for c in a.get("cids") or []:
                if c in st["cards"]:
                    st["cards"][c]["new"] = False
            return self.state()
        if fn in ("rb_rr_me", "rb_rr_set"):
            if fn == "rb_rr_set" and a.get("what") == "skin":
                st["skin"] = int(a.get("val") or 0)
            return self.state()
        if fn == "rb_rr_deck_save":
            decks = list(st.get("decks") or [[]] * 5)
            decks[int(a.get("slot") or 0)] = list(a.get("cards") or [])
            st["decks"] = decks
            if a.get("sel"):
                st["deck_sel"] = int(a.get("slot") or 0)
            return self.state()
        if fn == "rb_rr_start":
            t = int(st.get("trophies") or 0)
            placed = st["placed"] = 3                          # 15.0: no placement battles (like the server)
            kind = "practice" if a.get("kind") == "practice" else "ranked"
            cap = ARENAS[min(9, t // 500)]["cap"]
            lo = min(9, t // 500) * 500
            hi = 5000 if lo >= 4500 else lo + 499
            bt = min(hi, int(a.get("bt_want") or t)) if kind == "practice" else max(lo, min(hi, t + random.randint(-60, 60)))
            deck = list((st.get("decks") or [[]])[int(st.get("deck_sel") or 0)])
            lv = {c: min(cap, int((st["cards"].get(c) or {}).get("l") or 1)) for c in deck}
            mid = "test-" + uuid.uuid4().hex[:8]
            self.matches[mid] = dict(kind=kind, bt=bt, t=t)
            king = min(cap, int(st.get("king") or 1))
            return {"id": mid, "kind": kind, "seed": random.randrange(1, 2_000_000_000), "cap": cap, "deck": deck, "levels": lv,
                    "king": king, "bot_t": bt, "bot_mem": [], "arena": max(1, min(10, (bt if kind == "practice" else t) // 500 + 1)),
                    "trophies": t, "placed": placed}
        if fn == "rb_rr_finish":
            g = self.matches.pop(str(a.get("mid")), None) or dict(kind="ranked", bt=int(st.get("trophies") or 0))
            res = a.get("res") or {}
            w = int(res.get("winner", 1))
            won = w == 0
            crowns = int(res.get("c_me") or 0)
            t = int(st.get("trophies") or 0)
            out = {"kind": g["kind"], "opp": g["bt"], "won": won, "draw": w == 2}
            if g["kind"] == "practice":
                out["delta"] = 0
                return out
            if g["kind"] == "placement":
                st["placed"] = int(st.get("placed") or 0) + 1
                st["place_w"] = int(st.get("place_w") or 0) + (1 if won else 0)
                d = 0
                if st["placed"] >= 3:
                    d = econ.PLACE_START[min(3, st["place_w"])] - t
            else:
                d = econ.trophy_change(t, g["bt"], 1.0 if won else (0.5 if w == 2 else 0.0), crowns)
                if won and self.next_win_delta:
                    d, self.next_win_delta = self.next_win_delta, None
            nt = max(0, min(5000, t + d))
            st["trophies"] = nt
            st["best"] = max(int(st.get("best") or 0), nt)
            st["wins" if won else "losses"] = int(st.get("wins" if won else "losses") or 0) + 1
            out.update(delta=d, trophies=nt, arena=max(1, min(10, nt // 500 + 1)), placed=st.get("placed"),
                       place_w=st.get("place_w"))
            if won:
                out["chest"] = self._add_chest("silver" if random.random() < 0.7 else "golden")
            return out
        if fn in ("rb_rr_leave", "rb_rr_live_push", "rb_rr_pvp_report"):
            return {"ok": True}
        if fn == "rb_rr_queue":
            return {"window": 150}                          # never "no queue": a test battle must not cancel itself
        if fn == "rb_rr_chest_unlock":
            for c in st["chests"]:
                if c.get("id") == a.get("cid_"):
                    c["left"] = 3600
            return self.state()
        if fn == "rb_rr_chest_open":
            ch = next((c for c in st["chests"] if c.get("id") == a.get("cid_")), None)
            if ch is None:
                raise ValueError("rb_bad_choice")
            st["chests"] = [c for c in st["chests"] if c is not ch]
            return {"got": self._roll(ch.get("kind", "silver")), "keys": 0, "state": self.state()}
        if fn == "rb_rr_bonus":
            return {"got": self._roll("free" if a.get("which") == "free" else "crown"), "state": self.state()}
        if fn == "rb_rr_upgrade":
            cid = str(a.get("card"))
            c = st["cards"].get(cid)
            if c is None:
                raise ValueError("rb_bad_choice")
            nxt = econ.next_upgrade(cid, int(c["l"]))
            if nxt is None:
                raise ValueError("rb_rr_max")
            need, gold, xp = nxt
            if int(c.get("c") or 0) < need:
                raise ValueError("rb_rr_copies")
            if int(st.get("gold") or 0) < gold:
                raise ValueError("rb_rr_gold")
            c["c"] = int(c["c"]) - need
            c["l"] = int(c["l"]) + 1
            st["gold"] = int(st["gold"]) - gold
            st["king_xp"] = int(st.get("king_xp") or 0) + xp
            st["king"] = econ.king_level(st["king_xp"])
            return {"lvl": c["l"], "xp": xp, "state": self.state()}
        if fn == "rb_rr_wild":
            cid, n = str(a.get("card")), int(a.get("n") or 0)
            r = CARDS[cid]["rar"]
            have = int((st.get("wild") or {}).get(r) or 0)
            if n <= 0 or have < n or cid not in st["cards"]:
                raise ValueError("rb_not_enough")
            st["wild"][r] = have - n
            st["cards"][cid]["c"] = int(st["cards"][cid]["c"]) + n
            return self.state()
        if fn in ("rb_rr_quest_claim", "rb_rr_road_claim", "rb_rr_season_claim"):
            if fn == "rb_rr_road_claim":
                st["road"] = list(st.get("road") or []) + [int(a.get("t") or 0)]
            elif fn == "rb_rr_season_claim":
                st["season_claimed"] = list(st.get("season_claimed") or []) + [int(a.get("tier") or 0)]
            else:
                i = int(a.get("i") or 0)
                if i == -1:
                    st["week_claimed"] = True
                elif 0 <= i < len(st.get("quests") or []):
                    st["quests"][i]["claimed"] = True
            st["gold"] = int(st.get("gold") or 0) + 150
            return {"got": {"gold": 150}, "state": self.state()}
        if fn == "rb_rr_shop":
            from .selftest_data import sample_lists
            return sample_lists()[3]
        if fn == "rb_rr_shop_buy":
            bought = list(st.get("shop_bought") or [])
            slot = int(a.get("slot") or 0)
            if slot in bought:
                raise ValueError("rb_already_claimed")
            from .selftest_data import sample_lists
            offers = sample_lists()[3]
            if not 0 <= slot < len(offers) or offers[slot].get("none"):
                raise ValueError("rb_bad_choice")
            o = offers[slot]
            price = int(o.get("price") or 0)
            if o.get("cur") == "gold":
                if int(st.get("gold") or 0) < price:
                    raise ValueError("rb_rr_gold")
                st["gold"] = int(st.get("gold") or 0) - price
            elif o.get("cur") == "keys":
                if int(st.get("keys") or 0) < price:
                    raise ValueError("rb_need_keys")
                st["keys"] = int(st.get("keys") or 0) - price
            st["shop_bought"] = bought + [slot]
            if o.get("cid"):
                cards = st.setdefault("cards", {})
                if o["cid"] in cards:
                    cards[o["cid"]]["c"] = int(cards[o["cid"]].get("c") or 0) + int(o["n"])
                got = {"cards": [{"cid": o["cid"], "n": int(o["n"])}]}
            elif o.get("chest"):
                got = {"chest": self._roll(o["chest"])}
            else:
                st["gold"] = int(st.get("gold") or 0) + int(o.get("gold") or 0)
                got = {"gold": int(o.get("gold") or 0)}
            return {"got": got, "state": self.state()}
        if fn in ("rb_rr_history", "rb_rr_live_list", "rb_rr_top", "rb_rr_profile"):
            from .selftest_data import sample_lists
            hist, top, live, _shop = sample_lists()
            return {"rb_rr_history": hist, "rb_rr_live_list": live, "rb_rr_top": top,
                    "rb_rr_profile": {"name": a.get("name") or "Test", "none": True}}[fn]
        if fn in ("rb_rr_replay", "rb_rr_watch"):
            raise ValueError("Replays and live battles are off in test mode")
        return {}

    # ---------------------------------------------------------------- helpers and the cheats
    def _add_chest(self, kind: str):
        used = {c.get("slot") for c in self.st["chests"]}
        free = [s for s in range(econ.SLOTS) if s not in used]
        if not free:
            return None
        ch = {"id": "t" + uuid.uuid4().hex[:6], "kind": kind, "arena": self.state()["arena"], "slot": free[0], "left": None}
        self.st["chests"].append(ch)
        return {"kind": kind, "slot": free[0]}

    def _roll(self, kind: str) -> dict:
        st = self.st
        arena = self.state()["arena"]
        pool = [c for c in cards_unlocked(arena)]
        n_stacks = {"free": 2, "crown": 3, "silver": 3, "golden": 4, "magic": 6, "frost": 5, "royal": 5, "mythic": 6}.get(kind, 3)
        cards = []
        for cid in random.sample(pool, min(n_stacks, len(pool))):
            r = CARDS[cid]["rar"]
            n = {"C": 12, "R": 5, "E": 2, "L": 1, "M": 1}[r]
            new = cid not in st["cards"]
            c = st["cards"].setdefault(cid, {"l": START_LEVEL[r], "c": 0, "new": True})
            c["c"] = int(c["c"]) + n
            cards.append({"cid": cid, "n": n, "rar": r, "new": new})
        gold = econ.chest_gold(kind, arena) if kind in econ.CHESTS else 50
        st["gold"] = int(st.get("gold") or 0) + gold
        return {"kind": kind, "gold": gold, "cards": cards}

    def set_trophies(self, t: int) -> None:
        st = self.st
        st["trophies"] = max(0, min(5000, int(t)))
        st["best"] = max(int(st.get("best") or 0), st["trophies"])
        st["placed"] = 3
        self.state()

    def unlock_all(self) -> None:
        cap = ARENAS[min(9, int(self.st.get("trophies") or 0) // 500)]["cap"]
        for cid in CARD_IDS:
            r = CARDS[cid]["rar"]
            c = self.st["cards"].setdefault(cid, {"l": START_LEVEL[r], "c": 0, "new": False})
            c["l"] = max(int(c["l"]), min(12, max(cap, START_LEVEL[r])))
            c["c"] = max(int(c.get("c") or 0), 50)

    def starter(self) -> None:
        from .selftest_data import sample_state
        fresh = sample_state()
        keep = {k: self.st.get(k) for k in ("name", "keys", "coins")}
        self.st.clear()
        self.st.update(fresh)
        self.st.update({k: v for k, v in keep.items() if v is not None})
        self.st.update(trophies=0, best=0, placed=3, place_w=0, tut=True, chests=[], road=[], gold=100)
        starter = [c for c in CARD_IDS if CARDS[c]["arena"] == 1]
        self.st["cards"] = {c: {"l": START_LEVEL[CARDS[c]["rar"]], "c": 0, "new": False} for c in starter}
        self.st["decks"] = [list(starter[:8])] * 5

    def riches(self) -> None:
        self.st["gold"] = int(self.st.get("gold") or 0) + 100000
        self.st["wild"] = {r: int((self.st.get("wild") or {}).get(r) or 0) + 50 for r in ("C", "R", "E", "L", "M")}

    def fill_chests(self) -> None:
        self.st["chests"] = []
        for kind in ("silver", "golden", "magic", "mythic"):
            ch = self._add_chest(kind)
            for c in self.st["chests"]:
                if ch and c.get("slot") == ch["slot"]:
                    c["left"] = 0

    def fresh_player(self) -> None:
        """Back to a brand-new player: tutorial not done, no placement, tutorial and guide not seen on this PC."""
        self.starter()
        self.st["tut"] = False
        for k in ("tutorials",):
            d = dict(self.ctx.cfg.get(k) or {})
            d.pop("royale", None)
            self.ctx.cfg[k] = d
        self.ctx.cfg["rr_guide_n"] = 0
        self.ctx.cfg["rr_book_seen"] = [0]

