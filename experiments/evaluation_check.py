"""Evaluation check: does the player the board score favors after turn 6 go on to win the game?

Plays heuristic against heuristic, records evaluate's score at the end of every turn, and prints how often
the player it favored won, for each turn, with a Wilson 95% interval. Turn 6 is three turns each.
Both seats play the same deck by default, since a deck that wins most games on its own would make any
score that favors it look good.

Use (from the repo root):
    python -m experiments.evaluation_check 200
    python -m experiments.evaluation_check 200 --deck-a dragapult_ex --deck-b dragapult_ex
"""

import argparse
import multiprocessing
import random
import time

from agents.registry import make_agent
from experiments.harness import load_deck, wilson_interval
from ptcg.engine import SafeAgent, play_game
from ptcg.evaluation import evaluate

# The master plan's check reads the score after turn 6, and the other turns are printed for comparison
CHECK_TURN = 6
REPORT_TURNS = range(2, 11)

#===================== Score recording ====================#

class TurnScoreRecorder:
    """Wrap an agent and record seat 0's score at the first decision of each turn, keyed by the turn just finished."""

    def __init__(self, agent, scores: dict[int, float]):
        self.agent = agent
        self.scores = scores  # Shared by both seats' wrappers, so each finished turn is scored once

    def __call__(self, obs):
        # The first decision of turn 7 shows the board as turn 6 left it
        current = obs["current"]
        if current is not None:
            finished_turn = current["turn"] - 1
            if finished_turn >= 1 and finished_turn not in self.scores:
                self.scores[finished_turn] = evaluate(obs, 0)
        return self.agent(obs)

#===================== One game ====================#

def play_one(job: tuple) -> dict:
    """Play one heuristic game in a worker process and return the winner and seat 0's score after each turn."""
    # 1) Build both bots, each told the other's deck list
    game_id, deck_a_name, deck_b_name = job
    random.seed(game_id)
    deck_a = load_deck(deck_a_name)
    deck_b = load_deck(deck_b_name)
    scores = {}
    bot_a = SafeAgent(TurnScoreRecorder(make_agent("heuristic", deck_a, [deck_b]), scores))
    bot_b = SafeAgent(TurnScoreRecorder(make_agent("heuristic", deck_b, [deck_a]), scores))

    # 2) Alternate seats so each deck goes first half the time
    a_is_player0 = game_id % 2 == 0
    result, _decisions, turns = play_game(bot_a, bot_b, deck_a, deck_b, a_is_player0)
    return {"result": result, "scores": scores, "turns": turns}

#===================== Summary ====================#

def leader_win_rate(results: list[dict], turn: int) -> tuple[int, int]:
    """Return (games the favored player won, games with a favored player) for the score after this turn."""
    wins = 0
    games = 0
    for game in results:
        # 1) Skip draws, games that ended before this turn was scored, and exactly even scores
        score = game["scores"].get(turn)
        is_draw = game["result"] == 2
        not_scored = score is None
        is_even = score == 0
        if is_draw or not_scored or is_even:
            continue

        # 2) A positive score favors seat 0, a negative one seat 1
        favored_seat = 0 if score > 0 else 1
        games += 1
        if favored_seat == game["result"]:
            wins += 1
    return wins, games


def print_summary(results: list[dict], seconds: float) -> None:
    """Print how often the favored player won after each reported turn, marking the check turn."""
    draws = sum(game["result"] == 2 for game in results)
    mean_turns = sum(game["turns"] for game in results) / len(results)
    print(f"{len(results)} games, {draws} draws, mean turns {mean_turns:.1f}, wall time {seconds:.0f}s")
    print("after turn | favored player won | Wilson 95% interval | games")
    for turn in REPORT_TURNS:
        wins, games = leader_win_rate(results, turn)
        if games == 0:
            print(f"{turn:>10} | no games reached it")
            continue
        low, high = wilson_interval(wins, games)
        mark = "  <- check" if turn == CHECK_TURN else ""
        print(f"{turn:>10} | {wins / games:>17.1%} | {low:>8.1%} to {high:.1%} | {games}{mark}")

#===================== Main ====================#

def main():
    """Play the games in a process pool and print the favored player's win rate after each turn."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("games", type=int)
    parser.add_argument("--deck-a", default="mega_lucario_ex")
    parser.add_argument("--deck-b", default="mega_lucario_ex")
    parser.add_argument("--processes", type=int, default=max(1, multiprocessing.cpu_count() - 2))
    args = parser.parse_args()

    jobs = [(game_id, args.deck_a, args.deck_b) for game_id in range(args.games)]
    start = time.perf_counter()
    with multiprocessing.Pool(min(args.processes, args.games)) as pool:
        results = pool.map(play_one, jobs, chunksize=1)
    print_summary(results, time.perf_counter() - start)

if __name__ == "__main__":
    main()
