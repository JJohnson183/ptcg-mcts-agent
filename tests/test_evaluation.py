# test_evaluation.py
# Tests for the board evaluation (ptcg/evaluation.py).
#
# What we test:
#   - knockout_prizes: 3 for a Mega ex, 2 for an ex, 1 otherwise
#   - evolution_stage: 0, 1 or 2 by stage
#   - biggest_attack_cost: the most expensive attack's Energy count
#   - active_pokemon: None for an empty or face-down Active spot
#   - energy_covers_cost: typed Energy, Colorless, and special Energy paying an attack's cost
#   - best_damage: only paid attacks count, with Weakness and Resistance
#   - knockout_threat: a knockout when damage reaches the HP left, capped at the prizes left to take
#   - active_hp_percent: HP left over max HP, 0 with no Active
#   - energy_toward_attacks: Energy in play, capped per Pokémon at its biggest attack cost
#   - evolution_stages: stages added up over the Active and the Bench
#   - deck_out_shortfall: cards short of the safe deck size
#   - weighted_features: each part on a hand-worked board, the seat flip, an empty Bench on either side
#   - evaluate: finished games, setup, prize lead, the tanh squash, the dict and the class scoring the same
#
# What we skip:
#   - empty_bench on its own: a one-line yes/no, covered through weighted_features

import copy
import math

import pytest

from cg.api import EnergyType, Observation, PlayerState, Pokemon, State, to_observation_class
from cg.game import battle_finish, battle_start
from ptcg.engine import CARDS_BY_ID
from ptcg.evaluation import (
    ACTIVE_HP_WEIGHT,
    DECK_OUT_LIMIT,
    DECK_OUT_WEIGHT,
    EMPTY_BENCH_WEIGHT,
    ENERGY_WEIGHT,
    EVOLUTION_WEIGHT,
    BENCH_WEIGHT,
    HAND_WEIGHT,
    OUR_KNOCKOUT_THREAT_WEIGHT,
    PRIZE_LEAD_WEIGHT,
    SCORE_SCALE,
    THEIR_KNOCKOUT_THREAT_WEIGHT,
    active_hp_percent,
    active_pokemon,
    best_damage,
    biggest_attack_cost,
    energy_covers_cost,
    deck_out_shortfall,
    evaluate,
    evolution_stage,
    evolution_stages,
    knockout_prizes,
    knockout_threat,
    energy_toward_attacks,
    weighted_features,
)
from tests.fakes import DECK

#========== Cards and Energy ==========#

# Card IDs from decks/mega_lucario_ex.csv and decks/dragapult_ex.csv
MAKUHITA = 673  # Basic, 80 HP
HARIYAMA = 674  # Stage 1, Wild Press costs 3 Fighting
RIOLU = 677  # Basic, 80 HP, weak to Psychic
MEGA_LUCARIO_EX = 678  # Stage 1 Mega ex, 340 HP, Aura Jab (1 Fighting: 130), Mega Brave (2 Fighting: 270)
MUNKIDORI = 112  # Psychic, 110 HP, resists Fighting, Mind Bend (Psychic + any: 60)
DREEPY = 119  # Basic, 70 HP
DRAGAPULT_EX = 121  # Stage 2 ex, 320 HP, no Weakness, Phantom Dive (Fire + Psychic: 200)
BUDEW = 235  # Itchy Pollen costs nothing

F = EnergyType.FIGHTING
P = EnergyType.PSYCHIC
R = EnergyType.FIRE
C = EnergyType.COLORLESS
RAINBOW = EnergyType.RAINBOW
TEAM_ROCKET = EnergyType.TEAM_ROCKET

#========== Board builders ==========#

# The feature functions read the engine's classes, so these build them directly with every field set

def pokemon(card_id, hp=None, energies=()):
    """Return a Pokémon in play with its card's max HP, the HP left and the Energy types attached."""
    max_hp = CARDS_BY_ID[card_id].hp
    hp_left = max_hp if hp is None else hp
    return Pokemon(id=card_id, serial=0, hp=hp_left, maxHp=max_hp, appearThisTurn=False,
                   energies=list(energies), energyCards=[], tools=[], preEvolution=[])


def side(active=None, bench=(), prizes_left=6, hand=5, deck=40):
    """Return one player's side of the board, with no Active when active is None."""
    return PlayerState(active=[] if active is None else [active], bench=list(bench), benchMax=5,
                       deckCount=deck, discard=[], prize=[None] * prizes_left, handCount=hand, hand=None,
                       poisoned=False, burned=False, asleep=False, paralyzed=False, confused=False)


