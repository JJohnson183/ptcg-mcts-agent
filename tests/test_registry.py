# test_registry.py
# Tests for the agent registry (agents/registry.py), the names the harness uses to build bots.
# play_game finishes its own games, so no test here may call battle_finish.
#
# What we test:
#   - every registered name builds a bot that survives pickling (worker processes) and plays a full game
#   - search settings reach the search agents

import pickle

import pytest

from agents.registry import AGENTS, make_agent
from ptcg.engine import SafeAgent, play_game
from tests.checks import LUCARIO, OPPONENT_DECKS, CheckedAgent, load_deck

FAST = {"budget_s": 0.01}


class TestRegistry:
    @pytest.mark.parametrize("name", sorted(AGENTS))
    def test_every_agent_pickles_and_plays(self, name):
        """Verify that each registered bot pickles and finishes a game with no illegal answers."""
        settings = FAST if name.startswith(("mcts", "planner")) else {}
        bot = pickle.loads(pickle.dumps(make_agent(name, LUCARIO, [load_deck(OPPONENT_DECKS[1])], **settings)))
        checked = CheckedAgent(bot)
        result, _, _ = play_game(checked, SafeAgent(make_agent("random", LUCARIO, [LUCARIO])),
                                 LUCARIO, load_deck(OPPONENT_DECKS[1]), True)
        assert result in (0, 1, 2)
        assert checked.illegal == []

    def test_settings_reach_mcts(self):
        """Verify that make_agent passes sweep settings to an MCTS agent of the named K."""
        bot = make_agent("mcts_k4", LUCARIO, [LUCARIO], budget_s=0.25, c=2.0, cutoff="own_turn", leaf="eval_only",
                         mode="inferred")
        assert (bot.guesses, bot.budget_s, bot.c, bot.cutoff, bot.leaf, bot.mode) == \
            (4, 0.25, 2.0, "own_turn", "eval_only", "inferred")
        assert bot.heuristic.mode == "inferred"  # the attack simulation uses the same opponent model

    # Experiment 8 (opponent model) sets the dealer mode on every agent, the heuristic included
    def test_mode_reaches_heuristic_and_planner(self):
        """Verify that make_agent passes the dealer mode to the heuristic and the planner."""
        assert make_agent("heuristic", LUCARIO, [LUCARIO], mode="placeholder").mode == "placeholder"
        assert make_agent("planner", LUCARIO, [LUCARIO], mode="inferred").mode == "inferred"
