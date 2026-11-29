"""Slide figures for the presentation, drawn from the harness CSVs in results/ in the style of plot_results.

Text is sized for a projected 1920 px wide slide (every label at least 24 px there), so the figures are small
multiples with large type rather than one tall chart. Writes four pictures to results/slides/:
    ladder.png         each step of the agent ladder, and each agent against the official Lucario agent
    controls.png       Experiment 6 with controls: our agents and the official Lucario agent against each official deck
    weights.png        the ten evaluation features and their weights (from ptcg/evaluation.py)
    what_mattered.png  a better evaluation, more thinking time and more guesses, side by side

Use (from the repo root):
    python -m experiments.plot_slides
    python -m experiments.plot_slides --results results --out results/slides
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Draw straight to a file, so no window opens
import matplotlib.pyplot as plt
from matplotlib.transforms import blended_transform_factory

import ptcg.evaluation as evaluation
from experiments.harness import RESULTS_DIR, wilson_interval
from experiments.plot_results import FONTS, GRIDLINE, INK, MUTED, SERIES_BLUE, SURFACE, read_rows

# Categorical order from the dataviz reference palette (validated for colour-blind separation on a light surface).
# Their contrast is below 3:1, so every mark also gets a text label
AGENT_COLORS = {"heuristic": "#257de0", "planner": "#f47230", "mcts_k1": "#00b894", "official_lucario": "#f2a600"}
AGENT_NAMES = {"heuristic": "Heuristic", "planner": "Planner", "mcts_k1": "MCTS", "official_lucario": "Official Lucario"}
NEGATIVE = "#f47230"  # weights that count against the evaluating player
LUCARIO = "mega_lucario_ex"
OPPONENTS = [("official_lucario", LUCARIO, "vs Mega Lucario ex (mirror)"),
             ("official_dragapult", "dragapult_ex", "vs Dragapult ex"),
             ("official_iono", "iono", "vs Iono's"),
             ("official_abomasnow", "mega_abomasnow_ex", "vs Mega Abomasnow ex")]

# Report Table 6: the same agents with the prize-lead-only evaluation and with the weighted one (200 games each,
# from the checks run before the harness; see docs/decisions/2026-11-27-mcts-sweeps.md)
ABLATION = {"planner": ((101, 200), (120, 200)), "mcts_k1": ((111, 200), (127, 200))}

# Evaluation features in words, in the order of ptcg/evaluation.py
FEATURES = [("Prizes taken (lead)", "PRIZE_LEAD_WEIGHT"),
            ("Prizes our Active could take", "OUR_KNOCKOUT_THREAT_WEIGHT"),
            ("Prizes their Active could take", "THEIR_KNOCKOUT_THREAT_WEIGHT"),
            ("Active HP fraction", "ACTIVE_HP_WEIGHT"),
            ("Energy toward attack costs", "ENERGY_WEIGHT"),
            ("Evolution stages in play", "EVOLUTION_WEIGHT"),
            ("Benched Pokémon", "BENCH_WEIGHT"),
            ("Empty Bench", "EMPTY_BENCH_WEIGHT"),
            ("Cards in hand", "HAND_WEIGHT"),
            ("Cards the deck is below 5", "DECK_OUT_WEIGHT")]

# Type sizes in points; at the sizes the slides show these figures, 20 pt is about 28 to 40 px
LABEL = 20
TITLE = 22
TICK = 16
ROW = 0.58          # inches per row of a dot panel
DPI = 200

#===================== Reading ====================#

def all_rows(results_dir: Path) -> list[dict]:
    """Return every game once: folders 8 and 9 hold copies of Experiment 5's MCTS-vs-heuristic files."""
    paths = []
    for folder in sorted(results_dir.glob("experiment_*")):
        number = folder.name.split("_")[1]
        paths += [path for path in sorted(folder.glob("*.csv"))
                  if not (number in ("8", "9") and path.name.startswith("mcts_k1_vs_heuristic_"))]
    return read_rows(paths)