def game_state(seat0, seat1, turn=5, result=-1):
    """Return a game state with the two sides in seats 0 and 1."""
    return State(turn=turn, turnActionCount=0, yourIndex=0, firstPlayer=0, supporterPlayed=False,
                 stadiumPlayed=False, energyAttached=False, retreated=False, result=result, stadium=[],
                 looking=None, players=[seat0, seat1])


def as_observation(state):
    """Return the state wrapped as the engine's Observation, the way search hands it over."""
    return Observation(select=None, logs=[], current=state)


def hand_worked_board():
    """Return a mid-game board whose weighted parts are worked out by hand in test_hand_worked_parts."""
    seat0 = side(active=pokemon(MEGA_LUCARIO_EX, energies=[F, F]), bench=[pokemon(RIOLU)],
                 prizes_left=4, hand=6, deck=DECK_OUT_LIMIT + 25)
    seat1 = side(active=pokemon(DRAGAPULT_EX, hp=160, energies=[R, P]), bench=[],
                 prizes_left=6, hand=3, deck=DECK_OUT_LIMIT - 2)
    return game_state(seat0, seat1)

#========== Real obs ==========#

# The dict path needs a real engine dict, so these boards start from a real obs instead of the builders
@pytest.fixture(scope="module")
def real_obs():
    """Return the first obs of a fresh game, with the game already finished."""
    obs, _ = battle_start(DECK, DECK)
    battle_finish()
    return obs


def board(real_obs, prizes_left, turn=5, result=-1):
    """Return a copy of the real obs with each seat's prizes left, the turn and the result set."""
    obs = copy.deepcopy(real_obs)
    obs["current"]["turn"] = turn
    obs["current"]["result"] = result
    for seat, count in enumerate(prizes_left):
        obs["current"]["players"][seat]["prize"] = [None] * count  # face-down prizes
    return obs

#========== knockout_prizes ==========#

class TestKnockoutPrizes:
    # The prize lead and knockout threats count prizes, so a wrong value misjudges every knockout
    @pytest.mark.parametrize("card_id, expected", [
        pytest.param(MEGA_LUCARIO_EX, 3, id="mega_ex"),
        pytest.param(DRAGAPULT_EX, 2, id="ex"),
        pytest.param(RIOLU, 1, id="regular"),
    ])
    def test_prizes_by_card_kind(self, card_id, expected):
        """Verify that a knockout gives 3 prizes for a Mega ex, 2 for an ex and 1 otherwise."""
        assert knockout_prizes(card_id) == expected

#========== evolution_stage ==========#

class TestEvolutionStage:
    # The evolution feature adds these up, so a wrong stage misjudges how built-up a board is
    @pytest.mark.parametrize("card_id, expected", [
        pytest.param(RIOLU, 0, id="basic"),
        pytest.param(MEGA_LUCARIO_EX, 1, id="stage_1"),
        pytest.param(DRAGAPULT_EX, 2, id="stage_2"),
    ])
    def test_stage_by_card(self, card_id, expected):
        """Verify that a Basic is stage 0, a Stage 1 is 1 and a Stage 2 is 2."""
        assert evolution_stage(card_id) == expected

#========== biggest_attack_cost ==========#

class TestBiggestAttackCost:
    # It caps the Energy counted per Pokémon, so a wrong cap over- or under-counts Energy in play
    @pytest.mark.parametrize("card_id, expected", [
        pytest.param(MEGA_LUCARIO_EX, 2, id="two_attacks_takes_the_bigger"),
        pytest.param(HARIYAMA, 3, id="three_energy_attack"),
        pytest.param(BUDEW, 0, id="free_attack"),
    ])
    def test_most_expensive_attack(self, card_id, expected):
        """Verify that the cost of the Pokémon's most expensive attack is returned."""
        assert biggest_attack_cost(card_id) == expected

#========== active_pokemon ==========#

class TestActivePokemon:
    # Every Active feature reads through this, so a face-down card must not be read as a Pokémon
    def test_empty_spot_gives_none(self):
        """Verify that an empty Active spot gives None."""
        assert active_pokemon(side(active=None)) is None

    # During setup the Active is face down, and its card is hidden
    def test_face_down_gives_none(self):
        """Verify that a face-down Active gives None."""
        player = side()
        player.active = [None]
        assert active_pokemon(player) is None

    # The normal case: the Pokémon in the Active spot comes back
    def test_face_up_gives_the_pokemon(self):
        """Verify that a face-up Active is returned."""
        riolu = pokemon(RIOLU)
        assert active_pokemon(side(active=riolu)) is riolu

