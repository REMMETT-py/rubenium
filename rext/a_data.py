
# ======================================================================================================================
# 11.13: R-EXTRACTION. Climb the mountain, loot, get out or lose everything.
#   One very long procedural map (5 biomes stacked from the plains at the bottom to the blizzard summit at the top),
#   a plane drop on the biome you pick, cold as the skill check, bots that have to spot you before they shoot,
#   buildings you walk into (the outside fades away), fishing, campfires, tokens, and R-Dollars that the server owns.
# ======================================================================================================================
import math as _rxm  # noqa: E402
import random as _rxr  # noqa: E402
from PyQt6.QtGui import QImage, QPixmap, QPolygonF, QTransform  # noqa: E402,F811

RX_WALK = 4.0                    # m/s. A biome is 90 s of walking straight up, the width 45 s from side to side.
RX_SPRINT = 5.5
RX_CROUCH = 2.2
RX_W = 180.0                     # metres
RX_BH = 360.0                    # one biome, metres
RX_NB = 5
RX_H = RX_BH * RX_NB             # 1800 m
RX_CELL = 2.0                    # terrain cell
RX_GW, RX_GH = int(RX_W / RX_CELL), int(RX_H / RX_CELL)
RX_DAY = 420.0                   # 7 min of day
RX_NIGHT = 180.0                 # 3 min of night
RX_MIN_RUN = 180.0               # extraction never opens before 3 min
RX_MAX_RUN = 1260.0              # 21 min: by then the storm covers the whole mountain
RX_STORM_START = 360.0           # 6 min: the storm forms on the peak...
RX_STORM_END = 1200.0            # ...and has rolled down to the very bottom at 20 min
RX_STORM_SPEED = RX_BH * 5 / (RX_STORM_END - RX_STORM_START)
RX_EVAC = 900.0                  # from 15 min every pad stays open
# what your loadout must be worth (shop prices) to drop into each biome: no free runs into the danger zones
RX_MIN_KIT = [0, 300, 1200, 2800, 5500]
RX_HOT = 3                       # hotbar slots
RX_INV = 12                      # 4 rows of 3
RX_MAX_TOKENS = 2

# terrain kinds
T_GRASS, T_PATH, T_CROP, T_WATER, T_MUD, T_PINE, T_ROCK, T_SNOW, T_ICE, T_DEEP, T_CLIFF, T_FLOOR = range(12)
# how much each ground slows you with bare feet (boots take some or all of it away)
RX_SLOW = {T_WATER: 0.58, T_MUD: 0.68, T_DEEP: 0.6, T_SNOW: 0.88, T_CROP: 0.92}
RX_FIRM = (T_GRASS, T_PATH, T_FLOOR, T_PINE, T_ROCK)

RX_BIOMES = [
    {"key": "plains", "name": "Plains", "danger": 1, "cold": 0.0, "col": "#6FBF5A",
     "about": "Open grass and gentle hills. Few bots, small loot, no cold.",
     "dangers": ["Open ground: little cover", "Light rain now and then"], "bots": 6, "loot": 1.0, "houses": 6},
    {"key": "farm", "name": "Farmlands", "danger": 2, "cold": 0.05, "col": "#C9B04A",
     "about": "Crops to hide in, flooded fields and streams that slow you and soak you.",
     "dangers": ["Mud everywhere: mud or rubber boots", "Water slows you and makes you wet (wet = colder)",
                 "Bots hide in the crops too", "Rain"], "bots": 8,
     "loot": 1.7, "houses": 8},
    {"key": "hills", "name": "Misty Foothills", "danger": 3, "cold": 0.35, "col": "#5E8F7A",
     "about": "Pine forest, rocky paths and fog that cuts how far anyone sees.",
     "dangers": ["Fog: short sight for you and for bots", "Cold starts here", "Better armed bots"], "bots": 8,
     "loot": 2.8, "houses": 6},
    {"key": "ridge", "name": "Frozen Ridge", "danger": 4, "cold": 0.75, "col": "#9FC3D9",
     "about": "Snow, rocks, icy patches you slide on, and old mountain cabins.",
     "dangers": ["Real cold: dress warm or freeze", "Ice: you slide without crampons", "Snow: snow boots",
                 "Well armed bots"], "bots": 9,
     "loot": 4.4, "houses": 6},
    {"key": "summit", "name": "Blizzard Summit", "danger": 5, "cold": 1.3, "col": "#E8F1FA",
     "about": "Snowstorms, deep snow and fortified radar stations with the best loot.",
     "dangers": ["Blizzards: almost no sight and freezing cold", "Deep snow: snow or expedition boots",
                 "The storm starts here at 6:00", "The best armed bots", "Radar vaults"], "bots": 9, "loot": 7.0, "houses": 5},
]

