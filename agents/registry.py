"""Agent registry: builds any bot by name, so the harness and experiment scripts can pick agents from a string.

Each entry takes (my_deck, opp_lists) and returns an agent(obs) -> list[int]. Build agents inside each
worker process (names pickle; engine state doesn't cross processes).
"""

from typing import Callable

from agents.heuristic_agent import HeuristicAgent
from agents.mcts_agent import MCTSAgent
from agents.planner_agent import PlannerAgent
from agents.official import abomasnow, dragapult, iono, lucario
from agents.random_agent import random_agent

Agent = Callable[[dict], list[int]]

#===================== Registry ====================#

AGENTS: dict[str, Callable[[list[int], list[list[int]]], Agent]] = {
    "random": lambda my_deck, opp_lists: random_agent,
    "heuristic": lambda my_deck, opp_lists: HeuristicAgent(my_deck, opp_lists),
    "heuristic_nosim": lambda my_deck, opp_lists: HeuristicAgent(my_deck, opp_lists, simulate=False),
    "planner": lambda my_deck, opp_lists: PlannerAgent(my_deck, opp_lists),
    "mcts_k1": lambda my_deck, opp_lists: MCTSAgent(my_deck, opp_lists, guesses=1),
    "mcts_k4": lambda my_deck, opp_lists: MCTSAgent(my_deck, opp_lists, guesses=4),
    "mcts_k8": lambda my_deck, opp_lists: MCTSAgent(my_deck, opp_lists, guesses=8),
    # The organizers' rule-based agents: each only plays its own deck (agents/official/OFFICIAL_DECKS)
    "official_lucario": lambda my_deck, opp_lists: lucario.agent,
    "official_dragapult": lambda my_deck, opp_lists: dragapult.agent,
    "official_iono": lambda my_deck, opp_lists: iono.agent,
    "official_abomasnow": lambda my_deck, opp_lists: abomasnow.agent,
}


def make_agent(name: str, my_deck: list[int], opp_lists: list[list[int]], **settings) -> Agent:
    """Return a new agent by registry name.

    settings go to the agents that use them: budget_s, c, cutoff, leaf (search agents) and mode (make_guess's
    opponent model: "known", "inferred" or "placeholder"; for "inferred", opp_lists is the candidate library).
    """
    if settings:
        if name in ("heuristic", "heuristic_nosim"):
            return HeuristicAgent(my_deck, opp_lists, simulate=name == "heuristic", mode=settings.get("mode", "known"))
        if name.startswith("mcts_k"):
            return MCTSAgent(my_deck, opp_lists, guesses=int(name[len("mcts_k"):]), **settings)
        if name == "planner":
            return PlannerAgent(my_deck, opp_lists, **settings)
    return AGENTS[name](my_deck, opp_lists)