def record(rows: list[dict], agent_a: str, agent_b: str, deck_b: str | None = None) -> tuple[int, int]:
    """Return A's wins and the number of games in one matchup (any deck for B unless deck_b is given)."""
    games = [row for row in rows if row["agent_a"] == agent_a and row["agent_b"] == agent_b
             and (deck_b is None or row["deck_b"] == deck_b)]
    return sum(row["winner"] == "A" for row in games), len(games)

#===================== Drawing ====================#

def new_figure(width: float, height: float):
    """Return an empty figure on the report's surface colour and fonts."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONTS
    figure = plt.figure(figsize=(width, height))
    figure.patch.set_facecolor(SURFACE)
    return figure


def add_panel(figure, x: float, y: float, width: float, height: float):
    """Add axes placed in inches from the figure's bottom left corner."""
    fig_w, fig_h = figure.get_size_inches()
    ax = figure.add_axes([x / fig_w, y / fig_h, width / fig_w, height / fig_h])
    ax.set_facecolor(SURFACE)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return ax


def dot_panel(ax, title: str, items: list[tuple], show_labels: bool = True) -> None:
    """Draw win rates as dots on 95% interval bands, one row per (label, wins, games, colour), on a 0-100% axis.

    An item with 0 games shows only its label, so panels side by side keep their rows aligned and labelled."""
    rows = len(items)
    ax.set_xlim(0, 1)
    ax.set_ylim(rows - 0.5, -0.5)
    ax.set_yticks([])
    ax.set_xticks([0, 0.5, 1], ["0%", "50%", "100%"])
    ax.tick_params(axis="x", length=0, pad=6, colors=MUTED, labelsize=TICK)
    for tick in (0, 0.25, 0.75, 1):
        ax.axvline(tick, color=GRIDLINE, linewidth=1, zorder=0)
    ax.axvline(0.5, color=MUTED, linewidth=1.4, zorder=1)
    ax.set_title(title, loc="left", color=INK, fontsize=TITLE, fontweight="semibold", pad=10)
    label_spot = blended_transform_factory(ax.transAxes, ax.transData)
    for row, (label, wins, games, color) in enumerate(items):
        if show_labels:
            ax.text(-0.04, row, label, transform=label_spot, ha="right", va="center", color=INK, fontsize=LABEL)
        if games == 0:
            continue
        rate = wins / games
        low, high = wilson_interval(wins, games)
        ax.plot([low, high], [row, row], color=color, alpha=0.3, linewidth=12, solid_capstyle="round", zorder=2)
        ax.scatter(rate, row, s=130, color=color, edgecolors=SURFACE, linewidths=2.5, zorder=3)
        ax.text(high + 0.03, row, f"{rate:.0%}", ha="left", va="center", color=INK, fontsize=LABEL,
                fontweight="semibold")


def save(figure, out: Path) -> None:
    figure.savefig(out, dpi=DPI, facecolor=SURFACE)
    plt.close(figure)

#===================== Figures ====================#

def ladder(rows: list[dict], out: Path) -> None:
    """Two panels: each search step against the one below, and each agent against the official Lucario agent."""
    steps = [("Heuristic vs random", *record(rows, "heuristic", "random"), AGENT_COLORS["heuristic"]),
             ("Planner vs heuristic", *record(rows, "planner", "heuristic"), AGENT_COLORS["planner"]),
             ("MCTS vs heuristic", *record(rows, "mcts_k1", "heuristic"), AGENT_COLORS["mcts_k1"])]
    official = [(AGENT_NAMES[agent], *record(rows, agent, "official_lucario", LUCARIO), AGENT_COLORS[agent])
                for agent in ("heuristic", "planner", "mcts_k1")]
    height = 0.75 + ROW * 3 + 0.45
    figure = new_figure(12.6, height)
    dot_panel(add_panel(figure, 3.0, 0.45, 3.1, ROW * 3), "Each step vs the one below", steps)
    dot_panel(add_panel(figure, 8.9, 0.45, 3.1, ROW * 3), "vs official Lucario agent", official)
    save(figure, out)


