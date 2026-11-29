"""Builds the final report PDF from the text below and the experiment CSVs in results/.

Every win rate in the report is computed here from the harness CSVs, so rerunning experiments and rebuilding
updates the numbers. Results from earlier B checks and sweeps (run with experiments/quick_match.py before the
harness existed) are typed in, with the docs they come from.

Use (from the repo root):
    python -m report.build_report                        # results/ next to this repo
    python -m report.build_report --results ../ptcg-mcts-agent/results
Writes report/report.pdf. Each experiment's own plot is in results/experiment_N/plot.png.
"""

import argparse
import csv
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String

from experiments.harness import wilson_interval

HERE = Path(__file__).resolve().parent
FIGURES = HERE / "figures"

#===================== Fonts and styles ====================#

FONT_DIR = Path("C:/Windows/Fonts")
pdfmetrics.registerFont(TTFont("Serif", FONT_DIR / "times.ttf"))
pdfmetrics.registerFont(TTFont("Serif-Bold", FONT_DIR / "timesbd.ttf"))
pdfmetrics.registerFont(TTFont("Serif-Italic", FONT_DIR / "timesi.ttf"))
pdfmetrics.registerFont(TTFont("Serif-BoldItalic", FONT_DIR / "timesbi.ttf"))
pdfmetrics.registerFont(TTFont("Mono", FONT_DIR / "consola.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic",
                              boldItalic="Serif-BoldItalic")

INK = colors.HexColor("#111111")
MUTED = colors.HexColor("#555555")
RULE = colors.HexColor("#999999")
HEAD_BG = colors.HexColor("#e8e8e8")

BODY = ParagraphStyle("body", fontName="Serif", fontSize=12, leading=14.4, alignment=TA_JUSTIFY, spaceAfter=6,
                      textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=10, leading=12, alignment=0)
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=10, leading=12, alignment=TA_CENTER, spaceBefore=3,
                         spaceAfter=10, textColor=MUTED)
H1 = ParagraphStyle("h1", fontName="Serif-Bold", fontSize=15, leading=18, spaceBefore=12, spaceAfter=6, textColor=INK,
                    keepWithNext=1)
H2 = ParagraphStyle("h2", fontName="Serif-Bold", fontSize=12.5, leading=15, spaceBefore=8, spaceAfter=4, textColor=INK,
                    keepWithNext=1)
TITLE = ParagraphStyle("title", fontName="Serif-Bold", fontSize=20, leading=25, alignment=TA_CENTER, spaceAfter=14)
CENTER = ParagraphStyle("center", parent=BODY, alignment=TA_CENTER)
CELL = ParagraphStyle("cell", fontName="Serif", fontSize=10, leading=12, textColor=INK)
CELL_BOLD = ParagraphStyle("cellb", parent=CELL, fontName="Serif-Bold")
REF = ParagraphStyle("ref", parent=BODY, fontSize=11, leading=13.2, leftIndent=24, firstLineIndent=-24, alignment=0)

GROUP = "Team AJ"
TITLE_TEXT = "Pok&eacute;mon TCG Monte Carlo Tree Search Agent"
AUTHORS = "Arriza Wibowo and Jordan Johnson"
COURSE = "CS 5820 Artificial Intelligence, Western Michigan University"
DATE = "November 28, 2026"
REPO = "https://github.com/JJohnson183/ptcg-mcts-agent"

#===================== References (numbered by first citation) ====================#

REFERENCES = {
    "kaggle": 'Kaggle, "Pok&eacute;mon TCG AI Battle Challenge," competition page and the cabt engine '
              '(cg library) documentation, 2026. [Online]. Available: '
              'https://www.kaggle.com/competitions/pokemon-tcg-ai-battle (accessed Nov. 28, 2026).',
    "aima": 'S. Russell and P. Norvig, <i>Artificial Intelligence: A Modern Approach</i>, 4th ed. Hoboken, NJ, '
            'USA: Pearson, 2020.',
    "browne": 'C. B. Browne, E. Powley, D. Whitehouse, S. M. Lucas, P. I. Cowling, P. Rohlfshagen, S. Tavener, '
              'D. Perez, S. Samothrakis, and S. Colton, "A survey of Monte Carlo tree search methods," <i>IEEE '
              'Transactions on Computational Intelligence and AI in Games</i>, vol. 4, no. 1, pp. 1-43, 2012, '
              'doi: 10.1109/TCIAIG.2012.2186810.',
    "ensemble": 'P. I. Cowling, C. D. Ward, and E. J. Powley, "Ensemble determinization in Monte Carlo tree search '
                'for the imperfect information card game Magic: The Gathering," <i>IEEE Transactions on '
                'Computational Intelligence and AI in Games</i>, vol. 4, no. 4, pp. 241-257, 2012, '
                'doi: 10.1109/TCIAIG.2012.2204883.',
    "ismcts": 'P. I. Cowling, E. J. Powley, and D. Whitehouse, "Information set Monte Carlo tree search," <i>IEEE '
              'Transactions on Computational Intelligence and AI in Games</i>, vol. 4, no. 2, pp. 120-143, 2012, '
              'doi: 10.1109/TCIAIG.2012.2200894.',
    "frank": 'I. Frank and D. Basin, "Search in games with incomplete information: A case study using Bridge card '
             'play," <i>Artificial Intelligence</i>, vol. 100, no. 1-2, pp. 87-123, 1998, '
             'doi: 10.1016/S0004-3702(97)00082-9.',
    "official": 'Pok&eacute;mon TCG AI Battle Challenge organizers, "Sample rule-based agents for the Mega Lucario '
                'ex, Dragapult ex, Iono\'s and Mega Abomasnow ex decks," Kaggle notebooks, 2026. [Online]. '
                'Available: https://www.kaggle.com/competitions/pokemon-tcg-ai-battle/code (accessed Nov. 28, 2026).',
    "kocsis": 'L. Kocsis and C. Szepesv&aacute;ri, "Bandit based Monte-Carlo planning," in <i>Machine Learning: '
              'ECML 2006</i>, Lecture Notes in Computer Science, vol. 4212. Berlin, Germany: Springer, 2006, '
              'pp. 282-293, doi: 10.1007/11871842_29.',
    "rosin": 'C. D. Rosin, "Multi-armed bandits with episode context," <i>Annals of Mathematics and Artificial '
             'Intelligence</i>, vol. 61, no. 3, pp. 203-230, 2011, doi: 10.1007/s10472-011-9258-6.',
    "silver": 'D. Silver, J. Schrittwieser, K. Simonyan, I. Antonoglou, A. Huang, A. Guez, T. Hubert, L. Baker, '
              'M. Lai, A. Bolton, Y. Chen, T. Lillicrap, F. Hui, L. Sifre, G. van den Driessche, T. Graepel, and '
              'D. Hassabis, "Mastering the game of Go without human knowledge," <i>Nature</i>, vol. 550, '
              'no. 7676, pp. 354-359, 2017, doi: 10.1038/nature24270.',
    "wilson": 'E. B. Wilson, "Probable inference, the law of succession, and statistical inference," <i>Journal of '
              'the American Statistical Association</i>, vol. 22, no. 158, pp. 209-212, 1927, '
              'doi: 10.1080/01621459.1927.10502953.',
    "repo": f'A. Wibowo and J. Johnson, "ptcg-mcts-agent," source code repository, 2026. [Online]. Available: {REPO} (accessed Nov. 28, 2026).',
}
cited: list[str] = []


def cite(text: str) -> str:
    """Replace {key} citations with [n], numbering references in the order they are first cited."""
    def number(match):
        keys = [key.strip() for key in match.group(1).split(",")]
        numbers = []
        for key in keys:
            if key not in REFERENCES:
                raise KeyError(f"unknown reference {key}")
            if key not in cited:
                cited.append(key)
            numbers.append(str(cited.index(key) + 1))
        return "[" + ", ".join(numbers) + "]"
    return re.sub(r"\{([a-z, ]+)\}", number, text)

#===================== Results from the harness CSVs ====================#

