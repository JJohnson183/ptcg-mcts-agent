"""Quick match: plays two registry agents against each other and prints A's win rate with a Wilson 95% interval.

TEMPORARY: Workstream B's development check until the real harness (Workstream A) exists; the harness
replaces this, with CSV output and plots. Games run in separate processes (the engine is one game per
process), seats alternate every game, and both bots go through SafeAgent.

Use (from the repo root):
    python -m experiments.quick_match heuristic random 200
    python -m experiments.quick_match mcts_k1 heuristic 100 --deck-b dragapult_ex --budget 0.5
    python -m experiments.quick_match mcts_k8 mcts_k1 100 --mode inferred   (A guesses B's list from the library)
"""

import argparse
import math
import multiprocessing
import random
import time
from pathlib import Path

from agents.registry import AGENTS, make_agent
from ptcg.engine import SafeAgent, play_game

# Candidate decklists for the "inferred" opponent model: every deck we play against
LIBRARY = ["mega_lucario_ex", "dragapult_ex", "iono", "mega_abomasnow_ex"]

#===================== Helpers ====================#

def load_deck(name: str) -> list[int]:
    """Return a deck from decks/<name>.csv, one card ID per line."""
    return [int(x) for x in Path(f"decks/{name}.csv").read_text().split()]


def wilson(wins: float, games: int, z: float = 1.96) -> tuple[float, float]:
    """Return the Wilson 95% interval for a win rate, which behaves better than the plain formula near 0% and 100%."""
    if games == 0:
        return 0.0, 1.0
    p = wins / games
    center = (p + z * z / (2 * games)) / (1 + z * z / games)
    half = z * math.sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / (1 + z * z / games)
    return max(0.0, center - half), min(1.0, center + half)


class TimedAgent:
    """Wrap an agent and record how long each of its decisions takes."""

    def __init__(self, agent):
        self.agent = agent
        self.times = []

    def __call__(self, obs):
        start = time.perf_counter()
        answer = self.agent(obs)
        self.times.append(time.perf_counter() - start)
        return answer

#===================== One game ====================#

def play_one(job: tuple) -> dict:
    """Play one game in a worker process and return its result from A's side."""
    game_id, name_a, name_b, deck_a_name, deck_b_name, settings_a, settings_b = job
    random.seed(game_id)
    deck_a, deck_b = load_deck(deck_a_name), load_deck(deck_b_name)

    # 1) Known-decklist mode tells each agent the opponent's list; inferred mode gives A the whole library
    opp_lists_a = [load_deck(d) for d in LIBRARY] if settings_a.get("mode") == "inferred" else [deck_b]
    timed_a = TimedAgent(make_agent(name_a, deck_a, opp_lists_a, **settings_a))
    bot_a = SafeAgent(timed_a)
    bot_b = SafeAgent(make_agent(name_b, deck_b, [deck_a], **settings_b))

    # 2) Alternate seats so neither agent always goes first
    a_is_player0 = game_id % 2 == 0
    result, decisions, turns = play_game(bot_a, bot_b, deck_a, deck_b, a_is_player0)
    a_seat = 0 if a_is_player0 else 1
    return {
        "a_won": result == a_seat,
        "draw": result == 2,
        "turns": turns,
        "decisions": decisions,
        "fallbacks_a": bot_a.fallbacks,
        "fallbacks_b": bot_b.fallbacks,
        "mean_s": sum(timed_a.times) / max(1, len(timed_a.times)),
        "max_s": max(timed_a.times, default=0.0),
    }

#===================== Match ====================#

