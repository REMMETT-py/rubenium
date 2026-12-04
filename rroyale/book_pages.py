"""The Strategy Book: one page to start with, then one page for each arena, unlocked when you reach that arena.
Pure data (English and French side by side): the screens draw it in book.py.

A page: title, chapter line, an intro, sections (heading + text), a diagram (drawn on the arena's own floor) and
two cards shown as live previews. Diagram steps use board tiles: x 0..18, y 0..32, your side is the bottom.
"""

# diagram steps: ("tower", kind, x, y, team) · ("unit", uid, x, y, team) · ("bld", uid, x, y, team)
# ("arrow", x1, y1, x2, y2, colour) · ("ring", x, y, r, colour) · ("zone", x, y, w, h, colour)
# ("label", x, y, en, fr) · team 0 = you (blue), 1 = them (red)

GOLD, GREEN, RED, BLUE, PINK, WHITE = "#FFD34D", "#7CF29A", "#FF6B6B", "#6FB2FF", "#FF4FD8", "#FFFFFF"

BASE_TOWERS = [("tower", "princess", 3.5, 25.5, 0), ("tower", "princess", 14.5, 25.5, 0), ("tower", "king", 9, 29, 0),
               ("tower", "princess", 3.5, 6.5, 1), ("tower", "princess", 14.5, 6.5, 1), ("tower", "king", 9, 3, 1)]
MY_TOWERS = BASE_TOWERS[:3]

