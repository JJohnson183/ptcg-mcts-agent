# test_mcts.py
# Tests for the turn planner (ptcg/planner.py) and MCTS (ptcg/mcts.py) and their agents.
# play_game finishes its own games, so no test here may call battle_finish.
#
# What we test:
#   - select_child: PUCT takes the best child for whoever chooses (Q is flipped at the opponent's nodes)
#   - build_children: multi-pick children are distinct, legal-sized and at most 16 plus the heuristic's pick
#   - PlannerAgent and MCTSAgent: full games with no illegal answers, every search freed (one per tree),
#     and MCTS still answers legally when the engine refuses many expansions
#
# What we skip:
#   - playing strength: measured by win rate (experiments/quick_match.py), not pass/fail

import pytest

import ptcg.mcts
import ptcg.search
from agents.heuristic_agent import HeuristicAgent
from agents.mcts_agent import MCTSAgent
from agents.planner_agent import PlannerAgent
from cg.api import to_observation_class
from ptcg.engine import play_game
from ptcg.mcts import MAX_MULTI_CHILDREN, Child, Node, build_children, select_child
from tests.checks import LUCARIO, CheckedAgent, SearchCounter

FAST = 0.02  # seconds per searched decision, so test games stay quick


def fake_node(chooser, child_values):
    """Return a visited node whose children have these average values (root player's view) and equal priors."""
    node = object.__new__(Node)
    node.chooser, node.N, node.W, node.terminal = chooser, 20, 0.0, False
    node.children = []
    for value in child_values:
        child = Child((len(node.children),), 1 / len(child_values))
        child.node = object.__new__(Node)
        child.node.N, child.node.W = 10, 10 * value
        node.children.append(child)
    return node


#========== PUCT ==========#

class TestSelectChild:
    def test_root_player_takes_highest_value(self):
        """Verify that at our own node, selection takes the child with the higher value for us."""
        assert select_child(fake_node(0, [0.5, -0.5]), root_player=0, c=1.0).select == (0,)

    # Sampled minimax: the opponent is assumed to play its own best move, which is our worst
    def test_opponent_takes_lowest_value(self):
        """Verify that at the opponent's node, selection takes the child that is worst for the root player."""
        assert select_child(fake_node(1, [0.5, -0.5]), root_player=0, c=1.0).select == (1,)

    def test_skips_invalid_children(self):
        """Verify that a child the engine refused is never selected, and None comes back when all are refused."""
        node = fake_node(0, [0.5, -0.5])
        node.children[0].invalid = True
        assert select_child(node, 0, 1.0).select == (1,)
        node.children[1].invalid = True
        assert select_child(node, 0, 1.0) is None


#========== children ==========#

class MultiPickChecker:
    """Play the heuristic, and at every multi-pick selection check the children MCTS would build."""

    def __init__(self):
        self.heuristic = HeuristicAgent(LUCARIO, [LUCARIO], simulate=False)
        self.checked = 0
        self.problems = []

    def __call__(self, obs):
        select = obs["select"]
        if select is not None and select["maxCount"] > 1:
            children = build_children(to_observation_class(obs))
            sizes_ok = all(select["minCount"] <= len(c.select) <= select["maxCount"] for c in children)
            distinct = len({c.select for c in children}) == len(children)
            if not (sizes_ok and distinct and len(children) <= MAX_MULTI_CHILDREN + 1):
                self.problems.append(select["context"])
            self.checked += 1
        return self.heuristic(obs)


class TestBuildChildren:
    def test_multi_pick_children_are_legal(self):
        """Verify that multi-pick children have legal sizes, no repeats, and at most 16 plus the heuristic's pick."""
        checker = MultiPickChecker()
        for seat0 in (True, False, True, False):
            play_game(checker, checker, LUCARIO, LUCARIO, seat0)
        assert checker.checked > 0
        assert checker.problems == []


#========== agents ==========#

class TestSearchAgents:
    @pytest.mark.parametrize("make", [
        pytest.param(lambda: PlannerAgent(LUCARIO, [LUCARIO], guesses=2, budget_s=FAST), id="planner"),
        pytest.param(lambda: MCTSAgent(LUCARIO, [LUCARIO], guesses=1, budget_s=FAST), id="mcts_k1"),
        pytest.param(lambda: MCTSAgent(LUCARIO, [LUCARIO], guesses=3, budget_s=FAST, leaf="eval_only"), id="mcts_k3"),
    ])
    def test_full_game_is_legal_and_frees_searches(self, monkeypatch, make):
        """Verify a full game against the heuristic with no illegal answers, and as many search_end as search_begin."""
        counter = SearchCounter(monkeypatch, ptcg.search)
        bot = CheckedAgent(make())
        result, _, _ = play_game(bot, HeuristicAgent(LUCARIO, [LUCARIO]), LUCARIO, LUCARIO, True)
        assert result in (0, 1, 2)
        assert bot.illegal == []
        assert counter.begins > 0
        assert counter.begins == counter.ends

    def test_one_search_per_tree(self, monkeypatch):
        """Verify that MCTS with K guesses opens exactly K searches (one tree each) per searched decision."""
        counter = SearchCounter(monkeypatch, ptcg.search)
        agent = MCTSAgent(LUCARIO, [LUCARIO], guesses=3, budget_s=FAST)
        play_game(CheckedAgent(agent), HeuristicAgent(LUCARIO, [LUCARIO], simulate=False), LUCARIO, LUCARIO, True)
        assert agent.stats["searches"] > 0
        assert counter.begins == 3 * agent.stats["searches"]

    # search_step raises on some multi-select combinations; the tree must mark those children invalid and move on
    def test_refused_expansions_are_skipped(self, monkeypatch):
        """Verify that MCTS still answers every decision legally when the engine refuses every other expansion."""
        calls = {"n": 0}
        real_try_step = ptcg.mcts.try_step

        def flaky_try_step(search_id, selection):
            calls["n"] += 1
            return None if calls["n"] % 2 == 0 else real_try_step(search_id, selection)

        monkeypatch.setattr(ptcg.mcts, "try_step", flaky_try_step)
        bot = CheckedAgent(MCTSAgent(LUCARIO, [LUCARIO], guesses=1, budget_s=FAST))
        result, _, _ = play_game(bot, HeuristicAgent(LUCARIO, [LUCARIO]), LUCARIO, LUCARIO, False)
        assert result in (0, 1, 2)
        assert bot.illegal == []
        assert calls["n"] > 0
