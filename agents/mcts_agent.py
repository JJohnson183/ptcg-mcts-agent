"""MCTS agent: determinized MCTS (ptcg.mcts) on decisions that matter, the heuristic everywhere else.

If a search ends with no visits (every move refused, or no time), the turn planner answers instead.
"""

from agents.heuristic_agent import HeuristicAgent
from cg.api import to_observation_class
from ptcg.mcts import choose, should_search
from ptcg.planner import plan, should_plan

#===================== Agent ====================#

class MCTSAgent:
    """Utility-based agent with K-guess MCTS. Picklable for worker processes; settings are the sweep's knobs."""

    def __init__(self, my_deck: list[int], opp_lists: list[list[int]], guesses: int = 1, budget_s: float = 1.0,
                 c: float = 1.0, cutoff: str = "opp_turn", leaf: str = "playout", mode: str = "known"):
        self.my_deck = list(my_deck)
        self.opp_lists = [list(d) for d in opp_lists]
        self.guesses = guesses
        self.budget_s = budget_s
        self.c = c
        self.cutoff = cutoff
        self.leaf = leaf
        self.mode = mode  # make_guess's opponent model: known, inferred or placeholder
        self.heuristic = HeuristicAgent(my_deck, opp_lists, mode=mode)
        self.stats = {}  # searches and iterations, for measuring speed
        self.last_explanation = None  # why the last searched decision was chosen, or None if the heuristic answered

    def __call__(self, obs: dict) -> list[int]:
        """Return the indexes of the options to play (or our 60 cards when the engine asks for a deck)."""
        self.last_explanation = None
        if obs["select"] is None:
            return list(self.my_deck)
        select = to_observation_class(obs).select
        if not should_search(select):
            return self.heuristic(obs)

        # 1) Search; 2) fall back to the planner (main phase) or the heuristic if the search found nothing
        self.last_explanation = {}
        answer = choose(obs, self.my_deck, self.opp_lists, self.guesses, self.budget_s,
                        self.c, self.cutoff, self.leaf, self.stats, self.mode, self.last_explanation)
        if answer is not None:
            return answer
        if should_plan(select):
            return plan(obs, self.my_deck, self.opp_lists, 1, self.budget_s, self.cutoff, self.mode,
                        self.last_explanation)
        self.last_explanation = None
        return self.heuristic(obs)
