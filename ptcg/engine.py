"""Engine wrapper: keeps agents valid and runs games on the Kaggle cabt engine (cg/)."""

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
