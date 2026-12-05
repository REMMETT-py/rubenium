"""Ruben Royale: every card, every token unit, the towers and the 10 arenas.

Pure data, no Qt. Stats are written at the reference level 9; `level_mult(lvl)` scales hit points and damage by 8 % a
level (so both sides of a match scale the same way and balance holds at any level).

Fields of a unit spec (troops, building units, tokens):
    hp, dmg, hit (s between hits), load (s before the first hit), rng (tiles), sight (tiles), spd (tiles/s),
    tgt: "g" ground only, "a" air only, "ga" both, "b" buildings and towers only
    fly, rad (body radius, tiles), mass, spl (splash radius), spl_self (the splash is centred on the attacker),
    proj (projectile speed tiles/s, 0 = melee or instant), and the specials documented in sim.py.
"""
from __future__ import annotations

REF_LEVEL = 9
MAX_LEVEL = 12
LEVEL_STEP = 1.08


def level_mult(lvl: int) -> float:
    """Exact and the same on every PC (repeated multiplication, no pow)."""
    m = 1.0
    if lvl >= REF_LEVEL:
        for _ in range(lvl - REF_LEVEL):
            m *= LEVEL_STEP
    else:
        for _ in range(REF_LEVEL - lvl):
            m /= LEVEL_STEP
    return m


RARITIES = ("C", "R", "E", "L", "M")
RARITY_NAME = {"C": ("Common", "Commune"), "R": ("Rare", "Rare"), "E": ("Epic", "Épique"),
               "L": ("Legendary", "Légendaire"), "M": ("Mythic", "Mythique")}
RARITY_COLOUR = {"C": "#B8C2CC", "R": "#3D9BFF", "E": "#B65CFF", "L": "#FFB020", "M": "#FF3D6E"}   # grey, blue, purple, gold, red
START_LEVEL = {"C": 1, "R": 1, "E": 1, "L": 1, "M": 1}      # 14.0.4: every card starts at level 1

# The towers, at level 9. Their level in a match is the (capped) King level.
TOWERS = {
    "princess": dict(hp=2540, dmg=90, hit=0.8, load=0.4, rng=7.5, sight=7.5, tgt="ga", rad=1.5, proj=18),
    "king": dict(hp=4000, dmg=95, hit=1.0, load=0.5, rng=7.0, sight=7.0, tgt="ga", rad=2.0, proj=18),
}

# Units that only ever appear from another card (spawners, death spawns, summons).
TOKENS = {
    "golem_shard": dict(hp=1000, dmg=120, hit=2.5, rng=1.2, spd=0.75, tgt="b", rad=0.7, mass=8, death_dmg=(130, 1.5)),
    "cloudlet": dict(hp=180, dmg=50, hit=1.0, rng=1.6, spd=1.33, tgt="ga", fly=True, rad=0.35, mass=1, proj=12),
    "bat": dict(hp=70, dmg=70, hit=1.0, rng=0.6, spd=2.0, tgt="ga", fly=True, rad=0.3, mass=1),
    "key_brawler": dict(hp=640, dmg=160, hit=1.3, rng=0.8, spd=1.0, tgt="g", rad=0.5, mass=5),
    "star_sprite": dict(hp=70, dmg=70, hit=1.0, rng=0.6, spd=1.5, tgt="g", rad=0.35, mass=1),
    # 15.2: Gift Drop's own imps, a little lighter than Ribbon Imps (a tower needs 2 shots, not 3)
    "gift_imp": dict(hp=175, dmg=110, hit=1.1, rng=0.6, spd=2.0, tgt="g", rad=0.4, mass=2),
}
TOKEN_NAMES = {"golem_shard": ("Golem Shard", "Éclat de golem"), "cloudlet": ("Cloudlet", "Nuageon"),
               "bat": ("Geode Bat", "Chauve-souris géode"), "key_brawler": ("Key Brawler", "Bagarreur à clé"),
               "star_sprite": ("Star Sprite", "Lutin étoilé"), "gift_imp": ("Gift Imp", "Diablotin cadeau")}

# (id, name EN, name FR, rarity, arena, cost, kind, tags, spec, flavour EN, flavour FR)
_C = []


def card(cid, en, fr, rar, arena, cost, kind, tags, spec, fen, ffr):
    _C.append(dict(id=cid, en=en, fr=fr, rar=rar, arena=arena, cost=cost, kind=kind, tags=tuple(tags.split()),
                   spec=spec, fen=fen, ffr=ffr))


# ---------------------------------------------------------------- Arena 1: Training Meadow (the 8 starters)
card("key_knight", "Key Knight", "Chevalier à clé", "C", 1, 3, "troop", "minitank melee",
     dict(hp=1450, dmg=167, hit=1.2, rng=1.2, spd=1.0, tgt="g", rad=0.5, mass=6, keyshield=200),
     "Every third swing turns his key: a shield clicks into place.",
     "Tous les trois coups, il tourne sa clé : un bouclier se verrouille.")
