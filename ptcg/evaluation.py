"""Board evaluation: scores a game situation for one player, from -1 (lost) to 1 (won)."""

import math

from cg.api import EnergyType, Observation, PlayerState, Pokemon, State, to_observation_class
from ptcg.engine import ATTACKS_BY_ID, CARDS_BY_ID

#===================== Weights ====================#

# Each weight is in prize cards: 1.0 counts as much as being one prize card ahead
PRIZE_LEAD_WEIGHT = 1.0
OUR_KNOCKOUT_THREAT_WEIGHT = 0.5  # Per prize our Active could take from theirs next turn
THEIR_KNOCKOUT_THREAT_WEIGHT = -0.6  # Per prize their Active could take from ours next turn
ACTIVE_HP_WEIGHT = 0.3  # Times our Active's HP percent minus theirs, so at most 0.3 (ours full, theirs nearly gone)
ENERGY_WEIGHT = 0.15  # Per Energy attached, counting at most each Pokémon's biggest attack cost
EVOLUTION_WEIGHT = 0.2  # Per evolution stage in play
BENCH_WEIGHT = 0.1  # Per benched Pokémon
EMPTY_BENCH_WEIGHT = -1.5  # With no Bench, a knockout on the Active loses the game
HAND_WEIGHT = 0.05  # Per card in hand
DECK_OUT_WEIGHT = -0.1  # Per card the deck is short of the safe size

#===================== Game rules ====================#

# The weighted sum goes through tanh(sum / 3), so a 3-prize lead scores about 0.76
SCORE_SCALE = 3

# A deck under 5 cards is close to running out, and drawing from an empty deck loses
DECK_OUT_LIMIT = 5

# The engine doubles damage against a Weakness and takes 30 off against a Resistance
WEAKNESS_MULTIPLIER = 2
RESISTANCE_REDUCTION = 30

# Special Energy that pays for more than one type: Team Rocket counts as Psychic or Darkness
TEAM_ROCKET_TYPES = (EnergyType.PSYCHIC, EnergyType.DARKNESS)

#===================== Card facts ====================#

def knockout_prizes(card_id: int) -> int:
    """Return how many prizes knocking out this Pokémon gives: 3 for a Mega ex, 2 for an ex, otherwise 1."""
    card = CARDS_BY_ID[card_id]
    if card.megaEx:  # Checked first, since a Mega ex is also marked ex
        return 3
    if card.ex:
        return 2
    return 1

def evolution_stage(card_id: int) -> int:
    """Return how many times this Pokémon has evolved: 0 for a Basic, 1 for a Stage 1, 2 for a Stage 2."""
    card = CARDS_BY_ID[card_id]
    if card.stage2:
        return 2
    if card.stage1:
        return 1
    return 0

def biggest_attack_cost(card_id: int) -> int:
    """Return the Energy count of this Pokémon's most expensive attack, or 0 if it has no attacks."""
    costs = [len(ATTACKS_BY_ID[attack_id].energies) for attack_id in CARDS_BY_ID[card_id].attacks]
    return max(costs, default=0)

def active_pokemon(player: PlayerState) -> Pokemon | None:
    """Return the player's Active Pokémon, or None if the spot is empty or face down."""
    if not player.active:
        return None
    return player.active[0]

#===================== Attacks ====================#

def energy_covers_cost(attached: list[int], cost: list[int]) -> bool:
    """Return whether the attached Energy types cover an attack's cost."""
    # 1) Split the cost: typed Energy must match, Colorless takes any type
    typed_cost = [energy for energy in cost if energy != EnergyType.COLORLESS]
    colorless_count = len(cost) - len(typed_cost)
    left = list(attached)

    # 2) Pay each typed cost with an exact match first, since those can't pay anything else
    unpaid = []
    for energy in typed_cost:
        if energy in left:
            left.remove(energy)
        else:
            unpaid.append(energy)

    # 3) Pay the rest with special Energy: Team Rocket first, since Rainbow can pay for any type
    for energy in unpaid:
        team_rocket_fits = energy in TEAM_ROCKET_TYPES and EnergyType.TEAM_ROCKET in left
        if team_rocket_fits:
            left.remove(EnergyType.TEAM_ROCKET)
        elif EnergyType.RAINBOW in left:
            left.remove(EnergyType.RAINBOW)
        else:
            return False

    # 4) Colorless is paid by whatever Energy is left over
    return len(left) >= colorless_count


def best_damage(attacker: Pokemon, defender: Pokemon) -> int:
    """Return the most damage the attacker's paid attacks deal to the defender, with Weakness and Resistance."""
    attacker_type = CARDS_BY_ID[attacker.id].energyType
    defender_card = CARDS_BY_ID[defender.id]
    best = 0
    for attack_id in CARDS_BY_ID[attacker.id].attacks:
        # 1) Only attacks whose cost is already attached
        attack = ATTACKS_BY_ID[attack_id]
        if not energy_covers_cost(attacker.energies, attack.energies):
            continue

        # 2) Weakness doubles the damage, Resistance takes 30 off
        damage = attack.damage
        if defender_card.weakness == attacker_type:
            damage *= WEAKNESS_MULTIPLIER
        if defender_card.resistance == attacker_type:
            damage = max(0, damage - RESISTANCE_REDUCTION)
        best = max(best, damage)
    return best