# rarity: the same five tiers as the rest of Rubenium (Common, Rare, Epic, Legendary, Mythic)
RX_TIERS = ["standard", "rare", "special", "epic", "exotic"]


def rx_tier_col(tier: str) -> QColor:
    return QColor(RARITY_COLOURS.get(tier, "#9AA4AD"))


def rx_tier_name(tier: str) -> str:
    return tr(RARITY_NAMES.get(tier, "Common"))


# --- the catalogue. price = shop price in R$ (0 = not sold), sell = what the shop pays, lvl = lowest biome it drops in
# kinds: gun, heal, shield, warm, ammo, body, head, cloak, rod, wood, cash, valuable, fish, token, tool, light, throw, mod
RX_ITEMS: dict = {}


def _it(key, name, kind, tier, price, sell, lvl=0, stack=1, **kw):
    RX_ITEMS[key] = dict(key=key, name=name, kind=kind, tier=tier, price=price, sell=sell, lvl=lvl, stack=stack, **kw)


# guns: dmg per pellet, rpm, mag, spread (deg), recoil (deg per shot), range (m), reload (s), pellets, spd (move mult)
_it("p9", "P-9 Pistol", "gun", "standard", 150, 60, 0, dmg=18, rpm=360, mag=12, spread=3.2, recoil=3.5, range=28,
    reload=1.3, pellets=1, spd=1.0, auto=False)
_it("scout", "Scout SMG", "gun", "rare", 650, 260, 0, dmg=13, rpm=780, mag=30, spread=5.0, recoil=1.9, range=24,
    reload=1.7, pellets=1, spd=1.0, auto=True)
_it("breacher", "Breacher Shotgun", "gun", "rare", 900, 360, 1, dmg=11, rpm=75, mag=6, spread=9.0, recoil=8.0, range=13,
    reload=2.6, pellets=8, spd=0.98, auto=False)
_it("ranger", "Ranger Rifle", "gun", "special", 1700, 680, 1, dmg=24, rpm=560, mag=30, spread=2.0, recoil=2.6, range=42,
    reload=2.1, pellets=1, spd=0.98, auto=True)
_it("longbow", "Longbow Marksman", "gun", "epic", 3300, 1300, 2, dmg=64, rpm=110, mag=8, spread=0.6, recoil=9.0,
    range=72, reload=2.5, pellets=1, spd=0.96, auto=False)
_it("warden", "Warden LMG", "gun", "exotic", 6800, 2700, 3, dmg=22, rpm=640, mag=80, spread=3.8, recoil=2.2, range=44,
    reload=5.2, pellets=1, spd=0.88, auto=True)
_it("ammo", "Ammo", "ammo", "standard", 2, 1, 0, stack=150)
# 11.13: tools. Without a map you have no map and no minimap: you go by the compass, the sun and your ears.
_it("tmap", "Trail Map", "tool", "rare", 350, 110, 0, use_desc="Map (M) and minimap while it is in your bags")
_it("torch", "Torch", "light", "standard", 140, 45, 0, cone=62, reach=20.0,
    use_desc="Hold it and press F: a wide beam. Bots see the beam too")