class Results:
    """Reads every experiment folder's CSVs and answers win-rate questions about one matchup."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.rows = {}
        for path in sorted(folder.glob("experiment_*/*.csv")):
            number = int(path.parent.name.split("_")[1])
            with path.open(newline="") as file:
                self.rows.setdefault(number, {})[path.name] = list(csv.DictReader(file))

    def get(self, number: int, agent_a: str, agent_b: str, deck_b: str | None = None) -> dict | None:
        """Return wins, games, rate and Wilson interval of A in one experiment's matchup, or None if not run."""
        wins = games = 0
        for rows in self.rows.get(number, {}).values():
            for row in rows:
                if row["agent_a"] == agent_a and row["agent_b"] == agent_b and (deck_b is None or row["deck_b"] == deck_b):
                    games += 1
                    wins += row["winner"] == "A"
        if games == 0:
            return None
        low, high = wilson_interval(wins, games)
        return {"wins": wins, "games": games, "rate": wins / games, "low": low, "high": high}

    def unique_rows(self):
        """Yield every game once: folders 8 and 9 hold copies of Experiment 5's MCTS-vs-heuristic CSVs."""
        for number, files in self.rows.items():
            for name, rows in files.items():
                if number in (8, 9) and name.startswith("mcts_k1_vs_heuristic_"):
                    continue
                yield from rows

    def draws(self) -> int:
        return sum(row["winner"] not in ("A", "B") for row in self.unique_rows())

    def seat_zero_wins(self, number: int, agent_a: str, agent_b: str) -> tuple[int, int]:
        """Return how many games the player in seat 0 (who moves first) won, and the number of games."""
        rows = [row for rows in self.rows.get(number, {}).values() for row in rows
                if row["agent_a"] == agent_a and row["agent_b"] == agent_b]
        return sum((row["winner"] == "A") == (row["a_seat"] == "0") for row in rows if row["winner"] in "AB"), len(rows)

    def replaced(self) -> tuple[int, int]:
        """Return how many answers SafeAgent replaced for our agents, and the number of games, over all CSVs."""
        replaced = games = 0
        for files in [None]:
            for rows in [list(self.unique_rows())]:
                for row in rows:
                    games += 1
                    replaced += int(row["a_replaced_answers"])
                    if not row["agent_b"].startswith(("official", "random")):
                        replaced += int(row["b_replaced_answers"])
        return replaced, games


def pct(value: float) -> str:
    return f"{100 * value:.1f}%"


def cell_text(r: dict | None) -> str:
    """Return "47.0% (40 to 54)" for a table cell, or "not run"."""
    if r is None:
        return "not run"
    return f"{pct(r['rate'])} ({100 * r['low']:.0f} to {100 * r['high']:.0f})"


def result_text(r: dict | None) -> str:
    """Return "61.0% (55.4% to 66.3%, 300 games)" or "pending"."""
    if r is None:
        return "pending"
    return f"{pct(r['rate'])} ({pct(r['low'])} to {pct(r['high'])}, {r['games']:,} games)"

#===================== Layout helpers ====================#

story = []


def h1(text: str):
    story.append(Paragraph(text, H1))


def h2(text: str):
    story.append(Paragraph(text, H2))


def p(text: str, style=BODY):
    story.append(Paragraph(cite(text), style))


def bullets(items: list[str]):
    story.append(ListFlowable([ListItem(Paragraph(cite(item), BODY), leftIndent=14) for item in items],
                              bulletType="bullet", start="•", leftIndent=14, bulletFontSize=9))


