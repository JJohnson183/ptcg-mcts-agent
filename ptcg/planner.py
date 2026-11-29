"""Turn planner: flat Monte Carlo search one turn deep. The stepping stone to MCTS and its fallback.

For each legal main-phase option and each of K guesses of the hidden cards: play that option in the engine,
let the heuristic finish our turn and play the opponent's whole next turn, then score the position with the
evaluation function. The option with the best average wins.

Course link (Slides 1.2, 2.3): a utility-based agent. It looks ahead with a model of the game and picks the
action whose predicted outcome has the highest utility (Eval at the cutoff), instead of reacting to the
current board like the reflex heuristic. Judging each option by the whole turn it leads to avoids scoring
moves one at a time (for example, fetching a card and then shuffling it away with the next play).
"""

import time

from cg.api import SelectType, to_observation_class
from ptcg.heuristic import pick, score_options
from ptcg.search import open_search, playout, stop_turn, try_step

TIE_BREAK = 1e-6  # heuristic score weight, so equal averages fall back to the heuristic's order

#===================== Core Functions ====================#

def should_plan(select) -> bool:
    """Return True for main-phase choices with at least two options; everything else goes to the heuristic."""
    return select.type == SelectType.MAIN and len(select.option) >= 2


def plan(obs: dict, my_deck: list[int], opp_lists: list[list[int]],
         guesses: int = 4, budget_s: float = 1.0, cutoff: str = "opp_turn", mode: str = "known",
         explain: dict | None = None) -> list[int]:
    """Return the main-phase option ([index]) with the best average Eval at the cutoff over K guesses.

    explain, if given, is filled with each played option's average Eval and number of guesses, for showing why."""
    # 1) Heuristic scores break ties and order the options
    observation = to_observation_class(obs)
    me = observation.current.yourIndex
    last_turn = stop_turn(observation, cutoff)
    prior = score_options(observation)
    options = sorted(range(len(prior)), key=lambda i: -prior[i])
    totals = [0.0] * len(prior)
    counts = [0] * len(prior)

    # 2) One search per guess; stop early when the time is up (the first guess always finishes)
    deadline = time.perf_counter() + budget_s
    for k in range(guesses):
        if k > 0 and time.perf_counter() >= deadline:
            break
        with open_search(obs, my_deck, opp_lists, mode) as root:
            for i in options:
                state = try_step(root.searchId, [i])
                if state is None:
                    continue  # the engine refused this option under this guess
                totals[i] += playout(state, me, last_turn)
                counts[i] += 1

    # 3) Best average; options never played keep the heuristic's order behind the rest
    def value(i: int) -> float:
        mean = totals[i] / counts[i] if counts[i] else -2.0
        return mean + TIE_BREAK * prior[i]
    if explain is not None:
        explain.clear()
        explain.update({"kind": "planner", "options": {
            (i,): {"mean": totals[i] / counts[i], "guesses": counts[i]} for i in options if counts[i]}})
    return [max(range(len(prior)), key=value)]