# grenades: thrown with a left click towards the crosshair, 2 s fuse, stopped by walls
_it("frag", "Frag Grenade", "throw", "special", 380, 120, 1, stack=3, dmg=90, radius=6.5, throw=20.0, fuse=2.0)
# weapon attachments: drag one onto a gun (backpack or loadout), drag it off to remove it.
# Main guns take 2, small guns (pistol, SMG) take 1. Never two of the same kind on one gun.
_it("m_light", "Weapon Light", "mod", "rare", 380, 120, 0, cone=48, reach=26.0,
    use_desc="A beam along the barrel (F). Bots see it too")
_it("m_laser", "Laser Sight", "mod", "rare", 560, 180, 1, recoil=0.85, spread=0.9,
    use_desc="A laser to your crosshair: recoil -15%, hip spread -10%")
_it("m_mag", "Extended Mag", "mod", "special", 900, 300, 1, mag=1.5, reload=1.1,
    use_desc="Magazine +50%, reload 10% slower")
_it("m_supp", "Suppressor", "mod", "special", 1150, 380, 2, quiet=0.45, dmg=0.92,
    use_desc="Heard less than half as far away, damage -8%")
_it("rod", "Fishing Rod", "rod", "standard", 120, 45, 0)
# healing and shields: amount, time to use (s)
_it("bandage", "Bandage", "heal", "standard", 45, 15, 0, stack=5, amount=20, use=2.5)
_it("medkit", "Medkit", "heal", "rare", 170, 60, 0, stack=3, amount=55, use=4.5)
_it("trauma", "Trauma Kit", "heal", "special", 450, 160, 2, stack=2, amount=100, use=6.0)
_it("cell", "Shield Cell", "shield", "rare", 180, 60, 0, stack=4, amount=25, use=2.5)
_it("shieldpack", "Shield Pack", "shield", "special", 480, 170, 1, stack=2, amount=60, use=5.0)
_it("warmers", "Hand Warmers", "warm", "standard", 60, 20, 0, stack=4, amount=15, use=1.5, slow=60)
_it("tea", "Hot Tea Flask", "warm", "rare", 160, 55, 1, stack=3, amount=40, use=3.0)
_it("wood", "Firewood", "wood", "standard", 0, 8, 0, stack=6)
_it("cash", "R-Dollars", "cash", "standard", 0, 1, 0, stack=5000)
# body armour: prot = share of damage taken off, ins = insulation, spd = move multiplier. Protection or warmth: rarely both.
for k, n, t, pr, se, prot, ins, spd, lvl in [
        ("vest_f", "Field Vest", "standard", 220, 80, 15, 4, 1.0, 0),
        ("sweater", "Wool Sweater", "standard", 160, 55, 0, 22, 1.0, 0),
        ("vest_k", "Kevlar Vest", "rare", 750, 280, 28, 4, 0.98, 0),
        ("fleece", "Fleece Jacket", "rare", 520, 190, 8, 36, 1.0, 0),
        ("hunter", "Hunter Coat", "rare", 680, 250, 15, 26, 0.99, 1),
        ("carrier", "Plate Carrier", "special", 1850, 700, 40, 0, 0.95, 1),
        ("parka", "Down Parka", "special", 1550, 590, 10, 62, 0.97, 1),
        ("alpine", "Alpine Shell", "special", 2100, 800, 24, 42, 0.97, 2),
        ("jugger", "Juggernaut Plate", "epic", 4300, 1650, 52, 0, 0.90, 2),
        ("expedition", "Expedition Suit", "epic", 3900, 1500, 14, 86, 0.94, 3),
        ("arctic", "Arctic Combat Suit", "epic", 5300, 2050, 34, 56, 0.93, 3),
        ("exo", "Summit Exo", "exotic", 9800, 3800, 42, 72, 0.92, 4)]:
    _it(k, n, "body", t, pr, se, lvl, prot=prot, ins=ins, spd=spd)