#===================== Features ====================#

# Each feature reads one player's side of the board, except knockout threat, which needs both sides

def knockout_threat(attacking: PlayerState, defending: PlayerState) -> int:
    """Return the prizes the attacking side would take if its Active knocked out the defending Active next turn."""
    # 1) No threat without a face-up Active on both sides
    attacker = active_pokemon(attacking)
    defender = active_pokemon(defending)
    if attacker is None or defender is None:
        return 0

    # 2) Not a knockout if the best attack can't reach the defender's HP left
    if best_damage(attacker, defender) < defender.hp:
        return 0

    # 3) A knockout can't take more prizes than the attacker has left to take
    # Example: knocking out a Mega ex (3 prizes) with only 1 prize left takes 1
    return min(knockout_prizes(defender.id), len(attacking.prize))

def active_hp_percent(player: PlayerState) -> float:
    """Return the Active's HP left as a percent of its max, from 0 to 1 (0.5 at half HP), or 0 with no face-up Active."""
    active = active_pokemon(player)
    if active is None:
        return 0.0
    return active.hp / active.maxHp

def energy_toward_attacks(player: PlayerState) -> int:
    """Return the Energy attached in play, counting at most each Pokémon's biggest attack cost."""
    # Energy beyond the biggest cost can't help an attack, so it isn't counted
    # Example: 4 Energy on Mega Lucario ex, whose biggest attack costs 2, counts as 2
    total = 0
    for pokemon in player.active + player.bench:
        if pokemon is None:
            continue
        total += min(len(pokemon.energies), biggest_attack_cost(pokemon.id))
    return total

def evolution_stages(player: PlayerState) -> int:
    """Return the evolution stages of every Pokémon in play added together."""
    total = 0
    for pokemon in player.active + player.bench:
        if pokemon is None:
            continue
        total += evolution_stage(pokemon.id)
    return total

def empty_bench(player: PlayerState) -> int:
    """Return 1 if the Bench is empty, otherwise 0."""
    return 1 if not player.bench else 0

def deck_out_shortfall(player: PlayerState) -> int:
    """Return how many cards the deck is short of the safe size, or 0 if it has enough."""
    # Example: 2 cards left is 3 short of 5
    return max(0, DECK_OUT_LIMIT - player.deckCount)

#===================== Core Functions ====================#

def weighted_features(state: State, player: int) -> dict[str, float]:
    """Return each feature's part of the score for player, by name, before tanh."""
    # Each part is the weight times ours minus theirs, so a positive part is good for player
    me = state.players[player]
    opp = state.players[1 - player]
    return {
        # Prize lead: the opponent's prizes left minus ours, so fewer left for us is better
        "prize_lead": PRIZE_LEAD_WEIGHT * (len(opp.prize) - len(me.prize)),
        "our_knockout_threat": OUR_KNOCKOUT_THREAT_WEIGHT * knockout_threat(me, opp),
        "their_knockout_threat": THEIR_KNOCKOUT_THREAT_WEIGHT * knockout_threat(opp, me),
        "active_hp": ACTIVE_HP_WEIGHT * (active_hp_percent(me) - active_hp_percent(opp)),
        "energy": ENERGY_WEIGHT * (energy_toward_attacks(me) - energy_toward_attacks(opp)),
        "evolution": EVOLUTION_WEIGHT * (evolution_stages(me) - evolution_stages(opp)),
        "bench": BENCH_WEIGHT * (len(me.bench) - len(opp.bench)),
        "empty_bench": EMPTY_BENCH_WEIGHT * (empty_bench(me) - empty_bench(opp)),
        "hand": HAND_WEIGHT * (me.handCount - opp.handCount),
        "deck_out": DECK_OUT_WEIGHT * (deck_out_shortfall(me) - deck_out_shortfall(opp)),
    }


def evaluate(observation: dict | Observation, player: int) -> float:
    """Return how good the board is for player, from -1 to 1."""
    # 1) Agents get a dict, search gets the class, so convert to class to be consistent
    if isinstance(observation, dict):
        observation = to_observation_class(observation)
    state = observation.current

    # 2) Finished game: 2 is a draw, otherwise result is the winning seat
    if state.result == 2:
        return 0.0
    if state.result >= 0:
        return 1.0 if state.result == player else -1.0

    # 3) Setup (turn 0): no prize taken yet, but one side's prizes are laid out before the other's
    if state.turn == 0:
        return 0.0

    # 4) Add up the weighted features and squash the sum into -1 to 1
    total = sum(weighted_features(state, player).values())
    return math.tanh(total / SCORE_SCALE)
