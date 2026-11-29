"""Slide figures for the presentation, drawn from the harness CSVs in results/ in the style of plot_results.

Writes four pictures to results/slides/:
    ladder.png         each step of the agent ladder, and each agent against the official Lucario agent
    controls.png       Experiment 6 with controls: four of our agents' columns against each official agent's deck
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

import ptcg.evaluation as evaluation
from experiments.harness import RESULTS_DIR, wilson_interval
from experiments.plot_results import (FONTS, GRIDLINE, INK, MUTED, SERIES_BLUE, SURFACE, matchup_totals,
                                      plot_matchups, read_rows)

# Categorical order from the dataviz reference palette (validated for colour-blind separation on a light surface).
# Their contrast is below 3:1, so every mark also gets a text label
AGENT_COLORS = {"heuristic": "#257de0", "planner": "#f47230", "mcts_k1": "#00b894", "official_lucario": "#f2a600"}
AGENT_NAMES = {"heuristic": "Our heuristic", "planner": "Our planner", "mcts_k1": "Our MCTS",
               "official_lucario": "Official Lucario agent"}
NEGATIVE = "#f47230"  # weights that count against the evaluating player
LUCARIO = "mega_lucario_ex"
OPPONENTS = [("official_lucario", LUCARIO, "Mega Lucario ex (mirror)"),
             ("official_dragapult", "dragapult_ex", "Dragapult ex"),
             ("official_iono", "iono", "Iono's"),
             ("official_abomasnow", "mega_abomasnow_ex", "Mega Abomasnow ex")]

# Report Table 6: the same agents with the prize-lead-only evaluation and with the weighted one (200 games each,
# from the checks run before the harness; see docs/decisions/2026-11-27-mcts-sweeps.md)
ABLATION = [("Planner", (101, 200), (120, 200)), ("MCTS", (111, 200), (127, 200))]

# Evaluation features in words, in the order of ptcg/evaluation.py
FEATURES = [("Prizes taken (lead)", "PRIZE_LEAD_WEIGHT"),
            ("Prizes our Active could take next turn", "OUR_KNOCKOUT_THREAT_WEIGHT"),
            ("Prizes their Active could take next turn", "THEIR_KNOCKOUT_THREAT_WEIGHT"),
            ("Active HP fraction", "ACTIVE_HP_WEIGHT"),
            ("Energy toward attack costs", "ENERGY_WEIGHT"),
            ("Evolution stages in play", "EVOLUTION_WEIGHT"),
            ("Benched Pokémon", "BENCH_WEIGHT"),
            ("Empty Bench", "EMPTY_BENCH_WEIGHT"),
            ("Cards in hand", "HAND_WEIGHT"),
            ("Cards the deck is below 5", "DECK_OUT_WEIGHT")]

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

#===================== Shared style ====================#

def new_figure(width: float, height: float, columns: int = 1):
    """Return a figure and its axes on the report's surface colour and fonts."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONTS
    figure, axes = plt.subplots(1, columns, figsize=(width, height))
    figure.patch.set_facecolor(SURFACE)
    for ax in (axes if columns > 1 else [axes]):
        ax.set_facecolor(SURFACE)
        for spine in ax.spines.values():
            spine.set_visible(False)
    return figure, axes


def win_rate_axis(ax, rows: int, top_pad: float = 0.6) -> None:
    """Set a 0% to 100% win-rate axis with faint gridlines and a marked 50% line, first row at the top."""
    ticks = [0, 0.25, 0.5, 0.75, 1]
    ax.set_xlim(0, 1)
    ax.set_ylim(rows - 0.5, -top_pad)
    ax.set_xticks(ticks, [f"{tick:.0%}" for tick in ticks])
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, pad=6, colors=MUTED, labelsize=10)
    for tick in ticks:
        ax.axvline(tick, color=MUTED if tick == 0.5 else GRIDLINE, linewidth=1.2 if tick == 0.5 else 1, zorder=0)


def dot(ax, y: float, wins: int, games: int, color: str, size: float = 70) -> tuple[float, float, float]:
    """Draw a win rate as a dot on its Wilson 95% interval band; return the rate and the interval."""
    rate = wins / games
    low, high = wilson_interval(wins, games)
    ax.plot([low, high], [y, y], color=color, alpha=0.3, linewidth=8, solid_capstyle="round", zorder=2)
    ax.scatter(rate, y, s=size, color=color, edgecolors=SURFACE, linewidths=2, zorder=3)
    return rate, low, high

#===================== Figures ====================#

def ladder(rows: list[dict], out: Path) -> None:
    """Draw the agent ladder: each search step against the one below, then each agent against the official agent."""
    keys = [("heuristic", "random"), ("planner", "heuristic"), ("mcts_k1", "heuristic"),
            ("heuristic", "official_lucario"), ("planner", "official_lucario"), ("mcts_k1", "official_lucario")]
    names = {"heuristic": "Heuristic", "planner": "Planner", "mcts_k1": "MCTS", "random": "Random",
             "official_lucario": "Official Lucario agent"}
    picked = [dict(row, agent_a=names[row["agent_a"]], agent_b=names[row["agent_b"]]) for row in rows
              if (row["agent_a"], row["agent_b"]) in keys and row["deck_b"] == LUCARIO]
    keys = [(names[a], names[b]) for a, b in keys]
    totals = matchup_totals(picked)
    ordered = {key: totals[key] for pair in keys for key in totals if key[:2] == pair}
    plot_matchups(ordered, out, "Each step up the ladder, and against the official agent")


