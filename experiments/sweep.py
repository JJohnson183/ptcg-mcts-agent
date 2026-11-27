"""Settings sweeps for MCTS: each setting is played against the heuristic and reported with a Wilson 95% interval.

Screening runs (100 games each by default) to see which settings matter before A's experiments spend full game
counts on them. A setting shared by several grids (the default K = 1, 1 s, c = 1, playout) is played once.
Writes a markdown table per grid to results/sweep_<timestamp>.md.

Use (from the repo root, plugged in; about an hour for every grid on 20 processes):
    python -m experiments.sweep                          # every grid
    python -m experiments.sweep --grids time guesses     # some grids
    python -m experiments.sweep --games 50               # quicker, wider intervals
"""

import argparse
import sys
import time
from pathlib import Path

from experiments.quick_match import run_match

#===================== Grids ====================#

# Each row: (label, agent name, settings). Everything not set uses MCTSAgent's defaults: K = 1, 1 s, c = 1.0,
# cutoff at the end of the opponent's next turn, playout leaves, known decklist
GRIDS = {
    "time": [
        ("K=1, 0.25 s", "mcts_k1", {"budget_s": 0.25}),
        ("K=1, 1 s", "mcts_k1", {"budget_s": 1.0}),
        ("K=1, 4 s", "mcts_k1", {"budget_s": 4.0}),
    ],
    "guesses": [
        ("K=1, 1 s", "mcts_k1", {"budget_s": 1.0}),
        ("K=4, 1 s", "mcts_k4", {"budget_s": 1.0}),
        ("K=8, 1 s", "mcts_k8", {"budget_s": 1.0}),
        ("K=8, 4 s", "mcts_k8", {"budget_s": 4.0}),
    ],
    "exploration": [
        ("c=0.5", "mcts_k1", {"budget_s": 1.0, "c": 0.5}),
        ("c=1.0", "mcts_k1", {"budget_s": 1.0}),
        ("c=2.0", "mcts_k1", {"budget_s": 1.0, "c": 2.0}),
    ],
    "leaf": [
        ("playout to cutoff", "mcts_k1", {"budget_s": 1.0}),
        ("Eval only", "mcts_k1", {"budget_s": 1.0, "leaf": "eval_only"}),
    ],
}

#===================== Main ====================#

def key(name: str, settings: dict) -> tuple:
    """Return a hashable id for an agent and its settings, with defaults filled in, so repeats are played once."""
    full = {"budget_s": 1.0, "c": 1.0, "cutoff": "opp_turn", "leaf": "playout", **settings}
    return (name, tuple(sorted(full.items())))


def main():
    """Play every selected grid against the heuristic and write one table per grid."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--grids", nargs="*", default=list(GRIDS), choices=list(GRIDS))
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--opponent", default="heuristic")
    parser.add_argument("--processes", type=int, default=20)
    args = parser.parse_args()
    # Output piped to a file on Windows defaults to cp1252, which can't print signs like ≥
    sys.stdout.reconfigure(encoding="utf-8")

    # 1) Play each distinct setting once
    played: dict = {}
    for grid in args.grids:
        for label, name, settings in GRIDS[grid]:
            k = key(name, settings)
            if k in played:
                continue
            print(f"\n=== {grid}: {label} ===", flush=True)
            played[k] = run_match(name, args.opponent, args.games, settings_a=dict(settings), processes=args.processes)

    # 2) One markdown table per grid
    out_lines = [f"Sweeps against {args.opponent}, {args.games} games per row, Lucario mirror\n"]
    for grid in args.grids:
        out_lines += [f"\n### {grid}\n", "| Setting | MCTS wins | 95% CI | s/decision | Fallbacks |", "|---|---|---|---|---|"]
        for label, name, settings in GRIDS[grid]:
            s = played[key(name, settings)]
            low, high = s["ci"]
            out_lines.append(f"| {label} | {s['rate']:.1%} | {low:.1%} to {high:.1%} | {s['mean_s']:.2f} | "
                             f"{s['fallbacks_a']} |")
    table = "\n".join(out_lines)
    print("\n" + table)
    Path("results").mkdir(exist_ok=True)
    out = Path("results") / f"sweep_{time.strftime('%Y%m%d_%H%M')}.md"
    out.write_text(table + "\n", encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
