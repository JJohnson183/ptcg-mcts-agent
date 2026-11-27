"""Heuristic scorer: gives every option a number, so an agent can play the best ones.

Course link (Slides 1.2, 2.2): used greedily on its own this is a reflex agent, choosing from the current
board with fixed condition-action rules. Inside search the same scores are the move prior and the playout
policy, the way a heuristic guides best-first search toward promising nodes first.
"""

from cg.api import (
    AreaType,
    CardType,
    EnergyType,
    Observation,
    OptionType,
    SelectContext,
    SelectType,
    to_observation_class,
)
from ptcg.engine import ATTACKS_BY_ID, CARDS_BY_ID

#===================== Card facts ====================#

# Names of Pokémon that evolve into an ex or Mega ex: the deck's main attacker line
MAIN_LINE_NAMES = {c.evolvesFrom for c in CARDS_BY_ID.values() if (c.ex or c.megaEx) and c.evolvesFrom}

# Supporters that are only worth it when a knockout follows (gust effects)
GUST_SUPPORTERS = {"Boss’s Orders"}
# Supporters that throw away the current hand, so they wait until the hand is nearly spent
HAND_DISCARD_SUPPORTERS = {"Carmine", "Larry’s Skill"}
# Items with a narrow use, scored by their own rule instead of the generic "search item" score
SWITCH_ITEMS = {"Switch"}
DAMAGE_BOOST_ITEMS = {"Premium Power Pro"}
DAMAGE_BOOST = 30
# Cards each draw Supporter takes from the deck (net), to avoid decking out; unknown Supporters count as 2
SUPPORTER_DRAWS = {"Carmine": 5, "Lillie's Determination": 3, "Larry’s Skill": 3, "Dawn": 3, "Crispin": 2,
                   "Canari": 4, "Brock’s Scouting": 2}
SAFE_DECK = 4  # keep at least this many cards in the deck after a voluntary draw

# Main-phase scores (higher goes first). An attack ends the turn, so anything worth doing first scores above 350
SCORE_BENCH_EMPTY = 1000
SCORE_EVOLVE = 900
SCORE_SEARCH_ITEM = 800
SCORE_SUPPORTER = 700
SCORE_ABILITY = 650
SCORE_BENCH_UNDER_3 = 600
SCORE_ATTACH = 500
SCORE_SETUP_PLAY = 400  # extra Basics, stadiums, tools and other plays that help before attacking
SCORE_RETREAT = 300
SCORE_END = 0


def card(card_id: int):
    """Return the CardData for a card ID."""
    return CARDS_BY_ID[card_id]


def is_type(card_id: int, card_type: CardType) -> bool:
    """Return True if the card is of this CardType."""
    return card(card_id).cardType == card_type


def prize_value(card_id: int) -> int:
    """Return how many prize cards knocking out this Pokémon gives: 3 for Mega ex, 2 for ex, else 1."""
    data = card(card_id)
    return 3 if data.megaEx else 2 if data.ex else 1


#===================== Energy and damage ====================#

def missing_energy(attached: list[int], cost: list[int]) -> int:
    """Return how many more energy units the attached energy needs to pay the cost (0 means payable)."""
    # 1) Typed costs first, each paid by the same type or a rainbow energy
    pool = list(attached)
    missing = 0
    colorless = 0
    for need in cost:
        if need == EnergyType.COLORLESS:
            colorless += 1
            continue
        if need in pool:
            pool.remove(need)
        elif EnergyType.RAINBOW in pool:
            pool.remove(EnergyType.RAINBOW)
        elif need in (EnergyType.PSYCHIC, EnergyType.DARKNESS) and EnergyType.TEAM_ROCKET in pool:
            pool.remove(EnergyType.TEAM_ROCKET)
        else:
            missing += 1

    # 2) Colorless costs take whatever is left
    return missing + max(0, colorless - len(pool))


def attack_ready(pokemon, attack_id: int) -> bool:
    """Return True if the Pokémon's attached energy pays for this attack."""
    return missing_energy(pokemon.energies, ATTACKS_BY_ID[attack_id].energies) == 0


def energy_gap(pokemon) -> int:
    """Return the fewest energy units the Pokémon still needs for any attack that deals damage (99 if none)."""
    gaps = [missing_energy(pokemon.energies, ATTACKS_BY_ID[a].energies)
            for a in card(pokemon.id).attacks if ATTACKS_BY_ID[a].damage > 0]
    return min(gaps, default=99)


