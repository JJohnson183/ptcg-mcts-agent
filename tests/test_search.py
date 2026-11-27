# test_search.py
# Tests for the shared search helpers (ptcg/search.py), on searches started from a real game.
#
# What we test:
#   - try_step: a refused pick gives None and the search survives it
#   - open_search: search_end runs once, also when the code inside raises
#   - playout: stops at the cutoff turn boundary or at the end of the game, with a value in [-1, 1]

import pytest

import ptcg.search
from cg.api import to_observation_class
from cg.game import battle_finish, battle_select, battle_start
from agents.random_agent import random_agent
from ptcg.search import CUTOFFS, open_search, playout, stop_turn, try_step
from tests.checks import LUCARIO, SearchCounter


def main_phase_obs():
    """Start a game and play randomly until the first main-phase decision after setup; return that obs."""
    obs, _ = battle_start(LUCARIO, LUCARIO)
    while obs["current"]["turn"] == 0 or obs["select"]["type"] != 0:
        obs = battle_select(random_agent(obs))
    return obs


# Every test here starts a game; a second battle_finish kills the process, so tests with no game go in another file
@pytest.fixture(autouse=True)
def finish_battle():
    """Free the engine's one global game after every test, even a failed one."""
    yield  # Wait for the test to run
    battle_finish()


#========== try_step ==========#

class TestTryStep:
    def test_refused_pick_gives_none_and_search_survives(self):
        """Verify that an out-of-range pick gives None, and a legal pick from the same state still works."""
        obs = main_phase_obs()
        with open_search(obs, LUCARIO, [LUCARIO]) as root:
            assert try_step(root.searchId, [len(root.observation.select.option)]) is None
            assert try_step(root.searchId, [0]) is not None


#========== open_search ==========#

class TestOpenSearch:
    # A search left open would leak engine memory every decision for the rest of the game
    def test_search_end_runs_when_body_raises(self, monkeypatch):
        """Verify that search_end runs exactly once even when the code inside the search raises."""
        obs = main_phase_obs()
        counter = SearchCounter(monkeypatch, ptcg.search)
        with pytest.raises(RuntimeError):
            with open_search(obs, LUCARIO, [LUCARIO]):
                raise RuntimeError("bug inside a search")
        assert counter.begins == 1
        assert counter.ends == 1


#========== playout ==========#

class TestPlayout:
    # Mid-turn positions look bad to the evaluation, so a playout must only ever score at a turn boundary
    @pytest.mark.parametrize("cutoff", list(CUTOFFS))
    def test_stops_at_cutoff_or_game_end(self, monkeypatch, cutoff):
        """Verify that the playout scores a position at or past the cutoff turn, or a finished game."""
        obs = main_phase_obs()
        scored = []
        real_evaluate = ptcg.search.evaluate
        monkeypatch.setattr(ptcg.search, "evaluate",
                            lambda o, p: scored.append((o.current.turn, o.current.result)) or real_evaluate(o, p))
        last_turn = stop_turn(to_observation_class(obs), cutoff)
        with open_search(obs, LUCARIO, [LUCARIO]) as root:
            value = playout(root, obs["current"]["yourIndex"], last_turn)
        assert -1.0 <= value <= 1.0
        turn, result = scored[-1]
        assert turn >= last_turn or result >= 0
