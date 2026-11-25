# test_engine.py
# Tests for our engine wrapper (ptcg/engine.py).
# play_game finishes its own games, so no test here may call battle_finish.
#
# What we test:
#   - SafeAgent: a valid answer passes, any bad answer or crash falls back to the first options,
#     the deck pick passes through, fallbacks are counted, an always-wrong bot finishes a real game
#   - play_game: random games finish in both seat orders, agents and decks sit in the chosen seats,
#     a bad deck raises
#   - lookup tables: a card ID gives the right card, a card's attack ID gives the right attack

import pytest

from agents.random_agent import random_agent
from ptcg.engine import ATTACKS_BY_ID, CARDS_BY_ID, SafeAgent, play_game
from tests.fakes import BAD_CARD_ID, DECK

# A fake obs with 3 options (numbered 0 to 2) where the bot must pick 1 or 2 of them
OBS = {"select": {"option": [{}, {}, {}], "minCount": 1, "maxCount": 2}}
FALLBACK = [0, 1]  # the first maxCount (2) options


def crashing_agent(obs):
    """Raise instead of answering, like a bot with a bug."""
    raise RuntimeError("bot bug")


class SeatRecorder:
    """Play randomly and record every seat it is asked to choose for."""

    def __init__(self):
        self.seats = set()

    def __call__(self, obs):
        self.seats.add(obs["current"]["yourIndex"])
        return random_agent(obs)


#========== SafeAgent ==========#

class TestSafeAgent:
    def test_valid_answer_passes(self):
        """A valid answer comes back as is, with no fallback counted."""
        bot = SafeAgent(lambda obs: [1])  # picks one valid option
        assert bot(OBS) == [1]
        assert bot.fallbacks == 0

    # Each of these would crash the game or forfeit it under env.run, so every one must be caught
    @pytest.mark.parametrize("answer", [
        pytest.param([], id="too few"),                 # 0 picks, at least 1 needed
        pytest.param([0, 1, 2], id="too many"),         # 3 picks, at most 2 allowed
        pytest.param([0, 0], id="repeat"),              # option 0 picked twice
        pytest.param([3], id="past last option"),       # options stop at 2
        pytest.param([-1], id="negative"),              # Python would read it as the last option
        pytest.param([0.0], id="float"),                # picks must be plain ints
        pytest.param(["0"], id="string"),
        pytest.param([None], id="None pick"),
        pytest.param(None, id="None instead of list"),  # the answer must be a list
    ])
    def test_bad_answer_falls_back(self, answer):
        """A bad answer is replaced by the first maxCount options and counted once."""
        bot = SafeAgent(lambda obs: answer)
        assert bot(OBS) == FALLBACK
        assert bot.fallbacks == 1

    def test_crash_falls_back(self):
        """A bot that raises gets one fallback."""
        bot = SafeAgent(crashing_agent)
        assert bot(OBS) == FALLBACK
        assert bot.fallbacks == 1

    # The deck pick is 60 card IDs, not option indexes, so the option checks must not touch it
    def test_deck_pick_passes_through(self):
        """With select None, the bot's deck comes back as is, with no fallback counted."""
        deck = list(range(60))  # 60 stand-in card IDs
        bot = SafeAgent(lambda obs: deck)
        assert bot({"select": None}) == deck
        assert bot.fallbacks == 0

    # Each bad answer adds one to the count, so the count is a running total
    def test_fallbacks_add_up(self):
        """Two bad answers in a row give a count of 2."""
        bot = SafeAgent(lambda obs: None)  # None is a bad answer every time
        bot(OBS)
        bot(OBS)
        assert bot.fallbacks == 2

    # The heuristic's "no illegal answer" check depends on every fallback being counted in a real game
    def test_always_wrong_bot_finishes_game(self):
        """Verify that an always wrong bot can finish a real game on fallbacks alone, and that every fallback is counted."""
        bot = SafeAgent(lambda obs: None)  # None is a bad answer every time
        result, decisions, _ = play_game(bot, bot, DECK, DECK, True)
        assert result in (0, 1, 2)
        assert bot.fallbacks == decisions


#========== play_game ==========#

class TestPlayGame:
    @pytest.mark.parametrize("a_is_player0", [True, False])
    def test_random_game_finishes(self, a_is_player0):
        """A random-vs-random game returns a seat or draw (0, 1, 2), and at least one decision and turn."""
        result, decisions, turns = play_game(random_agent, random_agent, DECK, DECK, a_is_player0)
        assert result in (0, 1, 2)
        assert decisions > 0
        assert turns > 0

    # Swapping seats is how the harness gives each bot both seats, so a wrong swap skews every result
    @pytest.mark.parametrize("a_is_player0, a_seat", [(True, 0), (False, 1)])
    def test_agent_a_sits_in_chosen_seat(self, a_is_player0, a_seat):
        """Agent a is only ever asked to choose for its own seat, and agent b for the other."""
        agent_a, agent_b = SeatRecorder(), SeatRecorder()
        play_game(agent_a, agent_b, DECK, DECK, a_is_player0)
        assert agent_a.seats == {a_seat}
        assert agent_b.seats == {1 - a_seat}

    # The error names a seat, so deck a's bad card shows where deck a was placed
    @pytest.mark.parametrize("a_is_player0, a_seat", [(True, 0), (False, 1)])
    def test_bad_deck_raises(self, a_is_player0, a_seat):
        """A bad card in deck a raises ValueError naming deck a's seat."""
        bad_deck = [BAD_CARD_ID] + DECK[1:]
        with pytest.raises(ValueError, match=f"seat {a_seat}"):
            play_game(random_agent, random_agent, bad_deck, DECK, a_is_player0)


#========== lookup tables ==========#

class TestLookupTables:
    # Checked against the download's EN Card Data.csv, not the engine, so the table is tied to a real card
    def test_card_id_gives_right_card(self):
        """Verify that looking up a card ID returns that card."""
        assert CARDS_BY_ID[1158].name == "Maximum Belt"  # 1158 is the sample deck's first card

    # A card lists its attacks by ID, so this is how bots will read an attack
    def test_card_attack_id_gives_right_attack(self):
        """Verify that a card's attack ID looks up that card's attack."""
        first_attack_id = CARDS_BY_ID[722].attacks[0]  # 722 is Snover, a Pokémon in the sample deck
        assert ATTACKS_BY_ID[first_attack_id].name == "Beat"  # Snover's first move in EN Card Data.csv