def base_damage(attack_id: int, attacker_id: int, defender_id: int) -> int:
    """Return the attack's printed damage after Weakness (x2) and Resistance (-30); card effects are ignored."""
    damage = ATTACKS_BY_ID[attack_id].damage
    attacker_type = card(attacker_id).energyType
    defender = card(defender_id)
    if damage > 0 and defender.weakness == attacker_type:
        damage *= 2
    if damage > 0 and defender.resistance == attacker_type:
        damage = max(0, damage - 30)
    return damage


def best_ready_damage(attacker, defender) -> int:
    """Return the largest damage the attacker can deal to the defender with attacks it can pay for now (0 if none)."""
    if attacker is None or defender is None:
        return 0
    return max((base_damage(a, attacker.id, defender.id) for a in card(attacker.id).attacks if attack_ready(attacker, a)),
               default=0)


def best_damage_if_powered(attacker, defender) -> int:
    """Return the largest damage the attacker could deal once fully powered (used to judge threats)."""
    if attacker is None or defender is None:
        return 0
    return max((base_damage(a, attacker.id, defender.id) for a in card(attacker.id).attacks), default=0)


#===================== Board helpers ====================#

class Board:
    """Read-only view of one decision: the chooser's side, the opponent's side and the selection."""

    def __init__(self, observation: Observation):
        self.observation = observation
        self.state = observation.current
        self.select = observation.select
        self.me_index = self.state.yourIndex
        self.me = self.state.players[self.me_index]
        self.opp = self.state.players[1 - self.me_index]
        self.my_active = self.me.active[0] if self.me.active else None
        self.opp_active = self.opp.active[0] if self.opp.active else None
        self.hand_ids = [c.id for c in (self.me.hand or [])]
        self.in_play = [p for p in [self.my_active] + list(self.me.bench) if p is not None]
        self.in_play_names = {card(p.id).name for p in self.in_play}

    def pokemon_at(self, area: int, index: int, player: int):
        """Return the Pokémon in a player's Active Spot or Bench slot, or None."""
        side = self.state.players[player]
        if area == AreaType.ACTIVE:
            return side.active[index] if index < len(side.active) else None
        if area == AreaType.BENCH:
            return side.bench[index] if index < len(side.bench) else None
        return None

    def card_id_at(self, area: int, index: int, player: int) -> int | None:
        """Return the card ID at a position in any zone, or None if it's face-down or unknown."""
        side = self.state.players[player] if player is not None else self.me
        zone = None
        if area == AreaType.DECK:
            zone = self.select.deck
        elif area == AreaType.HAND:
            zone = side.hand
        elif area == AreaType.DISCARD:
            zone = side.discard
        elif area in (AreaType.ACTIVE, AreaType.BENCH):
            pokemon = self.pokemon_at(area, index, player)
            return pokemon.id if pokemon is not None else None
        elif area == AreaType.PRIZE:
            zone = side.prize
        elif area == AreaType.STADIUM:
            zone = self.state.stadium
        elif area == AreaType.LOOKING:
            zone = self.state.looking
        if zone is None or index is None or index >= len(zone) or zone[index] is None:
            return None
        return zone[index].id

    def evolution_needed(self, card_id: int) -> bool:
        """Return True if the card evolves from a Pokémon we have in play and no copy of it is in hand."""
        data = card(card_id)
        return (data.evolvesFrom in self.in_play_names
                and card_id not in self.hand_ids)

    def has_ready_bench_attacker(self) -> bool:
        """Return True if a benched Pokémon can attack right now."""
        return any(best_ready_damage(p, self.opp_active) > 0 for p in self.me.bench)

    def basics_in_hand(self) -> int:
        """Return how many Basic Pokémon are in hand."""
        return sum(1 for i in self.hand_ids if is_type(i, CardType.POKEMON) and card(i).basic)


#===================== Main phase ====================#