card("coin_archers", "Coin Archers", "Archères à pièces", "C", 1, 3, "troop", "support antiair",
     dict(n=2, hp=290, dmg=99, hit=0.9, rng=5.0, spd=1.0, tgt="ga", rad=0.4, mass=3, proj=12),
     "Two sisters who fire polished coins. They never miss a payday.",
     "Deux sœurs qui tirent des pièces polies. Elles ne ratent jamais une paie.")
card("spark_arrows", "Spark Arrows", "Flèches étincelles", "C", 1, 3, "spell", "spell_small",
     dict(rad=4.0, dmg=270, tower_pct=0.25, travel=14.0),
     "A rain of sparks that clears anything small.",
     "Une pluie d'étincelles qui balaie tout ce qui est petit.")
card("pocket_bomber", "Pocket Bomber", "Bombardier de poche", "C", 1, 2, "troop", "splash support",
     dict(hp=350, dmg=225, hit=1.8, rng=4.5, spd=1.0, tgt="g", rad=0.4, mass=3, proj=8, spl=1.5),
     "Keeps his bombs in his pockets. Do not ask how many pockets.",
     "Il garde ses bombes dans ses poches. Ne demande pas combien de poches.")
card("vault_giant", "Vault Giant", "Géant du coffre", "C", 1, 5, "troop", "wincon tank",
     dict(hp=3600, dmg=222, hit=1.5, rng=1.2, sight=7.5, spd=0.75, tgt="b", rad=0.95, mass=18),
     "He carries a vault on his back and only cares about towers.",
     "Il porte un coffre-fort sur le dos et ne pense qu'aux tours.")
card("crystal_sharpshooter", "Crystal Sharpshooter", "Tireuse de cristal", "C", 1, 4, "troop", "support antiair",
     dict(hp=700, dmg=168, hit=1.1, rng=6.0, spd=1.0, tgt="ga", rad=0.45, mass=4, proj=16),
     "Her rifle is cut from one Rubenium crystal. So is her aim.",
     "Son fusil est taillé dans un seul cristal de Rubenium. Sa visée aussi.")
card("ember_orb", "Ember Orb", "Orbe de braise", "C", 1, 4, "spell", "spell_mid",
     dict(rad=2.5, dmg=690, tower_pct=0.3, travel=10.0, knock=1.0),
     "A ball of molten Rubium. It knocks the small ones back.",
     "Une boule de Rubium en fusion. Elle repousse les petits.")
card("gilded_brute", "Gilded Brute", "Brute dorée", "C", 1, 4, "troop", "minitank melee dps",
     dict(hp=1250, dmg=680, hit=1.6, rng=0.9, spd=1.5, tgt="g", rad=0.55, mass=5),
     "Small, gold-plated and furious. Hits like a falling safe.",
     "Petite, plaquée or et furieuse. Frappe comme un coffre qui tombe.")

# ---------------------------------------------------------------- Arena 2: Mossy Quarry
card("ribbon_imps", "Ribbon Imps", "Diablotins à rubans", "C", 2, 2, "troop", "swarm melee cycle",
     dict(n=3, hp=200, dmg=110, hit=1.1, rng=0.6, spd=2.0, tgt="g", rad=0.4, mass=2),
     "Three imps wrapped in gift ribbon, all teeth and no patience.",
     "Trois diablotins emballés de rubans, tout en dents et sans patience.")
card("spear_sprites", "Spear Sprites", "Lutins à lances", "C", 2, 2, "troop", "swarm support antiair cycle",
     dict(n=3, hp=120, dmg=70, hit=1.3, rng=5.0, spd=2.0, tgt="ga", rad=0.4, mass=2, proj=12),
     "They throw spears twice their size. They are very proud of it.",
     "Ils lancent des lances deux fois plus grandes qu'eux. Ils en sont très fiers.")
card("coin_cannon", "Coin Cannon", "Canon à pièces", "C", 2, 3, "building", "building_def",
     dict(hp=950, life=30, dmg=200, hit=0.9, load=0.3, rng=5.5, tgt="g", rad=1.0, proj=20),
     "Loads loose change and fires it very, very fast.",
     "Chargé de petite monnaie qu'il tire très, très vite.")
card("frost_moths", "Frost Moths", "Phalènes de givre", "C", 2, 2, "troop", "swarm air cycle",
     dict(n=5, hp=70, dmg=70, hit=1.0, rng=0.6, spd=2.0, tgt="ga", fly=True, rad=0.35, mass=1),
     "Five moths with icy wings. They swarm anything that moves.",
     "Cinq phalènes aux ailes glacées. Elles envahissent tout ce qui bouge.")

