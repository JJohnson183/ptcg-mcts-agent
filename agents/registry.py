"""Agent registry: builds any bot by name, so the harness and experiment scripts can pick agents from a string.

Each entry takes (my_deck, opp_lists) and returns an agent(obs) -> list[int]. Build agents inside each
worker process (names pickle; engine state doesn't cross processes).
"""

from typing import Callable

from agents.heuristic_agent import HeuristicAgent
from agents.mcts_agent import MCTSAgent
from agents.planner_agent import PlannerAgent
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
}


def make_agent(name: str, my_deck: list[int], opp_lists: list[list[int]], **settings) -> Agent:
    """Return a new agent by registry name; settings (e.g. budget_s=0.25, c=2.0) go to MCTS and planner agents."""
    if settings:
        if name.startswith("mcts_k"):
            return MCTSAgent(my_deck, opp_lists, guesses=int(name[len("mcts_k"):]), **settings)
        if name == "planner":
            return PlannerAgent(my_deck, opp_lists, **settings)
    return AGENTS[name](my_deck, opp_lists)