def score_play(board: Board, option) -> float:
    """Score playing a card from hand: Pokémon to the Bench, Items, Supporters, Stadiums, Tools."""
    card_id = board.hand_ids[option.index]
    data = card(card_id)
    bench_size = len(board.me.bench)

    # 1) Basic Pokémon to the Bench
    if data.cardType == CardType.POKEMON:
        if bench_size >= board.me.benchMax:
            return -1
        main_line = 20 if data.name in MAIN_LINE_NAMES else 0
        if bench_size == 0:
            return SCORE_BENCH_EMPTY + main_line
        if bench_size < 3:
            return SCORE_BENCH_UNDER_3 + main_line
        return SCORE_SETUP_PLAY + main_line

    # 2) Supporters
    if data.cardType == CardType.SUPPORTER:
        if data.name in GUST_SUPPORTERS:
            return SCORE_SUPPORTER if gust_sets_up_knockout(board) else -1
        hand_left = len(board.hand_ids) - 1
        if board.me.deckCount - SUPPORTER_DRAWS.get(data.name, 2) < SAFE_DECK:
            return -1  # would risk decking out
        if data.name in HAND_DISCARD_SUPPORTERS:
            return SCORE_SUPPORTER if hand_left <= 2 else 150
        return SCORE_SUPPORTER if hand_left <= 4 else SCORE_SETUP_PLAY - 50

    # 3) Items with narrow uses
    if data.name in SWITCH_ITEMS:
        return SCORE_RETREAT + 50 if retreat_helps(board) else -1
    if data.name in DAMAGE_BOOST_ITEMS:
        return SCORE_SETUP_PLAY + 50 if boost_helps(board) else -1

    # 4) Stadiums: play one if none is out or the opponent's is
    if data.cardType == CardType.STADIUM:
        stadium = board.state.stadium
        if stadium and stadium[0].playerIndex == board.me_index:
            return -1
        return SCORE_SETUP_PLAY

    # 5) Tools go on before attacking
    if data.cardType == CardType.TOOL:
        return SCORE_SETUP_PLAY + 30

    # 6) Other Items search, draw or recover cards
    if data.cardType == CardType.ITEM:
        if board.me.deckCount <= SAFE_DECK:
            return -1  # searching thins a nearly empty deck
        needs_piece = bench_size < 3 or any(board.evolution_needed(c.cardId) for c in CARDS_BY_ID.values()
                                            if c.evolvesFrom in board.in_play_names)
        return SCORE_SEARCH_ITEM if needs_piece else SCORE_SETUP_PLAY + 20

    return SCORE_SETUP_PLAY - 100


def gust_sets_up_knockout(board: Board) -> bool:
    """Return True if our Active can knock out one of the opponent's Benched Pokémon right now."""
    return any(best_ready_damage(board.my_active, p) >= p.hp for p in board.opp.bench)


def boost_helps(board: Board) -> bool:
    """Return True if a damage boost turns our Active's attack into a knockout this turn."""
    damage = best_ready_damage(board.my_active, board.opp_active)
    if damage == 0 or board.opp_active is None:
        return False
    return damage < board.opp_active.hp <= damage + DAMAGE_BOOST


def retreat_helps(board: Board) -> bool:
    """Return True if the Active can't attack (or is about to be knocked out) and a benched Pokémon can."""
    if board.my_active is None or not board.has_ready_bench_attacker():
        return False
    can_attack = best_ready_damage(board.my_active, board.opp_active) > 0
    threatened = best_damage_if_powered(board.opp_active, board.my_active) >= board.my_active.hp
    return not can_attack or threatened


def score_attach(board: Board, option) -> float:
    """Score attaching a card from hand to a Pokémon: energy where it gets closest to attacking, tools before attacks."""
    card_id = board.card_id_at(option.area, option.index, board.me_index)
    target = board.pokemon_at(option.inPlayArea, option.inPlayIndex, board.me_index)
    if card_id is None or target is None:
        return SCORE_ATTACH - 100
    data = card(card_id)

    # 1) Tools
    if data.cardType == CardType.TOOL:
        return SCORE_SETUP_PLAY + 30 + (20 if option.inPlayArea == AreaType.ACTIVE else 0)

    # 2) Energy: useful if it brings any damaging attack closer, best if it pays for a new one right now
    energy_type = data.energyType if data.cardType == CardType.BASIC_ENERGY else EnergyType.RAINBOW
    target_after = list(target.energies) + [energy_type]
    damaging = [ATTACKS_BY_ID[a] for a in card(target.id).attacks if ATTACKS_BY_ID[a].damage > 0]
    gaps = [(missing_energy(target.energies, a.energies), missing_energy(target_after, a.energies), a.damage)
            for a in damaging]
    closer = [(b, a, dmg) for b, a, dmg in gaps if a < b]
    after = min((a for b, a, dmg in closer), default=99)
    score = SCORE_ATTACH
    if not closer:
        score -= 250  # doesn't bring any attack closer
    newly_paid = max((dmg for b, a, dmg in closer if a == 0), default=0)
    if option.inPlayArea == AreaType.ACTIVE and newly_paid:
        score += 60 + newly_paid / 10  # lets the Active use a (stronger) attack this turn
    if card(target.id).name in MAIN_LINE_NAMES or card(target.id).megaEx or card(target.id).ex:
        score += 40
    score -= 5 * after
    return score