# ---------------------------------------------------------------- Arena 3: Sandstone Bazaar
card("tin_soldiers", "Tin Soldiers", "Soldats de plomb", "C", 3, 1, "troop", "swarm melee cycle",
     dict(n=3, hp=70, dmg=70, hit=1.0, rng=0.5, spd=1.5, tgt="g", rad=0.35, mass=1),
     "Wind them up and point them at trouble.",
     "Remonte-les et pointe-les vers les ennuis.")
card("static_snap", "Static Snap", "Décharge statique", "C", 3, 2, "spell", "spell_small",
     dict(rad=2.5, dmg=190, tower_pct=0.3, travel=0, stun=0.5),
     "A quick crackle that stuns everything for half a second.",
     "Un crépitement qui étourdit tout pendant une demi-seconde.")
card("whirl_maiden", "Whirl Maiden", "Danseuse tourbillon", "R", 3, 4, "troop", "minitank splash melee",
     dict(hp=1650, dmg=220, hit=1.5, rng=1.2, spd=1.0, tgt="g", rad=0.5, mass=7, spl=2.0, spl_self=True),
     "Spins her chain of keys and clears a circle around her.",
     "Elle fait tourner sa chaîne de clés et fait le vide autour d'elle.")
card("sled_courier", "Sled Courier", "Coursier à luge", "R", 3, 4, "troop", "wincon fast",
     dict(hp=1620, dmg=290, hit=1.6, rng=0.8, sight=9.5, spd=2.0, tgt="b", rad=0.6, mass=6, jump_river=True),
     "Delivers straight to the tower. Jumps the river to save time.",
     "Livre directement à la tour. Saute la rivière pour gagner du temps.")
card("toy_chest", "Toy Chest", "Coffre à jouets", "R", 3, 3, "building", "building_def spawner",
     dict(hp=520, life=40, rad=1.0, spawn=("tin_soldiers", 1, 3.1, 1.0), death_spawn=("tin_soldiers", 3)),
     "Opens every few seconds. Something marches out.",
     "Il s'ouvre toutes les quelques secondes. Quelque chose en sort au pas.")

# ---------------------------------------------------------------- Arena 4: Frozen Harbour
card("frost_wisp", "Frost Wisp", "Feu follet de givre", "C", 4, 1, "troop", "cycle splash",
     dict(hp=190, dmg=95, rng=2.5, spd=2.0, tgt="ga", rad=0.35, mass=1, kamikaze=True, spl=1.5, freeze_hit=1.2, proj=8),
     "Leaps on its target and freezes it solid.",
     "Bondit sur sa cible et la gèle sur place.")
card("gift_gargoyles", "Gift Gargoyles", "Gargouilles cadeau", "C", 4, 3, "troop", "air support antiair",
     dict(n=3, hp=230, dmg=100, hit=1.1, rng=2.0, spd=1.5, tgt="ga", fly=True, rad=0.45, mass=2, proj=14),
     "Stone wings, ribbon tails, bad tempers.",
     "Ailes de pierre, queues en ruban, mauvais caractère.")
card("winter_case", "Winter Case", "Caisse d'hiver", "E", 4, 4, "spell", "spell_mid",
     dict(rad=3.2, dmg=270, tower_pct=0.3, travel=20.0, freeze=4.5),
     "Opens a winter case right on top of them. Everything freezes.",
     "Ouvre une caisse d'hiver juste sur eux. Tout gèle.")
card("frost_drakeling", "Frost Drakeling", "Dragonnet de givre", "E", 4, 4, "troop", "air splash antiair",
     dict(hp=1000, dmg=133, hit=1.5, rng=3.5, spd=1.5, tgt="ga", fly=True, rad=0.6, mass=5, spl=1.5, proj=10),
     "Breathes frost in wide puffs. Loves a crowd.",
     "Souffle du givre en grandes bouffées. Adore la foule.")
card("thermal_beacon", "Thermal Beacon", "Balise thermique", "R", 4, 5, "building", "building_def antitank",
     dict(hp=1600, life=45, hit=0.4, load=0.4, rng=6.0, tgt="ga", rad=1.0, ramp=(30, 100, 420)),
     "Its beam gets hotter the longer it holds a target.",
     "Son rayon chauffe de plus en plus tant qu'il tient sa cible.")
card("winter_yeti", "Winter Yeti", "Yéti de l'hiver", "E", 4, 6, "troop", "tank melee",
     dict(hp=3300, dmg=260, hit=1.5, rng=1.2, spd=0.75, tgt="g", rad=0.9, mass=16, slow_hit=(0.65, 2.0)),
     "Every punch leaves frost behind. Things move slowly after.",
     "Chaque coup laisse du givre. Tout bouge lentement ensuite.")