for k, n, t, pr, se, prot, ins, sight, lvl in [
        ("beanie", "Beanie", "standard", 60, 20, 0, 8, 0, 0),
        ("helmet", "Combat Helmet", "rare", 420, 150, 12, 0, 0, 0),
        ("furhat", "Fur Hat", "rare", 360, 130, 0, 18, 0, 1),
        ("goggles", "Storm Goggles", "special", 950, 360, 0, 10, 25, 2),
        ("insul_helm", "Insulated Helmet", "special", 1250, 470, 10, 15, 0, 2),
        ("summit_hood", "Summit Hood", "epic", 2600, 1000, 8, 26, 15, 3)]:
    _it(k, n, "head", t, pr, se, lvl, prot=prot, ins=ins, sight=sight)
# cloaks: hide = how much less visible you are on matching ground. They do nothing anywhere else.
_it("crop_suit", "Crop Costume", "cloak", "rare", 520, 190, 1, hide=0.65, on=[T_CROP], ins=0)
_it("ghillie", "Ghillie Wrap", "cloak", "rare", 540, 200, 0, hide=0.5, on=[T_GRASS, T_PINE], ins=0)
_it("snow_cloak", "Snow Cloak", "cloak", "special", 1150, 430, 3, hide=0.45, on=[T_SNOW, T_DEEP, T_ICE], ins=6)
# boots: each ground has its boot. mud / snow / ice / water = share of that ground's penalty they remove (ice: grip),
# firm = speed on firm ground (grass, paths, rock, floors), dry = how much less you get soaked
for k, n, t, pr, se, mud, snow, ice, water, firm, ins, dry, lvl in [
        ("sneakers", "Trail Sneakers", "standard", 90, 30, 0.0, 0.0, 0.0, 0.0, 1.05, 0, 0.0, 0),
        ("rubber", "Rubber Boots", "standard", 130, 45, 0.5, 0.1, 0.0, 0.35, 0.97, 2, 0.5, 0),
        ("hiking", "Hiking Boots", "rare", 480, 170, 0.35, 0.3, 0.15, 0.1, 1.04, 6, 0.2, 0),
        ("mudboots", "Mud Boots", "rare", 520, 190, 1.0, 0.15, 0.0, 0.6, 0.97, 4, 0.8, 1),
        ("snowboots", "Snow Boots", "special", 1350, 500, 0.3, 0.85, 0.3, 0.2, 0.95, 12, 0.5, 2),
        ("crampons", "Crampons", "special", 1450, 540, 0.2, 0.5, 1.0, 0.0, 0.94, 6, 0.2, 2),
        ("expboots", "Expedition Boots", "epic", 3100, 1180, 0.6, 1.0, 0.8, 0.4, 0.97, 18, 0.7, 3),
        ("treads", "Summit Treads", "exotic", 6600, 2550, 0.9, 1.0, 1.0, 0.7, 1.0, 22, 0.9, 4)]:
    _it(k, n, "feet", t, pr, se, lvl, mud=mud, snow=snow, ice=ice, water=water, firm=firm, ins=ins, dry=dry)
# valuables (sell only) and fish
for k, n, t, se, lvl in [("scrap", "Scrap Metal", "standard", 18, 0), ("wire", "Copper Wire", "standard", 35, 0),
                         ("watch", "Old Watch", "rare", 90, 1), ("lens", "Camera Lens", "rare", 140, 1),
                         ("ring", "Gold Ring", "special", 320, 2), ("map", "Survey Map", "special", 420, 2),
                         ("chip", "Radar Chip", "epic", 900, 3), ("idol", "Frozen Idol", "epic", 1300, 3),
                         ("relic", "Rubenium Relic", "exotic", 2600, 4)]:
    _it(k, n, "valuable", t, 0, se, lvl, stack=5)
