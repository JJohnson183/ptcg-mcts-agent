"""Runs experiments 2 to 9 through the harness, one results folder per experiment, then plots each folder.

Experiment 1 (random vs random, is the harness fair?) was run first, on its own. Experiment 10 (learned
weights) is optional and not run. Game counts are the report's: 1,000 games for fast rule-based matchups, 200 to
400 for the planner and MCTS (about +-7 to +-5 points at a 95% interval). 20 MCTS processes ran this 16 GB laptop
out of memory, so search runs use 14 processes. For the report, matchups of 200 or more search games were played in
two batches a day apart and pooled; one run of this script plays the same totals in one go.

Use (from the repo root, on AC power; about 4 hours for every experiment on 14 processes):
    python -m experiments.run_experiments              # every experiment, in the order below
    python -m experiments.run_experiments --only 2 4   # some experiments
    python -m experiments.run_experiments --plot-only  # redraw the plots from the CSVs already saved
"""

import argparse
import shutil
import sys
from pathlib import Path

from agents.official import OFFICIAL_DECKS
from experiments.harness import RESULTS_DIR, run_matchup
from experiments.plot_results import PLOT_NAME, matchup_totals, plot_matchups, read_rows, run_order

LUCARIO = "mega_lucario_ex"

#===================== Experiments ====================#

# Experiment number -> (plot title, list of matchups). Each matchup is (agent A, agent B, games, extra run_matchup
# arguments). Order is the run order: cheap and most important first, the 4 s row last
EXPERIMENTS = {
    2: ("Experiment 2: does the heuristic work?", [
        ("heuristic", "random", 1000, {}),
    ]),
    3: ("Experiment 3: how good is our pilot?", [
        ("heuristic", "official_lucario", 1000, {}),
    ]),
    4: ("Experiment 4: does one-turn planning help?", [
        ("planner", "heuristic", 400, {}),
    ]),
    5: ("Experiment 5: does deeper search help?", [
        ("mcts_k1", "heuristic", 400, {}),
        ("mcts_k1", "planner", 200, {}),
    ]),
    # Experiment 6 also plays controls: the same official agents against our heuristic and planner and against the
    # official Lucario agent, so a win can be credited to search or to the deck matchup
    6: ("Experiment 6: MCTS against the official agents on their own decks", [
        # Mega Abomasnow ex has 400 search games: 200 more of MCTS and the planner confirmed the gap between them
        ("mcts_k1", name, 400 if name == "official_abomasnow" else 200, {"deck_b": deck})
        for name, deck in OFFICIAL_DECKS.items()
    ] + [
        (agent, name, 1000, {"deck_b": deck}) for name, deck in OFFICIAL_DECKS.items() if name != "official_lucario"
        for agent in ("official_lucario", "heuristic")
    ] + [
        ("planner", name, 400 if name == "official_abomasnow" else 200, {"deck_b": deck})
        for name, deck in OFFICIAL_DECKS.items()
    ]),
    8: ("Experiment 8: does the opponent model matter?", [
        ("mcts_k1", "heuristic", 100, {"settings_a": {"mode": "placeholder"}, "label_a": "mcts_k1 placeholder"}),
        ("mcts_k1", "heuristic", 100, {"settings_a": {"mode": "inferred"}, "label_a": "mcts_k1 inferred"}),
    ]),
    7: ("Experiment 7: does reasoning about hidden cards help?", [
        ("mcts_k8", "mcts_k1", 200, {}),
    ]),
    9: ("Experiment 9: how does strength scale with time?", [
        ("mcts_k1", "heuristic", 200, {"settings_a": {"budget_s": 0.25}, "label_a": "mcts_k1 0.25 s"}),
        ("mcts_k1", "heuristic", 200, {"settings_a": {"budget_s": 4.0}, "label_a": "mcts_k1 4 s"}),
    ]),
}

# Rows shared with Experiment 5 instead of replayed: MCTS K = 1 at the defaults (1 s, known decklist) vs the heuristic
SHARED_FROM_5 = {8: "known decklist", 9: "1 s"}

#===================== Main ====================#

def folder(number: int) -> Path:
    """Return the results folder of an experiment."""
    return RESULTS_DIR / f"experiment_{number}"


def share_default_row(number: int) -> None:
    """Copy Experiment 5's MCTS-vs-heuristic CSVs into another experiment's folder, so its plot shows the default row."""
    for path in folder(5).glob("mcts_k1_vs_heuristic_*.csv"):
        shutil.copy(path, folder(number) / path.name)


def plot(number: int) -> None:
    """Draw one experiment's folder of CSVs into its plot.png."""
    csv_files = run_order(list(folder(number).glob("*.csv")))
    if not csv_files:
        print(f"experiment {number}: no CSVs to plot")
        return
    plot_matchups(matchup_totals(read_rows(csv_files)), folder(number) / PLOT_NAME, EXPERIMENTS[number][0])
    print(f"experiment {number}: plotted {len(csv_files)} files to {folder(number) / PLOT_NAME}", flush=True)


def main():
    """Run the selected experiments in order, plotting each as soon as it finishes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", type=int, default=list(EXPERIMENTS), choices=list(EXPERIMENTS))
    parser.add_argument("--plot-only", action="store_true", help="redraw plots from saved CSVs without playing")
    parser.add_argument("--processes", type=int, help="worker processes (default: the harness's, cores minus 2)")
    args = parser.parse_args()
    # Output piped to a file on Windows defaults to cp1252; keep printing safe for any sign
    sys.stdout.reconfigure(encoding="utf-8")

    for number in [n for n in EXPERIMENTS if n in args.only]:
        title, matchups = EXPERIMENTS[number]
        folder(number).mkdir(parents=True, exist_ok=True)
        if not args.plot_only:
            print(f"\n######## {title} ########", flush=True)
            for agent_a, agent_b, games, extra in matchups:
                extra = dict(extra)
                if args.processes:
                    extra["processes"] = args.processes
                run_matchup(agent_a, agent_b, games, deck_a=LUCARIO, folder=f"experiment_{number}", **extra)
        if number in SHARED_FROM_5:
            share_default_row(number)
        plot(number)


if __name__ == "__main__":
    main()