# ---------------------------------------------------------------- Arena 5: Gilded Vault (first Legendaries)
card("burrow_banker", "Burrow Banker", "Banquier fouisseur", "L", 5, 3, "troop", "wincon minitank",
     dict(hp=1160, dmg=172, hit=1.2, rng=1.2, spd=1.0, tgt="g", rad=0.5, mass=6, burrow=True, tower_pct=0.5),
     "Digs under the arena and comes up wherever the money is.",
     "Creuse sous l'arène et ressort là où se trouve l'argent.")
card("jackpot_princess", "Jackpot Princess", "Princesse du jackpot", "L", 5, 3, "troop", "support splash longrange",
     dict(hp=260, dmg=140, hit=3.0, rng=9.0, sight=9.5, spd=1.0, tgt="ga", rad=0.4, mass=3, spl=1.6, proj=9),
     "Fires golden flares from very far away. Hits the jackpot every time.",
     "Tire des fusées dorées de très loin. Touche le jackpot à chaque fois.")
card("golden_golem", "Golden Golem", "Golem doré", "E", 5, 8, "troop", "wincon tank heavy",
     dict(hp=4800, dmg=270, hit=2.5, rng=1.2, sight=7.5, spd=0.75, tgt="b", rad=1.05, mass=20,
          death_spawn=("golem_shard", 2), death_dmg=(270, 2.0)),
     "Solid gold, slow as a bank queue. Breaks into two when it falls.",
     "Or massif, lent comme une file à la banque. Se brise en deux en tombant.")
card("coin_rocket", "Coin Rocket", "Fusée à pièces", "R", 5, 6, "spell", "spell_big",
     dict(rad=2.0, dmg=1480, tower_pct=0.35, travel=6.0, knock=0.5),
     "A rocket full of coins. Slow to arrive, very loud when it does.",
     "Une fusée pleine de pièces. Lente à arriver, très bruyante à l'arrivée.")
card("tinker_wizard", "Tinker Wizard", "Mage bricoleur", "R", 5, 5, "troop", "support splash antiair",
     dict(hp=700, dmg=250, hit=1.4, rng=5.5, spd=1.0, tgt="ga", rad=0.45, mass=4, spl=1.5, proj=10),
     "His fireballs are home-made. They still work.",
     "Ses boules de feu sont faites maison. Elles marchent quand même.")
card("gift_drop", "Gift Drop", "Colis surprise", "E", 5, 4, "spell", "wincon bait",
     dict(rad=1.0, dmg=0, tower_pct=0.0, travel=4.2, summon=("gift_imp", 3), anywhere=True, summon_dep=1.2),
     "Throw a gift anywhere. Surprise: it is full of imps.",
     "Lance un cadeau n'importe où. Surprise : il est plein de diablotins.")
card("pickpocket", "Pickpocket", "Pickpocket", "L", 5, 3, "troop", "minitank melee",
     dict(hp=680, dmg=155, hit=1.0, rng=0.8, spd=1.5, tgt="g", rad=0.45, mass=4, dash=(3.5, 6.0)),
     "Dashes at her target and cannot be touched while she does.",
     "Fonce sur sa cible et ne peut pas être touchée pendant sa course.")

# ---------------------------------------------------------------- Arena 6: Neon Foundry
card("ember_spirits", "Ember Spirits", "Esprits de braise", "C", 6, 2, "troop", "cycle splash swarm",
     dict(n=3, hp=90, dmg=190, rng=2.5, spd=2.0, tgt="ga", rad=0.35, mass=1, kamikaze=True, spl=2.0, proj=8),
     "Three sparks from the forge that burst on whatever they reach.",
     "Trois étincelles de la forge qui explosent sur ce qu'elles touchent.")
card("forge_furnace", "Forge Furnace", "Fournaise de forge", "R", 6, 4, "building", "spawner",
     dict(hp=1000, life=46, rad=1.0, spawn=("ember_spirits", 2, 7.6, 1.0)),
     "Breathes out ember spirits every few seconds.",
     "Crache des esprits de braise toutes les quelques secondes.")
card("arc_wagon", "Arc Wagon", "Chariot à arc", "L", 6, 6, "troop", "support splash dps",
     dict(hp=1460, dmg=1180, hit=3.6, load=3.6, rng=5.0, spd=0.75, tgt="g", rad=0.8, mass=15, spl=1.8, proj=12,
          charge_shot=True),
     "Charges one huge arc of lightning. A stun makes it start again.",
     "Charge un énorme arc électrique. Un étourdissement le fait recommencer.")
card("foundry_titan", "Foundry Titan", "Titan de la fonderie", "E", 6, 7, "troop", "tank melee dps heavy",
     dict(hp=3400, dmg=700, hit=1.8, rng=1.2, spd=0.75, tgt="g", rad=0.9, mass=18),
     "Built in the foundry to win any fight on the ground.",
     "Construit à la fonderie pour gagner tous les combats au sol.")
