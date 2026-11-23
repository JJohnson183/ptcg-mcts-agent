# test_cg_engine.py
# Tests for the Kaggle engine (cg/) itself: the facts our wrapper is built on.
#
# What we test:
#   - battle_start: a good deck starts with no error, a bad card ID in either seat is reported
#   - battle_select: a non-int answer is refused, an out-of-range answer is refused but the game survives
#   - a full random-vs-random game runs to a result

import random
from pathlib import Path

import pytest

from cg.game import battle_finish, battle_select, battle_start

# Sample 60-card deck, one card ID per line
DECK = [int(x) for x in (Path(__file__).parent.parent / "decks" / "sample.csv").read_text().split()]
BAD_CARD_ID = 999999


def random_agent(obs):
    """Pick random moves from the engine's list (play a card, attack, end turn...), as many as allowed, no repeats."""
    select = obs["select"]
    return random.sample(range(len(select["option"])), select["maxCount"])


def play_out(obs):
    """Answer with random_agent until the game ends, then return the last obs."""
    while obs["current"]["result"] < 0:
        obs = battle_select(random_agent(obs))
    return obs


# Every test here starts a game; a second battle_finish kills the process, so tests with no game go in another file
@pytest.fixture(autouse=True)
def finish_battle():
    """Free the engine's one global game after every test, even a failed one."""

    yield # Wait for the test to run
    battle_finish()


#========== battle_start ==========#

class TestBattleStart:
    def test_good_deck_has_no_error(self):
        """A good deck gives an obs, errorPlayer -1 and errorType 0."""
        obs, start = battle_start(DECK, DECK)
        assert obs is not None
        assert start.errorPlayer == -1
        assert start.errorType == 0

    # Teardown's battle_finish also checks that finishing after a failed start does not crash
    @pytest.mark.parametrize("seat", [0, 1])
    def test_rejects_bad_deck(self, seat):
        """An unknown card ID gives no obs, and errorPlayer names the seat with the bad deck."""
        decks = [DECK, DECK]
        decks[seat] = [BAD_CARD_ID] + DECK[1:]
        obs, start = battle_start(*decks)
        assert obs is None
        assert start.errorPlayer == seat
        assert start.errorType == 1


#========== battle_select ==========#

class TestBattleSelect:
    def test_rejects_float(self):
        """A non-int answer raises ValueError before the engine sees it (so numpy ints fail too)."""
        battle_start(DECK, DECK)
        with pytest.raises(ValueError, match=r"not list\[int\]"):
            battle_select([0.0])

    def test_survives_out_of_range(self):
        """An option index past the end raises IndexError, and legal answers then finish the game."""
        obs, _ = battle_start(DECK, DECK)
        with pytest.raises(IndexError):
            battle_select([len(obs["select"]["option"])])
        assert play_out(obs)["current"]["result"] in (0, 1, 2)


#========== full game ==========#

class TestFullGame:
    def test_random_game_finishes(self):
        """A random-vs-random game ends with seat 0, seat 1 or a draw (2)."""
        obs, _ = battle_start(DECK, DECK)
        assert play_out(obs)["current"]["result"] in (0, 1, 2)
