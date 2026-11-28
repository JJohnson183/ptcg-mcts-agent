"""Experiment harness: plays two registry agents against each other and writes one CSV row per game.

Games run in a process pool, one engine game per process at a time. A's seat alternates every game,
both bots go through SafeAgent, and A's win rate is printed with a Wilson 95% interval.

Use (from the repo root):
    python -m experiments.harness random random 1000
    python -m experiments.harness heuristic random 200 --deck-b dragapult_ex --folder experiment_2
    python -m experiments.harness mcts_k1 heuristic 400 --budget 4 --mode inferred --folder experiment_9
"""

import argparse
import csv
import math
import multiprocessing
import random
import time
from pathlib import Path

from agents.registry import AGENTS, make_agent
from ptcg.engine import SafeAgent, play_game

# 1.96 standard deviations either side of the mean covers 95% of a normal curve
Z_95 = 1.96

# Candidate decklists an agent guesses from in the "inferred" opponent model
LIBRARY = ["mega_lucario_ex", "dragapult_ex", "iono", "mega_abomasnow_ex"]

RESULTS_DIR = Path("results")

# One CSV row per game. Columns are the master plan's, plus how many answers SafeAgent replaced
COLUMNS = [
    "game_id",
    "agent_a",
    "agent_b",
    "deck_a",
    "deck_b",
    "a_seat",                      # 0 means A went first
    "winner",                      # "A", "B" or "draw"
    "turns",
    "total_decisions",             # Both players' decisions added together
    "a_mean_seconds_per_decision",
    "a_max_seconds_per_decision",
    "a_replaced_answers",          # Illegal answers or crashes SafeAgent swapped for a legal pick
    "b_replaced_answers",
    "seed",                        # Python's random seed; the engine's own shuffling may not follow it
]

#===================== Decks ====================#

def load_deck(name: str) -> list[int]:
    """Return the deck in decks/<name>.csv, one card ID per line."""
    return [int(card_id) for card_id in Path(f"decks/{name}.csv").read_text().split()]


def opponent_lists(settings: dict, opponent_deck: list[int]) -> list[list[int]]:
    """Return the decklists an agent is told its opponent may play: the whole library when inferring, else the real one."""
    if settings.get("mode") == "inferred":
        return [load_deck(name) for name in LIBRARY]
    return [opponent_deck]

#===================== Win rates ====================#

def wilson_interval(wins: int, games: int) -> tuple[float, float]:
    """Return the Wilson 95% interval (low, high) for a win rate of wins out of games."""
    # 1) With no games played, the win rate could be anything
    if games == 0:
        return 0.0, 1.0

    # 2) Wilson's formula pulls the center toward 50% and widens the range near 0% and 100%,
    #    so 0 wins out of 10 still gives a range above 0% instead of exactly 0% to 0%
    rate = wins / games
    z_squared = Z_95 * Z_95
    shrink = 1 + z_squared / games
    center = (rate + z_squared / (2 * games)) / shrink
    spread = rate * (1 - rate) / games + z_squared / (4 * games * games)
    half_width = Z_95 * math.sqrt(spread) / shrink

    # 3) Rounding can push an end a hair past 0 or 1, so clamp it
    low = max(0.0, center - half_width)
    high = min(1.0, center + half_width)
    return low, high

#===================== One game ====================#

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


def a_seat_for(game_id: int) -> int:
    """Return A's seat for this game: 0 (first) on even games, 1 on odd games, so each agent goes first half the time."""
    return game_id % 2


def winner_label(result: int, a_seat: int) -> str:
    """Turn play_game's winning seat (0, 1, or 2 for a draw) into "A", "B" or "draw"."""
    if result == 2:
        return "draw"
    if result == a_seat:
        return "A"
    return "B"


def play_recorded_game(agent_a, agent_b, deck_a: list[int], deck_b: list[int], a_seat: int) -> dict:
    """Play one game with A in the given seat and return the winner, lengths, A's timing and replaced answers."""
    # 1) Time A's own decisions inside SafeAgent, so replaced answers don't count as A's thinking
    timed_a = TimedAgent(agent_a)
    bot_a = SafeAgent(timed_a)
    bot_b = SafeAgent(agent_b)

    # 2) Play, then turn the winning seat back into A or B
    a_is_player0 = a_seat == 0
    result, decisions, turns = play_game(bot_a, bot_b, deck_a, deck_b, a_is_player0)
    decision_count = max(1, len(timed_a.times))
    return {
        "a_seat": a_seat,
        "winner": winner_label(result, a_seat),
        "turns": turns,
        "total_decisions": decisions,
        "a_mean_seconds_per_decision": sum(timed_a.times) / decision_count,
        "a_max_seconds_per_decision": max(timed_a.times, default=0.0),
        "a_replaced_answers": bot_a.fallbacks,
        "b_replaced_answers": bot_b.fallbacks,
    }


