"""Plot results: agent A's win rate in each matchup, with its Wilson 95% interval, from a folder of harness CSVs.

Plots every CSV in results/<folder>/ (or results/ itself with no folder) and saves plot.png in that folder.
Rows from several files of the same matchup (same agents and decks) are added together into one point.

Use (from the repo root):
    python -m experiments.plot_results
    python -m experiments.plot_results experiment_1
    python -m experiments.plot_results experiment_1 --title "Is the harness fair?"
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Draw straight to a file, so no window opens
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from experiments.harness import RESULTS_DIR, wilson_interval

PLOT_NAME = "plot.png"

#===================== Reading ====================#

def read_rows(paths: list[Path]) -> list[dict]:
    """Return every game row from the harness CSV files, in file order."""
    rows = []
    for path in paths:
        with path.open(newline="") as file:
            rows.extend(csv.DictReader(file))
    return rows


def matchup_totals(rows: list[dict]) -> dict[tuple, dict]:
    """Return A's wins and the game count per matchup, keyed by (agent A, agent B, deck A, deck B), in first-seen order."""
    totals = {}
    for row in rows:
        # 1) A matchup is the same two agents on the same two decks, whichever file it came from
        key = (row["agent_a"], row["agent_b"], row["deck_a"], row["deck_b"])
        if key not in totals:
            totals[key] = {"wins": 0, "games": 0}

        # 2) A draw counts as a game A did not win, as in the harness summary
        totals[key]["games"] += 1
        if row["winner"] == "A":
            totals[key]["wins"] += 1
    return totals


def matchup_label(key: tuple, games: int) -> str:
    """Return a matchup's axis label, naming the deck once when both sides play the same one."""
    agent_a, agent_b, deck_a, deck_b = key
    if deck_a == deck_b:
        return f"{agent_a} vs {agent_b} ({deck_a}, {games} games)"
    return f"{agent_a} ({deck_a}) vs {agent_b} ({deck_b}), {games} games"

#===================== Plotting ====================#

def plot_matchups(totals: dict[tuple, dict], out_path: Path, title: str) -> None:
    """Draw one row per matchup: A's win rate as a dot, its Wilson interval as a line, and 50% as a dashed line."""
    # 1) Work out each matchup's rate and how far its interval reaches on either side
    labels = []
    rates = []
    below = []
    above = []
    for key, total in totals.items():
        wins = total["wins"]
        games = total["games"]
        rate = wins / games
        low, high = wilson_interval(wins, games)
        labels.append(matchup_label(key, games))
        rates.append(rate)
        below.append(rate - low)
        above.append(high - rate)

    # 2) The first matchup goes at the top, so rows read in the order they were given
    rows = len(labels)
    heights = list(range(rows - 1, -1, -1))

    figure, axes = plt.subplots(figsize=(9, 1.2 + 0.5 * rows))
    axes.errorbar(rates, heights, xerr=[below, above], fmt="o", capsize=4)
    axes.axvline(0.5, linestyle="--", color="gray")
    axes.set_yticks(heights, labels)
    axes.set_xlim(0, 1)
    axes.set_ylim(-0.5, rows - 0.5)
    axes.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    axes.set_xlabel("A's win rate (Wilson 95% interval)")
    axes.set_title(title)
    figure.tight_layout()

    # 3) Save the picture, creating its folder if needed
    out_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out_path, dpi=150)
    plt.close(figure)

#===================== Main ====================#

def main():
    """Read every CSV in the folder, add up each matchup and save the plot beside them."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", default="", help="subfolder of results/, such as experiment_1")
    parser.add_argument("--title", help="plot title (default: the folder name)")
    args = parser.parse_args()

    # 1) Stop with a clear message when there is nothing to plot
    folder = RESULTS_DIR / args.folder
    csv_files = sorted(folder.glob("*.csv"))
    if not csv_files:
        parser.error(f"no CSV files in {folder}")

    # 2) Add up each matchup and save the plot in the same folder
    totals = matchup_totals(read_rows(csv_files))
    title = args.title or args.folder or "Win rate by matchup"
    out_path = folder / PLOT_NAME
    plot_matchups(totals, out_path, title)
    print(f"{len(csv_files)} files, {len(totals)} matchups plotted to {out_path}")

if __name__ == "__main__":
    main()