for k, n, t, se, lvl in [("minnow", "Minnow", "standard", 12, 0), ("perch", "Perch", "standard", 26, 0),
                         ("trout", "Trout", "rare", 60, 1), ("salmon", "Salmon", "special", 140, 2),
                         ("char", "Arctic Char", "epic", 320, 3)]:
    _it(k, n, "fish", t, 0, se, lvl, stack=5)

# tokens (jetons): bought in the shop, one raid each, at most 2 per raid. Small effects at Common, bigger at Mythic,
# never anything that wins a fight on its own.
RX_TOKENS = [
    ("tk_steady", "Steady Hands", "standard", "Recoil -8%", {"recoil": 0.92}),
    ("tk_step", "Light Step", "standard", "Move speed +3%", {"speed": 1.03}),
    ("tk_socks", "Thick Socks", "standard", "Cold drain -8%", {"cold": 0.92}),
    ("tk_loot", "Quick Hands", "standard", "Search time -12%", {"search": 0.88}),
    ("tk_lungs", "Deep Breath", "standard", "Stamina +10%", {"stamina": 1.10}),
    ("tk_mule", "Pack Mule", "rare", "Stacks hold 50% more", {"stack": 1.5}),
    ("tk_medic", "Field Medic", "rare", "Healing items +20%", {"heal": 1.2}),
    ("tk_eye", "Low Profile", "rare", "Bots spot you 12% slower", {"spot": 0.88}),
    ("tk_blood", "Warm Blood", "rare", "Max warmth +15", {"warm_max": 15}),
    ("tk_reload", "Trigger Discipline", "rare", "Reload 15% faster", {"reload": 0.85}),
    ("tk_ghost", "Ghost", "special", "Bots spot you 20% slower in cover", {"cover": 0.8}),
    ("tk_skin", "Iron Skin", "special", "Damage taken -8%", {"armor": 0.92}),
    ("tk_fire", "Firestarter", "special", "Campfires light free and burn 60 s", {"fire": 1}),
    ("tk_lucky", "Lucky Find", "special", "Rare loot chance +10%", {"luck": 1.10}),
    ("tk_angler", "Angler", "special", "Fish bite twice as fast", {"fish": 0.5}),
    ("tk_adren", "Adrenal Reserve", "epic", "Once: heal 40 when below 25 health", {"adren": 1}),
    ("tk_thermal", "Thermal Core", "epic", "Cold drain -25%", {"cold": 0.75}),
    ("tk_sense", "Treasure Sense", "epic", "Containers within 25 m show on the map", {"sense": 25}),
    ("tk_sharp", "Sharpshooter", "epic", "Spread -20%, recoil -15%", {"spread": 0.8, "recoil": 0.85}),
    ("tk_second", "Second Wind", "exotic", "Once: a killing hit leaves you on 1 health", {"second": 1}),
    ("tk_fortune", "Fortune's Favour", "exotic", "Sell value of this raid's haul +15%", {"fortune": 1.15}),
]
RX_SMALL_GUNS = ("p9", "scout")


def rx_mod_slots(key: str) -> int:
    return 1 if key in RX_SMALL_GUNS else 2


def rx_mods(st) -> list:
    """The attachments on a gun stack [key, 1, ammo, [mods]]."""
    if st and len(st) > 3 and isinstance(st[3], list):
        return st[3]
    return []


def rx_can_mod(st, mod: str) -> bool:
    if not st or rx_item(st[0])["kind"] != "gun" or rx_item(mod)["kind"] != "mod":
        return False
    m = rx_mods(st)
    return mod not in m and len(m) < rx_mod_slots(st[0])


def rx_attach(st, mod: str) -> bool:
    if not rx_can_mod(st, mod):
        return False
    while len(st) < 3:
        st.append(rx_item(st[0]).get("mag", 0) if len(st) == 2 else 0)
    if len(st) < 4 or not isinstance(st[3], list):
        st[3:] = [[]]
    st[3].append(mod)
    return True