def table(rows: list[list[str]], widths: list[float], caption: str = "", bold_first_col=False, split=False):
    """Add a ruled table with a grey header row and a caption above it."""
    cells = []
    for i, row in enumerate(rows):
        style = CELL_BOLD if i == 0 else CELL
        cells.append([Paragraph(cite(str(value)), CELL_BOLD if (bold_first_col and j == 0 and i > 0) else style)
                      for j, value in enumerate(row)])
    t = Table(cells, colWidths=[w * inch for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
        ("LINEBELOW", (0, 1), (-1, -2), 0.25, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    block = []
    if caption:
        block.append(Paragraph(cite(caption), CAPTION))
    block.append(t)
    block.append(Spacer(1, 8))
    story.extend(block) if split else story.append(KeepTogether(block))


def figure(path: Path, width_in: float, caption: str):
    if not path.exists():
        p(f"<i>[Figure missing: {path.name}]</i>")
        return
    from PIL import Image as PILImage
    w, h = PILImage.open(path).size
    story.append(KeepTogether([Image(str(path), width=width_in * inch, height=width_in * inch * h / w),
                               Paragraph(cite(caption), CAPTION)]))


def decision_flow() -> Drawing:
    """Draw how MCTS answers one decision: dealer guesses, tree search with the heuristic, Eval at the cutoff."""
    d = Drawing(6.5 * inch, 2.35 * inch)
    boxes = [
        (0.0, 1.2, "Observation", "what we can see"),
        (1.35, 1.2, "Worth searching?", "main phase or a target"),
        (2.7, 1.2, "Dealer: K guesses", "from the decklists"),
        (4.05, 1.2, "One tree per guess", "PUCT, heuristic prior"),
        (5.4, 1.2, "Most visits", "summed over trees"),
        (1.35, 0.1, "Heuristic answers", "everything else, instantly"),
        (4.05, 0.1, "Playout to cutoff", "heuristic plays, then Eval"),
    ]
    w, h = 1.1 * inch, 0.62 * inch
    for x, y, title, sub in boxes:
        d.add(Rect(x * inch, y * inch, w, h, rx=5, ry=5, fillColor=colors.HexColor("#f2f2f2"), strokeColor=INK,
                   strokeWidth=0.8))
        d.add(String(x * inch + w / 2, y * inch + h - 0.24 * inch, title, fontName="Serif-Bold", fontSize=9,
                     textAnchor="middle"))
        d.add(String(x * inch + w / 2, y * inch + 0.13 * inch, sub, fontName="Serif", fontSize=7.5,
                     textAnchor="middle", fillColor=MUTED))

    def arrow(x1, y1, x2, y2, label=""):
        d.add(Line(x1 * inch, y1 * inch, x2 * inch, y2 * inch, strokeColor=INK, strokeWidth=0.8))
        if x2 != x1:
            sign = 1 if x2 > x1 else -1
            pts = [x2 * inch, y2 * inch, (x2 - sign * 0.08) * inch, (y2 + 0.04) * inch,
                   (x2 - sign * 0.08) * inch, (y2 - 0.04) * inch]
        else:
            sign = 1 if y2 > y1 else -1
            pts = [x2 * inch, y2 * inch, (x2 - 0.04) * inch, (y2 - sign * 0.08) * inch,
                   (x2 + 0.04) * inch, (y2 - sign * 0.08) * inch]
        d.add(Polygon(pts, fillColor=INK, strokeColor=INK, strokeWidth=0.5))
        if label:
            d.add(String((x1 + x2) / 2 * inch + 0.05 * inch, (y1 + y2) / 2 * inch, label, fontName="Serif",
                         fontSize=7.5, fillColor=MUTED))

    for x in (1.1, 2.45, 3.8, 5.15):
        arrow(x, 1.51, x + 0.25, 1.51)
    arrow(1.9, 1.2, 1.9, 0.72, "no")
    arrow(4.48, 1.2, 4.48, 0.72, "leaf")
    arrow(4.72, 0.72, 4.72, 1.2, "value")
    return d

#===================== Report text ====================#

def build(results: Results, out: Path):
    R = results
    e = {
        "e1": R.get(1, "random", "random"),
        "e2": R.get(2, "heuristic", "random"),
        "e3": R.get(3, "heuristic", "official_lucario"),
        "e4": R.get(4, "planner", "heuristic"),
        "e5h": R.get(5, "mcts_k1", "heuristic"),
        "e5p": R.get(5, "mcts_k1", "planner"),
        "e6l": R.get(6, "mcts_k1", "official_lucario"),
        "e6d": R.get(6, "mcts_k1", "official_dragapult"),
        "e6i": R.get(6, "mcts_k1", "official_iono"),
        "e6a": R.get(6, "mcts_k1", "official_abomasnow"),
        "e7": R.get(7, "mcts_k8", "mcts_k1"),
        "e8p": R.get(8, "mcts_k1 placeholder", "heuristic"),
        "e8i": R.get(8, "mcts_k1 inferred", "heuristic"),
        "e9q": R.get(9, "mcts_k1 0.25 s", "heuristic"),
        "e9f": R.get(9, "mcts_k1 4 s", "heuristic"),
        "chl": R.get(3, "heuristic", "official_lucario"),
        "chd": R.get(6, "heuristic", "official_dragapult"),
        "chi": R.get(6, "heuristic", "official_iono"),
        "cha": R.get(6, "heuristic", "official_abomasnow"),
        "cpl": R.get(6, "planner", "official_lucario"),
        "cpd": R.get(6, "planner", "official_dragapult"),
        "cpi": R.get(6, "planner", "official_iono"),
        "cpa": R.get(6, "planner", "official_abomasnow"),
        "cod": R.get(6, "official_lucario", "official_dragapult"),
        "coi": R.get(6, "official_lucario", "official_iono"),
        "coa": R.get(6, "official_lucario", "official_abomasnow"),
    }
    t = {key: result_text(value) for key, value in e.items()}
    # Short forms for use inside parentheses in running text, such as "60.5% over 200 games"
    t.update({key + "s": "pending" if value is None else f"{pct(value['rate'])} over {value['games']:,} games"
              for key, value in e.items()})
    replaced, games_total = R.replaced()
    draws = R.draws()
    seat0, seat_games = R.seat_zero_wins(1, "random", "random")
    t["seat0"] = f"{100 * seat0 / seat_games:.1f}%"
    t["BEST"] = BEST.format(**t)

    # ---------- Cover page ----------
    story.append(Spacer(1, 0.6 * inch))
    story.append(Paragraph(TITLE_TEXT, TITLE))
    story.append(Paragraph(f"{GROUP}", CENTER))
    story.append(Paragraph(AUTHORS, CENTER))
    story.append(Paragraph(COURSE, CENTER))
    story.append(Paragraph(f"Final Project, Option B &middot; {DATE}", CENTER))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("Abstract", H2))
    p(ABSTRACT.format(**t))
    story.append(PageBreak())

    # ---------- 1. Introduction ----------
    h1("1. Introduction")
    p("The Pok&eacute;mon Trading Card Game (TCG) is a two-player card game. The rules needed to read this report "
      "fit in one paragraph (a glossary of every term ships with the code as report/glossary.pdf). Each player brings a 60-card deck and sets aside six "
      "face-down <b>prize cards</b>. Each side has one <b>Active</b> Pok&eacute;mon, the only one that attacks and "
      "can be attacked, and up to five reserve Pok&eacute;mon on the <b>Bench</b>. A Pok&eacute;mon has hit points "
      "(<b>HP</b>); when damage reaches its HP it is <b>knocked out</b>, its owner promotes a Benched Pok&eacute;mon "
      "to Active, and the attacker takes one prize card (two for a Pok&eacute;mon <b>ex</b>, three for a <b>Mega</b> "
      "Pok&eacute;mon ex). Attacks cost <b>Energy</b> cards, attached to a Pok&eacute;mon one per turn. "
      "<b>Trainer</b> cards are one-shot effects: Items (any number per turn, often searching the deck for a card), "
      "Supporters (one per turn) and Stadiums (a shared effect). Basic Pok&eacute;mon can <b>evolve</b> into "
      "stronger stages, and the Active can <b>retreat</b> (swap with a Benched one) by discarding Energy. A player "
      "wins by taking all six prizes, by leaving the opponent with no Pok&eacute;mon in play, or when the opponent "
      "cannot draw at the start of their turn. A deck is named after its main Pok&eacute;mon (ours is "
      "<b>Mega Lucario ex</b>), except <b>Iono's</b>, named after the game character whose Pok&eacute;mon it uses, and two agents playing the same deck is a <b>mirror match</b>. One turn is a "
      "sequence of many small decisions: what to Bench, where to attach Energy, which Trainers to play with which "
      "targets, whether to retreat, and how to attack.")
    p("The game is hard for an AI for three reasons that the course framework names directly {aima}. It is "
      "<b>partially observable</b>: the opponent's hand, the order of both decks and the face-down prizes are "
      "hidden. It is <b>stochastic</b>: decks are shuffled and some cards flip coins. And its <b>branching factor</b> "
      "is large and irregular, because a single card can ask the player to choose any subset of cards from a "
      "search of their deck. Plain minimax over the true game tree is out of reach, and even writing down the "
      "tree requires knowing cards we cannot see.")
    p("Our project builds on the Kaggle Pok&eacute;mon TCG AI Battle Challenge {kaggle}, which publishes the full "
      "rules engine (called cabt) together with a search interface: an agent can hand the engine a complete guess "
      "of every hidden card and then step through hypothetical moves from the current position. Once the hidden "
      "cards are guessed, the engine is an exact simulator of the game, the ingredient that makes Monte Carlo Tree Search (MCTS) possible "
      "{browne}. Our deck is Mega Lucario ex, one of the competition's four starter decks.")
    p("We designed, implemented and evaluated a ladder of four agents, each built on the one below it, so that each "
      "step up the ladder is a measurable result: a <b>random</b> agent; a <b>rule-based heuristic</b> (a simple "
      "reflex agent with a one-step lookahead check on attacks); a <b>one-turn planner</b> that tries every option on a few sampled guesses of the hidden cards "
      "and scores the position after the opponent's reply turn (flat Monte Carlo); and our core agent, <b>MCTS with determinization</b>, which samples complete guesses of the hidden "
      "cards from real decklists and searches each guess with the heuristic as a guide "
      "{ensemble, ismcts}; our MCTS searches one guess per decision. The main question is whether search adds playing strength on top of hand-written "
      "knowledge, and which parts of the search matter.")
    p("We contribute the four agents with a hidden-card dealer and evaluation function, a parallel experiment "
      "harness, nine experiments with control matchups, an ablation and settings sweeps, and a text interface for "
      "playing against any agent. The code is public {repo}.")

    # ---------- 2. Problem specification ----------
    h1("2. Problem Specification")
    h2("2.1 Task")
    p("At every decision the engine gives the agent an observation and a list of legal options, and the agent "
      "returns the indexes of the options it picks (between a minimum and a maximum count that the engine states). "
      "The task is to choose these answers so as to win full games of Pok&eacute;mon TCG with the Mega Lucario ex "
      "deck. A game has about 140 decisions between both players, about 70 of them ours; the agent must answer each "
      "one legally, within the "
      "competition's limit of 10 minutes of thinking per player per game.")
    h2("2.2 Environment properties")
    table([
        ["Property {aima}", "Pok&eacute;mon TCG on the cabt engine", "Consequence for the design"],
        ["Partially observable", "Opponent's hand, both deck orders and face-down prizes are hidden",
         "Search needs guesses of the hidden cards (determinization)"],
        ["Stochastic", "Shuffles, coin flips, random draws", "Average over several outcomes, not one line"],
        ["Multi-agent, competitive", "Two players with opposite goals", "Model the opponent's replies (minimax-style)"],
        ["Sequential", "Early choices (which Pok&eacute;mon to bench) decide later turns", "Look ahead past the current card"],
        ["Static (semidynamic under the clock), discrete", "The board does not change while the agent thinks, but the "
         "competition's game clock runs; finite options", "Time can be spent on search, within a budget"],
        ["Known rules", "The engine is an exact simulator once hidden cards are guessed", "No model needs to be learned"],
    ], [1.45, 2.55, 2.5], "Table 1. The task environment, in the terms of the course text.")
    h2("2.3 Assumptions and domain boundaries")
    bullets([
        "<b>Our deck is fixed</b>: the 60-card Mega Lucario ex starter list. Deck building is out of scope.",
        "<b>Opponents</b> are the four starter decks (Mega Lucario ex, Dragapult ex, Iono's, Mega Abomasnow ex) played "
        "by the organizers' sample rule-based agents {official} (we call them the <i>official agents</i>), plus our "
        "own agents.",
        "<b>Known decklist.</b> By default the agent is told which 60 cards the opponent's deck contains, but not "
        "their order, the opponent's hand or the prizes, the way a tournament player knows the popular decks. We test "
        "this assumption in Experiment 8 by making the agent infer the deck from a library of four candidates.",
        "<b>No clock in experiments.</b> We call the engine directly instead of through Kaggle's game runner, so there "
        "is no 10-minute clock; our default search budget of 1 second per searched decision uses about one minute "
        "per game, well inside that limit.",
        "<b>Single games</b>, not best-of-three matches; <b>text interaction</b> for the human player.",
    ])
    h2("2.4 Performance measure")
    p("The measure is the <b>win rate</b> of agent A against agent B over N games, with A's seat alternating every "
      "game so that going first is not counted as skill. A draw ("
      f"{draws} in {games_total:,} games) counts as a non-win. We "
      "report a Wilson 95% confidence interval for every win rate {wilson}, which stays well behaved near 0% and "
      "100%; an agent is called stronger only when the whole interval is above 50%. When we compare two win rates "
      "measured in different matchups, we use a two-proportion z-test and give its p-value. Secondary measures are the number of illegal answers (always zero for our agents, "
      "see Section 4.2) and the seconds per decision.")

    # ---------- 3. Agent design ----------
    h1("3. Agent Design")
    h2("3.1 PEAS description")
    table([
        ["", "Description"],
        ["Performance", "Win the game: take all six prizes first, or leave the opponent with no Pok&eacute;mon or no "
                        "cards to draw. Measured as win rate with a 95% interval; zero illegal answers; time per "
                        "decision within the budget."],
        ["Environment", "A two-player game of Pok&eacute;mon TCG in the cabt engine: each side's Active Spot, Bench (up "
                        "to five), hand, deck, discard pile, prizes and a shared Stadium; an opponent agent with "
                        "its own deck."],
        ["Actuators", "A list of option indexes per decision: play a card, attach Energy, evolve, use an ability, "
                      "retreat, attack or end the turn; and sub-choices such as targets, cards to search for or "
                      "discard, yes or no, and counts."],
        ["Sensors", "The observation: the question being asked (the engine distinguishes 49 kinds, such as the main "
                    "phase or choosing a target, each with minimum and maximum picks and the option list), the visible state of both players (Pok&eacute;mon with HP, Energy and tools; "
                    "our hand; hand, deck and prize counts; discard piles) and a log of events since the last "
                    "decision."],
    ], [1.1, 5.4], "Table 2. PEAS description of the agent.", bold_first_col=True)
    story.append(KeepTogether([decision_flow(), Paragraph("Figure 1. How the MCTS agent answers one decision.",
                                                          CAPTION)]))
    h2("3.2 A ladder of agent types")
    p("The four agents follow the course's agent types {aima}. The <b>random</b> agent is the floor. The "
      "<b>heuristic</b> agent is a <b>simple reflex agent</b>: condition-action rules map the current percept to a "
      "score for each option, with one addition, a one-step lookahead check that simulates its own attack. The <b>turn planner</b> and <b>MCTS</b> are "
      "<b>utility-based agents</b>: they simulate the consequences of each option with the engine and choose the one "
      "whose outcome the evaluation function rates highest. Each agent reuses the one below it: the planner and "
      "MCTS use the heuristic both to play out simulated turns and, for MCTS, as a prior over which moves to try "
      "first. This design makes every arrow on the ladder an experiment: if an agent beats the one below it, the "
      "layer it adds helped.")
    p("Figure 1 shows how the MCTS agent answers a single decision. It searches only where a choice matters (the "
      "main phase of a turn, promotions, and attack or effect targets); the heuristic answers routine questions, "
      "such as which Energy to discard, instantly.")

    # ---------- 4. Implementation ----------
    h1("4. Implementation")
    h2("4.1 Tools and architecture")
    p("Everything is written in Python 3.13 on top of the cabt engine library from the competition {kaggle}, which "
      "plays one game per process and exposes <font name='Mono' size='10'>battle_start</font>, "
      "<font name='Mono' size='10'>battle_select</font> and the search calls "
      "<font name='Mono' size='10'>search_begin</font> and <font name='Mono' size='10'>search_step</font>. Games run "
      "in parallel in a process pool. Plots use matplotlib; tests use pytest (more than 200 tests, covering every "
      "agent playing full legal games). No machine-learning library or dataset is used: the only data are the "
      "five decklists and the games the agents play. The code is split into shared modules "
      "(<font name='Mono' size='10'>ptcg/</font>: engine wrapper, dealer, evaluation, heuristic, search), complete "
      "agents (<font name='Mono' size='10'>agents/</font>) and experiment scripts "
      "(<font name='Mono' size='10'>experiments/</font>). The engine measured 160 to 190 random games per second "
      "and 7,400 to 9,000 search steps per second on our laptop (Intel i7-13700H, 16 GB).")
    p("Jordan Johnson built the engine side (wrapper, dealer, evaluation function, harness) and Arriza Wibowo the "
      "agents and search (heuristic, planner, MCTS, sweeps). Simple placeholder versions of the dealer and "
      "evaluation were written first, so the search agents could be built and tested before the real ones existed.")
    h2("4.2 Engine wrapper and legality")
    p("Every agent, ours or the organizers', plays through a wrapper that checks each answer before it reaches the "
      "engine: indexes in range, no repeats, and a count between the minimum and maximum. If an agent gives an "
      "illegal answer or crashes, the wrapper substitutes a legal pick and counts the event. Across all "
      f"{games_total:,} games in our experiment files, our agents' answers were replaced {replaced} times.")
    h2("4.3 Hidden-card dealer")
    p("To search, the engine needs a complete game: every hidden card must be named. The dealer builds one such "
      "guess. Each player's hidden cards are their decklist minus every card already seen (in play, attached, in a "
      "visible hand, in the discard pile, revealed by an effect), shuffled and dealt into the hand, face-down prizes "
      "and draw pile in the right sizes. Engine rules are respected, for example the opponent's Active, which is face down "
      "during setup, is always guessed as a Basic (unevolved) Pok&eacute;mon. In <i>known</i> mode the opponent's decklist is given; in "
      "<i>inferred</i> mode the dealer picks, from a library of four decks, the one most likely to have produced "
      "the opponent's seen cards; the <i>placeholder</i> mode fills every hidden card with basic Energy and serves "
      "as the uninformed baseline. A guess takes about 50 microseconds.")
    h2("4.4 Board evaluation function")
    p("The search needs to score positions where the game is not over. We use a linear weighted evaluation "
      "function, as in the course's treatment of adversarial search {aima}: ten features, each computed as "
      "<i>ours minus theirs</i> and weighted in units of one prize card (Table 3). The sum goes through "
      "tanh(sum / 3), giving a value in (-1, 1); a won game scores +1 and a lost one -1. As a check, in repeated runs of 200 "
      "heuristic-against-heuristic Lucario mirror games, the player the function favored after three turns each "
      "went on to win 72% to 75% of games.")
    table([
        ["Feature f<sub>i</sub>", "w<sub>i</sub>", "Feature f<sub>i</sub>", "w<sub>i</sub>"],
        ["Prizes taken, ours minus theirs", "1.0", "Energy toward attack costs, ours minus theirs", "0.15"],
        ["Prizes our Active could take next turn", "0.5", "Evolution stages in play, ours minus theirs", "0.2"],
        ["Prizes their Active could take next turn", "-0.6", "Benched Pok&eacute;mon, ours minus theirs", "0.1"],
        ["Active HP fraction, ours minus theirs", "0.3", "Empty Bench, ours (1/0) minus theirs (1/0)", "-1.5"],
        ["Cards in hand, ours minus theirs", "0.05", "Cards our deck is below 5, minus theirs", "-0.1"],
    ], [2.25, 0.5, 3.05, 0.5], "Table 3. Evaluation features, from the evaluating player's side; "
       "V = tanh(&Sigma; w<sub>i</sub>f<sub>i</sub> / 3).")
    h2("4.5 Heuristic agent (reflex)")
    p("The heuristic scores every main-phase option with fixed priorities that encode how the deck is played: fill "
      "an empty Bench first (1,000), then evolve (900), play search Items (800), Supporters (700), abilities (650), "
      "fill the Bench to three (600), attach Energy (500), other setup plays (400), retreat (300); ending the turn "
      "scores 0. An attack scores 200 plus 50 per prize if it knocks out the target, and is checked by simulating "
      "it in a copy of the game. At each decision it picks the highest-scoring option (or the top ones, when the engine asks for "
      "several), and ends the turn when no option scores above zero. Sub-choices (which card to "
      "search for, what to discard, which Pok&eacute;mon to promote) are scored by context: a target that can be "
      "knocked out, highest prize value first; Energy where it brings an attack closer. Testing found two real "
      "flaws: the agent lost 16% of games to random by drawing its deck empty, fixed with guards that stop drawing extra cards "
      "when the deck is low; and it attached all Energy to the cheapest attack, fixed by valuing progress toward any "
      "damaging attack.")
    h2("4.6 One-turn planner (flat Monte Carlo over guesses)")
    p("For each main-phase option, the planner draws K = 4 guesses of the hidden cards, plays the option in the "
      "engine, lets the heuristic finish our turn and play the opponent's whole next turn, and scores the result "
      "with the evaluation function. It plays the option with the best average score, breaking ties in the "
      "heuristic's order, within a soft budget of 0.5 seconds per decision. There are no random playouts: the "
      "Monte Carlo part is the sampling of hidden cards. It catches mistakes a card-by-card rule cannot see, "
      "such as searching the deck for an Energy card and then playing a card that shuffles the hand back into the "
      "deck.")
    h2("4.7 MCTS with determinization (core agent)")
    p("MCTS grows a game tree a little at a time {browne, kocsis}. Each iteration <b>selects</b> a path from the "
      "root, <b>expands</b> one new node by asking the engine for the position after a move, <b>evaluates</b> the "
      "new node, and <b>backs up</b> the value along the path. Our implementation makes four choices:")
    bullets([
        "<b>PUCT selection</b> (the AlphaZero form {silver} of PUCB {rosin}): a child is chosen by Q + c &middot; P &middot; sqrt(N<sub>parent</sub>) "
        "/ (1 + N<sub>child</sub>), where Q is the mean value, N counts visits, c = 1 sets the amount of exploration "
        "and P is a prior from the heuristic, softmax(score / 100). Search therefore tries the heuristic's favorite "
        "moves first, like informed best-first search. At the opponent's nodes Q is negated, the sampled version "
        "of minimax's MIN player.",
        "<b>Determinization</b> {ensemble}: the agent draws K complete guesses from the dealer, grows one tree per "
        "guess, and plays the move with the most visits summed over all trees. K = 1 by default (Section 5.4).",
        "<b>Cutoff and evaluation</b>: the tree stops at the end of the opponent's next turn, the same horizon as "
        "the planner. A new node is scored by letting the heuristic play to that cutoff and applying the "
        "evaluation function there, never mid-turn, where boards look "
        "misleading (Energy not yet attached, the attack not yet made).",
        "<b>Engineering for the engine</b>: every node keeps its own engine search handle, so moves are never "
        "replayed; moves the engine refuses mark a child invalid; multi-card choices keep only the 16 combinations "
        "with the highest summed heuristic score (top-k pruning, which can miss the best combination); and every search is closed in a finally block so "
        "memory is not leaked. With 1 second per searched decision the agent runs about 5,000 iterations, because many paths reach the "
        "cutoff inside the tree and are scored without a playout. About 50 decisions per game are searched; the "
        "rest are answered by the heuristic, so the mean time per decision is 0.65 seconds.",
    ])
    p("Determinization has a known weakness, <b>strategy fusion</b> {frank}: inside each tree both players act as "
      "if the guess were the truth, so a move can look good because a different follow-up works in each guess, "
      "even though in the real game the agent cannot tell which guess is true. Information Set MCTS {ismcts} "
      "removes this by sharing one tree across guesses; we discuss it as future work.")
    h2("4.8 Experiment harness, official agents and human play")
    p("The harness plays any two agents, picked by name, for N games across a process pool, alternates A's seat "
      "every game, writes one CSV row per game (agents, decks, seat, winner, turns, decisions, seconds per "
      "decision, replaced answers, seed) and prints A's win rate with a Wilson interval. A plotting script draws "
      "every matchup in a folder as a point with its interval. The organizers' four official rule-based agents "
      "{official} were added unchanged except for where they read their decklist, so they can play in the harness. Inside our search, the opponent's "
      "simulated turns are always played by our heuristic, which was written for the Lucario deck. "
      "Finally, a human player is one more agent: it prints both boards, a recap of the opponent's actions and the "
      "options in words, and checks typed answers before passing them on, so a person can play any of the agents "
      "with <font name='Mono' size='10'>python -m experiments.play_human mcts_k1</font>.")

    # ---------- 5. Methods and results ----------
    h1("5. Methods and Results")
    h2("5.1 Experimental setup")
    p("All experiments ran on one laptop (Intel i7-13700H, 16 GB of memory). Unless noted, both sides play the "
      "Mega Lucario ex deck (the mirror match, so the only difference is the agent), our agents know the "
      "opponent's decklist, the evaluation function is the weighted one of Section 4.4, and MCTS uses K = 1 guess, "
      "1 second per searched decision and c = 1. Baseline matchups were played for 1,000 games; search matchups for "
      "100 to 400, because each MCTS game takes about a minute and each MCTS worker process needed about 830 MB, "
      "which limited us to 14 games at a time. Some search matchups (Experiments 5 to 7, the 4 s run "
      "and MCTS against the official agents) were run in two or three batches and pooled (per-batch rates "
      "differed by at most 13 points); the last 200 games of MCTS and "
      "the planner against Mega Abomasnow ex were added after a first comparison, to check the gap between them. Table 4 lists every experiment.")
    table([
        ["#", "Question", "A vs B", "A's win rate (95% interval, games)"],
        ["1", "Is the harness fair?", "random vs random", t["e1"]],
        ["2", "Does the heuristic work?", "heuristic vs random", t["e2"]],
        ["3", "How good is our pilot?", "heuristic vs official Lucario agent", t["e3"]],
        ["4", "Does planning help?", "planner vs heuristic", t["e4"]],
        ["5", "Does search help?", "MCTS vs heuristic", t["e5h"]],
        ["", "", "MCTS vs planner", t["e5p"]],
        ["6", "Official agents", "MCTS vs official Lucario (mirror)", t["e6l"]],
        ["", "(own decks)", "MCTS vs official Dragapult ex", t["e6d"]],
        ["", "", "MCTS vs official Iono's", t["e6i"]],
        ["", "", "MCTS vs official Abomasnow ex", t["e6a"]],
        ["7", "Do more guesses help?", "MCTS K = 8 vs MCTS K = 1", t["e7"]],
        ["8", "Opponent model?", "MCTS (known list) vs heuristic (Exp. 5 games)", t["e5h"]],
        ["", "", "MCTS (inferred list) vs heuristic", t["e8i"]],
        ["", "", "MCTS (placeholder) vs heuristic", t["e8p"]],
        ["9", "Does more time help?", "MCTS 0.25 s vs heuristic", t["e9q"]],
        ["", "", "MCTS 1 s vs heuristic (Exp. 5 games)", t["e5h"]],
        ["", "", "MCTS 4 s vs heuristic", t["e9f"]],
    ], [0.3, 1.55, 2.25, 2.4], "Table 4. Experiments 1 to 9, from the harness CSVs (Lucario mirror unless noted).",
       split=True)
    h2("5.2 Results by experiment")
    for paragraph in RESULTS_TEXT:
        p(paragraph.format(**t))
        if paragraph.startswith("<b>Experiment 6"):
            c = {key: cell_text(value) for key, value in e.items()}
            table([
                ["Opponent (official agent, own deck)", "Our heuristic", "Our planner", "Our MCTS",
                 "Official Lucario agent"],
                ["Mega Lucario ex (mirror)", c["chl"], c["cpl"], c["e6l"], "(itself)"],
                ["Dragapult ex", c["chd"], c["cpd"], c["e6d"], c["cod"]],
                ["Iono's", c["chi"], c["cpi"], c["e6i"], c["coi"]],
                ["Mega Abomasnow ex", c["cha"], c["cpa"], c["e6a"], c["coa"]],
            ], [1.7, 1.2, 1.2, 1.2, 1.2], "Table 5. Experiment 6 with controls: win rate (95% interval) of each "
               "agent playing Mega Lucario ex against each official agent. Games per cell: 1,000 for the rule-based "
               f"agents, {e['cpd']['games']} for the planner and MCTS ({e['e6a']['games']} against Mega Abomasnow ex).")
    h2("5.3 Ablation: what the evaluation function is worth")
    p("Before the weighted evaluation existed, the search agents used a placeholder that scored only the prize "
      "lead. We ran the same checks with both, with the same agents, dealer and code; only the evaluation changed "
      "(Table 6). This isolates the contribution of the evaluation function to the search agents' strength.")
    table([
        ["Matchup (vs heuristic unless noted)", "Games", "Prize lead only", "Weighted evaluation"],
        ["Turn planner", "200", "50.5% (43.6% to 57.4%)", "60.0% (53.1% to 66.5%)"],
        ["MCTS, K = 1", "200", "55.5% (48.6% to 62.2%)", "63.5% (56.6% to 69.9%)"],
        ["MCTS, K = 1, inferred decklist", "100", "57.0% (47.2% to 66.3%)", "61.0% (51.2% to 70.0%)"],
        ["MCTS, K = 4", "100; 300", "45.0% (35.6% to 54.8%)", "62.3% (56.7% to 67.6%)"],
        ["MCTS, leaf scored without playout", "100", "51.0% (41.3% to 60.6%)", "58.0% (48.2% to 67.2%)"],
        ["MCTS K = 8 vs MCTS K = 1", "100", "46.0% (36.6% to 55.7%)", "46.0% (36.6% to 55.7%)"],
    ], [2.35, 0.75, 1.7, 1.7], "Table 6. Prize-lead evaluation against the weighted evaluation (checks run before "
       "the harness, Lucario mirror, real dealer; K = 4 has 100 games prize-only, 300 weighted; the two K = 8 rows "
       "are separate runs that happened to give the same result).")
    p("With the prize lead alone, the planner was no better than the heuristic: most turns end with prizes "
      "unchanged, so most options tied and the planner fell back to the heuristic's order. With the weighted "
      "evaluation it wins 60% (+9.5 points, p = 0.06). MCTS gained +8 points (p = 0.10), less, because its tree "
      "already reaches some of the prize changes the placeholder could see. These checks ran with 14 to 20 games "
      "in parallel on an older code version, one reason the same MCTS scores 63.5% here and 58.0% in Experiment 5. Extra guesses (K = 4) went from costing strength to "
      "breaking even, and scoring leaves without a playout stopped being a handicap, because the weighted "
      "features see mid-turn progress such as attached Energy and knockout threats.")
    h2("5.4 Settings sweeps")
    p("We screened MCTS settings with 100 games per setting against the heuristic (Table 7), then confirmed the two "
      "leaders with 200 more games each. Screens of 100 games have intervals about 19 points wide, so the leaders "
      "were expected to regress: c = 0.5 went from 68% to 63.0% and K = 4 from 65% to 61.0%. Pooled over 300 "
      "games, c = 0.5 (64.7%, 59.1% to 69.9%) and K = 4 (62.3%) are not significantly better than the default "
      "(61.0%, 55.4% to 66.3%; p = 0.35 and 0.74), so the defaults were kept. The default's 61.0% pools its "
      "100-game screen with its 200 games in Table 6.")
    table([
        ["Setting", "Prize only", "Weighted", "Setting", "Prize only", "Weighted"],
        ["K = 1, 0.25 s", "57%", "58%", "K = 8, 4 s", "60%", "57%"],
        ["K = 1, 1 s (default)", "59%", "56%; 61.0% over 300", "c = 0.5", "48%", "68%; 63.0% over next 200"],
        ["K = 1, 4 s", "60%", "62%", "c = 2.0", "53%", "62%"],
        ["K = 4, 1 s", "45%", "65%; 61.0% over next 200", "Leaf without playout", "51%", "58%"],
        ["K = 8, 1 s", "49%", "61%", "", "", ""],
    ], [1.3, 0.65, 1.3, 1.3, 0.65, 1.3], "Table 7. MCTS settings screens against the heuristic (100 games each unless noted).")

    # ---------- 6. Key findings ----------
    h1("6. Key Findings and Significance")
    for paragraph in FINDINGS_TEXT:
        p(paragraph.format(**t))

    # ---------- 7. Critical reflection and conclusion ----------
    h1("7. Critical Reflection and Conclusion")
    h2("7.1 Limitations")
    bullets([
        "<b>Game counts.</b> Search matchups have 100 to 400 games, so differences smaller than about 7 to 10 points "
        "cannot be told apart from noise. Several of our comparisons (K = 8 against K = 1, MCTS against the planner) "
        "sit inside that band.",
        "<b>Hand-set weights.</b> The evaluation weights were chosen by hand and checked, not learned.",
        "<b>One deck, one opponent model.</b> Our agent only plays Mega Lucario ex, by default knows the "
        "opponent's decklist, and simulates every opponent with our Lucario heuristic. Experiment 8 tested the "
        "inferred decklist only in the mirror, where the first candidate is correct, so inference is untested.",
        "<b>Wall-clock budgets.</b> With 14 games in parallel each search runs fewer iterations than it would alone.",
        "<b>Seat effect.</b> Going first helps the search agent: MCTS beat the heuristic 66.5% of the time going "
        "first and 49.5% going second. Seats alternate, so this cancels out of every win rate.",
    ])
    h2("7.2 Challenges")
    p("The engine supports one game per process, its search calls reject some multi-card combinations, and each "
      "search must be closed or memory leaks; 20 MCTS games at once exhausted the laptop's 16 GB, so experiments ran "
      "14 at a time. The most instructive bugs (the heuristic's deck-outs and Energy placement, the planner's ties "
      "under the prize-only evaluation) were found as win rates, not by reading code.")
    h2("7.3 Future work")
    bullets([
        "<b>Information Set MCTS</b> {ismcts}: one shared tree with a fresh guess per iteration, which removes "
        "strategy fusion and is the natural way to make more guesses pay off.",
        "<b>Learned evaluation weights</b>: fit the ten features to game outcomes with logistic regression and "
        "test them head to head.",
        "<b>A deck-aware opponent model</b>, so the search simulates each opposing deck the way its own pilot "
        "would.",

    ])
    h2("7.4 Conclusion")
    for paragraph in CONCLUSION_TEXT:
        p(paragraph.format(**t))

    # ---------- References ----------
    h1("References")
    for number, key in enumerate(cited, start=1):
        story.append(Paragraph(f"[{number}]&nbsp;&nbsp;{REFERENCES[key]}", REF))
    unused = [key for key in REFERENCES if key not in cited]
    if unused:
        raise ValueError(f"references never cited: {unused}")

    def footer(canvas, doc):
        if doc.page == 1:
            return
        canvas.saveState()
        canvas.setFont("Serif", 9)
        canvas.setFillColor(MUTED)
        canvas.drawCentredString(letter[0] / 2, 0.5 * inch, str(doc.page - 1))
        canvas.restoreState()

    doc = SimpleDocTemplate(str(out), pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=inch,
                            bottomMargin=inch, title="Pokemon TCG Monte Carlo Tree Search Agent", author=AUTHORS)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)

#===================== Glossary (separate PDF, report/glossary.pdf) ====================#

GLOSSARY_AI = [
    ["Agent, PEAS", "An agent maps what it perceives to actions. PEAS (Performance measure, Environment, Actuators, "
     "Sensors) is the course's template for specifying the task an agent faces (Table 2)."],
    ["Simple / model-based reflex agent", "A simple reflex agent chooses with condition-action rules on the current "
     "percept; a model-based one also keeps internal state about what it cannot see. Our heuristic is a simple "
     "reflex agent with a one-step lookahead check that simulates its own attack."],
    ["Utility-based agent", "Chooses the action whose predicted outcome scores highest under a utility (here, "
     "evaluation) function. Our planner and MCTS are utility-based."],
    ["Environment properties", "Partially observable (hidden information), stochastic (chance), multi-agent, "
     "sequential (choices affect the future), static or semidynamic (the board waits but a clock runs), discrete "
     "(finitely many options) (Table 1)."],
    ["Branching factor", "The number of options at a decision. Here it is large and irregular, because one card "
     "can ask for any subset of cards."],
    ["Heuristic, informed search", "Domain knowledge that estimates which option is best. Informed search uses it "
     "to decide what to explore first; MCTS uses our heuristic as a prior and as its playout policy."],
    ["Minimax, MAX and MIN", "Game-tree search in which one player maximizes and the other minimizes the value. "
     "MCTS samples this: at the opponent's nodes the value is negated."],
    ["Cutoff and evaluation function", "Search stops at a depth (the cutoff) and scores non-final positions with "
     "an evaluation function Eval(s), a weighted sum of features (Section 4.4, Table 3)."],
    ["Monte Carlo method", "Estimating a quantity by averaging over random samples. Our planner averages over "
     "sampled guesses of the hidden cards (flat Monte Carlo: one level of options, no tree)."],
    ["MCTS", "Monte Carlo Tree Search: grows a game tree by repeating selection, expansion, evaluation (often by "
     "a playout) and backup, spending effort on the most promising moves {browne}."],
    ["Playout (rollout)", "Playing the game forward from a node with a fast policy (our heuristic) to estimate its "
     "value. Ours stops at the cutoff, not at the end of the game."],
    ["UCT, PUCB, PUCT", "Rules for choosing which child to explore: average value plus an exploration bonus that "
     "shrinks with visits. PUCT weights the bonus by a prior probability P (formula in Table A3)."],
    ["Exploration constant c", "Balances trying uncertain moves (exploration) against repeating good ones "
     "(exploitation). Ours is c = 1."],
    ["Determinization", "Replace hidden information with one sampled complete guess, then search as if the game "
     "were fully observable. Searching one guess per decision (K = 1) is also called perfect-information Monte "
     "Carlo with one sample."],
    ["Strategy fusion", "The flaw of determinization: each tree assumes its guess is true, so it may pick a move "
     "that only works if it could later tell which guess is true, which it cannot."],
    ["ISMCTS", "Information Set MCTS: one tree over what the player actually knows, with a fresh guess each "
     "iteration; it avoids strategy fusion. Future work here."],
    ["Top-k pruning", "Keeping only the k best-scoring candidates and discarding the rest; fast but can lose the "
     "best option."],
    ["Ablation", "Removing or replacing one component, with everything else fixed, to measure what it contributes "
     "(Table 6)."],
    ["Confidence interval", "A range that would contain the true win rate in 95% of repeated experiments. We use "
     "the Wilson interval (formula in Table A3)."],
    ["Two-proportion z-test, p-value", "Tests whether two win rates differ. The p-value is the chance of a gap at "
     "least this large if they did not; below 0.05 we call the difference significant."],
    ["Regression to the mean", "A setting picked because it scored best in a short screen will usually score "
     "lower when re-tested, since part of its lead was luck (Section 5.4)."],
]

GLOSSARY_GAME = [
    ["Deck, decklist", "Each player's 60 cards. The decklist is which 60 cards; their order is hidden after "
     "shuffling. Hand: cards a player holds, hidden from the opponent. Discard pile: used cards, visible."],
    ["Prize cards", "Six cards each player sets aside face down. Knocking out an opposing Pok&eacute;mon lets "
     "you take one (two for an ex, three for a Mega ex); taking all six wins."],
    ["Active, Bench, promote", "The Active Pok&eacute;mon is the single one in front that attacks and is "
     "attacked. Up to five others wait on the Bench. When the Active is knocked out, its owner promotes a Benched "
     "one; with no Bench left, that player loses."],
    ["HP, damage, knock out", "Hit points. Attacks put damage on the opposing Active; when damage reaches its "
     "HP it is knocked out (discarded) and the attacker takes prizes."],
    ["Pok&eacute;mon ex, Mega ex", "Stronger Pok&eacute;mon that give up more prizes when knocked out: two for "
     "an ex, three for a Mega ex."],
    ["Basic, evolve, stage", "Basic Pok&eacute;mon can be played directly. Evolving places a stronger card "
     "(Stage 1, then Stage 2) on top of it in a later turn."],
    ["Energy, attach, attack cost", "Energy cards power attacks. A player may attach one Energy per turn to one "
     "of their Pok&eacute;mon; each attack lists the Energy it needs."],
    ["Trainer: Item, Supporter, Stadium, Tool", "Non-Pok&eacute;mon cards with one-shot effects. Items: any "
     "number per turn (for example search the deck). Supporters: one per turn, stronger. Stadium: stays in "
     "play and affects both players. Tool: attached to a Pok&eacute;mon."],
    ["Ability", "A Pok&eacute;mon's effect that is not an attack and can be used during the turn."],
    ["Retreat, switch", "Swapping the Active with a Benched Pok&eacute;mon. Retreating costs discarding Energy; "
     "some Trainer cards switch for free."],
    ["Weakness", "A Pok&eacute;mon with Weakness to an attacker's type takes double damage from it."],
    ["Deck out", "Losing because your deck is empty when you must draw at the start of your turn."],
    ["Main phase", "The part of a turn in which the player plays cards, attaches Energy, uses abilities and "
     "retreats, before attacking or ending the turn."],
    ["Starter decks", "The competition's four decks, each named after its main Pok&eacute;mon: Mega Lucario ex "
     "(ours, Fighting type), Dragapult ex (Psychic/Dragon), Iono's (Lightning Pok&eacute;mon cards whose names "
     "begin \"Iono's\") and Mega Abomasnow ex (Water)."],
    ["Mirror match", "Both players use the same deck, so any difference in results comes from the agents."],
    ["Pilot, official agents", "The program (or person) playing a deck. The official agents are the "
     "competition organizers' sample rule-based programs, one per starter deck {official}."],
    ["Seat, going first", "Seat 0 moves first. Our harness alternates seats every game."],
    ["cabt engine, option, observation", "The competition's rules engine. At each decision it sends an "
     "observation (visible state, the question asked, the legal options) and accepts the indexes of the chosen "
     "options."],
]

GLOSSARY_FORMULAS = [
    ["PUCT selection", "a* = argmax<sub>a</sub> [ Q(s,a) + c &middot; P(s,a) &middot; sqrt(N(s)) / (1 + N(s,a)) ], "
     "Q = mean backed-up value, N = visit counts, c = 1. At the opponent's nodes Q is negated (MIN)."],
    ["Prior from the heuristic", "P(s,a) = softmax(h(a) / 100) over the legal options, where h is the heuristic "
     "score below. A 100-point gap gives about 2.7 times the prior."],
    ["Final move (MCTS)", "Play argmax<sub>a</sub> &Sigma;<sub>k</sub> N<sub>k</sub>(root, a), the most visits "
     "summed over the K trees (K = 1 by default)."],
    ["Evaluation function", "V(s) = tanh( &Sigma;<sub>i</sub> w<sub>i</sub> f<sub>i</sub>(s) / 3 ), in (-1, 1); "
     "a won game is +1 and a lost one -1. Features and weights in Table 3, each in units of one prize card; "
     "a 3-prize lead alone gives tanh(1) = 0.76."],
    ["Heuristic scores h(a)", "Fill an empty Bench 1,000; evolve 900; search Item 800; Supporter 700; ability "
     "650; Bench up to three 600; attach Energy 500; other setup 400; retreat 300; end turn 0. Attack: 200 + 50 "
     "per prize if the simulated attack knocks out the target."],
    ["Planner choice", "a* = argmax<sub>a</sub> (1/K) &Sigma;<sub>k=1..K</sub> V(after a, our turn and the "
     "opponent's next turn, on guess k), K = 4, ties broken by h(a)."],
    ["Win rate", "p&#770; = wins / n, with A's seat alternating so each agent goes first in half the games."],
    ["Wilson 95% interval", "( p&#770; + z&sup2;/2n &plusmn; z &middot; sqrt( p&#770;(1-p&#770;)/n + "
     "z&sup2;/4n&sup2; ) ) / (1 + z&sup2;/n), z = 1.96 {wilson}. Near 50% it is about &plusmn;10 points at n = 100, "
     "&plusmn;7 at 200, &plusmn;5 at 400 and &plusmn;3 at 1,000."],
    ["Two-proportion z-test", "z = (p&#770;<sub>1</sub> - p&#770;<sub>2</sub>) / sqrt( p&#772;(1-p&#772;)"
     "(1/n<sub>1</sub> + 1/n<sub>2</sub>) ), p&#772; the pooled rate; two-sided p-value = 2(1 - &Phi;(|z|))."],
]


def build_glossary(out: Path):
    """Write the glossary companion PDF: AI terms, game terms and formulas, each as a two-column table.

    Run after build(), so citation numbers match the report's reference list."""
    story.clear()
    story.append(Paragraph(f"Glossary: {TITLE_TEXT}", TITLE))
    story.append(Paragraph(f"{GROUP} &middot; {AUTHORS}", CENTER))
    p("A companion to the report, for readers who have not played the Pok&eacute;mon TCG: the AI concepts, game "
      "terms and formulas it uses. Section, table and reference numbers refer to the report.", SMALL)
    table([["Term", "Meaning"]] + GLOSSARY_AI, [1.6, 4.9], "Table A1. AI concepts.", bold_first_col=True,
          split=True)
    table([["Term", "Meaning"]] + GLOSSARY_GAME, [1.6, 4.9], "Table A2. Game terms.", bold_first_col=True,
          split=True)
    table([["Formula", "Definition"]] + GLOSSARY_FORMULAS, [1.6, 4.9], "Table A3. Formulas and scores.",
          bold_first_col=True, split=True)
    doc = SimpleDocTemplate(str(out), pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=inch,
                            bottomMargin=inch, title="Glossary: Pokemon TCG Monte Carlo Tree Search Agent",
                            author=AUTHORS)
    doc.build(story)

#===================== Text that depends on results ====================#

ABSTRACT = (
    "<b>Problem.</b> The Pok&eacute;mon Trading Card Game is partially observable, stochastic and has a large, "
    "irregular branching factor, which rules out plain game-tree search. The competition's engine, however, can "
    "simulate the game exactly once the hidden cards are guessed, which makes sampling-based search possible. "
    "Our hypothesis is that Monte Carlo Tree "
    "Search (MCTS) over sampled guesses of the hidden cards, guided by a hand-written heuristic, plays stronger "
    "than the heuristic alone. "
    "<b>Methods.</b> On the Kaggle competition's rules engine we built a ladder of agents for one fixed deck, Mega "
    "Lucario ex: a rule-based reflex agent, a one-turn planner (flat Monte Carlo over sampled guesses), and MCTS "
    "with determinization, which deals a complete guess of the hidden cards from the opponent's decklist, selects "
    "moves with PUCT using the heuristic as a prior, and scores positions at the end of the opponent's next turn "
    "with a ten-feature weighted evaluation function. Our MCTS searches one guess per decision. We measured "
    "every step with win rates and Wilson 95% intervals over 100 to 1,000 games per matchup, including the "
    "organizers' sample rule-based agents and control matchups. "
    "<b>Findings.</b> The heuristic beats random {e2} but loses to the organizers' Lucario agent {e3}. Both search "
    "agents beat the heuristic, each winning {e4} against it, and draw level with the organizers' Lucario agent "
    "(planner {cpls}, MCTS {e6ls}), but MCTS does not beat the planner ({e5ps}). Control matchups against the "
    "other decks show that search helps against some decks but not all, and that the planner is never behind "
    "MCTS in any matchup's point estimate (pooled +4.3 points, p = 0.054; 7 points against Mega Abomasnow ex, "
    "p = 0.03, suggestive with four decks compared). More "
    "guesses of the hidden cards added nothing; a better evaluation function added a suggestive "
    "8 to 9.5 points (p = 0.06 and 0.10) and sixteen times more thinking time 6.5 points over 1 s (p = 0.12), none "
    "significant. We select the one-turn planner as our "
    "best method: never behind MCTS in any matchup's point estimate, and simpler."
)

RESULTS_TEXT = [
    "<b>Experiment 1</b> checks the harness: random against random wins {e1}, an interval "
    "containing 50%. Because identical agents alternate seats, this mainly checks the bookkeeping; the seat "
    "effect shows separately, as the player moving first won {seat0} of these games.",
    "<b>Experiment 2.</b> The heuristic wins {e2} against random, above our proposal's target of 80%.",
    "<b>Experiment 3.</b> Against the organizers' Lucario agent, a rule-based program for the same deck, our "
    "heuristic wins only {e3}. The official agent plans its attack for the turn (which attacker, which target, "
    "whether to switch first) and plays Trainer cards in service of that plan, where our heuristic scores each card "
    "on its own.",
    "<b>Experiment 4.</b> The one-turn planner beats the heuristic, {e4}: trying each option and judging the "
    "position after the opponent's reply adds strength on top of the same rules.",
    "<b>Experiment 5.</b> MCTS beats the heuristic, {e5h}. Against the planner, however, it wins {e5p}, a tie. Both "
    "stop at the same horizon, the end of the opponent's next turn; MCTS also searches the choices inside that "
    "window, including the opponent's replies, but at 1 second per decision this does not turn into more wins.",
    "<b>Experiment 6.</b> Table 5 shows each of our agents, and the organizers' Lucario agent as a reference, "
    "against the four official agents on their own decks. Comparing each column with our heuristic separates what "
    "search adds from what the deck matchup gives. In the mirror, both search agents lift the heuristic's {chls} "
    "to a level match with the official agent (planner {cpls}, MCTS {e6ls}). Against Iono's deck both gain 16 to "
    "18 points over the heuristic (p &lt; 0.001). Against Dragapult ex all our agents score 64% to 66%: some decks "
    "beat others whoever plays them, and that result is the deck matchup, which the official Lucario agent also wins, not search. Against Mega Abomasnow "
    "ex the planner gains 11 points over the heuristic ({cpas}, p &lt; 0.001) and MCTS only 3 ({e6as}, p = 0.22). "
    "The 7-point gap between them (p = 0.03) held up when we doubled both to 400 games, but with four decks "
    "compared it is suggestive rather than conclusive. The official Lucario agent does at least as well as ours "
    "against every deck, and clearly better against Iono's ({cois}) and Mega Abomasnow ex ({coas}). One likely "
    "cause is our opponent model: inside both searches, the opponent's turns are played by our heuristic, which "
    "was written for the Lucario deck and plays these decks poorly. MCTS leans on that model harder than the "
    "planner, since it searches the opponent's replies as MIN nodes guided by the same heuristic, which may be "
    "why it suffers most against the least Lucario-like deck; we have not tested this explanation.",
    "<b>Experiment 7.</b> Eight guesses of the hidden cards do not beat one: MCTS with K = 8 wins {e7} against "
    "MCTS with K = 1. The simplest reason is the budget: with a fixed second, each of the eight trees gets an eighth "
    "of the iterations. Averaging the trees also cannot fix strategy fusion, since every tree still assumes its "
    "own guess is the truth. The sweeps agree (Table 7).",
    "<b>Experiment 8.</b> With placeholder guesses (every hidden card is a basic Energy, so the search expects an "
    "opponent who can never play a Trainer card) MCTS wins {e8p}, no longer clearly better than the heuristic. With "
    "guesses dealt from the known decklist it wins {e5h}, clearly better. The 6-point gap suggests realistic "
    "guesses help, but it is not significant (p = 0.28). Inferring the decklist from four candidates gave {e8i}; in "
    "the mirror match the inferred mode's first candidate is the right deck, so this run does not test inference.",
    "<b>Experiment 9.</b> Against the heuristic, MCTS wins {e9q} at 0.25 seconds per decision, {e5h} at 1 second "
    "and {e9f} at 4 seconds. The 0.25 s and 1 s results are level; 4 s adds 6.5 points over 1 s, suggestive but not "
    "significant (p = 0.12). The search is limited at least as much by its horizon, its opponent model and its "
    "evaluation function as by its number of iterations.",
]

FINDINGS_TEXT = [
    "<b>1. Search adds strength on top of hand-written knowledge, in the matchup the knowledge was written "
    "for.</b> Both search agents beat the heuristic that guides them (each {e4s}), and both turn the "
    "heuristic's clear loss to the organizers' Lucario agent ({e3s}) into a level match. This is the course's "
    "argument for informed search, measured: the heuristic alone is a fixed policy, and using it as a guide inside "
    "a search turns the same knowledge into a stronger player. Going from one-turn planning to MCTS, however, did "
    "not add strength: MCTS ties the planner head to head ({e5ps}) and is never stronger in Table 5.",
    "<b>2. A search is only as good as its models.</b> Against other decks, search helped against Iono's deck, "
    "the planner also against Mega Abomasnow ex, and neither against Dragapult ex, while the official Lucario "
    "agent did better than ours against two decks (Table 5). Our search simulates every opponent with a heuristic written for Lucario, and scores positions with "
    "hand-set weights. In the ablation (Table 6) a better evaluation function added a suggestive 8 to 9.5 points "
    "(p = 0.06 and 0.10), similar in size to the 6.5 points from 4 s over 1 s of thinking time (p = 0.12, "
    "Experiment 9), while more guesses added nothing.",
    "<b>3. More guesses of the hidden cards do not help determinization.</b> Eight guesses did not beat one "
    "({e7s}), and placeholder guesses scored 6 points lower, within noise (p = 0.28, Experiment 8). Each guess is "
    "searched as if it were the truth, so splitting the budget across more guesses only makes each tree shallower; "
    "a method that shares one tree across guesses, such as ISMCTS {{ismcts}}, is the natural fix.",
    "{BEST}",
]

BEST = (
    "<b>Best method.</b> We choose the <b>one-turn planner</b> (flat Monte Carlo over K = 4 guesses of the "
    "hidden cards, the heuristic playing out to the end of the opponent's next turn, scored by the weighted "
    "evaluation) as our best method. Our selection rule is measured strength first, then simplicity. On "
    "strength it is never behind MCTS in any point estimate, though every interval overlaps: they tie head to head ({e5ps}) and in the mirror, and against the four official "
    "agents the planner is level or ahead everywhere, most against Mega Abomasnow ex ({cpas} against {e6as}, "
    "p = 0.03; pooled over all four, +4.3 points, p = 0.054). Neither gap is conclusive, so the tie-breaker is "
    "the consistent direction of Table 5 plus simplicity: no tree, one engine handle per guess instead of one per "
    "node, and less memory per game. Cost alone does not decide it: the planner averages 0.15 to 0.27 seconds "
    "per decision against MCTS's 0.65 at its default budget, but MCTS at 0.25 s (0.17 s per decision) was as "
    "strong against the heuristic (Experiment 9). MCTS remains the more extensible design, the base "
    "for ISMCTS and a deck-aware opponent model; at our budgets, though, the simpler search wins."
)

CONCLUSION_TEXT = [
    "We designed, implemented and evaluated an agent for the Pok&eacute;mon TCG on the Kaggle competition's engine. "
    "Starting from the PEAS description of a partially observable, stochastic, multi-agent environment, we built a "
    "ladder of agents from a reflex heuristic to MCTS with determinization, and measured each step with 100 to "
    "1,000 games per matchup and confidence intervals. Both search agents beat our own heuristic and play the "
    "organizers' Lucario agent to a level match in the mirror, and the simpler one-turn planner proved at least "
    "as strong as MCTS and simpler, so it is our best method. Control matchups showed where search "
    "stops helping: against other decks, both searches are held back by an opponent model written for one deck.",
    "Looking back, three things went well. Writing placeholder versions of the shared pieces first let both of us "
    "work in parallel. Wrapping every agent so it can never send an illegal answer meant zero replaced answers "
    "across all experiments. And measuring everything as win rates with intervals caught real bugs (deck-outs, "
    "Energy placement), kept us from over-reading lucky results, and, through the controls, corrected our first "
    "reading of Experiment 6. What went less well was compute, which capped our game "
    "counts and left ISMCTS and learned weights for future work.",
]

#===================== Main ====================#

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default="results", help="folder holding experiment_1 ... experiment_9")
    args = parser.parse_args()
    out = HERE / "report.pdf"
    build(Results(Path(args.results)), out)
    print(f"wrote {out}")
    build_glossary(HERE / "glossary.pdf")
    print(f"wrote {HERE / 'glossary.pdf'}")


if __name__ == "__main__":
    main()
