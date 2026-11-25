"""Board evaluation: scores a game situation for one player, from -1 (lost) to 1 (won)."""

import math

from cg.api import Observation, to_observation_class

#===================== Core Functions ====================#

def evaluate(observation: dict | Observation, player: int) -> float:
    """Return how good the board is for player, from -1 to 1, by prize lead only for now."""
    # 1) Agents get a dict, search gets the class, so convert to class to be consistent
    if isinstance(observation, dict):
        observation = to_observation_class(observation)
    state = observation.current

    # 2) Finished game: 2 is a draw, otherwise result is the winning seat
    if state.result == 2:
        return 0.0
    if state.result >= 0:
        return 1.0 if state.result == player else -1.0

    # 3) Setup (turn 0): no prize taken yet, but one side's prizes are laid out before the other's
    if state.turn == 0:
        return 0.0

    # 4) Prize lead: the opponent's prizes left minus ours, so fewer left for us is better
    prize_lead = len(state.players[1 - player].prize) - len(state.players[player].prize)
    return math.tanh(prize_lead / 3)
