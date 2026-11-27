"""Heuristic agent: the reflex agent (Slides 1.2). Plays the best-scoring options from ptcg.heuristic.

Before scoring attacks it plays each one once in the engine on one guess of the hidden cards, so attack
scores use real damage and knockouts (Weakness, Resistance and card effects included).
"""

from cg.api import Observation, OptionType, SelectType, to_observation_class
from ptcg.heuristic import Board, pick, score_options
from ptcg.search import heuristic_step, open_search, try_step

MAX_ATTACK_FOLLOW_UP = 20  # sub-choices to answer after an attack before reading its result

#===================== Attack simulation ====================#

def simulate_attacks(obs: dict, observation: Observation, my_deck: list[int], opp_lists: list[list[int]],
                     mode: str = "known") -> dict:
    """Return {attackId: (damage dealt, prizes taken)} by playing each attack once on one guess of the hidden cards."""
    board = Board(observation)
    attacks = [(i, o) for i, o in enumerate(board.select.option) if o.type == OptionType.ATTACK]
    if not attacks or board.opp_active is None:
        return {}

    results = {}
    me = board.me_index
    with open_search(obs, my_deck, opp_lists, mode) as root:
        for index, option in attacks:
            # 1) Step the attack, then answer our follow-up choices until the turn passes or the game ends
            state = try_step(root.searchId, [index])
            for _ in range(MAX_ATTACK_FOLLOW_UP):
                if state is None:
                    break
                current = state.observation.current
                if current.result >= 0 or current.turn != board.state.turn:
                    break
                state = heuristic_step(state)
            if state is None:
                continue

            # 2) Prizes we took, and damage if the same Pokémon is still Active
            after = state.observation.current
            prizes = len(board.me.prize) - len(after.players[me].prize)
            if after.result == me:
                prizes = max(prizes, 1)
            opp_after = after.players[1 - me].active
            damage = 0
            if opp_after and opp_after[0] is not None and opp_after[0].serial == board.opp_active.serial:
                damage = board.opp_active.hp - opp_after[0].hp
            elif prizes > 0:
                damage = board.opp_active.hp
            results[option.attackId] = (damage, prizes)
    return results

#===================== Agent ====================#

class HeuristicAgent:
    """Reflex agent: scores every option and plays the best ones. A class so it can be sent to worker processes."""

    def __init__(self, my_deck: list[int], opp_lists: list[list[int]], simulate: bool = True, mode: str = "known"):
        self.my_deck = list(my_deck)
        self.opp_lists = [list(d) for d in opp_lists]
        self.simulate = simulate
        self.mode = mode  # make_guess's opponent model for the attack simulation

    def __call__(self, obs: dict) -> list[int]:
        """Return the indexes of the options to play (or our 60 cards when the engine asks for a deck)."""
        # 1) Deck request under Kaggle's runner
        if obs["select"] is None:
            return list(self.my_deck)

        # 2) Simulate attacks only on main-phase choices that offer one
        observation = to_observation_class(obs)
        simulated = None
        if (self.simulate and obs["select"]["type"] == SelectType.MAIN
                and any(o["type"] == OptionType.ATTACK for o in obs["select"]["option"])):
            simulated = simulate_attacks(obs, observation, self.my_deck, self.opp_lists, self.mode)
        return pick(observation.select, score_options(observation, simulated))


def heuristic_agent(obs: dict) -> list[int]:
    """Plain-function heuristic with printed damage only (no deck needed), like random_agent."""
    if obs["select"] is None:
        raise ValueError("heuristic_agent has no deck; use HeuristicAgent(my_deck, opp_lists)")
    return pick(obs["select"], score_options(obs))