def controls(rows: list[dict], out: Path) -> None:
    """Draw Experiment 6 with controls: one group per official agent, one labelled row per Lucario agent."""
    agents = list(AGENT_COLORS)
    per_group = len(agents)
    figure, ax = new_figure(10, 7.6)
    figure.subplots_adjust(left=0.30, right=0.86, top=0.90, bottom=0.07)
    total_rows = len(OPPONENTS) * (per_group + 1) - 2  # the official agent doesn't play itself
    win_rate_axis(ax, total_rows, top_pad=0.9)
    y = 0
    for opponent, deck, title in OPPONENTS:
        ax.text(-0.02, y - 0.65, f"vs {title}", transform=ax.get_yaxis_transform(), ha="right", va="center",
                color=INK, fontsize=12, fontweight="semibold")
        for agent in agents:
            wins, games = (record(rows, "heuristic", "official_lucario") if agent == "heuristic" and opponent == "official_lucario"
                           else record(rows, agent, opponent, deck))
            if agent == "official_lucario" and opponent == "official_lucario" or games == 0:
                continue
            rate, low, high = dot(ax, y, wins, games, AGENT_COLORS[agent])
            ax.text(-0.02, y, AGENT_NAMES[agent], transform=ax.get_yaxis_transform(), ha="right", va="center",
                    color=MUTED, fontsize=10)
            ax.text(1.02, y, f"{rate:.0%}  ({games:,} games)", transform=ax.get_yaxis_transform(), ha="left",
                    va="center", color=INK, fontsize=10)
            y += 1
        y += 1
    figure.suptitle("Our agents (all playing Mega Lucario ex) against each official agent", x=0.03, ha="left",
                    color=INK, fontsize=14, fontweight="semibold")
    figure.text(0.03, 0.925, "Dot = win rate, band = 95% interval, line = 50%. Compare each agent with our heuristic "
                "to see what search adds beyond the deck matchup.", color=MUTED, fontsize=10)
    figure.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(figure)


def weights(out: Path) -> None:
    """Draw the ten evaluation weights as horizontal bars, in units of one prize card."""
    values = [(name, getattr(evaluation, constant)) for name, constant in FEATURES]
    figure, ax = new_figure(10, 5.6)
    figure.subplots_adjust(left=0.40, right=0.93, top=0.84, bottom=0.08)
    for row, (name, weight) in enumerate(values):
        color = SERIES_BLUE if weight > 0 else NEGATIVE
        ax.barh(row, weight, height=0.62, color=color, zorder=2)
        ax.text(weight + (0.04 if weight > 0 else -0.04), row, f"{weight:+g}", ha="left" if weight > 0 else "right",
                va="center", color=INK, fontsize=10)
        ax.text(-0.02, row, name, transform=ax.get_yaxis_transform(), ha="right", va="center", color=INK, fontsize=11)
    ax.axvline(0, color=MUTED, linewidth=1.2, zorder=1)
    ax.set_ylim(len(values) - 0.5, -0.6)
    ax.set_xlim(-1.9, 1.35)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, colors=MUTED, labelsize=10)
    ax.grid(axis="x", color=GRIDLINE, zorder=0)
    figure.suptitle("The evaluation function: ten features, weighted in prize cards", x=0.03, ha="left", color=INK,
                    fontsize=14, fontweight="semibold")
    figure.text(0.03, 0.885, "Each feature is ours minus theirs; blue helps us, orange hurts us. "
                "Score = tanh(sum / 3), from -1 (losing) to +1 (winning).", color=MUTED, fontsize=10)
    figure.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(figure)


def what_mattered(rows: list[dict], out: Path) -> None:
    """Draw three panels: a better evaluation, more thinking time, more guesses (each as win rates with intervals)."""
    panels = [
        ("Better evaluation\n(vs heuristic)", [(f"{name}, prize lead only", *before) for name, before, _ in ABLATION]
         + [(f"{name}, weighted", *after) for name, _, after in ABLATION]),
        ("More thinking time\n(MCTS vs heuristic)", [
            ("0.25 s per decision", *record(rows, "mcts_k1 0.25 s", "heuristic")),
            ("1 s per decision", *record(rows, "mcts_k1", "heuristic")),
            ("4 s per decision", *record(rows, "mcts_k1 4 s", "heuristic"))]),
        ("More guesses\n(MCTS head to head)", [("8 guesses vs 1 guess", *record(rows, "mcts_k8", "mcts_k1"))]),
    ]
    figure, axes = new_figure(13, 4.6, columns=3)
    figure.subplots_adjust(left=0.13, right=0.98, top=0.74, bottom=0.10, wspace=0.75)
    for ax, (title, items) in zip(axes, panels):
        win_rate_axis(ax, len(items))
        ax.set_title(title, color=INK, fontsize=12, fontweight="semibold", loc="left", pad=12)
        for row, (label, wins, games) in enumerate(items):
            rate, _, high = dot(ax, row, wins, games, SERIES_BLUE)
            ax.text(-0.03, row, label, transform=ax.get_yaxis_transform(), ha="right", va="center", color=INK,
                    fontsize=10)
            ax.text(high + 0.03, row, f"{rate:.0%}", ha="left", va="center", color=INK, fontsize=10,
                    fontweight="semibold")
    figure.suptitle("What changed strength: none of these gains is statistically significant, and more guesses "
                    "added nothing", x=0.02, ha="left", color=INK, fontsize=13, fontweight="semibold")
    figure.text(0.02, 0.86, "Dot = win rate, band = 95% interval, line = 50%. Evaluation numbers are the report's "
                "Table 6 checks; the rest are the harness CSVs.", color=MUTED, fontsize=10)
    figure.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(figure)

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
