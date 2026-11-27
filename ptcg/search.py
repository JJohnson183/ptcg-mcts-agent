"""Search helpers shared by the turn planner and MCTS: safe steps, one search per guess, and cutoff playouts.

Course link (Slides 2.3): searching to the end of the game is infeasible, so every simulation is cut off at
a turn boundary and the position is scored with the evaluation function, like depth-limited minimax with Eval.
"""

from contextlib import contextmanager

from cg.api import Observation, SearchState, search_begin, search_end, search_step, to_observation_class
from ptcg.dealer import make_guess
from ptcg.evaluation import evaluate
from ptcg.heuristic import pick, score_options

#===================== Cutoffs ====================#

# How many turn ends a simulation runs past before it is scored
CUTOFFS = {
    "own_turn": 1,   # end of our current turn
    "opp_turn": 2,   # end of the opponent's next turn (default, what the master plan's evaluation is built for)
    "two_turns": 4,  # two full rounds
}
MAX_PLAYOUT_STEPS = 400  # safety stop; a heuristic turn takes about 10 to 40 decisions

#===================== Core Functions ====================#

def try_step(search_id: int, selection: list[int]) -> SearchState | None:
    """Return the next search state, or None if the engine refuses the selection (a branch to mark invalid)."""
    try:
        return search_step(search_id, selection)
    except (ValueError, RuntimeError):
        return None


@contextmanager
def open_search(obs: dict, my_deck: list[int], opp_lists: list[list[int]], mode: str = "known"):
    """Start a search on one guess of the hidden cards and always free it with search_end, even on an error.

    mode is make_guess's opponent model: "known" (opp_lists[0] is their list), "inferred" (pick from opp_lists
    by the cards seen) or "placeholder" (stand-in cards), once Workstream A's dealer supports them.
    """
    # 1) search_begin needs the class form of the exact observation the agent was given
    observation = to_observation_class(obs) if isinstance(obs, dict) else obs
    root = search_begin(observation, **make_guess(obs, my_deck, opp_lists, mode=mode))
    try:
        yield root
    finally:
        search_end()


def stop_turn(observation: Observation, cutoff: str) -> int:
    """Return the turn number at whose start a simulation from this observation stops and is scored."""
    return observation.current.turn + CUTOFFS[cutoff]


def heuristic_step(state: SearchState) -> SearchState | None:
    """Play the heuristic's answer from a search state; if the engine refuses it, try SafeAgent's fallback."""
    select = state.observation.select
    nxt = try_step(state.searchId, pick(select, score_options(state.observation)))
    if nxt is None:
        nxt = try_step(state.searchId, list(range(select.maxCount)))  # the first options, as many as allowed
    return nxt


def playout(state: SearchState, root_player: int, last_turn: int) -> float:
    """Let the heuristic play both sides from state until the game ends or turn last_turn starts, then score it.

    Returns a value in [-1, 1] from root_player's point of view: 1 or -1 for a finished game, otherwise
    the evaluation function at the turn boundary (positions are only scored between turns).
    """
    for _ in range(MAX_PLAYOUT_STEPS):
        current = state.observation.current
        if current.result >= 0 or current.turn >= last_turn:
            break
        nxt = heuristic_step(state)
        if nxt is None:
            break
        state = nxt
    return evaluate(state.observation, root_player)
