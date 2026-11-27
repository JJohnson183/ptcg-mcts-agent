# test_decks.py
# Tests for our deck lists (decks/): every deck we play with or against is legal for the engine.
#
# What we test:
#   - battle_start accepts each deck (errorType 0: no bad card ID, no more than 4 copies, a Basic Pokémon,
#     at most one ACE SPEC), with each deck in seat 0 against our Lucario deck

import pytest

from cg.game import battle_finish, battle_start
from tests.checks import LUCARIO, OPPONENT_DECKS, load_deck


# Every test here starts a game; a second battle_finish kills the process, so tests with no game go in another file
@pytest.fixture(autouse=True)
def finish_battle():
    """Free the engine's one global game after every test, even a failed one."""
    yield  # Wait for the test to run
    battle_finish()


#========== deck lists ==========#

class TestDecks:
    @pytest.mark.parametrize("name", OPPONENT_DECKS)
    def test_deck_is_legal(self, name):
        """Verify that the deck has 60 cards and starts a game with no deck error."""
        deck = load_deck(name)
        assert len(deck) == 60
        obs, start = battle_start(deck, LUCARIO)
        assert obs is not None
        assert start.errorPlayer == -1
        assert start.errorType == 0
