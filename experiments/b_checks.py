"""Workstream B's "done when" checks in one command, so they can be rerun as soon as A's dealer or evaluation lands.

Each check is a quick_match run (process pool, alternating seats, SafeAgent, Wilson 95% CI). The table is printed
and saved to results/b_checks_<timestamp>.md. The official tables still come from A's harness and experiments.

Use (from the repo root, plugged in; about 35 minutes for everything on 20 processes):
    python -m experiments.b_checks
    python -m experiments.b_checks --only heuristic planner     (checks whose name starts with these)
    python -m experiments.b_checks --scale 0.5                  (half the games, for a quick look)
"""

import argparse
import sys
import time
from pathlib import Path

from experiments.quick_match import run_match

#===================== Checks ====================#

# name, agent A, agent B, games, A settings, target from the master plan
CHECKS = [
    ("heuristic_vs_random", "heuristic", "random", 200, {}, "≥80% wins"),
    ("planner_vs_heuristic", "planner", "heuristic", 200, {}, "beats the heuristic"),
    ("mcts_k1_vs_heuristic", "mcts_k1", "heuristic", 200, {}, "beats the heuristic"),
    ("mcts_k1_vs_planner", "mcts_k1", "planner", 100, {}, "beats the planner"),
    ("mcts_k8_vs_mcts_k1", "mcts_k8", "mcts_k1", 100, {}, "beats K = 1 (needs the real dealer)"),
    ("mcts_k1_inferred_vs_heuristic", "mcts_k1", "heuristic", 100, {"mode": "inferred"},
     "opponent model: inferred list (needs the real dealer)"),
]

#===================== Main ====================#

def main():
    """Run the selected checks and write a markdown table of the results."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", default=[], help="run only checks whose name starts with one of these")
    parser.add_argument("--scale", type=float, default=1.0, help="multiply every game count (e.g. 0.5)")
    parser.add_argument("--processes", type=int, default=20)
    args = parser.parse_args()
    # Output piped to a file on Windows defaults to cp1252, which can't print signs like ≥
    sys.stdout.reconfigure(encoding="utf-8")

    # 1) Run each selected check
    rows = []
    for name, agent_a, agent_b, games, settings, target in CHECKS:
        if args.only and not any(name.startswith(prefix) for prefix in args.only):
            continue
        print(f"\n=== {name} ===", flush=True)
        summary = run_match(agent_a, agent_b, max(2, int(games * args.scale)), settings_a=dict(settings),
                            processes=args.processes)
        rows.append((name, target, summary))

    # 2) Markdown table, printed and saved
    lines = ["| Check | Target | Games | A wins | 95% CI | Fallbacks (A/B) | A s/decision |",
             "|---|---|---|---|---|---|---|"]
    for name, target, s in rows:
        low, high = s["ci"]
        lines.append(f"| {name} | {target} | {s['games']} | {s['rate']:.1%} | {low:.1%} to {high:.1%} | "
                     f"{s['fallbacks_a']}/{s['fallbacks_b']} | {s['mean_s']:.3f} |")
    table = "\n".join(lines)
    print("\n" + table)
    Path("results").mkdir(exist_ok=True)
    out = Path("results") / f"b_checks_{time.strftime('%Y%m%d_%H%M')}.md"
    out.write_text(table + "\n", encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