#========== energy_covers_cost ==========#

class TestEnergyCoversCost:
    # Knockout threats count only paid attacks, so a wrong answer invents or hides a threat
    @pytest.mark.parametrize("attached, cost, expected", [
        pytest.param([F, F], [F, F], True, id="exact_match"),
        pytest.param([F], [F, F], False, id="one_short"),
        pytest.param([P, P], [F, F], False, id="wrong_type"),
        pytest.param([P, F], [P, C], True, id="colorless_from_leftover"),
        pytest.param([P], [P, C], False, id="nothing_left_for_colorless"),
        pytest.param([], [], True, id="free_attack"),
        pytest.param([RAINBOW], [F], True, id="rainbow_pays_any_type"),
        pytest.param([TEAM_ROCKET], [P], True, id="team_rocket_pays_psychic"),
        pytest.param([TEAM_ROCKET], [R], False, id="team_rocket_cant_pay_fire"),
        pytest.param([F, RAINBOW], [R, F], True, id="exact_match_saves_rainbow"),
        pytest.param([RAINBOW, TEAM_ROCKET], [P, R], True, id="team_rocket_before_rainbow"),
    ])
    def test_cost_matching(self, attached, cost, expected):
        """Verify that attached Energy pays a cost only when every typed and Colorless part is covered."""
        assert energy_covers_cost(attached, cost) is expected

#========== best_damage ==========#

class TestBestDamage:
    # The knockout threat compares this with HP, so it must count only attacks the Pokémon can use now
    @pytest.mark.parametrize("energies, expected", [
        pytest.param([], 0, id="no_energy"),
        pytest.param([F], 130, id="only_aura_jab_paid"),
        pytest.param([F, F], 270, id="mega_brave_paid"),
    ])
    def test_only_paid_attacks_count(self, energies, expected):
        """Verify that the damage comes from the biggest attack whose cost is attached."""
        attacker = pokemon(MEGA_LUCARIO_EX, energies=energies)
        assert best_damage(attacker, pokemon(DREEPY)) == expected

    # The engine doubles damage against a Weakness, and some knockouts depend on it
    def test_weakness_doubles(self):
        """Verify that damage doubles against a Pokémon weak to the attacker's type."""
        attacker = pokemon(MUNKIDORI, energies=[P, P])
        assert best_damage(attacker, pokemon(RIOLU)) == 120

    # The engine takes 30 off against a Resistance
    def test_resistance_takes_30_off(self):
        """Verify that damage drops by 30 against a Pokémon resistant to the attacker's type."""
        attacker = pokemon(MEGA_LUCARIO_EX, energies=[F, F])
        assert best_damage(attacker, pokemon(MUNKIDORI)) == 240

#========== knockout_threat ==========#

class TestKnockoutThreat:
    # These are the knockout cases: reaching the HP left counts, falling short does not
    @pytest.mark.parametrize("defender_hp, expected", [
        pytest.param(200, 2, id="more_than_enough"),
        pytest.param(270, 2, id="exactly_enough"),
        pytest.param(320, 0, id="falls_short"),
    ])
    def test_knockout_when_damage_reaches_hp(self, defender_hp, expected):
        """Verify that the threat is the defender's prizes when the best damage reaches its HP left, else 0."""
        attacking = side(active=pokemon(MEGA_LUCARIO_EX, energies=[F, F]))
        defending = side(active=pokemon(DRAGAPULT_EX, hp=defender_hp))
        assert knockout_threat(attacking, defending) == expected

    # A knockout can't take more prizes than remain, so near the end its value is the prizes left
    def test_capped_at_prizes_left(self):
        """Verify that the threat is capped at the attacker's prizes left."""
        attacking = side(active=pokemon(DRAGAPULT_EX, energies=[R, P]), prizes_left=1)
        defending = side(active=pokemon(MEGA_LUCARIO_EX, hp=150))
        assert knockout_threat(attacking, defending) == 1

    # Without an Active on both sides there is nothing to attack, or nothing to attack with
    def test_no_active_gives_zero(self):
        """Verify that the threat is 0 when either side has no Active."""
        ready = side(active=pokemon(MEGA_LUCARIO_EX, energies=[F, F]))
        empty = side(active=None)
        assert knockout_threat(ready, empty) == 0
        assert knockout_threat(empty, ready) == 0

#========== active_hp_percent ==========#

