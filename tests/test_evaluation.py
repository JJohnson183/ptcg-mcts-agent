# test_evaluation.py
# Tests for the board evaluation (ptcg/evaluation.py), on fake boards copied from one real obs.
#
# What we test:
#   - evaluate: scores finished games, gives the same score for the dict and the engine's class
#
# What we skip:
#   - scores of unfinished boards (prize lead, setup): temporary until the real evaluation replaces them

import copy

import pytest

from cg.api import to_observation_class
from cg.game import battle_finish, battle_start
from ptcg.evaluation import evaluate
from tests.fakes import DECK


# The engine's class needs every field filled, so fake boards start from a real obs instead of a hand-built dict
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