def score_evolve(board: Board, option) -> float:
    """Score evolving: always good, best on the main attacker's line and the Active."""
    card_id = board.card_id_at(option.area, option.index, board.me_index)
    if card_id is None:
        return SCORE_EVOLVE
    data = card(card_id)
    bonus = 50 if (data.megaEx or data.ex) else 0
    bonus += 10 if option.inPlayArea == AreaType.ACTIVE else 0
    return SCORE_EVOLVE + bonus


def score_attack(board: Board, option, simulated: dict | None) -> float:
    """Score an attack: a knockout is 200 + 50 per prize, otherwise 100 + damage / 10 (capped at 350)."""
    # 1) Use the engine's result when it was simulated, else printed damage with Weakness and Resistance
    if simulated is not None and option.attackId in simulated:
        damage, prizes = simulated[option.attackId]
    else:
        damage = base_damage(option.attackId, board.my_active.id, board.opp_active.id) if board.opp_active else 0
        prizes = prize_value(board.opp_active.id) if board.opp_active and damage >= board.opp_active.hp else 0

    # 2) Knockouts first, by prizes taken
    if prizes > 0:
        return min(350, 200 + 50 * prizes)
    return min(199, 100 + damage / 10)


def score_main(board: Board, option, simulated: dict | None) -> float:
    """Score one main-phase option."""
    kind = option.type
    if kind == OptionType.PLAY:
        return score_play(board, option)
    if kind == OptionType.ATTACH:
        return score_attach(board, option)
    if kind == OptionType.EVOLVE:
        return score_evolve(board, option)
    if kind == OptionType.ABILITY:
        if board.me.deckCount <= SAFE_DECK + 2:
            return -1  # most abilities draw or search; don't deck out
        return SCORE_ABILITY if len(board.hand_ids) < 8 else SCORE_SETUP_PLAY - 200
    if kind == OptionType.RETREAT:
        return SCORE_RETREAT if retreat_helps(board) else -1
    if kind == OptionType.ATTACK:
        return score_attack(board, option, simulated)
    if kind == OptionType.END:
        return SCORE_END
    return -1  # DISCARD a card in play and anything new


#===================== Sub-choices ====================#

def own_promote_score(board: Board, pokemon, setup: bool) -> float:
    """Score putting one of our Pokémon into the Active Spot: one that attacks soon, sturdy if setting up."""
    if pokemon is None:
        return 0
    data = card(pokemon.id)
    score = 100 - 25 * min(energy_gap(pokemon), 4) + pokemon.hp / 10
    score += best_ready_damage(pokemon, board.opp_active) / 5
    if setup and data.name in MAIN_LINE_NAMES:
        score -= 40  # keep the main attacker's Basic safe on the Bench while it evolves
    score -= 5 * data.retreatCost
    return score


def opp_target_score(board: Board, pokemon) -> float:
    """Score one of the opponent's Pokémon as a target: knockouts first by prize value, else valuable targets."""
    if pokemon is None:
        return 0
    prizes = prize_value(pokemon.id)
    if best_ready_damage(board.my_active, pokemon) >= pokemon.hp:
        return 10000 + 1000 * prizes
    evolved = 200 if pokemon.preEvolution else 0
    return prizes * 1000 + len(pokemon.energies) * 150 + evolved - pokemon.hp


def card_keep_value(board: Board, card_id: int | None) -> float:
    """Return how much a card is worth keeping in hand (low is fine to discard)."""
    if card_id is None:
        return 0
    data = card(card_id)
    copies = board.hand_ids.count(card_id)
    if data.cardType in (CardType.BASIC_ENERGY, CardType.SPECIAL_ENERGY):
        powered = board.in_play and all(energy_gap(p) == 0 for p in board.in_play)
        return 10 if powered or board.hand_ids.count(card_id) > 2 else 40
    if data.cardType == CardType.POKEMON:
        if data.evolvesFrom and data.evolvesFrom in board.in_play_names:
            return 100
        return 60 if data.basic and len(board.me.bench) < 3 else 35
    if data.cardType == CardType.SUPPORTER:
        return 25 if copies > 1 else 55
    if data.cardType == CardType.STADIUM:
        return 15
    return 30