card("conduit_mortar", "Conduit Mortar", "Mortier conduit", "C", 6, 4, "building", "wincon siege splash",
     dict(hp=1050, life=30, dmg=230, hit=4.5, load=3.0, rng=11.5, minrng=3.5, tgt="g", rad=1.0, spl=2.0, proj=6),
     "Lobs glowing shells from very far. Cannot hit what is close.",
     "Lance des obus brillants de très loin. Ne peut pas toucher ce qui est proche.")
card("spark_drone", "Spark Drone", "Drone étincelle", "R", 6, 3, "troop", "air antiair support",
     dict(hp=620, dmg=125, hit=1.0, rng=2.5, spd=1.5, tgt="ga", fly=True, rad=0.45, mass=3, proj=16),
     "A little flying spark plug. Buzzes and zaps.",
     "Une petite bougie volante. Bourdonne et électrocute.")
card("lightning_ledger", "Lightning Ledger", "Registre foudroyant", "E", 6, 6, "spell", "spell_big",
     dict(rad=3.5, dmg=1180, tower_pct=0.3, travel=0, stun=0.6, top3=True),
     "Strikes the three biggest entries in the area.",
     "Frappe les trois plus grosses entrées de la zone.")

# ---------------------------------------------------------------- Arena 7: Storm Spire
card("storm_caller", "Storm Caller", "Appelle-orage", "L", 7, 4, "troop", "support antiair stun",
     dict(hp=600, dmg=190, hit=1.8, rng=5.0, spd=1.5, tgt="ga", rad=0.45, mass=4, chain=2, stun_hit=0.5,
          deploy_dmg=(160, 2.0, 0.5)),
     "Calls two bolts at once. Each one stuns for a moment.",
     "Appelle deux éclairs à la fois. Chacun étourdit un instant.")
card("cloud_whale", "Cloud Whale", "Baleine des nuages", "L", 7, 7, "troop", "wincon tank air",
     dict(hp=2950, dmg=45, hit=1.3, rng=2.0, sight=7.5, spd=0.75, tgt="b", fly=True, rad=1.0, mass=18, proj=10,
          death_spawn=("cloudlet", 6)),
     "Drifts towards the towers. When it pops, cloudlets rain down.",
     "Dérive vers les tours. Quand elle éclate, des nuageons pleuvent.")
card("whirlwind", "Whirlwind", "Tourbillon", "E", 7, 3, "spell", "spell_small control",
     dict(rad=5.5, dmg=200, tower_pct=0.0, travel=0, pull=(2.0, 3.0)),
     "Pulls everything in its circle towards the middle.",
     "Attire tout ce qui est dans son cercle vers le centre.")
card("storm_riders", "Storm Riders", "Cavaliers d'orage", "E", 7, 5, "troop", "wincon fast",
     dict(n=4, hp=800, dmg=85, hit=1.2, rng=0.8, sight=9.5, spd=1.5, tgt="b", rad=0.5, mass=5, jump_river=True,
          formation="row"),
     "Four riders leaping the river in a line. Aim them at a tower.",
     "Quatre cavaliers qui sautent la rivière en ligne. Vise une tour.")
card("lightning_rod", "Lightning Rod", "Paratonnerre", "C", 7, 4, "building", "building_def antiair",
     dict(hp=1180, life=30, dmg=215, hit=1.1, load=0.5, rng=5.5, tgt="ga", rad=1.0),
     "Hits anything near it with a bolt, flying or not.",
     "Frappe tout ce qui approche d'un éclair, en vol ou non.")
card("battering_key", "Battering Key", "Clé-bélier", "R", 7, 4, "troop", "wincon fast",
     dict(hp=810, dmg=225, rng=0.6, sight=7.5, spd=1.5, tgt="b", rad=0.8, mass=10, ram=True,
          death_spawn=("key_brawler", 2)),
     "Two brawlers run a giant key into the nearest building.",
     "Deux bagarreurs foncent avec une clé géante sur le bâtiment le plus proche.")
card("gust_ranger", "Gust Ranger", "Rôdeur des rafales", "R", 7, 3, "troop", "support antiair longrange",
     dict(hp=260, dmg=100, hit=0.7, rng=6.5, spd=2.0, tgt="ga", rad=0.4, mass=3, proj=18),
     "Very far, very fast, very fragile.",
     "Très loin, très vite, très fragile.")
card("storm_trio", "Storm Trio", "Trio d'orage", "R", 7, 9, "troop", "support antiair heavy",
     dict(n=3, hp=720, dmg=200, hit=1.1, rng=6.0, spd=1.0, tgt="ga", rad=0.45, mass=4, proj=16, formation="tri"),
     "Three sharpshooters who never agree, except on targets.",
     "Trois tireuses jamais d'accord, sauf sur les cibles.")

