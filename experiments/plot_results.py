"""Plot results: agent A's win rate in each matchup, with its Wilson 95% interval, from a folder of harness CSVs.

Plots every CSV in results/<folder>/ (or results/ itself with no folder) and saves plot.png in that folder.
Rows from several files of the same matchup (same agents and decks) are added together into one point.
Matchups are listed in the order they were first run, oldest at the top.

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
from matplotlib.transforms import blended_transform_factory

from experiments.harness import RESULTS_DIR, wilson_interval

PLOT_NAME = "plot.png"

INK = "#0b0b0b"
MUTED = "#898781"
GRIDLINE = "#e1e0d9"
SURFACE = "#fcfcfb"
SERIES_BLUE = "#2a78d6"
FONTS = ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"]

FIGURE_WIDTH = 9
ROW_HEIGHT = 0.66
HEADER_HEIGHT = 1.05
FOOTER_HEIGHT = 0.5
LABEL_X = 0.04
VALUE_X = 0.865
PLOT_LEFT = 0.37
PLOT_RIGHT = 0.84
TICKS = [0, 0.25, 0.5, 0.75, 1]

#===================== Reading ====================#

def saved_time(path: Path) -> str:
    """Return the date and time the harness put at the end of a CSV name, such as 20261127-135858."""
    # Split at the last underscore only, since agent names like mcts_k1 hold underscores too
    return path.stem.rsplit("_", 1)[-1]


def run_order(paths: list[Path]) -> list[Path]:
    """Return the CSV files sorted by when the harness saved them, oldest first."""
    # The time is written year first with fixed widths, so sorting it as text sorts it by time
    return sorted(paths, key=saved_time)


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


def deck_name(name: str) -> str:
    """Return a deck file name in words, such as "Mega Lucario ex" for mega_lucario_ex."""
    words = []
    for word in name.split("_"):
        # "ex" is part of the card name and stays lowercase
        if word == "ex":
            words.append(word)
        else:
            words.append(word.capitalize())
    return " ".join(words)


def matchup_label(key: tuple, games: int) -> tuple[str, str]:
    """Return a matchup's two label lines: the agents, then the decks and game count, naming a shared deck once."""
    agent_a, agent_b, deck_a, deck_b = key
    if deck_a == deck_b:
        decks = f"{deck_name(deck_a)} mirror"
    else:
        decks = f"{deck_name(deck_a)} vs {deck_name(deck_b)}"
    return f"{agent_a} vs {agent_b}", f"{decks} · {games:,} games"

#===================== Plotting ====================#

def style_axes(axes, rows: int) -> None:
    """Set up the win-rate axis from 0% to 100%, with faint gridlines and a marked 50% line."""
    for spine in axes.spines.values():
        spine.set_visible(False)
    axes.set_xlim(0, 1)
    axes.set_ylim(rows - 0.5, -0.6)  # Upside down, so the first matchup is the top row
    axes.set_xticks(TICKS, [f"{tick:.0%}" for tick in TICKS])
    axes.set_yticks([])
    axes.tick_params(axis="x", length=0, pad=6, colors=MUTED, labelsize=9)
    for tick in TICKS:
        if tick != 0.5:
            axes.axvline(tick, color=GRIDLINE, linewidth=1, zorder=0)
    axes.axvline(0.5, color=MUTED, linewidth=1.2, zorder=1)
    axes.text(0.5, -0.62, "even", ha="center", va="bottom", color=MUTED, fontsize=9)


def draw_row(axes, label_position, row: int, key: tuple, wins: int, games: int) -> None:
    """Draw one matchup: labels on the left, the interval band and win-rate dot, and the numbers on the right."""
    # 1) Work out the win rate and its interval
    rate = wins / games
    low, high = wilson_interval(wins, games)
    agents, details = matchup_label(key, games)

    # 2) The band and dot sit on the win-rate axis
    axes.plot([low, high], [row, row], color=SERIES_BLUE, alpha=0.25, linewidth=10, solid_capstyle="round",
              zorder=2, clip_on=False)
    axes.scatter(rate, row, s=80, color=SERIES_BLUE, edgecolors=SURFACE, linewidths=2, zorder=3)

    # 3) The text sits at fixed spots across the figure, level with the row
    axes.text(LABEL_X, row - 0.04, agents, transform=label_position, ha="left", va="bottom", color=INK,
              fontsize=11, fontweight="semibold")
    axes.text(LABEL_X, row + 0.04, details, transform=label_position, ha="left", va="top", color=MUTED, fontsize=9)
    axes.text(VALUE_X, row - 0.04, f"{rate:.0%}", transform=label_position, ha="left", va="bottom", color=INK,
              fontsize=11, fontweight="semibold")
    axes.text(VALUE_X, row + 0.04, f"{low:.0%} to {high:.0%}", transform=label_position, ha="left", va="top",
              color=MUTED, fontsize=9)


def plot_matchups(totals: dict[tuple, dict], out_path: Path, title: str) -> None:
    """Draw one row per matchup, in the order given, with a title and key, and save it as a picture."""
    # 1) Size the figure to the number of matchups
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONTS
    rows = len(totals)
    height = HEADER_HEIGHT + FOOTER_HEIGHT + ROW_HEIGHT * rows
    figure, axes = plt.subplots(figsize=(FIGURE_WIDTH, height))
    figure.patch.set_facecolor(SURFACE)
    axes.set_facecolor(SURFACE)
    figure.subplots_adjust(left=PLOT_LEFT, right=PLOT_RIGHT, top=1 - HEADER_HEIGHT / height,
                           bottom=FOOTER_HEIGHT / height)
    style_axes(axes, rows)

    # 2) Draw each matchup. Its text is placed across the figure, at the height of its row
    label_position = blended_transform_factory(figure.transFigure, axes.transData)
    for row, (key, total) in enumerate(totals.items()):
        draw_row(axes, label_position, row, key, total["wins"], total["games"])

    # 3) Title and key
    figure.text(LABEL_X, 1 - 0.3 / height, title, ha="left", va="top", color=INK, fontsize=15,
                fontweight="semibold")
    figure.text(LABEL_X, 1 - 0.68 / height, "Dot: A's win rate.  Band: 95% interval (Wilson).", ha="left",
                va="top", color=MUTED, fontsize=9.5)

    # 4) Save the picture, creating its folder if needed
    out_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out_path, dpi=200, facecolor=SURFACE)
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
    csv_files = run_order(list(folder.glob("*.csv")))
    if not csv_files:
        parser.error(f"no CSV files in {folder}")

    # 2) Add up each matchup and save the plot in the same folder
    totals = matchup_totals(read_rows(csv_files))
    if args.title:
        title = args.title
    elif args.folder:
        title = args.folder.replace("_", " ").capitalize()  # experiment_1 becomes "Experiment 1"
    else:
        title = "Win rate by matchup"
    out_path = folder / PLOT_NAME
    plot_matchups(totals, out_path, title)
    print(f"{len(csv_files)} files, {len(totals)} matchups plotted to {out_path}")

if __name__ == "__main__":
    main()