class TestActiveHpPercent:
    # The Active HP feature compares these, so the fraction must be HP left over max HP
    def test_half_hp(self):
        """Verify that an Active at half HP gives 0.5."""
        assert active_hp_percent(side(active=pokemon(RIOLU, hp=40))) == 0.5

    # With no Active there is no HP to count, and dividing must not be tried
    def test_no_active_gives_zero(self):
        """Verify that no Active gives 0."""
        assert active_hp_percent(side(active=None)) == 0.0

#========== energy_toward_attacks ==========#

class TestEnergyTowardAttacks:
    # Extra Energy can't pay for anything more, so it must not make a board look stronger
    def test_capped_at_biggest_cost(self):
        """Verify that Energy past a Pokémon's biggest attack cost is not counted."""
        player = side(active=pokemon(MEGA_LUCARIO_EX, energies=[F, F, F, F]))
        assert energy_toward_attacks(player) == 2

    # A Pokémon whose attacks are free gets nothing from Energy
    def test_free_attacker_counts_none(self):
        """Verify that Energy on a Pokémon with only free attacks counts 0."""
        player = side(active=pokemon(BUDEW, energies=[F]))
        assert energy_toward_attacks(player) == 0

    # Energy on the Bench readies the next attacker, so it counts too
    def test_counts_bench(self):
        """Verify that Energy on the Active and the Bench is added up."""
        player = side(active=pokemon(RIOLU, energies=[F]), bench=[pokemon(MEGA_LUCARIO_EX, energies=[F, F])])
        assert energy_toward_attacks(player) == 3

#========== evolution_stages ==========#

class TestEvolutionStages:
    # Evolved Pokémon on the Bench are progress too, so the whole board is added up
    def test_adds_active_and_bench(self):
        """Verify that the stages of the Active and every benched Pokémon are added up."""
        player = side(active=pokemon(MEGA_LUCARIO_EX), bench=[pokemon(RIOLU), pokemon(HARIYAMA)])
        assert evolution_stages(player) == 2

#========== deck_out_shortfall ==========#

class TestDeckOutShortfall:
    # The deck-out risk grows per missing card, and a healthy deck must add nothing
    @pytest.mark.parametrize("deck, expected", [
        pytest.param(DECK_OUT_LIMIT + 25, 0, id="plenty"),
        pytest.param(DECK_OUT_LIMIT, 0, id="at_the_limit"),
        pytest.param(DECK_OUT_LIMIT - 1, 1, id="one_short"),
        pytest.param(0, DECK_OUT_LIMIT, id="empty"),
    ])
    def test_cards_short_of_the_limit(self, deck, expected):
        """Verify that the shortfall is how many cards the deck has under the deck-out limit."""
        assert deck_out_shortfall(side(deck=deck)) == expected

#========== weighted_features ==========#