# ---------------------------------------------------------------- Arena 8: Crystal Caverns (first Mythic)
card("crystal_monarch", "Crystal Monarch", "Monarque de cristal", "M", 8, 5, "troop", "minitank splash melee mythic",
     dict(hp=2600, dmg=260, hit=1.4, rng=1.2, spd=1.0, tgt="g", rad=0.8, mass=14, spl=1.8, spl_self=True,
          ability=("prism", 1, 20.0)),
     "Ability, Prism Ward: a crystal shield and a shockwave around her.",
     "Capacité, Rempart prisme : un bouclier de cristal et une onde de choc autour d'elle.")
card("prism_wizard", "Prism Wizard", "Mage prisme", "L", 8, 3, "troop", "support splash antiair control",
     dict(hp=590, dmg=75, hit=1.7, rng=5.5, spd=1.0, tgt="ga", rad=0.45, mass=4, spl=1.5, proj=10,
          slow_hit=(0.65, 2.5)),
     "Bends light into a slow blue cold.",
     "Plie la lumière en un froid bleu qui ralentit.")
card("crystal_lancer", "Crystal Lancer", "Lancier de cristal", "E", 8, 5, "troop", "minitank melee charge",
     dict(hp=1600, dmg=330, hit=1.4, rng=1.6, spd=1.0, tgt="g", rad=0.7, mass=10, charge=(2.5, 2.0)),
     "After a short run, his lance hits twice as hard.",
     "Après une courte course, sa lance frappe deux fois plus fort.")
card("shard_storm", "Shard Storm", "Tempête d'éclats", "E", 8, 4, "spell", "spell_mid control",
     dict(rad=3.5, dmg=0, tower_pct=0.25, travel=0, dot=(92, 8.0), slow=0.85),
     "A slow storm of crystal shards that wears everything down.",
     "Une lente tempête d'éclats de cristal qui use tout.")
card("crystal_guards", "Crystal Guards", "Gardes de cristal", "E", 8, 3, "troop", "swarm melee",
     dict(n=3, hp=100, dmg=90, hit=1.2, rng=1.6, spd=1.5, tgt="g", rad=0.4, mass=3, shield=200),
     "Small guards behind big crystal shields.",
     "De petits gardes derrière de grands boucliers de cristal.")
card("resonance_hut", "Resonance Hut", "Hutte de résonance", "R", 8, 6, "building", "spawner",
     dict(hp=1400, life=50, rad=1.0, spawn=("key_brawler", 2, 15.0, 1.0)),
     "Two brawlers walk out each time the crystals ring.",
     "Deux bagarreurs sortent chaque fois que les cristaux sonnent.")
card("rubium_well", "Rubium Well", "Puits de Rubium", "R", 8, 6, "building", "pump",
     dict(hp=700, life=70, rad=1.0, pump=8.5),
     "Pumps up 1 Rubium every few seconds. Worth it, if it lives.",
     "Pompe 1 Rubium toutes les quelques secondes. Rentable, s'il survit.")
card("geode_witch", "Geode Witch", "Sorcière géode", "L", 8, 4, "troop", "minitank melee spawner",
     dict(hp=950, dmg=230, hit=1.5, rng=0.9, spd=1.5, tgt="g", rad=0.5, mass=6, spawn=("bat", 2, 6.0, 4.0),
          death_spawn=("bat", 2)),
     "Bats come out of her crystal cloak, even after she falls.",
     "Des chauves-souris sortent de sa cape de cristal, même après sa chute.")

# ---------------------------------------------------------------- Arena 9: Starfall Observatory
card("star_queen", "Star Archer Queen", "Reine archère stellaire", "M", 9, 5, "troop", "support antiair mythic",
     dict(hp=800, dmg=186, hit=0.9, rng=5.0, spd=1.0, tgt="ga", rad=0.45, mass=5, proj=18,
          ability=("cloak", 1, 19.0)),
     "Ability, Starfall Cloak: she vanishes for 3.5 s and shoots much faster.",
     "Capacité, Cape d'étoiles : elle disparaît 3,5 s et tire bien plus vite.")
card("comet_shower", "Comet Shower", "Pluie de comètes", "L", 9, 5, "spell", "wincon",
     dict(rad=4.0, dmg=0, tower_pct=0.0, travel=0, shower=("star_sprite", 16, 8.0), anywhere=True),
     "For nine seconds, star sprites fall from the sky.",
     "Pendant neuf secondes, des lutins étoilés tombent du ciel.")
card("rune_roller", "Rune Roller", "Rouleur de runes", "E", 9, 5, "troop", "splash tank control",
     dict(hp=1820, dmg=260, hit=2.5, rng=5.0, spd=0.75, tgt="g", rad=0.7, mass=12, pierce=(7.5, 0.9, 1.0)),
     "Rolls a rune stone that knocks back everything on its path.",
     "Fait rouler une pierre runique qui repousse tout sur son passage.")