def controls(rows: list[dict], out: Path) -> None:
    """Small multiples, one per official deck: our three agents and the official Lucario agent against it."""
    figure = new_figure(11.0, 2 * (0.75 + ROW * 4 + 0.45))
    panel_h = ROW * 4
    spots = [(2.5, 0.45 + panel_h + 1.2), (7.2, 0.45 + panel_h + 1.2), (2.5, 0.45), (7.2, 0.45)]
    for index, ((opponent, deck, title), (x, y)) in enumerate(zip(OPPONENTS, spots)):
        items = []
        for agent in AGENT_COLORS:
            # The heuristic's mirror games against the official agent are Experiment 3's, on any deck file
            wins, games = record(rows, agent, opponent, None if agent == "heuristic" and opponent == "official_lucario"
                                 else deck)
            items.append((AGENT_NAMES[agent], wins, games, AGENT_COLORS[agent]))
        dot_panel(add_panel(figure, x, y, 3.3, panel_h), title, items, show_labels=index % 2 == 0)
    save(figure, out)


def weights(out: Path) -> None:
    """Draw the ten evaluation weights as horizontal bars, in units of one prize card."""
    values = [(name, getattr(evaluation, constant)) for name, constant in FEATURES]
    figure = new_figure(10.5, 6.6)
    ax = add_panel(figure, 4.4, 0.5, 5.6, 5.9)
    for row, (name, weight) in enumerate(values):
        color = SERIES_BLUE if weight > 0 else NEGATIVE
        ax.barh(row, weight, height=0.64, color=color, zorder=2)
        ax.text(weight + (0.05 if weight > 0 else -0.05), row, f"{weight:+g}", ha="left" if weight > 0 else "right",
                va="center", color=INK, fontsize=LABEL, fontweight="semibold")
        ax.text(0.02, row, name, transform=blended_transform_factory(figure.transFigure, ax.transData),
                ha="left", va="center", color=INK, fontsize=LABEL)
    ax.axvline(0, color=MUTED, linewidth=1.4, zorder=1)
    ax.set_ylim(len(values) - 0.5, -0.6)
    ax.set_xlim(-2.0, 1.45)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, colors=MUTED, labelsize=TICK)
    ax.grid(axis="x", color=GRIDLINE, zorder=0)
    save(figure, out)


def what_mattered(rows: list[dict], out: Path) -> None:
    """Three panels: a better evaluation, more thinking time, more guesses (each as win rates with intervals)."""
    evaluation_items = []
    for agent, (before, after) in ABLATION.items():
        name = AGENT_NAMES[agent]
        evaluation_items += [(f"{name}, prize only", *before, AGENT_COLORS[agent]),
                             (f"{name}, weighted", *after, AGENT_COLORS[agent])]
    time_items = [(label, *record(rows, name, "heuristic"), AGENT_COLORS["mcts_k1"])
                  for label, name in (("0.25 s", "mcts_k1 0.25 s"), ("1 s", "mcts_k1"), ("4 s", "mcts_k1 4 s"))]
    guess_items = [("8 vs 1 guess", *record(rows, "mcts_k8", "mcts_k1"), AGENT_COLORS["mcts_k1"])]
    figure = new_figure(14.2, 0.75 + ROW * 4 + 0.45)
    dot_panel(add_panel(figure, 2.7, 0.45, 2.6, ROW * 4), "Better evaluation", evaluation_items)
    dot_panel(add_panel(figure, 6.4, 0.45 + ROW, 2.6, ROW * 3), "More thinking time (MCTS)", time_items)
    dot_panel(add_panel(figure, 11.3, 0.45 + ROW * 1.5, 2.6, ROW), "More guesses", guess_items)
    save(figure, out)

#===================== Main ====================#

def build_all(results_dir: Path, out_dir: Path) -> list[Path]:
    """Draw every slide figure into out_dir and return their paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = all_rows(results_dir)
    paths = [out_dir / name for name in ("ladder.png", "controls.png", "weights.png", "what_mattered.png")]
    ladder(rows, paths[0])
    controls(rows, paths[1])
    weights(paths[2])
    what_mattered(rows, paths[3])
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default=str(RESULTS_DIR), help="folder holding experiment_1 ... experiment_9")
    parser.add_argument("--out", default=str(RESULTS_DIR / "slides"), help="folder for the pictures")
    args = parser.parse_args()
    for path in build_all(Path(args.results), Path(args.out)):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
