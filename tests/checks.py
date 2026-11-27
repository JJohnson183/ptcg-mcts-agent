# checks.py
# Shared helpers for Workstream B's agent tests: our decks, and a bot wrapper that checks every answer.

from pathlib import Path

from cg.api import CardType, OptionType, SelectContext, SelectType
from ptcg.engine import CARDS_BY_ID

DECKS_DIR = Path(__file__).parent.parent / "decks"


def load_deck(name: str) -> list[int]:
    """Return a deck from decks/<name>.csv, one card ID per line."""
    return [int(x) for x in (DECKS_DIR / f"{name}.csv").read_text().split()]


LUCARIO = load_deck("mega_lucario_ex")
OPPONENT_DECKS = ["mega_lucario_ex", "dragapult_ex", "iono", "mega_abomasnow_ex"]


class CheckedAgent:
    """Wrap a bot and record every answer that would be illegal, every selection kind seen, and empty-bench turn ends.

    Unlike SafeAgent it doesn't fix bad answers, so a test can assert there were none.
    """

    def __init__(self, agent):
        self.agent = agent
        self.illegal = []           # (type, context, answer) for each bad answer
        self.kinds = set()          # (SelectType name, SelectContext name) seen
        self.empty_bench_ends = 0   # times we ended the turn with an empty bench and a Basic we could play

    def __call__(self, obs):
        select = obs["select"]
        answer = self.agent(obs)
        if select is None:
            return answer

        # 1) Legal: plain ints, the right count, no repeats, real options
        self.kinds.add((SelectType(select["type"]).name, SelectContext(select["context"]).name))
        legal = (isinstance(answer, list) and all(type(i) is int for i in answer)
                 and select["minCount"] <= len(answer) <= select["maxCount"]
                 and len(set(answer)) == len(answer)
                 and all(0 <= i < len(select["option"]) for i in answer))
        if not legal:
            self.illegal.append((select["type"], select["context"], answer))
            return list(range(select["maxCount"]))

        # 2) Ending the turn (End, or an attack, which also ends it) while the bench is empty and a Basic could be played
        if (select["type"] == SelectType.MAIN
                and select["option"][answer[0]]["type"] in (OptionType.END, OptionType.ATTACK)):
            me = obs["current"]["players"][obs["current"]["yourIndex"]]
            playable_basic = any(
                o["type"] == OptionType.PLAY
                and CARDS_BY_ID[me["hand"][o["index"]]["id"]].cardType == CardType.POKEMON
                and CARDS_BY_ID[me["hand"][o["index"]]["id"]].basic
                for o in select["option"])
            if not me["bench"] and playable_basic:
                self.empty_bench_ends += 1
        return answer


class SearchCounter:
    """Count search_begin and search_end calls made through a module, passing each call on to the engine."""

    def __init__(self, monkeypatch, module):
        self.begins = 0
        self.ends = 0
        real_begin, real_end = module.search_begin, module.search_end

        def begin(*args, **kwargs):
            self.begins += 1
            return real_begin(*args, **kwargs)

        def end():
            self.ends += 1
            real_end()

        monkeypatch.setattr(module, "search_begin", begin)
        monkeypatch.setattr(module, "search_end", end)