PAGES = [
    # ------------------------------------------------------------------------------------------ 0: always open
    dict(
        arena=0,
        title=("How a battle works", "Comment se joue un combat"),
        chapter=("The first page · open to everyone", "La première page · ouverte à tous"),
        intro=("Three minutes, two sides, six towers. Everything you need to win your first battles is on this page; "
               "every arena you reach opens a new page with a new idea.",
               "Trois minutes, deux camps, six tours. Tout ce qu'il faut pour gagner tes premiers combats est sur cette page ; "
               "chaque arène atteinte ouvre une nouvelle page avec une nouvelle idée."),
        window=(0, 32),
        diagram=BASE_TOWERS + [
            ("zone", 0, 15, 18, 2, BLUE),
            ("ring", 3.5, 16, 1.6, GOLD), ("ring", 14.5, 16, 1.6, GOLD),
            ("label", 9, 16, "River: cross on the bridges", "Rivière : on traverse par les ponts"),
            ("label", 9, 9.5, "Their half", "Leur moitié"),
            ("label", 9, 22.5, "Your half: place troops here", "Ta moitié : pose tes troupes ici"),
            ("label", 3.5, 28.3, "Princess Tower: 1 crown", "Tour de princesse : 1 couronne"),
            ("label", 9, 31.4, "King Tower: 3 crowns, the win", "Tour du Roi : 3 couronnes, la victoire"),
        ],
        caption=("The board: you are at the bottom. Ground troops cross on the two bridges (gold circles); flyers go "
                 "straight over the river.",
                 "Le plateau : tu es en bas. Les troupes au sol traversent par les deux ponts (cercles dorés) ; les "
                 "volants passent tout droit au-dessus de la rivière."),
        sections=[
            (("Rubium pays for everything", "Le Rubium paie tout"),
             ("The pink bar under your hand fills by itself, about 1 every 2.8 seconds, up to 10. Every card has a cost "
              "in its gem. Rubium past 10 is lost, so never sit at a full bar: play something, even a cheap card.",
              "La barre rose sous ta main se remplit seule, environ 1 toutes les 2,8 secondes, jusqu'à 10. Chaque carte "
              "a son coût dans sa gemme. Le Rubium au-delà de 10 est perdu : ne reste jamais barre pleine, joue quelque "
              "chose, même une carte pas chère.")),
            (("Placing a card", "Poser une carte"),
             ("Click a card (or press 1 to 4), then click on your half, or drag the card there. The ghost shows where it "
              "lands and its range; red tiles are where you can't place it. Spells go anywhere. Right-click drops the card.",
              "Clique une carte (ou appuie sur 1 à 4), puis clique sur ta moitié, ou fais-la glisser. Le fantôme montre "
              "où elle arrive et sa portée ; les cases rouges sont interdites. Les sorts vont partout. Clic droit pour "
              "lâcher la carte.")),
            (("The cycle", "Le cycle"),
             ("You bring 8 cards: 4 in your hand, 4 waiting. A card you play goes to the back of the line and comes back "
              "after 4 more plays. 'Next' shows the one coming in. Knowing when a card comes back is half of this game.",
              "Tu as 8 cartes : 4 en main, 4 en attente. Une carte jouée passe en bout de file et revient après 4 autres "
              "cartes. « Suivante » montre celle qui arrive. Savoir quand une carte revient, c'est la moitié du jeu.")),
            (("Crowns and time", "Couronnes et temps"),
             ("A Princess Tower is 1 crown; the King Tower is 3 and ends the battle. The King sleeps until he is hit or "
              "loses a tower. The last minute gives Rubium twice as fast. Equal crowns at 3:00? Overtime: the first tower "
              "to fall wins, with Rubium three times as fast.",
              "Une Tour de princesse vaut 1 couronne ; la Tour du Roi en vaut 3 et termine le combat. Le Roi dort tant "
              "qu'il n'est pas touché ou qu'il n'a pas perdu de tour. La dernière minute donne le Rubium deux fois plus "
              "vite. Égalité à 3:00 ? Prolongation : la première tour qui tombe gagne, Rubium trois fois plus vite.")),
            (("The battle screen", "L'écran de combat"),
             ("Left: your opponent, the cards they have shown, and the battle feed. Right: the card you hold, your cycle, "
              "their estimated Rubium and who leads each lane. Press H (or the ? button) in a battle to see every part "
              "explained on screen.",
              "À gauche : ton adversaire, les cartes qu'il a montrées et le fil du combat. À droite : la carte tenue, ton "
              "cycle, son Rubium estimé et qui mène dans chaque couloir. Appuie sur H (ou le bouton ?) en combat pour "
              "voir chaque partie expliquée à l'écran.")),
            (("Trophies", "Trophées"),
             ("Win against someone at your level: about +30. Lose: about -30. Leaving a battle counts as a loss. Your "
              "opponent is always matched to your trophies and plays with your card levels: you only climb by playing "
              "better, not by playing more.",
              "Gagne contre quelqu'un de ton niveau : environ +30. Perds : environ -30. Quitter un combat compte comme une "
              "défaite. Ton adversaire est toujours à ton niveau de trophées et joue avec tes niveaux de cartes : on ne "
              "monte qu'en jouant mieux, pas en jouant plus.")),
        ],
        cards=["key_knight", "spark_arrows"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 1
    dict(
        arena=1,
        title=("Defend first, then attack", "Défendre d'abord, puis attaquer"),
        chapter=("Arena 1 · Training Meadow · from 0 trophies", "Arène 1 · Prairie d'entraînement · dès 0 trophée"),
        intro=("Most battles at this level are won on defence. Your towers shoot anything near them: let them work for "
               "you, and every Rubium you save on defence is Rubium for your attack.",
               "À ce niveau, la plupart des combats se gagnent en défense. Tes tours tirent sur tout ce qui approche : "
               "laisse-les travailler pour toi, et chaque Rubium économisé en défense sert à ton attaque."),
        window=(13, 32),
        diagram=MY_TOWERS + [
            ("unit", "key_knight", 3.5, 17.6, 1),
            ("arrow", 3.5, 18.2, 6.6, 21.3, RED),
            ("unit", "gilded_brute", 7.5, 22.5, 0),
            ("ring", 7.5, 22.5, 1.3, GREEN),
            ("label", 7.5, 20.2, "Place it here: both towers can shoot", "Pose-la ici : les deux tours peuvent tirer"),
            ("zone", 4.5, 20, 9, 6, GREEN),
            ("label", 9, 26.8, "The kill zone", "La zone de tir"),
        ],
        caption=("An enemy knight crosses the left bridge. Drop your defender a few tiles inside, between your towers: "
                 "the knight turns to it and walks into the fire of both towers.",
                 "Un chevalier ennemi traverse le pont de gauche. Pose ton défenseur quelques cases à l'intérieur, entre "
                 "tes tours : le chevalier se tourne vers lui et marche sous le tir des deux tours."),
        sections=[
            (("Don't rush the bridge", "Ne fonce pas au pont"),
             ("Placing a troop right at the bridge meets the enemy where only one tower helps. Wait a second and place "
              "it deeper: the attacker spends longer under fire and your troop survives to counter-attack.",
              "Poser une troupe juste au pont accueille l'ennemi là où une seule tour aide. Attends une seconde et pose-la "
              "plus loin : l'attaquant reste plus longtemps sous le feu et ta troupe survit pour contre-attaquer.")),
            (("Count the trade", "Compte l'échange"),
             ("If their 5-Rubium card dies to your 3-Rubium answer, you are 2 Rubium ahead. Win a few trades like that and "
              "you can attack while they can't answer. The battle log after each match shows your trades.",
              "Si sa carte à 5 Rubium meurt contre ta réponse à 3, tu as 2 Rubium d'avance. Gagne quelques échanges comme "
              "ça et tu pourras attaquer quand il ne peut plus répondre. Le journal après chaque match montre tes échanges.")),
            (("The counter-push", "La contre-attaque"),
             ("Troops that survive a defence keep walking. Add one card behind them and you attack with Rubium you already "
              "spent: this is the cheapest attack there is.",
              "Les troupes qui survivent à une défense continuent leur chemin. Ajoute une carte derrière elles et tu "
              "attaques avec du Rubium déjà dépensé : c'est l'attaque la moins chère qui existe.")),
            (("Archers behind a knight", "Des archères derrière un chevalier"),
             ("Ranged troops like Coin Archers hit from behind the fight. Put a sturdy troop in front and the damage behind "
              "it: the front one takes the hits while the back one does the work.",
              "Les troupes à distance comme les Archères à pièces frappent derrière le combat. Mets une troupe solide "
              "devant et les dégâts derrière : celle de devant encaisse pendant que celle de derrière travaille.")),
        ],
        cards=["coin_archers", "gilded_brute"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 2
    dict(
        arena=2,
        title=("Swarms, splash and spells", "Nuées, dégâts de zone et sorts"),
        chapter=("Arena 2 · Mossy Quarry · from 500 trophies", "Arène 2 · Carrière moussue · dès 500 trophées"),
        intro=("New cards arrive in groups: imps, sprites, moths. A group shreds a single big troop, but one splash hit "
               "or one spell can wipe it out. Knowing which beats which is the core of every deck.",
               "Les nouvelles cartes arrivent en groupes : diablotins, lutins, phalènes. Un groupe déchiquette une grosse "
               "troupe seule, mais un seul coup de zone ou un sort peut l'effacer. Savoir qui bat qui, c'est le cœur de "
               "chaque deck."),
        window=(12, 30),
        diagram=MY_TOWERS + [
            ("unit", "ribbon_imps", 8.4, 19.6, 1), ("unit", "ribbon_imps", 9.2, 19.3, 1), ("unit", "ribbon_imps", 9.8, 20.1, 1),
            ("unit", "ribbon_imps", 8.9, 20.5, 1),
            ("ring", 9.1, 19.9, 2.2, PINK),
            ("label", 9.1, 16.9, "One spell on the whole group", "Un sort sur tout le groupe"),
            ("unit", "pocket_bomber", 12.5, 23.5, 0),
            ("arrow", 12.0, 23.0, 10.2, 20.8, GREEN),
            ("label", 13.2, 25.3, "or splash from behind", "ou des dégâts de zone derrière"),
        ],
        caption=("Four imps cost 2 Rubium. A 3-Rubium spell that kills them all is fine; one that hits a single imp is a "
                 "waste. Wait until the group bunches up.",
                 "Quatre diablotins coûtent 2 Rubium. Un sort à 3 qui les tue tous, c'est bien ; un sort qui n'en touche "
                 "qu'un, c'est du gâchis. Attends que le groupe se resserre."),
        sections=[
            (("Rock, paper, scissors", "Pierre, feuille, ciseaux"),
             ("Big single-target troops beat small groups only if splash helps them. Groups beat big troops. Splash and "
              "spells beat groups. Every card page shows what it is good and weak against: read them before building a deck.",
              "Les grosses troupes à cible unique ne battent les groupes que si des dégâts de zone les aident. Les groupes "
              "battent les grosses troupes. La zone et les sorts battent les groupes. Chaque fiche de carte dit contre "
              "quoi elle est forte ou faible : lis-les avant de faire un deck.")),
            (("Spell value", "La valeur d'un sort"),
             ("A spell is worth casting when it kills more Rubium than it costs, or finishes a tower. Hitting a tower and "
              "a group at once is the best of both. The battle log counts spells that hit one troop or none.",
              "Un sort vaut le coup quand il tue plus de Rubium qu'il ne coûte, ou achève une tour. Toucher une tour et "
              "un groupe à la fois, c'est le mieux des deux. Le journal compte les sorts qui touchent une troupe ou aucune.")),
            (("Bait the spell", "Appâter le sort"),
             ("If you have two or three group cards, your opponent's small spell can't answer them all. Play one, watch "
              "the spell go, then the next group has nothing to stop it.",
              "Si tu as deux ou trois cartes de groupe, le petit sort adverse ne peut pas toutes les contrer. Joues-en "
              "une, regarde le sort partir, puis le groupe suivant n'a plus rien en face.")),
            (("Buildings arrive", "Les bâtiments arrivent"),
             ("The Coin Cannon stands still and shoots ground troops. Buildings slowly lose health on their own, so place "
              "them just before you need them.",
              "Le Canon à pièces reste en place et tire sur les troupes au sol. Les bâtiments perdent de la vie tout seuls, "
              "alors pose-les juste avant d'en avoir besoin.")),
        ],
        cards=["ribbon_imps", "pocket_bomber"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 3
    dict(
        arena=3,
        title=("Pulling tanks with buildings", "Attirer les tanks avec des bâtiments"),
        chapter=("Arena 3 · Sandstone Bazaar · from 1 000 trophies", "Arène 3 · Bazar de grès · dès 1 000 trophées"),
        intro=("Some troops only hit buildings and towers. They ignore your troops completely: a well-placed building "
               "turns them away from your tower and walks them through the fire of both towers.",
               "Certaines troupes ne frappent que les bâtiments et les tours. Elles ignorent complètement tes troupes : un "
               "bâtiment bien placé les détourne de ta tour et les fait passer sous le tir des deux tours."),
        window=(13, 32),
        diagram=MY_TOWERS + [
            ("unit", "vault_giant", 14.5, 17.6, 1),
            ("arrow", 14.2, 18.4, 10.3, 22.0, RED),
            ("bld", "coin_cannon", 9.5, 22.5, 0),
            ("ring", 9.5, 22.5, 4.3, GREEN),
            ("arrow", 14.5, 18.4, 14.5, 23.0, "#888888"),
            ("label", 14.0, 21.0, "without it", "sans lui"),
            ("label", 9.5, 25.0, "Centre, 4 tiles from the river", "Au centre, à 4 cases de la rivière"),
        ],
        caption=("The giant would walk straight down to your right tower (grey). With the cannon in the centre it turns "
                 "inward and spends its whole life between both towers.",
                 "Le géant descendrait tout droit vers ta tour de droite (gris). Avec le canon au centre, il se tourne "
                 "vers l'intérieur et passe toute sa vie entre tes deux tours."),
        sections=[
            (("The pull spot", "Le point d'attraction"),
             ("Place a defensive building in the middle of your half, about 4 tiles below the river. Too high and they "
              "reach it fast; too low and they lock onto the tower first. The middle is in range of both towers.",
              "Pose un bâtiment défensif au milieu de ta moitié, environ 4 cases sous la rivière. Trop haut, ils "
              "l'atteignent vite ; trop bas, ils visent d'abord la tour. Le milieu est à portée des deux tours.")),
            (("Timing the building", "Le bon moment"),
             ("Place it the moment the tank crosses the bridge, not before: a building placed early has already lost "
              "health by the time it's needed, and your opponent sees it coming.",
              "Pose-le au moment où le tank traverse le pont, pas avant : un bâtiment posé trop tôt a déjà perdu de la "
              "vie quand il sert, et l'adversaire le voit venir.")),
            (("Fast building hunters", "Les chasseurs de bâtiments rapides"),
             ("The Sled Courier only hits buildings and jumps straight over the river, so it arrives fast. The same pull "
              "works: a building in the centre turns it away from your tower, but place it the moment it lands.",
              "Le Coursier à luge ne frappe que les bâtiments et saute directement par-dessus la rivière : il arrive vite. "
              "Le même piège marche : un bâtiment au centre le détourne de ta tour, mais pose-le dès qu'il atterrit.")),
            (("Spawners", "Les générateurs"),
             ("The Toy Chest makes soldiers over time. Behind your King Tower it is a steady stream of defenders; "
              "answer the enemy's with a spell that reaches both the chest and its troops.",
              "Le Coffre à jouets crée des soldats avec le temps. Derrière ta Tour du Roi, c'est un flot régulier de "
              "défenseurs ; réponds à celui de l'adversaire avec un sort qui touche le coffre et ses troupes.")),
        ],
        cards=["coin_cannon", "vault_giant"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 4
    dict(
        arena=4,
        title=("Air and anti-air", "L'air et l'anti-air"),
        chapter=("Arena 4 · Frozen Harbour · from 1 500 trophies", "Arène 4 · Port gelé · dès 1 500 trophées"),
        intro=("Flyers cross the river anywhere and most ground troops can't touch them. A deck with no answer to air "
               "loses to the first dragon it meets.",
               "Les volants traversent la rivière n'importe où et la plupart des troupes au sol ne peuvent pas les toucher. "
               "Un deck sans réponse aérienne perd contre le premier dragon venu."),
        window=(12, 32),
        diagram=MY_TOWERS + [
            ("unit", "frost_drakeling", 9.0, 15.8, 1),
            ("arrow", 9.0, 16.6, 13.0, 23.0, RED),
            ("label", 9.0, 13.6, "Flyers ignore the bridges", "Les volants ignorent les ponts"),
            ("unit", "coin_archers", 14.6, 28.0, 0), ("unit", "coin_archers", 15.4, 28.0, 0),
            ("ring", 15.0, 28.0, 1.1, GREEN),
            ("label", 15.0, 30.6, "Hits air: behind the tower", "Touche les airs : derrière la tour"),
        ],
        caption=("A drakeling flies straight at your tower. Troops that hit air, placed behind the tower, shoot it while "
                 "the tower helps; a ground-only troop would just watch.",
                 "Un Dragonnet de givre vole droit sur ta tour. Des troupes qui touchent les airs, posées derrière la tour, "
                 "la visent pendant que la tour aide ; une troupe qui ne frappe qu'au sol regarderait."),
        sections=[
            (("Two answers to air", "Deux réponses à l'air"),
             ("Keep at least two cards that hit air (archers, sprites, a building like the Thermal Beacon, or a spell). "
              "With only one, your opponent plays their flyer when it is out of your hand.",
              "Garde au moins deux cartes qui touchent les airs (archères, lutins, un bâtiment comme la Balise thermique, "
              "ou un sort). Avec une seule, l'adversaire joue son volant quand elle n'est pas dans ta main.")),
            (("Freeze for the finish", "Geler pour finir"),
             ("Winter Case freezes everything it touches. Freeze their defenders when your push reaches the tower, not "
              "before: the seconds of freeze are seconds of free damage.",
              "La Caisse d'hiver gèle tout ce qu'elle touche. Gèle leurs défenseurs quand ton attaque atteint la tour, "
              "pas avant : chaque seconde de gel est une seconde de dégâts gratuits.")),
            (("The beam that grows", "Le rayon qui grandit"),
             ("The Thermal Beacon's beam gets stronger the longer it holds one target: it melts tanks. Answer it with a "
              "stun (it resets) or many small troops (it keeps switching).",
              "Le rayon de la Balise thermique se renforce tant qu'il garde la même cible : il fait fondre les tanks. "
              "Réponds par un étourdissement (il repart à zéro) ou plein de petites troupes (il change sans cesse).")),
            (("Air decks", "Les decks aériens"),
             ("A deck of several flyers makes ground decks helpless, but a single good splash card that hits air "
              "(Pocket Bomber can't; Frost Wisp can) turns the tables. Check who answers what before you commit.",
              "Un deck de plusieurs volants rend les decks au sol impuissants, mais une bonne carte de zone qui touche "
              "les airs change tout. Vérifie qui répond à quoi avant de t'engager.")),
        ],
        cards=["frost_drakeling", "thermal_beacon"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 5
    dict(
        arena=5,
        title=("Reading their Rubium", "Lire leur Rubium"),
        chapter=("Arena 5 · Gilded Vault · from 2 000 trophies", "Arène 5 · Chambre forte dorée · dès 2 000 trophées"),
        intro=("You can't see your opponent's Rubium, but you can count it. Every card they play has a cost you know. "
               "The panel on the right counts for you: attack when they are low.",
               "Tu ne vois pas le Rubium adverse, mais tu peux le compter. Chaque carte jouée a un coût connu. Le panneau "
               "de droite compte pour toi : attaque quand il est bas."),
        window=(14, 32),
        diagram=MY_TOWERS + [
            ("unit", "golden_golem", 9.0, 30.6, 0),
            ("arrow", 9.0, 29.6, 14.0, 18.5, GOLD),
            ("label", 9.0, 26.5, "A big tank from behind the King", "Un gros tank depuis derrière le Roi"),
            ("unit", "jackpot_princess", 12.0, 24.0, 0),
            ("label", 12.5, 21.6, "support joins when it passes", "le soutien le rejoint au passage"),
        ],
        caption=("Behind your King Tower, a slow tank takes the whole width of your half to walk to the bridge: plenty of "
                 "Rubium to build support behind it.",
                 "Derrière ta Tour du Roi, un tank lent met toute ta moitié à atteindre le pont : de quoi accumuler du "
                 "Rubium pour le soutien derrière lui."),
        sections=[
            (("Count, then strike", "Compte, puis frappe"),
             ("They just spent 7 on a push? For a few seconds they have almost nothing. Defend cheaply, then attack the "
              "other lane at once: they can't answer both.",
              "Il vient de dépenser 7 dans une attaque ? Pendant quelques secondes, il n'a presque plus rien. Défends à "
              "petit prix, puis attaque l'autre couloir tout de suite : il ne peut pas répondre aux deux.")),
            (("Never full, never empty", "Jamais plein, jamais vide"),
             ("At 10 you lose Rubium; at 0 you can't answer. Keep enough for your best defence while you attack, and "
              "play a cheap card before you hit 10.",
              "À 10, tu perds du Rubium ; à 0, tu ne peux pas répondre. Garde de quoi faire ta meilleure défense pendant "
              "que tu attaques, et joue une carte pas chère avant d'arriver à 10.")),
            (("Legendaries", "Les Légendaires"),
             ("Burrow Banker digs anywhere on the arena from your King Tower; Pickpocket dashes at targets and can't be "
              "hurt while dashing; Jackpot Princess hits groups from very far. Each rewards a plan more than a panic play.",
              "Le Banquier fouisseur creuse jusqu'à n'importe quel point de l'arène depuis ta Tour du Roi ; le Pickpocket "
              "fonce sur ses cibles et ne peut pas être touché pendant sa course ; la Princesse du jackpot frappe les "
              "groupes de très loin. Chacune récompense un plan plus qu'un coup de panique.")),
            (("Double Rubium", "Rubium double"),
             ("In the last minute everything comes twice as fast. Big pushes become possible: save your best card for "
              "then, when your opponent may have spent theirs.",
              "Dans la dernière minute, tout arrive deux fois plus vite. Les grosses attaques deviennent possibles : garde "
              "ta meilleure carte pour ce moment, quand l'adversaire a peut-être dépensé la sienne.")),
        ],
        cards=["burrow_banker", "jackpot_princess"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 6
    dict(
        arena=6,
        title=("Beatdown: building a real push", "Beatdown : monter une vraie attaque"),
        chapter=("Arena 6 · Neon Foundry · from 2 500 trophies", "Arène 6 · Fonderie néon · dès 2 500 trophées"),
        intro=("A push is a tank in front and damage behind it, arriving together. One card at a time is easy to stop; "
               "three cards arriving at once are not.",
               "Une attaque, c'est un tank devant et des dégâts derrière, qui arrivent ensemble. Une carte à la fois, c'est "
               "facile à arrêter ; trois cartes en même temps, non."),
        window=(4, 24),
        diagram=[("tower", "princess", 3.5, 6.5, 1), ("tower", "princess", 14.5, 6.5, 1), ("tower", "king", 9, 3, 1),
                 ("unit", "foundry_titan", 14.5, 12.0, 0),
                 ("unit", "arc_wagon", 14.5, 15.2, 0),
                 ("unit", "spark_drone", 13.4, 14.2, 0),
                 ("arrow", 14.5, 11.0, 14.5, 8.6, GOLD),
                 ("label", 10.8, 12.0, "the tank takes the hits", "le tank encaisse"),
                 ("label", 10.6, 15.6, "damage behind it", "les dégâts derrière"),
                 ("ring", 14.5, 6.5, 2.4, RED)],
        caption=("The Foundry Titan walks first; the Arc Wagon and a drone follow two tiles behind. The tower shoots the "
                 "titan while the wagon's charged shots hit the tower.",
                 "Le Titan de la fonderie passe devant ; le Chariot à arc et un drone suivent deux cases derrière. La tour "
                 "tire sur le titan pendant que les tirs chargés du chariot frappent la tour."),
        sections=[
            (("When to start", "Quand commencer"),
             ("Start a big push at 9 or 10 Rubium, with the tank at the back of your side. By the time it reaches the "
              "bridge you have enough for the support. Starting at 4 is how pushes die alone.",
              "Lance une grosse attaque à 9 ou 10 de Rubium, le tank au fond de ton côté. Quand il atteint le pont, tu as "
              "de quoi poser le soutien. Commencer à 4, c'est comme ça qu'une attaque meurt seule.")),
            (("Support that matters", "Un soutien qui compte"),
             ("Behind a tank, the best support kills what defends: splash against groups, air hitters against flyers. "
              "Ember Spirits clear a swarm in one jump.",
              "Derrière un tank, le meilleur soutien tue ce qui défend : de la zone contre les groupes, des troupes "
              "anti-air contre les volants. Les Esprits de braise nettoient une nuée en un saut.")),
            (("Siege from your side", "Le siège depuis ton côté"),
             ("The Conduit Mortar shoots across the river from your half. Defend it, and the enemy tower slowly falls. "
              "Against it, send something that reaches it fast, or a spell.",
              "Le Mortier conduit tire par-dessus la rivière depuis ta moitié. Protège-le, et la tour ennemie tombe "
              "lentement. Contre lui, envoie une troupe rapide, ou un sort.")),
            (("Big spells", "Les gros sorts"),
             ("Lightning Ledger strikes the three toughest targets in its circle and stuns them. Use it on their support "
              "behind a tank, or on a tower that is almost down.",
              "Le Registre foudroyant frappe les trois cibles les plus solides de son cercle et les étourdit. Utilise-le "
              "sur le soutien derrière un tank, ou sur une tour presque à terre.")),
        ],
        cards=["foundry_titan", "arc_wagon"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 7
    dict(
        arena=7,
        title=("Control and timing", "Contrôle et timing"),
        chapter=("Arena 7 · Storm Spire · from 3 000 trophies", "Arène 7 · Flèche des orages · dès 3 000 trophées"),
        intro=("Control decks win by defending perfectly and chipping towers with small, safe attacks. Their weapons "
               "are spells and timing: a stun at the right moment beats a stronger card.",
               "Les decks de contrôle gagnent en défendant parfaitement et en grignotant les tours avec de petites attaques "
               "sûres. Leurs armes : les sorts et le timing. Un étourdissement au bon moment bat une carte plus forte."),
        window=(12, 32),
        diagram=MY_TOWERS + [
            ("unit", "storm_riders", 7.6, 18.8, 1), ("unit", "storm_riders", 8.6, 18.4, 1), ("unit", "storm_riders", 9.6, 18.8, 1),
            ("unit", "storm_riders", 10.6, 18.4, 1),
            ("ring", 9.0, 21.0, 2.0, PINK),
            ("arrow", 7.6, 19.3, 8.6, 20.6, PINK), ("arrow", 10.6, 18.9, 9.4, 20.5, PINK),
            ("label", 9.0, 23.6, "Whirlwind pulls them together", "Le Tourbillon les rassemble"),
            ("bld", "lightning_rod", 9.0, 25.0, 0),
        ],
        caption=("A row of riders spread across the lane. Whirlwind drags them into one spot; then a single splash or "
                 "spell finishes all of them.",
                 "Une rangée de cavaliers étalée dans le couloir. Le Tourbillon les ramène en un point ; un seul coup de "
                 "zone ou un sort les achève tous."),
        sections=[
            (("Stuns reset", "Les étourdissements remettent à zéro"),
             ("A stun stops a troop and resets charges and growing beams. Save Static Snap for a charging troop (the "
              "Crystal Lancer hits twice as hard after a run) or a Thermal Beacon at full power.",
              "Un étourdissement arrête une troupe et annule les charges et les rayons qui grandissent. Garde la Décharge "
              "statique pour une troupe qui charge (le Lancier de cristal frappe deux fois plus fort après une course) ou "
              "une Balise thermique à pleine puissance.")),
            (("Combine spells", "Combine les sorts"),
             ("Pull, then hit: Whirlwind gathers a group so your next spell or splash troop catches everyone. Two cheap "
              "cards that work together beat one big card.",
              "Attirer, puis frapper : le Tourbillon rassemble un groupe pour que ton sort ou ta troupe de zone suivante "
              "touche tout le monde. Deux cartes pas chères qui s'entraident battent une grosse carte.")),
            (("Chip damage", "Grignoter"),
             ("Control doesn't need big pushes. A cheap troop that survives your defence and takes 300 off a tower, "
              "every minute, wins on crowns at 3:00.",
              "Le contrôle n'a pas besoin de grosses attaques. Une troupe pas chère qui survit à ta défense et retire 300 "
              "à une tour, chaque minute, gagne aux couronnes à 3:00.")),
            (("Storm cards", "Les cartes d'orage"),
             ("Storm Riders jump the river and only hit buildings: fast pressure that a building in the centre pulls "
              "away. Battering Key rams the first building it meets and leaves two brawlers behind.",
              "Les Cavaliers d'orage sautent la rivière et ne frappent que les bâtiments : une pression rapide qu'un "
              "bâtiment au centre détourne. La Clé-bélier enfonce le premier bâtiment rencontré et laisse deux bagarreurs.")),
        ],
        cards=["whirlwind", "storm_riders"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 8
    dict(
        arena=8,
        title=("Cycle: out-thinking their answer", "Le cycle : déjouer leur réponse"),
        chapter=("Arena 8 · Crystal Caverns · from 3 500 trophies", "Arène 8 · Cavernes de cristal · dès 3 500 trophées"),
        intro=("Every card they played is shown on the left; the dim ones were played in their last 4 moves, so they "
               "cannot be in their hand. Attack the moment their answer is out of reach.",
               "Chaque carte jouée par l'adversaire est affichée à gauche ; les grisées datent de ses 4 derniers coups, "
               "elles ne peuvent donc pas être dans sa main. Attaque dès que sa réponse est hors de portée."),
        window=(12, 32),
        diagram=MY_TOWERS + [
            ("unit", "crystal_lancer", 3.5, 19.0, 0),
            ("arrow", 3.5, 18.2, 3.5, 13.6, GOLD),
            ("label", 9.0, 14.6, "Their building was just played: it is 4 cards away",
             "Leur bâtiment vient d'être joué : il est à 4 cartes"),
            ("label", 9.0, 21.2, "Your win condition goes now", "Ta carte de victoire part maintenant"),
            ("bld", "rubium_well", 9.0, 30.6, 0),
            ("label", 13.0, 30.6, "a well builds Rubium", "un puits fait du Rubium"),
        ],
        caption=("They used their building on your last push. For the next four plays it can't come back: that's your "
                 "window to send the win condition.",
                 "Ils ont utilisé leur bâtiment sur ta dernière attaque. Pendant leurs quatre prochains coups, il ne peut "
                 "pas revenir : c'est ta fenêtre pour envoyer ta carte de victoire."),
        sections=[
            (("Cheap cycle", "Le cycle pas cher"),
             ("A deck averaging under 3.2 Rubium gets its best card back quickly. Play two cheap cards to bring your win "
              "condition round again before their answer returns.",
              "Un deck à moins de 3,2 de Rubium en moyenne récupère vite sa meilleure carte. Joue deux cartes pas chères "
              "pour faire revenir ta carte de victoire avant que leur réponse ne revienne.")),
            (("Mythics", "Les Mythiques"),
             ("A Mythic has an ability (Q or its button) that costs Rubium and recharges. Crystal Monarch's prism is "
              "best used when the enemy has just committed: an ability at the wrong time is Rubium thrown away.",
              "Une Mythique a une capacité (Q ou son bouton) qui coûte du Rubium et se recharge. Le prisme du Monarque de "
              "cristal sert au mieux quand l'ennemi vient de s'engager : une capacité au mauvais moment, c'est du "
              "Rubium jeté.")),
            (("Pumps and risk", "Les pompes et le risque"),
             ("The Rubium Well pays back over time, but it costs 6 now. Play it only when they can't punish you, and "
              "never when their big push is coming.",
              "Le Puits de Rubium se rembourse avec le temps, mais il coûte 6 tout de suite. Joue-le seulement quand ils "
              "ne peuvent pas te punir, et jamais quand leur grosse attaque arrive.")),
            (("Guards and shields", "Gardes et boucliers"),
             ("Crystal Guards carry a shield that takes one whole hit. Small spells only break the shield: answer them "
              "with troops, or splash twice.",
              "Les Gardes de cristal ont un bouclier qui encaisse un coup entier. Les petits sorts ne cassent que le "
              "bouclier : réponds avec des troupes, ou de la zone deux fois.")),
        ],
        cards=["crystal_lancer", "crystal_monarch"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 9
    dict(
        arena=9,
        title=("Split pressure and the long game", "La pression des deux côtés"),
        chapter=("Arena 9 · Starfall Observatory · from 4 000 trophies", "Arène 9 · Observatoire des étoiles filantes · dès 4 000 trophées"),
        intro=("At this level everyone defends well. You win by making them defend in two places at once, or by "
               "attacking from where they can't reach.",
               "À ce niveau, tout le monde défend bien. Tu gagnes en les obligeant à défendre à deux endroits à la fois, "
               "ou en attaquant d'où ils ne peuvent pas t'atteindre."),
        window=(4, 30),
        diagram=[("tower", "princess", 3.5, 6.5, 1), ("tower", "princess", 14.5, 6.5, 1), ("tower", "king", 9, 3, 1),
                 ("tower", "princess", 3.5, 25.5, 0), ("tower", "princess", 14.5, 25.5, 0),
                 ("unit", "rune_roller", 3.5, 13.0, 0), ("arrow", 3.5, 12.2, 3.5, 8.8, GOLD),
                 ("unit", "nova_wyrm", 14.5, 13.0, 0), ("arrow", 14.5, 12.2, 14.5, 8.8, GOLD),
                 ("label", 9.0, 11.0, "Both lanes at once", "Les deux couloirs à la fois"),
                 ("bld", "star_ballista", 9.0, 19.0, 0),
                 ("arrow", 9.0, 18.0, 13.6, 7.8, PINK),
                 ("label", 9.0, 21.0, "The ballista hits from your side", "La baliste frappe depuis ton côté")],
        caption=("A roller on the left, a wyrm on the right: every Rubium they spend on one lane is missing on the other. "
                 "The Star Ballista hits towers from 11 tiles away.",
                 "Un rouleau à gauche, un wyrm à droite : chaque Rubium dépensé d'un côté manque de l'autre. La Baliste "
                 "stellaire touche les tours à 11 cases."),
        sections=[
            (("Split, don't spread", "Diviser, pas éparpiller"),
             ("A split push works when each side is a real threat. Two weak half-attacks are just two easy defences. Send "
              "the cheaper threat first so they spend, then the strong one.",
              "Une attaque divisée marche quand chaque côté est une vraie menace. Deux demi-attaques faibles, ce sont "
              "deux défenses faciles. Envoie d'abord la menace la moins chère pour les faire dépenser, puis la forte.")),
            (("Rolling stones", "Les pierres qui roulent"),
             ("Rune Roller's stone and the Nebula Log roll through every ground troop in a line and knock them back: "
              "perfect against groups and pushes stacked in one lane.",
              "La pierre du Rouleur de runes et la Bûche nébuleuse roulent à travers toutes les troupes au sol d'une ligne "
              "et les repoussent : parfait contre les groupes et les attaques empilées dans un couloir.")),
            (("Heal the push", "Soigner l'attaque"),
             ("The Starlight Medic heals the troops around it. Behind a tank, the tank lasts far longer; alone, the medic "
              "is easy prey.",
              "La Soigneuse étoilée soigne les troupes autour d'elle. Derrière un tank, il tient bien plus longtemps ; "
              "seule, la soigneuse est une proie facile.")),
            (("Comets", "Les comètes"),
             ("Comet Shower calls sprites from the sky over several seconds: it controls a whole area. Cast it where "
              "their push will be, not where it is.",
              "La Pluie de comètes appelle des lutins du ciel pendant plusieurs secondes : elle contrôle toute une zone. "
              "Lance-la là où leur attaque sera, pas là où elle est.")),
        ],
        cards=["rune_roller", "star_ballista"],
    ),
    # ------------------------------------------------------------------------------------------ Arena 10
    dict(
        arena=10,
        title=("Mastery: Surge, overtime and mind games", "Maîtrise : Surcharge, prolongation et bluff"),
        chapter=("Arena 10 · The Rubenium Core · from 4 500 trophies", "Arène 10 · Le Noyau de Rubenium · dès 4 500 trophées"),
        intro=("The last arena, the strongest opponents. Small edges decide everything: one Surge at the right time, one "
               "tower in overtime, one card they didn't expect.",
               "La dernière arène, les adversaires les plus forts. De petits écarts décident de tout : une Surcharge au bon "
               "moment, une tour en prolongation, une carte inattendue."),
        window=(3, 22),
        diagram=[("tower", "princess", 14.5, 6.5, 1), ("tower", "king", 9, 3, 1),
                 ("zone", 1.0, 5.0, 5.5, 5.0, GREEN),
                 ("label", 3.6, 4.4, "The pocket", "La poche"),
                 ("label", 3.6, 11.0, "Their left tower fell: place here", "Leur tour gauche est tombée : pose ici"),
                 ("unit", "core_legion", 3.4, 8.0, 0),
                 ("arrow", 4.2, 7.4, 7.2, 4.2, GOLD),
                 ("label", 9.0, 16.0, "Surge ready: your next card costs 2 less", "Surcharge prête : ta prochaine carte coûte 2 de moins")],
        caption=("Once a Princess Tower falls, you may place troops in the pocket in front of where it stood, right next "
                 "to the King. Every attack from there is a threat to win.",
                 "Quand une Tour de princesse tombe, tu peux poser des troupes dans la poche devant son emplacement, juste "
                 "à côté du Roi. Chaque attaque depuis là menace de gagner."),
        sections=[
            (("Plan the Surge", "Prévoir la Surcharge"),
             ("Destroy 14 Rubium of enemy troops and your next card costs 2 less, once per battle. Spend it on your most "
              "expensive card, in double Rubium, for a push they can't match.",
              "Détruis 14 Rubium de troupes ennemies et ta prochaine carte coûte 2 de moins, une fois par combat. "
              "Utilise-la sur ta carte la plus chère, en Rubium double, pour une attaque qu'ils ne peuvent pas suivre.")),
            (("Overtime", "La prolongation"),
             ("Sudden death: the first tower to fall wins, and Rubium comes three times as fast. A tower at low health is "
              "a target for any spell. Defend first; one clean counter-push wins it.",
              "Mort subite : la première tour qui tombe gagne, et le Rubium arrive trois fois plus vite. Une tour basse "
              "est la cible de n'importe quel sort. Défends d'abord ; une contre-attaque propre suffit.")),
            (("Show nothing", "Ne rien montrer"),
             ("Your opponent learns your deck as you play it. Hold your key answer until it is needed and open with a "
              "card that tells them little.",
              "L'adversaire apprend ton deck à mesure que tu joues. Garde ta réponse clé jusqu'au moment où il la faut et "
              "commence par une carte qui en dit peu.")),
            (("The Core's Mythics", "Les Mythiques du Noyau"),
             ("Core Warden and Vault Phantom are the strongest single cards in the game, and the most punished when "
              "wasted. Vault Phantom can phase through a defence; Core Warden holds a lane alone. Bait their answer first.",
              "Le Gardien du Noyau et le Fantôme du coffre sont les cartes les plus fortes du jeu, et les plus punies "
              "quand elles sont gâchées. Le Fantôme peut traverser une défense ; le Gardien tient un couloir seul. "
              "Appâte d'abord leur réponse.")),
        ],
        cards=["core_warden", "overflow"],
    ),
]