def deck_pick_value(board: Board, card_id: int | None) -> float:
    """Score a card to take from the deck or discard into hand: missing evolution, Basic, Supporter, energy."""
    if card_id is None:
        return 1
    data = card(card_id)
    has_supporter = any(is_type(i, CardType.SUPPORTER) for i in board.hand_ids)
    has_energy = any(is_type(i, CardType.BASIC_ENERGY) for i in board.hand_ids)
    if data.cardType == CardType.POKEMON:
        if board.evolution_needed(card_id):
            return 900 + (50 if data.megaEx or data.ex else 0)
        if data.basic and len(board.me.bench) < 3:
            return 700 + (20 if data.name in MAIN_LINE_NAMES else 0)
        if data.evolvesFrom and card_id not in board.hand_ids:
            return 450
        return 200
    if data.cardType == CardType.SUPPORTER:
        return 500 if not has_supporter else 150
    if data.cardType in (CardType.BASIC_ENERGY, CardType.SPECIAL_ENERGY):
        return 400 if not has_energy else 250
    return 300


def option_pokemon(board: Board, option):
    """Return (Pokémon, owner) for an option that points at a Pokémon in play, else (None, None)."""
    owner = option.playerIndex if option.playerIndex is not None else board.me_index
    if option.area in (AreaType.ACTIVE, AreaType.BENCH):
        return board.pokemon_at(option.area, option.index, owner), owner
    return None, None


def score_card_option(board: Board, option, context: int) -> float:
    """Score one CARD option (a card or a Pokémon) for the current sub-choice context."""
    pokemon, owner = option_pokemon(board, option)
    mine = owner == board.me_index
    card_id = board.card_id_at(option.area, option.index, option.playerIndex if option.playerIndex is not None else board.me_index)

    # 1) Choosing which Pokémon goes Active, or where damage, gusts and effects land
    if context in (SelectContext.SETUP_ACTIVE_POKEMON, SelectContext.TO_ACTIVE, SelectContext.SWITCH):
        if option.area == AreaType.HAND and card_id is not None:
            return own_promote_score(board, _fake_pokemon(card_id), context == SelectContext.SETUP_ACTIVE_POKEMON)
        return own_promote_score(board, pokemon, False) if mine else opp_target_score(board, pokemon)
    if context in (SelectContext.DAMAGE_COUNTER, SelectContext.DAMAGE_COUNTER_ANY, SelectContext.DAMAGE,
                   SelectContext.EFFECT_TARGET, SelectContext.DEVOLVE):
        if pokemon is not None:
            return opp_target_score(board, pokemon) if not mine else -opp_target_score(board, pokemon)
        return 0
    if context in (SelectContext.HEAL, SelectContext.REMOVE_DAMAGE_COUNTER):
        return (pokemon.maxHp - pokemon.hp) if pokemon is not None and mine else 0

    # 2) Putting Pokémon on the Bench or into play: more is better, main line first
    if context in (SelectContext.SETUP_BENCH_POKEMON, SelectContext.TO_BENCH, SelectContext.TO_FIELD):
        if card_id is None:
            return 1
        return 100 + (20 if card(card_id).name in MAIN_LINE_NAMES else 0) + card(card_id).hp / 100

    # 3) Taking cards into hand (deck search, recovery)
    if context in (SelectContext.TO_HAND, SelectContext.ATTACH_TO, SelectContext.LOOK, SelectContext.NOT_MOVE):
        return deck_pick_value(board, card_id) if mine or option.area == AreaType.DECK else 1

    # 4) Attaching to one of our Pokémon: the one closest to attacking, main line first
    if context == SelectContext.ATTACH_FROM:
        if pokemon is None:
            return 1
        gap = energy_gap(pokemon)
        main_line = 50 if (card(pokemon.id).name in MAIN_LINE_NAMES or card(pokemon.id).megaEx) else 0
        return (10 if gap == 0 else 200 - 30 * min(gap, 4)) + main_line

    # 5) Discarding or putting back: our least useful cards, the opponent's most useful
    if context in (SelectContext.DISCARD, SelectContext.TO_DECK, SelectContext.TO_DECK_BOTTOM, SelectContext.TO_PRIZE):
        if not mine:
            return deck_pick_value(board, card_id)
        return 100 - card_keep_value(board, card_id)

    # 6) Evolution choices: evolve the Active and into ex first
    if context in (SelectContext.EVOLVES_FROM, SelectContext.EVOLVES_TO):
        target_id = pokemon.id if pokemon is not None else card_id
        if target_id is None:
            return 1
        return 100 + (50 if card(target_id).megaEx or card(target_id).ex else 0) + (20 if option.area == AreaType.ACTIVE else 0)
    if context == SelectContext.DETACH_FROM:
        return 0 if mine else opp_target_score(board, pokemon)
    return 0


