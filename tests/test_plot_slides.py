# test_plot_slides.py
# Tests for the presentation figures (experiments/plot_slides.py).
#
# What we test:
#   - all_rows: Experiment 5's copied files in folders 8 and 9 are counted once
#   - record: wins and games for one matchup, optionally for one opponent deck
#   - build_all: all four figures are drawn from a small fake results folder
#
# What we skip:
#   - how the figures look: checked by eye on the slides

import csv

from experiments.plot_slides import OPPONENTS, all_rows, build_all, record

FIELDS = ["agent_a", "agent_b", "deck_a", "deck_b", "winner"]
LUCARIO = "mega_lucario_ex"

#========== Fake results folder ==========#

def write_csv(path, agent_a, agent_b, winners, deck_b=LUCARIO):
    """Write one harness-style CSV with one row per winner ("A" or "B")."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        for winner in winners:
            writer.writerow({"agent_a": agent_a, "agent_b": agent_b, "deck_a": LUCARIO, "deck_b": deck_b,
                             "winner": winner})


def fake_results(root):
    """Build a results folder with every matchup the slide figures read, two games each (one win)."""
    games = ["A", "B"]
    write_csv(root / "experiment_2" / "heuristic_vs_random_1.csv", "heuristic", "random", games)
    write_csv(root / "experiment_3" / "heuristic_vs_official_lucario_1.csv", "heuristic", "official_lucario", games)
    write_csv(root / "experiment_4" / "planner_vs_heuristic_1.csv", "planner", "heuristic", games)
    write_csv(root / "experiment_5" / "mcts_k1_vs_heuristic_1.csv", "mcts_k1", "heuristic", games)
    for agent in ("heuristic", "planner", "mcts_k1", "official_lucario"):
        for opponent, deck, _ in OPPONENTS:
            if agent != opponent:
                write_csv(root / "experiment_6" / f"{agent}_vs_{opponent}_1.csv", agent, opponent, games, deck)
    write_csv(root / "experiment_7" / "mcts_k8_vs_mcts_k1_1.csv", "mcts_k8", "mcts_k1", games)
    write_csv(root / "experiment_9" / "mcts_k1-0.25-s_vs_heuristic_1.csv", "mcts_k1 0.25 s", "heuristic", games)
    write_csv(root / "experiment_9" / "mcts_k1-4-s_vs_heuristic_1.csv", "mcts_k1 4 s", "heuristic", games)
    # Copies of Experiment 5's file, as run_experiments puts in folders 8 and 9
    for number in (8, 9):
        write_csv(root / f"experiment_{number}" / "mcts_k1_vs_heuristic_1.csv", "mcts_k1", "heuristic", games)

#========== Tests ==========#

class TestReading:
    def test_copies_of_experiment_5_are_counted_once(self, tmp_path):
        """Verify that the MCTS-vs-heuristic copies in folders 8 and 9 don't add games."""
        fake_results(tmp_path)
        assert record(all_rows(tmp_path), "mcts_k1", "heuristic") == (1, 2)

    def test_record_filters_by_opponent_deck(self, tmp_path):
        """Verify that record counts only the games against the given deck when one is named."""
        fake_results(tmp_path)
        rows = all_rows(tmp_path)
        assert record(rows, "planner", "official_iono", "iono") == (1, 2)
        assert record(rows, "planner", "official_iono", "dragapult_ex") == (0, 0)


class TestFigures:
    def test_all_four_figures_are_drawn(self, tmp_path):
        """Verify that build_all writes the four slide pictures from a results folder."""
        fake_results(tmp_path / "results")
        paths = build_all(tmp_path / "results", tmp_path / "slides")
        assert [path.name for path in paths] == ["ladder.png", "controls.png", "weights.png", "what_mattered.png"]
        assert all(path.exists() and path.stat().st_size > 10_000 for path in paths)
