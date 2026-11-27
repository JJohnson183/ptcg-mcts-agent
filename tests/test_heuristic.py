# test_heuristic.py
# Tests for the heuristic scorer (ptcg/heuristic.py) and the heuristic agent (agents/heuristic_agent.py).
# play_game finishes its own games, so no test here may call battle_finish.
#
# What we test:
#   - pick: answers have the allowed count, no repeats, and only positive extras
#   - missing_energy: typed, colorless and rainbow costs
#   - HeuristicAgent: no illegal answer and no empty-bench turn end in full games against every deck, in both
#     seats; its attack simulation searches inside a real game without breaking it, and frees every search
#
# What we skip:
#   - whether the scores are good moves: that is measured by win rate (experiments/quick_match.py)

import pytest

import ptcg.search
from agents.heuristic_agent import HeuristicAgent
from agents.random_agent import random_agent
from cg.api import EnergyType
from ptcg.engine import play_game
from ptcg.heuristic import missing_energy, pick
from tests.checks import LUCARIO, OPPONENT_DECKS, CheckedAgent, SearchCounter, load_deck


def select(min_count, max_count, options):
    """Return a fake selection dict with this many options."""
    return {"minCount": min_count, "maxCount": max_count, "option": [{}] * options}


#========== pick ==========#

class TestPick:
    def test_takes_best_single(self):
        """Verify that a one-pick selection takes the highest score."""
        assert pick(select(1, 1, 3), [5, 9, 1]) == [1]

    def test_optional_pick_skips_bad_options(self):
        """Verify that with minCount 0, options scoring 0 or less are left out."""
        assert pick(select(0, 2, 3), [-1, 0, -5]) == []

    def test_takes_all_good_up_to_max(self):
        """Verify that every positive option is taken, best first, but no more than maxCount."""
        assert pick(select(0, 2, 4), [3, 8, 1, 5]) == [1, 3]

    def test_forced_count_takes_least_bad(self):
        """Verify that minCount is met even when every score is negative."""
        assert pick(select(2, 2, 3), [-3, -1, -2]) == [1, 2]


#========== energy ==========#

class TestMissingEnergy:
    F, C, W, R = EnergyType.FIGHTING, EnergyType.COLORLESS, EnergyType.WATER, EnergyType.RAINBOW

    @pytest.mark.parametrize("attached, cost, missing", [
        pytest.param([F], [F], 0, id="paid"),
        pytest.param([], [F, F], 2, id="nothing attached"),
        pytest.param([W], [F, C], 1, id="wrong type pays colorless only"),
        pytest.param([R, F], [F, F], 0, id="rainbow pays a type"),
        pytest.param([F, F, F], [C, C], 0, id="extra energy"),
    ])
    def test_missing(self, attached, cost, missing):
        """Verify how many energy units are still needed for a cost."""
        assert missing_energy(attached, cost) == missing


#========== full games ==========#

class TestHeuristicAgent:
    # Kaggle forfeits a game on any illegal answer, so every selection kind met in play must be answered legally
    @pytest.mark.parametrize("opponent", OPPONENT_DECKS)
    @pytest.mark.parametrize("seat0", [True, False])
    def test_full_games_are_legal(self, opponent, seat0):
        """Verify no illegal answers and no empty-bench turn ends over a full game against random on each deck."""
        bot = CheckedAgent(HeuristicAgent(LUCARIO, [load_deck(opponent)]))
        result, _, _ = play_game(bot, random_agent, LUCARIO, load_deck(opponent), seat0)
        assert result in (0, 1, 2)
        assert bot.illegal == []
        assert bot.empty_bench_ends == 0

    def test_mirror_is_legal_for_both(self):
        """Verify that two heuristic bots finish a mirror match with no illegal answers on either side."""
        a = CheckedAgent(HeuristicAgent(LUCARIO, [LUCARIO]))
        b = CheckedAgent(HeuristicAgent(LUCARIO, [LUCARIO]))
        play_game(a, b, LUCARIO, LUCARIO, True)
        assert a.illegal == [] and b.illegal == []

    # Attack simulation opens a search mid-game; a search left open or one that breaks the real game would show here
    def test_attack_simulation_frees_every_search(self, monkeypatch):
        """Verify that every search the agent opens is ended, and the real game still finishes."""
        counter = SearchCounter(monkeypatch, ptcg.search)
        bot = CheckedAgent(HeuristicAgent(LUCARIO, [LUCARIO]))
        result, _, _ = play_game(bot, random_agent, LUCARIO, LUCARIO, True)
        assert result in (0, 1, 2)
        assert counter.begins > 0
        assert counter.begins == counter.ends

    def test_deck_request_returns_deck(self):
        """Verify that the deck request (select None, as under Kaggle's runner) gets our 60 cards."""
        assert HeuristicAgent(LUCARIO, [LUCARIO])({"select": None}) == LUCARIO