class TestWeightedFeatures:
    # Each part is one feature's share of the score, so a wrong part points at that feature
    def test_hand_worked_parts(self):
        """Verify that each part matches the hand-worked value for seat 0."""
        # 1) SETUP: seat 0 has Mega Lucario ex (2 Fighting) and a benched Riolu, 4 prizes left, 6 cards in hand, a full deck.
        #    Seat 1 has Dragapult ex at 160 of 320 HP (Fire + Psychic), no Bench, 6 prizes left, 3 in hand, a deck 2 under the limit.
        state = hand_worked_board()

        # 2) TESTING
        parts = weighted_features(state, 0)

        # 3) ASSERT: each line is the weight times ours minus theirs
        expected = {
            "prize_lead": PRIZE_LEAD_WEIGHT * (6 - 4),
            "our_knockout_threat": OUR_KNOCKOUT_THREAT_WEIGHT * 2,  # Mega Brave 270 knocks out the 160 HP Dragapult ex
            "their_knockout_threat": THEIR_KNOCKOUT_THREAT_WEIGHT * 0,  # Phantom Dive 200 doesn't reach 340 HP
            "active_hp": ACTIVE_HP_WEIGHT * (1.0 - 0.5),
            "energy": ENERGY_WEIGHT * (2 - 2),  # Riolu has none, both Actives have their full cost
            "evolution": EVOLUTION_WEIGHT * (1 - 2),  # Stage 1 against Stage 2
            "bench": BENCH_WEIGHT * (1 - 0),
            "empty_bench": EMPTY_BENCH_WEIGHT * (0 - 1),  # Their empty Bench is good for us
            "hand": HAND_WEIGHT * (6 - 3),
            "deck_out": DECK_OUT_WEIGHT * (0 - 2),  # Their deck is 2 short of the limit
        }
        assert parts == pytest.approx(expected)

    # Every part except the knockout threats is ours minus theirs, so swapping seats must flip its sign
    def test_seat_flip_negates_non_threat_parts(self):
        """Verify that every part except the knockout threats flips sign for the other seat."""
        state = hand_worked_board()
        parts0 = weighted_features(state, 0)
        parts1 = weighted_features(state, 1)
        for name in parts0:
            if name in ("our_knockout_threat", "their_knockout_threat"):
                continue
            assert parts1[name] == pytest.approx(-parts0[name]), name

    # The threats have different weights, so seat 0's threat shows up as seat 1's incoming threat at its own weight
    def test_our_threat_is_their_threat_for_the_other_seat(self):
        """Verify that seat 0's knockout threat is seat 1's incoming threat."""
        parts1 = weighted_features(hand_worked_board(), 1)
        assert parts1["their_knockout_threat"] == pytest.approx(THEIR_KNOCKOUT_THREAT_WEIGHT * 2)

    # Either player's empty Bench can end the game, so it counts against whoever has it
    @pytest.mark.parametrize("our_bench, their_bench, expected", [
        pytest.param([], [pokemon(DREEPY)], EMPTY_BENCH_WEIGHT, id="ours_empty"),
        pytest.param([pokemon(DREEPY)], [], -EMPTY_BENCH_WEIGHT, id="theirs_empty"),
        pytest.param([], [], 0.0, id="both_empty"),
    ])
    def test_empty_bench_on_either_side(self, our_bench, their_bench, expected):
        """Verify that an empty Bench counts against whichever player has it."""
        state = game_state(side(active=pokemon(RIOLU), bench=our_bench), side(active=pokemon(RIOLU), bench=their_bench))
        assert weighted_features(state, 0)["empty_bench"] == expected

#========== evaluate ==========#

class TestEvaluate:
    # Search takes these as the true outcome, so a wrong finished-game score sends it the wrong way
    @pytest.mark.parametrize("result, player, expected", [
        pytest.param(0, 0, 1.0, id="won"),
        pytest.param(0, 1, -1.0, id="lost"),
        pytest.param(2, 0, 0.0, id="draw"),
    ])
    def test_finished_game_scores(self, real_obs, result, player, expected):
        """Verify that a finished game scores 1 for the winner, -1 for the loser and 0 for a draw."""
        assert evaluate(board(real_obs, (2, 4), 9, result), player) == expected

    # Agents hold the dict and search holds the class, so both must score a board the same
    def test_dict_and_class_score_the_same(self, real_obs):
        """Verify that a board scores the same as a dict and as the engine's class."""
        obs = board(real_obs, (4, 6))
        assert evaluate(obs, 0) == evaluate(to_observation_class(obs), 0)

    # One side's prizes are laid out before the other's during setup, so a lopsided count there means nothing
    def test_setup_scores_zero(self):
        """Verify that a turn-0 board scores 0 even with lopsided prizes."""
        state = game_state(side(prizes_left=6), side(prizes_left=0), turn=0)
        assert evaluate(as_observation(state), 0) == 0.0

    # With everything else even, the score is the prize lead alone, the way B's placeholder scored it
    @pytest.mark.parametrize("prizes_left, expected", [
        pytest.param((6, 6), 0.0, id="even"),
        pytest.param((5, 6), math.tanh(PRIZE_LEAD_WEIGHT / SCORE_SCALE), id="one_ahead"),
        pytest.param((6, 5), -math.tanh(PRIZE_LEAD_WEIGHT / SCORE_SCALE), id="one_behind"),
    ])
    def test_prize_lead_alone(self, prizes_left, expected):
        """Verify that a board even in everything but prizes scores tanh of the weighted prize lead over the score scale."""
        ours, theirs = prizes_left
        state = game_state(side(active=pokemon(RIOLU), prizes_left=ours), side(active=pokemon(RIOLU), prizes_left=theirs))
        assert evaluate(as_observation(state), 0) == pytest.approx(expected)

    # Search needs scores between -1 and 1, so the weighted sum goes through tanh after dividing by the score scale
    def test_squashes_weighted_sum(self):
        """Verify that the score is tanh of the weighted parts' sum over 3."""
        state = hand_worked_board()
        total = sum(weighted_features(state, 0).values())
        assert evaluate(as_observation(state), 0) == pytest.approx(math.tanh(total / SCORE_SCALE))