def play_one_game(job: tuple) -> dict:
    """Build both agents by name in a worker process, play one game and return its CSV row."""
    # 1) Seed Python's random first, so agent building and play both follow it
    game_id, seed, agent_a_name, agent_b_name, deck_a_name, deck_b_name, settings_a, settings_b, label_a = job
    random.seed(seed)

    # 2) Each agent is told the other's decklist, or the whole library when inferring it
    deck_a = load_deck(deck_a_name)
    deck_b = load_deck(deck_b_name)
    agent_a = make_agent(agent_a_name, deck_a, opponent_lists(settings_a, deck_b), **settings_a)
    agent_b = make_agent(agent_b_name, deck_b, opponent_lists(settings_b, deck_a), **settings_b)

    # 3) Play and label the row
    played = play_recorded_game(agent_a, agent_b, deck_a, deck_b, a_seat_for(game_id))
    labels = {
        "game_id": game_id,
        "agent_a": label_a or agent_a_name,  # A label keeps setting variants apart in the CSV and plot
        "agent_b": agent_b_name,
        "deck_a": deck_a_name,
        "deck_b": deck_b_name,
        "seed": seed,
    }
    return {**labels, **played}

#===================== Matchup ====================#

def write_rows(rows: list[dict], path: Path) -> None:
    """Write the game rows to a CSV file with a header row, creating its folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def print_summary(rows: list[dict], path: Path, seconds: float) -> None:
    """Print A's win rate with its Wilson interval, draws, replaced answers, A's timing and the CSV path."""
    games = len(rows)
    wins = sum(row["winner"] == "A" for row in rows)
    draws = sum(row["winner"] == "draw" for row in rows)
    low, high = wilson_interval(wins, games)
    replaced_a = sum(row["a_replaced_answers"] for row in rows)
    replaced_b = sum(row["b_replaced_answers"] for row in rows)
    mean_seconds = sum(row["a_mean_seconds_per_decision"] for row in rows) / games
    max_seconds = max(row["a_max_seconds_per_decision"] for row in rows)

    first = rows[0]
    print(f"{first['agent_a']} ({first['deck_a']}) vs {first['agent_b']} ({first['deck_b']}), {games} games")
    print(f"  A wins: {wins}/{games} = {wins / games:.1%}  (Wilson 95% interval {low:.1%} to {high:.1%}), draws {draws}")
    print(f"  replaced answers: A {replaced_a}, B {replaced_b}")
    print(f"  A seconds per decision: mean {mean_seconds:.4f}, max {max_seconds:.3f}")
    print(f"  wall time {seconds:.0f}s, rows in {path}", flush=True)


def run_matchup(agent_a: str, agent_b: str, games: int, deck_a: str = "mega_lucario_ex",
                deck_b: str = "mega_lucario_ex", settings_a: dict | None = None, settings_b: dict | None = None,
                processes: int = max(1, multiprocessing.cpu_count() - 2), folder: str = "",
                label_a: str = "") -> list[dict]:
    """Play games between two registry agents in a process pool, write the CSV, print the summary, return the rows.

    The CSV goes in results/<folder>/, or results/ itself when folder is empty. label_a, such as "mcts_k1 4 s",
    replaces A's name in the CSV and file name, so runs of one agent with different settings plot as separate rows.
    """
    # 1) Draw a fresh seed per game, so repeat runs of a matchup don't replay the same randomness
    settings_a = settings_a or {}
    settings_b = settings_b or {}
    jobs = []
    for game_id in range(games):
        seed = random.randrange(2**32)
        jobs.append((game_id, seed, agent_a, agent_b, deck_a, deck_b, settings_a, settings_b, label_a))

    # 2) Play every game in the pool, one engine game per process at a time
    start = time.perf_counter()
    with multiprocessing.Pool(min(processes, games)) as pool:
        rows = pool.map(play_one_game, jobs, chunksize=1)
    seconds = time.perf_counter() - start

    # 3) Save one row per game under a timestamped name, so a new run never overwrites an old one
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name_a = (label_a or agent_a).replace(" ", "-")  # No spaces in file names
    path = RESULTS_DIR / folder / f"{name_a}_vs_{agent_b}_{stamp}.csv"
    write_rows(rows, path)
    print_summary(rows, path, seconds)
    return rows

#===================== Main ====================#

def main():
    """Parse the matchup, play it through the harness and print the summary."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("agent_a", choices=sorted(AGENTS))
    parser.add_argument("agent_b", choices=sorted(AGENTS))
    parser.add_argument("games", type=int)
    parser.add_argument("--deck-a", default="mega_lucario_ex")
    parser.add_argument("--deck-b", default="mega_lucario_ex")
    parser.add_argument("--processes", type=int, default=max(1, multiprocessing.cpu_count() - 2))
    parser.add_argument("--folder", default="", help="subfolder of results/ for the CSV, such as experiment_1")
    parser.add_argument("--mode", choices=["known", "inferred", "placeholder"],
                        help="agent A's guess at the opponent's deck (default: the agent's own, known)")
    parser.add_argument("--budget", type=float, help="agent A's seconds per move, for the planner and MCTS agents")
    args = parser.parse_args()

    # Only the flags given become settings, so leaving them out keeps each agent's own defaults
    settings_a = {}
    if args.mode is not None:
        settings_a["mode"] = args.mode
    if args.budget is not None:
        settings_a["budget_s"] = args.budget
    run_matchup(args.agent_a, args.agent_b, args.games, args.deck_a, args.deck_b, settings_a=settings_a,
                processes=args.processes, folder=args.folder)

if __name__ == "__main__":
    main()