def rx_mag(st) -> int:
    it = rx_item(st[0])
    m = it.get("mag", 0)
    if "m_mag" in rx_mods(st):
        m = int(round(m * 1.5))
    return m


def rx_gun_fx(st, field: str, default=1.0) -> float:
    v = default
    for m in rx_mods(st):
        x = rx_item(m).get(field)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            v *= x
    return v


def rx_flat(stacks) -> list:
    """Stacks as the server counts them: a gun's attachments become stacks of their own."""
    out = []
    for s in stacks:
        if not s:
            continue
        out.append([s[0], int(s[1])])
        for m in rx_mods(s):
            out.append([m, 1])
    return out


RX_TOKEN_PRICE = {"standard": 300, "rare": 700, "special": 1500, "epic": 3200, "exotic": 6500}
for _k, _n, _t, _d, _fx in RX_TOKENS:
    _it(_k, _n, "token", _t, RX_TOKEN_PRICE[_t], 0, 99, desc=_d, fx=_fx)

# loot tables per biome: (item, weight, min, max). Rarer things only higher up (lvl in the catalogue).
RX_LOOT_COMMON = [("ammo", 30, 20, 60), ("bandage", 14, 1, 2), ("sneakers", 2, 1, 1), ("rubber", 2, 1, 1), ("cash", 22, 10, 40), ("scrap", 18, 1, 2),
                  ("wire", 12, 1, 1), ("wood", 10, 1, 2), ("warmers", 7, 1, 2), ("medkit", 5, 1, 1),
                  ("cell", 5, 1, 1), ("p9", 3, 1, 1), ("beanie", 3, 1, 1), ("vest_f", 2, 1, 1), ("sweater", 2, 1, 1),
                  ("rod", 1, 1, 1), ("torch", 3, 1, 1), ("tmap", 2, 1, 1), ("m_light", 1, 1, 1)]
RX_LOOT_EXTRA = [  # extra entries per biome index, added on top
    [],
    [("scout", 2, 1, 1), ("mudboots", 2, 1, 1), ("hiking", 1, 1, 1), ("watch", 6, 1, 1), ("lens", 4, 1, 1), ("tea", 4, 1, 1), ("breacher", 2, 1, 1), ("ranger", 1, 1, 1),
     ("fleece", 2, 1, 1), ("hunter", 2, 1, 1), ("crop_suit", 1, 1, 1),
     ("shieldpack", 1, 1, 1), ("frag", 2, 1, 1), ("m_laser", 1, 1, 1), ("m_mag", 1, 1, 1)],
    [("snowboots", 1, 1, 1), ("crampons", 1, 1, 1), ("ring", 5, 1, 1), ("map", 3, 1, 1), ("trauma", 3, 1, 1), ("ranger", 3, 1, 1), ("longbow", 1, 1, 1),
     ("parka", 2, 1, 1), ("alpine", 1, 1, 1), ("carrier", 1, 1, 1), ("goggles", 1, 1, 1), ("insul_helm", 1, 1, 1),
     ("watch", 4, 1, 1), ("tea", 4, 1, 2), ("frag", 3, 1, 2), ("m_supp", 1, 1, 1), ("m_mag", 1, 1, 1)],
    [("expboots", 1, 1, 1), ("chip", 4, 1, 1), ("idol", 3, 1, 1), ("ring", 5, 1, 1), ("longbow", 2, 1, 1), ("warden", 1, 1, 1),
     ("expedition", 1, 1, 1), ("arctic", 1, 1, 1), ("jugger", 1, 1, 1), ("summit_hood", 1, 1, 1),
     ("snow_cloak", 1, 1, 1), ("trauma", 4, 1, 1), ("tea", 6, 1, 2), ("cash", 10, 60, 160), ("frag", 3, 1, 2),
     ("m_supp", 1, 1, 1)],
    [("treads", 1, 1, 1), ("chip", 7, 1, 2), ("idol", 5, 1, 1), ("relic", 1, 1, 1), ("warden", 2, 1, 1), ("longbow", 3, 1, 1),
     ("exo", 1, 1, 1), ("arctic", 2, 1, 1), ("expedition", 2, 1, 1), ("summit_hood", 2, 1, 1), ("trauma", 5, 1, 1),
     ("shieldpack", 4, 1, 1), ("tea", 8, 1, 2), ("cash", 14, 120, 300)],
]
# the most a raid can bring home (value of what you gained), checked again by the server
RX_HAUL_CAP = [1500, 3000, 5000, 8000, 12000]


