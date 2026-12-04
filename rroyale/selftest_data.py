"""Sample data for the offline self-test and the screenshots (no server needed)."""
from __future__ import annotations

from .cards import CARDS, CARD_IDS, START_LEVEL


def sample_state() -> dict:
    cards = {}
    for i, c in enumerate(CARD_IDS):
        if CARDS[c]["arena"] <= 6:
            lv = START_LEVEL[CARDS[c]["rar"]] + (2 if CARDS[c]["rar"] == "C" else 0)
            cards[c] = {"l": lv, "c": (i * 7) % 30, "new": i % 9 == 0}
    deck = ["vault_giant", "coin_archers", "spark_arrows", "pocket_bomber", "gilded_brute", "frost_moths", "coin_cannon", "ember_orb"]
    return {"trophies": 2730, "best": 2810, "arena": 6, "placed": 3, "place_w": 2, "king_xp": 1500, "king": 7, "gold": 4210,
            "decks": [deck] * 5, "deck_sel": 0, "wins": 64, "losses": 51, "draws": 2, "three": 9, "towers": 131,
            "pity": {"E": 3, "L": 41, "M": 0}, "free_in": 0, "crowns_n": 7, "crown_in": 0, "road": [100, 200, 250, 300],
            "quests": [{"k": "win", "n": 3, "got": 2, "claimed": False}, {"k": "play", "n": 40, "got": 40, "claimed": False},
                       {"k": "three", "n": 1, "got": 1, "claimed": True}],
            "week_wins": 12, "week_claimed": False, "shop_day": "2026-12-04", "shop_seed": 1, "shop_bought": [8],
            "wild": {"C": 2, "R": 1, "E": 0, "L": 0}, "season": "2026-12", "season_crowns": 74, "season_claimed": [1, 2, 3],
            "bot_mem": [], "played": {}, "tut": False, "skin": 0, "chest_seq": 12, "keys": 14, "coins": 52000, "name": "Ruben",
            "cards": cards,
            "chests": [{"id": "a", "kind": "golden", "arena": 6, "slot": 0, "left": 0},
                       {"id": "b", "kind": "silver", "arena": 6, "slot": 1, "left": 4200},
                       {"id": "c", "kind": "magic", "arena": 6, "slot": 3, "left": None}],
            "open": None, "queue": None}


def sample_lists():
    deck = ["vault_giant", "coin_archers", "spark_arrows", "pocket_bomber", "gilded_brute", "frost_moths", "coin_cannon", "ember_orb"]
    other = ["sled_courier", "ribbon_imps", "static_snap", "whirl_maiden", "toy_chest", "frost_wisp", "ember_orb", "spear_sprites"]
    hist = [{"id": "x%d" % i, "kind": "ranked", "at": "2026-12-04T09:%02d" % i, "me": 1, "opp": n, "bot": i % 2 == 0,
             "won": i % 3 != 0, "c_me": 1 + i % 3, "c_op": i % 2, "delta": 28 if i % 3 else -31, "t_me": 2700, "t_op": 2750,
             "deck_me": deck, "deck_op": other, "replay": True}
            for i, n in enumerate(["Coinsworth", "Lena", "Vault Viv", "Max"])]
    top = {"rows": [{"name": n, "trophies": t, "best": t, "arena": t // 500 + 1, "wins": 100, "deck": deck, "me": n == "Ruben"}
                    for n, t in (("Lena", 4620), ("Max", 4105), ("Ruben", 2730), ("Juju", 1980))],
           "my_rank": 3, "season": [{"name": "Lena", "crowns": 140}, {"name": "Ruben", "crowns": 74}]}
    live = [{"id": "l1", "kind": "pvp", "n1": "Lena", "n2": "Max", "t1": 4620, "t2": 4105, "arena": 10, "tick": 1200,
             "watchers": 3, "friend": True}]
    shop = [{"chest": "royal", "price": 5, "cur": "keys"}, {"none": True},
            {"cid": "frost_drakeling", "n": 2, "price": 2000, "cur": "gold"}, {"cid": "winter_case", "n": 1, "price": 1000, "cur": "gold"},
            {"cid": "sled_courier", "n": 5, "price": 500, "cur": "gold"}, {"cid": "crystal_sharpshooter", "n": 3, "price": 300, "cur": "gold"},
            {"cid": "coin_archers", "n": 20, "price": 200, "cur": "gold"}, {"cid": "pocket_bomber", "n": 10, "price": 100, "cur": "gold"},
            {"gold": 120, "price": 0, "cur": "free"}]
    return hist, top, live, shop


def sample_view(screens):
    """A battle screen with two bots, run 25 seconds in."""
    from . import bots as B, view
    from .cards import cards_unlocked
    pool = cards_unlocked(6)
    a = B.pick_bot(0, pool, seed=5, skill=0.7)
    b = B.pick_bot(0, pool, seed=6, skill=0.7)
    b0 = B.Bot(0, 0.7, a["deck"], 1, a["arch"])
    b1 = B.Bot(1, 0.7, b["deck"], 2, b["arch"])
    v = view.RoyaleView(dict(mode="bot", seed=9, decks=[a["deck"], b["deck"]], me=0, arena=6, names=("Ruben", b["name"]),
                             trophies=(2730, 2750), cap=8, king_lvls=(8, 8), bot=b1))
    v.resize(1280, 800)
    v.countdown = 0
    v.timer.stop()
    for _ in range(500):
        b0.update(v.m)
        v._step()
    return v


def fake_server(ctx):
    """Answers the few calls a battle makes, like the server would (for the offline self-test)."""

    def call(fn, args, done=None, once=False, hold=False):
        st = ctx.rr
        deck = st["decks"][0]
        ans = {}
        if fn == "rb_rr_start":
            ans = {"id": "m-test", "kind": "ranked", "seed": 4242, "cap": 8, "deck": deck, "levels": {c: 8 for c in deck}, "king": 8,
                   "bot_t": 2700, "bot_mem": [{"arch": "beatdown", "deck": [], "op": ""}], "arena": 6, "trophies": 2730, "placed": 3}
        elif fn == "rb_rr_finish":
            ans = {"delta": 27, "trophies": 2757, "arena": 6, "chest": {"kind": "golden", "slot": 2}, "opp": 2700, "kind": "ranked",
                   "won": True}
        elif fn == "rb_rr_me":
            ans = st
        if done is not None:
            done(True, ans)
    return call


def sample_replay() -> dict:
    """A short match recorded by two bots, as rb_rr_replay would send it."""
    import json
    from . import bots as B
    from .cards import cards_unlocked
    from .sim import Match
    pool = cards_unlocked(5)
    a = B.pick_bot(0, pool, seed=11, skill=0.6)
    b = B.pick_bot(0, pool, seed=12, skill=0.6)
    m = Match(77, [a["deck"], b["deck"]], cap=7, events=False)
    b0, b1 = B.Bot(0, 0.6, a["deck"], 1, a["arch"]), B.Bot(1, 0.6, b["deck"], 2, b["arch"])
    while m.tick < 900:
        b0.update(m)
        b1.update(m)
        m.step()
    return {"id": "r-test", "kind": "ranked", "seed": 77, "cap": 7, "deck1": a["deck"], "deck2": b["deck"], "lv1": {}, "lv2": {},
            "king1": 9, "king2": 9, "arena": 5, "state": "done", "log": json.dumps(m.log), "tick": m.tick, "t1": 2200, "t2": 2240,
            "n1": "Ruben", "n2": b["name"], "live": False, "watchers": 0}
