# test_dealer.py
# Tests for the hidden-card dealer (ptcg/dealer.py), on real random games.
#
# What we test:
#   - make_guess: the engine's search accepts the guess at every decision, each list matches its hidden zone's size,
#     a face-down opponent Active and both setup decks get a Basic Pokémon
#
# What we skip:
#   - how close the guess is to the real cards: the placeholder fills energy on purpose

import pytest

from agents.random_agent import random_agent
from cg.api import search_begin, search_end, to_observation_class
from cg.game import battle_finish, battle_select, battle_start
from ptcg.dealer import make_guess
from ptcg.engine import CARDS_BY_ID
from tests.fakes import DECK


def guess_at_each_decision():
    """Play a random game and give back, at each decision, the board and make_guess's guess for it."""
    obs, _ = battle_start(DECK, DECK)
    while obs["current"]["result"] < 0:
        yield obs, make_guess(obs, DECK, [DECK])
        obs = battle_select(random_agent(obs))


def players(obs):
    """Return (our state, the opponent's state) from the obs."""
    state = obs["current"]
    return state["players"][state["yourIndex"]], state["players"][1 - state["yourIndex"]]


# Every test here starts a game; a second battle_finish kills the process, so tests with no game go in another file
@pytest.fixture(autouse=True)
def finish_battle():
    """Free the engine's one global game after every test, even a failed one."""
    yield  # Wait for the test to run
    battle_finish()


#========== make_guess ==========#

class TestMakeGuess:
    def test_engine_accepts_every_guess(self):
        """Verify that search_begin accepts the guess at every decision of a random game."""
        for obs, guess in guess_at_each_decision():
            search_begin(to_observation_class(obs), **guess)
            search_end()

    # Each hidden zone needs an exact count, but search_begin only catches lists that are too short
    def test_list_sizes_match_hidden_zones(self):
        """Verify that each guessed list has exactly as many cards as its hidden zone."""
        for obs, guess in guess_at_each_decision():
            me, opp = players(obs)
            assert len(guess["your_deck"]) == me["deckCount"]
            assert len(guess["your_prize"]) == len(me["prize"])
            assert len(guess["opponent_deck"]) == opp["deckCount"]
            assert len(guess["opponent_prize"]) == len(opp["prize"])
            assert len(guess["opponent_hand"]) == opp["handCount"]

    # The engine refuses a face-down Active that isn't a Pokémon; counting the cases stops a silent pass
    def test_face_down_active_gets_basic_pokemon(self):
        """Verify that a face-down opponent Active is guessed as one Basic Pokémon, and that the case came up."""
        # 1) Keep the Active guess from every decision where the opponent's Active is face-down
        face_down_guesses = []
        for obs, guess in guess_at_each_decision():
            _, opp = players(obs)
            if opp["active"] == [None]:
                face_down_guesses.append(guess["opponent_active"])

        # 2) The case must come up, and each guess must be one Basic Pokémon
        assert face_down_guesses
        for active in face_down_guesses:
            assert len(active) == 1
            assert CARDS_BY_ID[active[0]].basic

    # The engine can't deal a setup hand from a deck with no Basic Pokémon, for either player
    def test_setup_decks_have_basic_pokemon(self):
        """Verify that both guessed decks hold a Basic Pokémon at every setup decision."""
        for obs, guess in guess_at_each_decision():
            if obs["current"]["turn"] == 0:
                assert any(CARDS_BY_ID[i].basic for i in guess["your_deck"])
                assert any(CARDS_BY_ID[i].basic for i in guess["opponent_deck"])