def rx_item(key: str) -> dict:
    return RX_ITEMS.get(key) or {"key": key, "name": key, "kind": "valuable", "tier": "standard", "price": 0,
                                 "sell": 0, "lvl": 0, "stack": 1}


def rx_value(stack) -> int:
    """What the shop pays for this stack ([key, count]), attachments included."""
    if not stack:
        return 0
    it = rx_item(stack[0])
    return int(it["sell"] * stack[1]) + sum(rx_item(m)["sell"] for m in rx_mods(stack))


def rx_roll_loot(rnd, biome: int, n: int, luck: float = 1.0) -> list:
    table = [t for t in RX_LOOT_COMMON if rx_item(t[0])["lvl"] <= biome]
    for b in range(1, biome + 1):
        table += [t for t in RX_LOOT_EXTRA[b] if t[0] in RX_ITEMS and t[1] > 0]
    out = []
    for _ in range(n):
        tot = 0.0
        ws = []
        for key, w, lo, hi in table:
            tier = RX_TIERS.index(rx_item(key)["tier"])
            w = w * (luck if tier >= 2 else 1.0)
            ws.append(w)
            tot += w
        x = rnd.random() * tot
        for (key, w, lo, hi), ww in zip(table, ws):
            x -= ww
            if x <= 0:
                cnt = rnd.randint(lo, hi)
                if key == "cash":
                    cnt = int(cnt * (1 + 0.6 * biome))
                out.append([key, cnt])
                break
    return out


def rx_fmt_time(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}"


def rx_boot_lines(it: dict) -> list:
    """What a pair of boots does, in words."""
    out = []
    for f, nm in (("mud", "mud"), ("snow", "snow"), ("ice", "ice"), ("water", "water")):
        v = it.get(f, 0)
        if v >= 0.95:
            out.append(tr("No slow-down in {g}").format(g=tr(nm)) if f != "ice" else tr("Full grip on ice"))
        elif v > 0:
            out.append(tr("{g}: {p}% less slow-down").format(g=tr(nm).capitalize(), p=int(v * 100)) if f != "ice" else
                       tr("Ice: {p}% better grip").format(p=int(v * 100)))
    fm = it.get("firm", 1.0)
    if fm != 1.0:
        out.append(tr("Firm ground: speed ×{s}").format(s=f"{fm:.2f}"))
    if it.get("ins"):
        out.append(tr("Insulation {i}").format(i=it["ins"]))
    if it.get("dry"):
        out.append(tr("Feet stay dry {p}% longer").format(p=int(it["dry"] * 100)))
    return out


def rx_kit_value(lo: dict) -> int:
    """What a loadout is worth at shop prices (tokens and the safe pocket don't count): the entry ticket for the
    higher biomes."""
    v = 0
    for k in ("body", "head", "cloak", "feet"):
        if lo.get(k):
            v += rx_item(lo[k])["price"]
    for st in (lo.get("hot") or []) + (lo.get("inv") or []):
        if st:
            v += rx_item(st[0])["price"] * int(st[1])
            v += sum(rx_item(m)["price"] for m in rx_mods(st))
    return v