def run_match(agent_a: str, agent_b: str, games: int, deck_a: str = "mega_lucario_ex", deck_b: str = "mega_lucario_ex",
              settings_a: dict | None = None, settings_b: dict | None = None,
              processes: int = max(1, multiprocessing.cpu_count() - 2)) -> dict:
    """Play games between two registry agents in a process pool, print the summary and return it."""
    # 1) Play every game in the pool
    settings_a, settings_b = settings_a or {}, settings_b or {}
    jobs = [(i, agent_a, agent_b, deck_a, deck_b, settings_a, settings_b) for i in range(games)]
    start = time.perf_counter()
    with multiprocessing.Pool(min(processes, games)) as pool:
        results = pool.map(play_one, jobs, chunksize=1)
    seconds = time.perf_counter() - start

    # 2) Summary
    wins = sum(r["a_won"] for r in results)
    low, high = wilson(wins, len(results))
    summary = {
        "agent_a": agent_a, "agent_b": agent_b, "deck_a": deck_a, "deck_b": deck_b, "settings_a": settings_a,
        "games": len(results), "wins": wins, "rate": wins / len(results), "ci": (low, high),
        "draws": sum(r["draw"] for r in results),
        "fallbacks_a": sum(r["fallbacks_a"] for r in results), "fallbacks_b": sum(r["fallbacks_b"] for r in results),
        "mean_s": sum(r["mean_s"] for r in results) / len(results), "max_s": max(r["max_s"] for r in results),
        "mean_turns": sum(r["turns"] for r in results) / len(results), "seconds": seconds,
    }
    print(f"{agent_a} ({deck_a}) vs {agent_b} ({deck_b}), {summary['games']} games, settings {settings_a or '-'}")
    print(f"  A wins: {wins}/{summary['games']} = {summary['rate']:.1%}  (Wilson 95% CI {low:.1%} to {high:.1%}), "
          f"draws {summary['draws']}")
    print(f"  fallbacks: A {summary['fallbacks_a']}, B {summary['fallbacks_b']}")
    print(f"  A seconds per decision: mean {summary['mean_s']:.3f}, max {summary['max_s']:.2f}")
    print(f"  mean turns {summary['mean_turns']:.1f}, wall time {seconds:.0f}s", flush=True)
    return summary

#===================== Main ====================#

def main():
    """Parse the matchup, play the games in a process pool, print the summary."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("agent_a", choices=sorted(AGENTS))
    parser.add_argument("agent_b", choices=sorted(AGENTS))
    parser.add_argument("games", type=int)
    parser.add_argument("--deck-a", default="mega_lucario_ex")
    parser.add_argument("--deck-b", default="mega_lucario_ex")
    parser.add_argument("--budget", type=float, help="seconds per searched decision for search agents")
    parser.add_argument("--c", type=float, help="MCTS exploration constant for agent A")
    parser.add_argument("--cutoff", choices=["own_turn", "opp_turn", "two_turns"], help="cutoff for agent A")
    parser.add_argument("--leaf", choices=["playout", "eval_only"], help="MCTS leaf value for agent A")
    parser.add_argument("--mode", choices=["known", "inferred", "placeholder"],
                        help="agent A's opponent model for make_guess (needs Workstream A's dealer)")
    parser.add_argument("--processes", type=int, default=max(1, multiprocessing.cpu_count() - 2))
    args = parser.parse_args()

    # 1) Settings apply to the search agents only
    settings_a, settings_b = {}, {}
    search = lambda name: name == "planner" or name.startswith("mcts_k")
    if args.budget is not None:
        if search(args.agent_a):
            settings_a["budget_s"] = args.budget
        if search(args.agent_b):
            settings_b["budget_s"] = args.budget
    for key, value in (("c", args.c), ("cutoff", args.cutoff), ("leaf", args.leaf)):
        if value is not None and search(args.agent_a):
            if key in ("c", "leaf") and args.agent_a == "planner":
                continue
            settings_a[key] = value
    if args.mode is not None and args.agent_a != "random":
        settings_a["mode"] = args.mode

    # 2) Play and summarize
    run_match(args.agent_a, args.agent_b, args.games, args.deck_a, args.deck_b, settings_a, settings_b, args.processes)

if __name__ == "__main__":
    main()