card("nova_wyrm", "Nova Wyrm", "Wyrm nova", "L", 9, 4, "troop", "air antitank antiair",
     dict(hp=1100, hit=0.4, load=0.4, rng=2.5, spd=1.5, tgt="ga", fly=True, rad=0.6, mass=5, ramp=(30, 100, 350)),
     "Its star beam burns hotter the longer it holds on.",
     "Son rayon d'étoile brûle plus fort tant qu'il tient sa cible.")
card("star_ballista", "Star Ballista", "Baliste stellaire", "E", 9, 6, "building", "wincon siege",
     dict(hp=1200, life=40, dmg=29, hit=0.3, load=0.3, rng=11.5, tgt="g", rad=1.0, proj=20, dep=3.5),
     "Takes time to set up, then fires bolts across the river.",
     "Met du temps à s'installer, puis tire des carreaux par-dessus la rivière.")
card("nebula_log", "Nebula Log", "Bûche nébuleuse", "L", 9, 2, "spell", "spell_small control",
     dict(rad=1.8, dmg=240, tower_pct=0.2, travel=0, roll=(10.1, 7.0, 0.7)),
     "A log of stardust that rolls forward and sweeps the ground.",
     "Une bûche de poussière d'étoiles qui roule et balaie le sol.")
card("moon_colossus", "Moon Colossus", "Colosse lunaire", "L", 9, 7, "troop", "tank splash melee heavy",
     dict(hp=3150, dmg=220, hit=1.7, rng=1.2, spd=1.0, tgt="g", rad=0.9, mass=18, spl=1.6, spl_self=True,
          deploy_dmg=(330, 2.2, 0.0), leap=(3.5, 5.0, 440, 2.2)),
     "Lands with a crash and leaps at anything a few tiles away.",
     "Atterrit avec fracas et bondit sur tout ce qui est à quelques cases.")
card("starlight_medic", "Starlight Medic", "Soigneuse étoilée", "C", 9, 4, "troop", "support healer melee",
     dict(hp=880, dmg=90, hit=1.5, rng=0.8, spd=1.0, tgt="g", rad=0.5, mass=5, heal=(75, 3.0, 1.0)),
     "Heals every friendly troop around her, a little every second.",
     "Soigne chaque troupe alliée autour d'elle, un peu chaque seconde.")

# ---------------------------------------------------------------- Arena 10: The Rubenium Core
card("core_warden", "Core Warden", "Gardien du Noyau", "M", 10, 6, "troop", "support antiair mythic",
     dict(hp=2100, dmg=200, hit=1.1, rng=5.0, spd=1.0, tgt="ga", rad=0.6, mass=10, proj=14,
          ability=("overcharge", 2, 20.0)),
     "Ability, Overcharge: friendly troops near him move and hit 35 % faster for 5 s.",
     "Capacité, Surcharge : les troupes alliées proches bougent et frappent 35 % plus vite pendant 5 s.")
card("vault_phantom", "Vault Phantom", "Fantôme du coffre", "M", 10, 4, "troop", "minitank melee dps mythic",
     dict(hp=1000, dmg=230, hit=1.2, rng=0.9, spd=1.5, tgt="g", rad=0.5, mass=6, ability=("phase", 1, 20.0)),
     "Ability, Phase Step: she steps through her target, untouchable, and hits three times as hard.",
     "Capacité, Pas de phase : elle traverse sa cible, intouchable, et frappe trois fois plus fort.")
card("overflow", "Overflow", "Débordement", "E", 10, 3, "spell", "spell_small antibuilding",
     dict(rad=3.5, dmg=0, tower_pct=0.35, travel=0, dot=(70, 3.0), slow=0.5, ground_only=True, bld_mult=3.5),
     "Rubium floods the ground. Buildings take it worst.",
     "Le Rubium inonde le sol. Les bâtiments le prennent le plus mal.")
card("core_legion", "Core Legion", "Légion du Noyau", "C", 10, 6, "troop", "swarm melee",
     dict(n=5, hp=440, dmg=110, hit=1.0, rng=1.6, spd=1.0, tgt="g", rad=0.45, mass=4, shield=190, formation="line"),
     "Five shielded guards marching in a line.",
     "Cinq gardes à bouclier qui marchent en ligne.")
card("core_twins", "Core Twins", "Jumeaux du Noyau", "C", 10, 6, "troop", "melee dps",
     dict(n=2, hp=1380, dmg=245, hit=1.4, rng=1.2, spd=1.67, tgt="g", rad=0.5, mass=6),
     "Two fast brutes charged with raw Rubenium.",
     "Deux brutes rapides chargées de Rubenium brut.")

CARDS = {c["id"]: c for c in _C}
CARD_IDS = [c["id"] for c in _C]
STARTERS = [c["id"] for c in _C if c["arena"] == 1]


def unit_spec(uid: str) -> dict:
    """The spec of one body: a card's (troop or building) or a token's."""
    if uid in CARDS:
        return CARDS[uid]["spec"]
    return TOKENS[uid]


