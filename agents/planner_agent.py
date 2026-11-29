"""Turn planner agent: plans main-phase choices one turn deep (ptcg.planner); the heuristic answers the rest."""

from agents.heuristic_agent import HeuristicAgent
from cg.api import to_observation_class
from ptcg.planner import plan, should_plan

#===================== Agent ====================#

class PlannerAgent:
    """Utility-based agent: flat Monte Carlo over main-phase options, K guesses each. Picklable for worker processes."""

    def __init__(self, my_deck: list[int], opp_lists: list[list[int]],
                 guesses: int = 4, budget_s: float = 0.5, cutoff: str = "opp_turn", mode: str = "known"):
        self.my_deck = list(my_deck)
        self.opp_lists = [list(d) for d in opp_lists]
        self.guesses = guesses
        self.budget_s = budget_s
        self.cutoff = cutoff
        self.mode = mode
        self.heuristic = HeuristicAgent(my_deck, opp_lists, mode=mode)
        self.last_explanation = None  # why the last planned decision was chosen, or None if the heuristic answered

    def __call__(self, obs: dict) -> list[int]:
        """Return the indexes of the options to play (or our 60 cards when the engine asks for a deck)."""
        self.last_explanation = None
        if obs["select"] is None:
            return list(self.my_deck)
        if should_plan(to_observation_class(obs).select):
            self.last_explanation = {}
            return plan(obs, self.my_deck, self.opp_lists, self.guesses, self.budget_s, self.cutoff, self.mode,
                        self.last_explanation)
        return self.heuristic(obs)
