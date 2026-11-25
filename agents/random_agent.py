"""Random agent: the weakest baseline, picking legal moves at random."""

import random


def random_agent(obs):
    """Pick random moves from the engine's list (play a card, attack, end turn...), as many as allowed, no repeats."""
    select = obs["select"]
    return random.sample(range(len(select["option"])), select["maxCount"])