def unit_name(uid: str, fr: bool = False) -> str:
    if uid in CARDS:
        return CARDS[uid]["fr" if fr else "en"]
    if uid in TOKEN_NAMES:
        return TOKEN_NAMES[uid][1 if fr else 0]
    return uid


def body_cost(uid: str) -> float:
    """What one body is worth in Rubium (for trades, the Surge and the bots)."""
    if uid in CARDS:
        c = CARDS[uid]
        return c["cost"] / max(1, c["spec"].get("n", 1))
    return {"golem_shard": 1.5, "cloudlet": 0.5, "bat": 0.4, "key_brawler": 1.2, "star_sprite": 0.4, "gift_imp": 1.0}.get(uid, 0.5)


# ---------------------------------------------------------------- the 10 arenas
ARENAS = [
    # (number, EN, FR, trophies from, level cap, sky/ground palette, river kind)
    dict(n=1, en="Training Meadow", fr="Prairie d'entraînement", at=0, cap=3, river="water",
         ground=("#5DBB4A", "#4FA63F"), accent="#9BE36A"),
    dict(n=2, en="Mossy Quarry", fr="Carrière moussue", at=500, cap=4, river="water",
         ground=("#7D8B72", "#6C7A61"), accent="#A6C48A"),
    dict(n=3, en="Sandstone Bazaar", fr="Bazar de grès", at=1000, cap=5, river="mud",
         ground=("#D8B370", "#C9A15F"), accent="#FFB84A"),
    dict(n=4, en="Frozen Harbour", fr="Port gelé", at=1500, cap=6, river="ice",
         ground=("#CFE3F2", "#B9D2E6"), accent="#7FD4FF"),
    dict(n=5, en="Gilded Vault", fr="Chambre forte dorée", at=2000, cap=7, river="gold",
         ground=("#5A4320", "#4C381A"), accent="#FFD34D"),
    dict(n=6, en="Neon Foundry", fr="Fonderie néon", at=2500, cap=8, river="lava",
         ground=("#2E3038", "#262830"), accent="#FF7A2E"),
    dict(n=7, en="Storm Spire", fr="Flèche des orages", at=3000, cap=9, river="storm",
         ground=("#3E4757", "#353D4C"), accent="#8FB6FF"),
    dict(n=8, en="Crystal Caverns", fr="Cavernes de cristal", at=3500, cap=10, river="crystal",
         ground=("#2A2346", "#231D3C"), accent="#C08CFF"),
    dict(n=9, en="Starfall Observatory", fr="Observatoire des étoiles filantes", at=4000, cap=11, river="light",
         ground=("#1B2138", "#161B30"), accent="#9FE7FF"),
    dict(n=10, en="The Rubenium Core", fr="Le Noyau de Rubenium", at=4500, cap=12, river="core",
         ground=("#1A0F2A", "#140B22"), accent="#FF4FD8"),
]
MAX_TROPHIES = 5000


def arena_of(trophies: int) -> int:
    """1 to 10: one arena every 500 trophies."""
    return max(1, min(10, int(trophies) // 500 + 1))


def level_cap(trophies: int) -> int:
    return ARENAS[arena_of(trophies) - 1]["cap"]


def cards_unlocked(arena: int) -> list:
    return [c for c in CARD_IDS if CARDS[c]["arena"] <= arena]


def deck_ok(deck) -> str:
    """'' when a deck can be played, else why not."""
    if not isinstance(deck, (list, tuple)) or len(deck) != 8:
        return "A deck has 8 cards"
    if len(set(deck)) != 8:
        return "A card can only be in a deck once"
    if any(c not in CARDS for c in deck):
        return "Unknown card"
    if sum(1 for c in deck if CARDS[c]["rar"] == "M") > 1:
        return "Only one Mythic per deck"
    return ""


def deck_avg(deck) -> float:
    return sum(CARDS[c]["cost"] for c in deck) / max(1, len(deck))


def deck_warnings(deck) -> list:
    """Friendly hints for the deck builder (English keys; translated by the UI)."""
    out = []
    tags = [set(CARDS[c]["tags"]) for c in deck if c in CARDS]
    if not any("wincon" in t for t in tags):
        out.append("No win condition: nothing in this deck goes for the towers on its own")
    if not any(("antiair" in t) or ("air" in t) for t in tags) and not any(
            CARDS[c]["spec"].get("tgt") == "ga" and CARDS[c]["kind"] != "spell" for c in deck if c in CARDS):
        out.append("Nothing can hit flying troops")
    if not any(CARDS[c]["kind"] == "spell" for c in deck if c in CARDS):
        out.append("No spell")
    if deck and deck_avg(deck) > 4.6:
        out.append("Very heavy: an average cost above 4.6 is slow to play")
    if not any("splash" in t for t in tags):
        out.append("No splash damage: swarms will be hard to stop")
    return out
