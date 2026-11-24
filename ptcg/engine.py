"""Engine wrapper: keeps agents valid and runs games on the Kaggle cabt engine (cg/)."""

from typing import Callable

from cg.api import Attack, CardData, all_attack, all_card_data
from cg.game import battle_finish, battle_select, battle_start

#===================== Lookup tables ====================#

# Built once at import: a card or attack ID gives its full details (name, HP, damage, cost...)
CARDS_BY_ID: dict[int, CardData] = {card.cardId: card for card in all_card_data()}
ATTACKS_BY_ID: dict[int, Attack] = {attack.attackId: attack for attack in all_attack()}

#===================== SafeAgent ====================#

class SafeAgent:
    """Wrap an agent so it never returns an invalid answer"""

    def __init__(self, agent_fn):
        self.agent_fn = agent_fn
        self.fallbacks = 0

    def __call__(self, obs):
        """Return the agent's answer if valid, else a fallback answer."""
        # 1) Get the options and how many to pick
        select = obs["select"]

        # 2) Game start: return the agent's 60-card deck as is
        if select is None:
            return self.agent_fn(obs)

        # 3) Get the agent's answer; on a crash or a non-int pick, use the fallback
        fallback = list(range(select["maxCount"]))  # the first options, as many as allowed
        try:
            answer = self.agent_fn(obs)
            if not all(isinstance(i, int) for i in answer):
                raise TypeError("every pick must be a plain int")
        except Exception:
            self.fallbacks += 1
            return fallback

        # 4) Check if the answer is invalid, use the fallback if so
        right_count = select["minCount"] <= len(answer) <= select["maxCount"]
        no_repeats = len(set(answer)) == len(answer)
        real_options = all(0 <= i < len(select["option"]) for i in answer)  # each pick points to a real option
        if not (right_count and no_repeats and real_options):
            self.fallbacks += 1
            return fallback

        # 5) Valid so return the agent's answer
        return answer

#===================== Core Functions ====================#
def play_game(
    agent_a: Callable[[dict], list[int]],
    agent_b: Callable[[dict], list[int]],
    deck_a: list[int],
    deck_b: list[int],
    a_is_player0: bool,
) -> tuple[int, int, int]:
    """Play one full game and return (result seat, decisions, turns); result 2 is a draw."""
    # 1) Put the decks and agents in either seat 0 or 1
    deck0, deck1 = (deck_a, deck_b) if a_is_player0 else (deck_b, deck_a)
    agents = (agent_a, agent_b) if a_is_player0 else (agent_b, agent_a)

    # 2) Start the game, store the first obvservation and the start info (which has error info if the decks are invalid)
    obs, start = battle_start(deck0, deck1)
    try:
        # 3) If the start has an issue for either player, raise an exception
        if start.errorPlayer >= 0:
            raise ValueError(f"deck error type {start.errorType} in seat {start.errorPlayer}")

        # 4) Loop decisions until the game ends, calling the appropriate agent for each decision
        decisions = 0
        while obs["current"]["result"] < 0: # -1 = ongoing, 0 = player 0 wins, 1 = player 1 wins, 2 = draw
            who = obs["current"]["yourIndex"]
            obs = battle_select(agents[who](obs))
            decisions += 1

        # 5) Result is a seat (0 or 1) or 2 for a draw, not agent a or b
        return obs["current"]["result"], decisions, obs["current"]["turn"]
    finally:
        battle_finish()