class _FakePokemon:
    """Stand-in Pokémon for a card still in hand, so setup choices can be scored like Pokémon in play."""

    def __init__(self, card_id: int):
        self.id = card_id
        self.hp = card(card_id).hp
        self.maxHp = self.hp
        self.energies = []
        self.preEvolution = []


def _fake_pokemon(card_id: int) -> _FakePokemon:
    """Return a fresh, unpowered Pokémon for a card ID."""
    return _FakePokemon(card_id)


def score_attached_option(board: Board, option, context: int) -> float:
    """Score an attached Energy or Tool (or a card) to discard or move: theirs on valuable targets, ours where spare."""
    pokemon, owner = option_pokemon(board, option)
    if pokemon is None:
        if option.type == OptionType.CARD:
            return score_card_option(board, option, SelectContext.DISCARD)
        return 0
    if owner != board.me_index:
        return opp_target_score(board, pokemon) / 100 + (20 if option.area == AreaType.ACTIVE else 0)
    # Ours: take from the Pokémon with spare energy, never the Active's last needed energy
    surplus = len(pokemon.energies) - max((len(ATTACKS_BY_ID[a].energies) for a in card(pokemon.id).attacks), default=0)
    score = 10 * surplus - (30 if option.area == AreaType.ACTIVE else 0)
    if context in (SelectContext.SWITCH_ENERGY, SelectContext.SWITCH_ENERGY_CARD):
        score = -score
    return score


SPECIAL_CONDITION_HARM = {3: 5, 2: 4, 0: 3, 1: 2, 4: 1}  # paralyze, sleep, poison, burn, confuse


def score_sub_option(board: Board, option) -> float:
    """Score one option of a non-main selection, by option type and the selection's context."""
    context = board.select.context
    kind = option.type
    if kind == OptionType.CARD:
        return score_card_option(board, option, context)
    if kind in (OptionType.TOOL_CARD, OptionType.ENERGY_CARD, OptionType.ENERGY):
        return score_attached_option(board, option, context)
    if kind == OptionType.YES:
        return 1
    if kind == OptionType.NO:
        return 0
    if kind == OptionType.NUMBER:
        # Draw as many as allowed unless the deck is nearly out; place or remove as many counters as allowed
        if context == SelectContext.DRAW_COUNT and board.me.deckCount <= 5:
            return -option.number
        return option.number
    if kind == OptionType.ATTACK:
        if context == SelectContext.DISABLE_ATTACK:
            return ATTACKS_BY_ID[option.attackId].damage
        return ATTACKS_BY_ID[option.attackId].damage + 1
    if kind == OptionType.EVOLVE:
        return score_evolve(board, option)
    if kind == OptionType.SPECIAL_CONDITION:
        harm = SPECIAL_CONDITION_HARM.get(option.specialConditionType, 0)
        return -harm if context == SelectContext.RECOVER_SPECIAL_CONDITION else harm
    return 0  # SKILL order and anything new: keep the engine's order


#===================== Core Functions ====================#

def score_options(obs: dict | Observation, simulated: dict | None = None) -> list[float]:
    """Return one score per option in obs's selection; higher is better. Shared interface from the master plan."""
    # 1) Agents get a dict, search gets the class, so convert to class to be consistent
    observation = to_observation_class(obs) if isinstance(obs, dict) else obs
    board = Board(observation)

    # 2) Main phase uses the table, everything else scores by context
    if board.select.type == SelectType.MAIN:
        return [score_main(board, o, simulated) for o in board.select.option]
    return [score_sub_option(board, o) for o in board.select.option]


def pick(select, scores: list[float]) -> list[int]:
    """Return the indexes to answer with: the best-scoring options, between minCount and maxCount of them, no repeats.

    Takes every option that scores above 0, but never fewer than minCount or more than maxCount.
    """
    # 1) Works for both the dict and the class form of the selection
    min_count = select["minCount"] if isinstance(select, dict) else select.minCount
    max_count = select["maxCount"] if isinstance(select, dict) else select.maxCount

    # 2) Best first; ties keep the engine's order
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    wanted = sum(1 for s in scores if s > 0)
    count = max(min_count, min(max_count, wanted))
    return order[:count]
