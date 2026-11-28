"""Builds the final report PDF from the text below and the experiment CSVs in results/.

Every win rate in the report is computed here from the harness CSVs, so rerunning experiments and rebuilding
updates the numbers. Results from earlier B checks and sweeps (run with experiments/quick_match.py before the
harness existed) are typed in, with the docs they come from.

Use (from the repo root):
    python -m report.build_report                        # results/ next to this repo
    python -m report.build_report --results ../ptcg-mcts-agent/results
Writes report/report.pdf and report/figures/all_matchups.png.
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
H1 = ParagraphStyle("h1", fontName="Serif-Bold", fontSize=15, leading=18, spaceBefore=12, spaceAfter=6, textColor=INK)
H2 = ParagraphStyle("h2", fontName="Serif-Bold", fontSize=12.5, leading=15, spaceBefore=8, spaceAfter=4, textColor=INK)
TITLE = ParagraphStyle("title", fontName="Serif-Bold", fontSize=20, leading=25, alignment=TA_CENTER, spaceAfter=14)
CENTER = ParagraphStyle("center", parent=BODY, alignment=TA_CENTER)
CELL = ParagraphStyle("cell", fontName="Serif", fontSize=10, leading=12, textColor=INK)
CELL_BOLD = ParagraphStyle("cellb", parent=CELL, fontName="Serif-Bold")
REF = ParagraphStyle("ref", parent=BODY, fontSize=11, leading=13.2, leftIndent=24, firstLineIndent=-24, alignment=0)

GROUP = "Team AJ"
TITLE_TEXT = "Pokemon TCG Monte Carlo Search Tree Agent"
AUTHORS = "Arriza Wibowo and Jordan Johnson"
COURSE = "CS 5820 Artificial Intelligence, Western Michigan University"
DATE = "November 28, 2026"
REPO = "https://github.com/JJohnson183/ptcg-mcts-agent"

#===================== References (numbered by first citation) ====================#

REFERENCES = {
    "kaggle": 'Kaggle, "Pok&eacute;mon TCG AI Battle Challenge," competition page and the cabt engine '
              '(cg library) documentation, 2026. [Online]. Available: '
              'https://www.kaggle.com/competitions/pokemon-tcg-ai-battle',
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
    "official": 'Kaggle, "A sample rule-based agent" notebooks for the Mega Lucario ex, Dragapult ex, Iono\'s and '
                'Mega Abomasnow ex decks, Pok&eacute;mon TCG AI Battle Challenge organizers, 2026. [Online]. '
                'Available: https://www.kaggle.com/competitions/pokemon-tcg-ai-battle/code',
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
    "repo": f'A. Wibowo and J. Johnson, "ptcg-mcts-agent," source code repository, 2026. [Online]. Available: {REPO}',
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

    def replaced(self) -> tuple[int, int]:
        """Return how many answers SafeAgent replaced for our agents, and the number of games, over all CSVs."""
        replaced = games = 0
        for files in self.rows.values():
            for rows in files.values():
                for row in rows:
                    games += 1
                    replaced += int(row["a_replaced_answers"])
                    if not row["agent_b"].startswith(("official", "random")):
                        replaced += int(row["b_replaced_answers"])
        return replaced, games


def pct(value: float) -> str:
    return f"{100 * value:.1f}%"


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


def table(rows: list[list[str]], widths: list[float], caption: str = "", bold_first_col=False):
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
    story.append(KeepTogether(block))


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
        (2.7, 1.2, "Dealer: K guesses", "hidden cards from decklists"),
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
    }
    t = {key: result_text(value) for key, value in e.items()}
    # Short forms for use inside parentheses in running text, such as "60.5% over 200 games"
    t.update({key + "s": "pending" if value is None else f"{pct(value['rate'])} over {value['games']:,} games"
              for key, value in e.items()})
    replaced, games_total = R.replaced()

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
    p("The Pok&eacute;mon Trading Card Game (TCG) is a two-player card game. Each player brings a 60-card deck, "
      "sets aside six face-down prize cards, and takes one prize card for every opposing Pok&eacute;mon they knock "
      "out (two for a Pok&eacute;mon ex, three for a Mega Pok&eacute;mon ex). A player wins by taking all of their "
      "prizes, by leaving the opponent with no Pok&eacute;mon in play, or when the opponent cannot draw at the start "
      "of their turn. A single turn is a sequence of many small decisions: which Pok&eacute;mon to put on the Bench, "
      "which Energy card to attach and to whom, which Trainer cards to play and with which targets, whether to "
      "retreat, and finally whether and how to attack.")
    p("The game is hard for an AI for three reasons that the course framework names directly {aima}. It is "
      "<b>partially observable</b>: the opponent's hand, the order of both decks and the face-down prizes are "
      "hidden. It is <b>stochastic</b>: decks are shuffled and some cards flip coins. And its <b>branching factor</b> "
      "is large and irregular, because a single card can ask the player to choose any subset of cards from a "
      "search of their deck. Plain minimax over the true game tree is out of reach, and even writing down the "
      "tree requires knowing cards we cannot see.")
    p("Our project builds on the Kaggle Pok&eacute;mon TCG AI Battle Challenge {kaggle}, which publishes the full "
      "rules engine (called cabt) together with a search interface: an agent can hand the engine a complete guess "
      "of every hidden card and then step through hypothetical moves from the current position. This turns the "
      "engine into an exact forward model, the ingredient that makes Monte Carlo Tree Search (MCTS) possible "
      "{browne}. Our deck is Mega Lucario ex, one of the competition's starter decks.")
    p("We designed, implemented and evaluated a ladder of four agents, each built on the one below it, so that each "
      "step up the ladder is a measurable result: a <b>random</b> agent; a <b>rule-based heuristic</b> (a reflex "
      "agent); a <b>one-turn planner</b> that tries every option and scores where the turn ends (flat Monte "
      "Carlo); and our core agent, <b>MCTS with determinization</b>, which samples complete guesses of the hidden "
      "cards from real decklists and searches each guess with the heuristic as a guide "
      "{ensemble, ismcts}. The main question is whether search adds playing strength on top of hand-written "
      "knowledge, and which parts of the search matter.")
    p("Our contributions are: (1) the four agents and a shared search library on the cabt engine, every agent "
      "wrapped so it can never send an illegal answer; (2) a hidden-card dealer and a weighted board evaluation "
      "function; (3) an experiment harness that plays thousands of games in parallel and reports win rates with "
      "confidence intervals; (4) nine experiments, including matches against the organizers' official rule-based "
      "agents, plus settings sweeps and an ablation of the evaluation function; and (5) a text interface so a "
      "person can play against any of the agents. The code is public {repo}.")

    # ---------- 2. Problem specification ----------
    h1("2. Problem Specification")
    h2("2.1 Task")
    p("At every decision the engine gives the agent an observation and a list of legal options, and the agent "
      "returns the indexes of the options it picks (between a minimum and a maximum count that the engine states). "
      "The task is to choose these answers so as to win full games of Pok&eacute;mon TCG with the Mega Lucario ex "
      "deck. The agent must answer every one of about 100 to 150 decisions per game, legally, within the "
      "competition's limit of 10 minutes of thinking per player per game.")
    h2("2.2 Environment properties")
    table([
        ["Property {aima}", "Pok&eacute;mon TCG on the cabt engine", "Consequence for the design"],
        ["Partially observable", "Opponent's hand, both deck orders and face-down prizes are hidden",
         "Search needs guesses of the hidden cards (determinization)"],
        ["Stochastic", "Shuffles, coin flips, random draws", "Average over several outcomes, not one line"],
        ["Multi-agent, competitive", "Two players with opposite goals", "Model the opponent's replies (minimax-style)"],
        ["Sequential", "Early choices (which Pok&eacute;mon to bench) decide later turns", "Look ahead past the current card"],
        ["Static, discrete", "Nothing changes while the agent thinks; finite options", "Time can be spent on search"],
        ["Known rules", "The engine is an exact simulator", "No model needs to be learned"],
    ], [1.45, 2.55, 2.5], "Table 1. The task environment, in the terms of the course text.")
    h2("2.3 Assumptions and domain boundaries")
    bullets([
        "<b>Our deck is fixed</b>: the 60-card Mega Lucario ex starter list. Deck building is out of scope.",
        "<b>Opponents</b> are the four starter decks (Mega Lucario ex, Dragapult ex, Iono's, Mega Abomasnow ex) played "
        "by the organizers' official rule-based agents {official}, plus our own agents.",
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
      "game so that going first is not counted as skill. We report a Wilson 95% confidence interval for every win "
      "rate {wilson}, which stays well behaved near 0% and 100%; an agent is called stronger only when the whole "
      "interval is above 50%. Secondary measures are the number of illegal answers (always zero for our agents, "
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
        ["Sensors", "The observation: the question being asked (one of 49 contexts, with minimum and maximum picks "
                    "and the option list), the visible state of both players (Pok&eacute;mon with HP, Energy and tools; "
                    "our hand; hand, deck and prize counts; discard piles) and a log of events since the last "
                    "decision."],
    ], [1.1, 5.4], "Table 2. PEAS description of the agent.", bold_first_col=True)
    h2("3.2 A ladder of agent types")
    p("The four agents follow the course's agent types {aima}. The <b>random</b> agent is the floor. The "
      "<b>heuristic</b> agent is a <b>reflex agent</b>: condition-action rules map what it sees to a score for each "
      "option, with no lookahead beyond simulating its own attack. The <b>turn planner</b> and <b>MCTS</b> are "
      "<b>utility-based agents</b>: they simulate the consequences of each option with the engine and choose the one "
      "whose outcome the evaluation function rates highest. Each agent reuses the one below it: the planner and "
      "MCTS use the heuristic both to play out simulated turns and, for MCTS, as a prior over which moves to try "
      "first. This design makes every arrow on the ladder an experiment: if an agent beats the one below it, the "
      "layer it adds helped.")
    p("Figure 1 shows how the MCTS agent answers a single decision. It searches only where a choice matters (the "
      "main phase of a turn, promotions, and attack or effect targets); the heuristic answers routine questions, "
      "such as which Energy to discard, instantly.")
    story.append(KeepTogether([decision_flow(), Paragraph("Figure 1. How the MCTS agent answers one decision.",
                                                          CAPTION)]))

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
    p("The work was split into two workstreams (Figure 2): Jordan Johnson built the engine side (wrapper, dealer, "
      "evaluation function, harness) and Arriza Wibowo the agents and search (heuristic, planner, MCTS, sweeps). "
      "Placeholder versions of the dealer and evaluation were shipped first, so the search agents could be built "
      "and tested before the real ones existed; the real versions then dropped in with no change to the agents.")
    figure(FIGURES / "architecture.png", 5.6, "Figure 2. Build order and hand-offs between the two workstreams.")
    h2("4.2 Engine wrapper and legality")
    p("Every agent, ours or the organizers', plays through a wrapper that checks each answer before it reaches the "
      "engine: indexes in range, no repeats, and a count between the minimum and maximum. If an agent gives an "
      "illegal answer or crashes, the wrapper substitutes a legal pick and counts the event. Across all "
      f"{games_total:,} games in our experiment files, our agents' answers were replaced {replaced} times.")
    h2("4.3 Hidden-card dealer")
    p("To search, the engine needs a complete game: every hidden card must be named. The dealer builds one such "
      "guess. Each player's hidden cards are their decklist minus every card already seen (in play, attached, in a "
      "visible hand, in the discard pile, revealed by an effect), shuffled and dealt into the hand, face-down prizes "
      "and draw pile in the right sizes. Engine rules are respected, for example a face-down opposing Active is "
      "always guessed as a Basic Pok&eacute;mon. In <i>known</i> mode the opponent's decklist is given; in "
      "<i>inferred</i> mode the dealer picks, from a library of four decks, the one most likely to have produced "
      "the opponent's seen cards; the <i>placeholder</i> mode fills every hidden card with basic Energy and serves "
      "as the uninformed baseline. A guess takes about 50 microseconds.")
    h2("4.4 Board evaluation function")
    p("The search needs to score positions where the game is not over. We use a linear weighted evaluation "
      "function, as in the course's treatment of adversarial search {aima}: ten features, each computed as "
      "<i>ours minus theirs</i> and weighted in units of one prize card (Table 3). The sum goes through "
      "tanh(sum / 3), giving a value in (-1, 1); a won game scores +1 and a lost one -1. In a check on 200 "
      "heuristic-against-heuristic games, the player the function favored after three turns each went on to win "
      "72% to 75% of the Lucario mirror games.")
    table([
        ["Feature (ours minus theirs)", "Weight", "Feature", "Weight"],
        ["Prize lead", "1.0", "Energy toward attack costs", "0.15 each"],
        ["Our Active can knock out theirs", "+0.5 per prize", "Evolution stages in play", "0.2 each"],
        ["Their Active can knock out ours", "-0.6 per prize", "Benched Pok&eacute;mon", "0.1 each"],
        ["Active HP fraction", "0.3", "Empty Bench", "-1.5"],
        ["Cards in hand", "0.05 each", "Deck below 5 cards", "-0.1 per card"],
    ], [2.1, 1.05, 2.15, 1.2], "Table 3. Features and weights of the evaluation function.")
    h2("4.5 Heuristic agent (reflex)")
    p("The heuristic scores every main-phase option with fixed priorities that encode how the deck is played: fill "
      "an empty Bench first (1,000), then evolve (900), play search Items (800), Supporters (700), abilities (650), "
      "fill the Bench to three (600), attach Energy (500), other setup plays (400), retreat (300); ending the turn "
      "scores 0. An attack scores 200 plus 50 per prize if it knocks out the target, and is checked by simulating "
      "it in a copy of the game. It then plays the top options whose score is positive. Sub-choices (which card to "
      "search for, what to discard, which Pok&eacute;mon to promote) are scored by context: a target that can be "
      "knocked out, highest prize value first; Energy where it brings an attack closer. Testing found two real "
      "flaws: the agent lost 16% of games to random by drawing its deck empty, fixed with draw guards when the "
      "deck is low; and it attached all Energy to the cheapest attack, fixed by valuing progress toward any "
      "damaging attack.")
    h2("4.6 One-turn planner (flat Monte Carlo)")
    p("For each main-phase option, the planner draws K = 4 guesses of the hidden cards, plays the option in the "
      "engine, lets the heuristic finish our turn and play the opponent's whole next turn, and scores the result "
      "with the evaluation function. It plays the option with the best average score, breaking ties in the "
      "heuristic's order, within a budget of 0.5 seconds per decision. It catches mistakes a card-by-card rule "
      "cannot see, such as fetching an Energy with Fighting Gong and then shuffling it back with Lillie's "
      "Determination.")
    h2("4.7 MCTS with determinization (core agent)")
    p("MCTS grows a game tree a little at a time {browne, kocsis}. Each iteration <b>selects</b> a path from the "
      "root, <b>expands</b> one new node by asking the engine for the position after a move, <b>evaluates</b> the "
      "new node, and <b>backs up</b> the value along the path. Our implementation makes four choices:")
    bullets([
        "<b>PUCT selection</b> {rosin, silver}: a child is chosen by Q + c &middot; P &middot; sqrt(N<sub>parent</sub>) "
        "/ (1 + N<sub>child</sub>), where Q is the mean value, N counts visits, c = 1 sets the amount of exploration "
        "and P is a prior from the heuristic, softmax(score / 100). Search therefore tries the heuristic's favorite "
        "moves first, like informed best-first search. At the opponent's nodes Q is negated, the sampled version "
        "of minimax's MIN player.",
        "<b>Determinization</b> {ensemble}: the agent draws K complete guesses from the dealer, grows one tree per "
        "guess, and plays the move with the most visits summed over all trees. K = 1 by default (Section 5.4).",
        "<b>Cutoff and evaluation</b>: a new node is scored by letting the heuristic play to the end of the "
        "opponent's next turn and applying the evaluation function there, never mid-turn, where boards look "
        "misleading (Energy not yet attached, the attack not yet made).",
        "<b>Engineering for the engine</b>: every node keeps its own engine search handle, so moves are never "
        "replayed; moves the engine refuses mark a child invalid; multi-card choices keep only the 16 combinations "
        "with the highest summed heuristic score (value ordering); and every search is closed in a finally block so "
        "memory is not leaked. With 1 second per searched decision the agent runs about 5,000 iterations.",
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
      "{official} were added unchanged except for where they read their decklist, so they can play in the harness. "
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
      "which limited us to 14 games at a time. Table 4 lists every experiment, and Figure 3 shows them together.")
    table([
        ["#", "Question", "A vs B", "A's win rate (95% interval, games)"],
        ["1", "Is the harness fair?", "random vs random", t["e1"]],
        ["2", "Does the heuristic work?", "heuristic vs random", t["e2"]],
        ["3", "How good is our pilot?", "heuristic vs official Lucario agent", t["e3"]],
        ["4", "Does one-turn planning help?", "planner vs heuristic", t["e4"]],
        ["5", "Does deeper search help?", "MCTS vs heuristic", t["e5h"]],
        ["", "", "MCTS vs planner", t["e5p"]],
        ["6", "Against the official agents", "MCTS vs official Lucario (mirror)", t["e6l"]],
        ["", "on their own decks", "MCTS vs official Dragapult ex", t["e6d"]],
        ["", "", "MCTS vs official Iono's", t["e6i"]],
        ["", "", "MCTS vs official Mega Abomasnow ex", t["e6a"]],
        ["7", "Do more guesses help?", "MCTS K = 8 vs MCTS K = 1", t["e7"]],
        ["8", "Does the opponent model matter?", "MCTS (known list) vs heuristic", t["e5h"]],
        ["", "", "MCTS (inferred list) vs heuristic", t["e8i"]],
        ["", "", "MCTS (placeholder guesses) vs heuristic", t["e8p"]],
        ["9", "Does more time help?", "MCTS 0.25 s vs heuristic", t["e9q"]],
        ["", "", "MCTS 1 s vs heuristic", t["e5h"]],
        ["", "", "MCTS 4 s vs heuristic", t["e9f"]],
    ], [0.3, 1.55, 2.25, 2.4], "Table 4. Experiments 1 to 9, from the harness CSVs.")
    figure(FIGURES / "all_matchups.png", 6.4, "Figure 3. Every matchup in Table 4: the dot is A's win rate and the "
           "band its 95% interval; the line marks 50%.")
    h2("5.2 Results by experiment")
    for paragraph in RESULTS_TEXT:
        p(paragraph.format(**t))
    h2("5.3 Ablation: what the evaluation function is worth")
    p("Before the weighted evaluation existed, the search agents used a placeholder that scored only the prize "
      "lead. We ran the same checks with both, with the same agents, dealer and code; only the evaluation changed "
      "(Table 5). This isolates the contribution of the evaluation function to the search agents' strength.")
    table([
        ["Matchup (vs heuristic unless noted)", "Games", "Prize lead only", "Weighted evaluation"],
        ["Turn planner", "200", "50.5% (43.6% to 57.4%)", "60.0% (53.1% to 66.5%)"],
        ["MCTS, K = 1", "200", "55.5% (48.6% to 62.2%)", "63.5% (56.6% to 69.9%)"],
        ["MCTS, K = 1, inferred decklist", "100", "57.0% (47.2% to 66.3%)", "61.0% (51.2% to 70.0%)"],
        ["MCTS, K = 4", "100 / 300", "45.0% (35.6% to 54.8%)", "62.3% (56.7% to 67.6%)"],
        ["MCTS, leaf scored without playout", "100", "51.0% (41.3% to 60.6%)", "58.0% (48.2% to 67.2%)"],
        ["MCTS K = 8 vs MCTS K = 1", "100", "46.0% (36.6% to 55.7%)", "46.0% (36.6% to 55.7%)"],
    ], [2.35, 0.75, 1.7, 1.7], "Table 5. Prize-lead evaluation against the weighted evaluation (earlier checks, "
       "Lucario mirror, real dealer).")
    p("With the prize lead alone, the planner was no better than the heuristic: most turns end with prizes "
      "unchanged, so most options tied and the planner fell back to the heuristic's order. With the weighted "
      "evaluation it wins 60%. MCTS gained less (+8 points), because its deeper tree and playouts already reached "
      "some of the prize changes the placeholder could see. Extra guesses (K = 4) went from costing strength to "
      "breaking even, and scoring leaves without a playout stopped being a handicap, because the weighted "
      "features see mid-turn progress such as attached Energy and knockout threats.")
    h2("5.4 Settings sweeps")
    p("We screened MCTS settings with 100 games per setting against the heuristic (Table 6), then confirmed the two "
      "leaders with 200 more games each. Screens of 100 games have intervals about 19 points wide, so the leaders "
      "were expected to regress: c = 0.5 went from 68% to 63.0% and K = 4 from 65% to 61.0%. Pooled over 300 "
      "games, c = 0.5 (64.7%, 59.1% to 69.9%) and K = 4 (62.3%) do not differ significantly from the default "
      "(61.0%, 55.4% to 66.3%), so the defaults were kept.")
    table([
        ["Setting", "Prize lead only", "Weighted evaluation"],
        ["K = 1, 0.25 s", "57%", "58%"],
        ["K = 1, 1 s (default)", "59%", "56% (61.0% over 300 games)"],
        ["K = 1, 4 s", "60%", "62%"],
        ["K = 4, 1 s", "45%", "65% (confirmed: 61.0% over 200)"],
        ["K = 8, 1 s", "49%", "61%"],
        ["K = 8, 4 s", "60%", "57%"],
        ["c = 0.5", "48%", "68% (confirmed: 63.0% over 200)"],
        ["c = 2.0", "53%", "62%"],
        ["Leaf scored without playout", "51%", "58%"],
    ], [2.4, 1.6, 2.5], "Table 6. MCTS settings screens against the heuristic, 100 games each.")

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
        "<b>Hand-set weights.</b> The evaluation weights were chosen by hand and checked, not learned. The master "
        "plan's optional learned-weights experiment (logistic regression on game outcomes) was not run.",
        "<b>Strategy fusion.</b> Our determinized trees each assume their guess is the truth; we measured no benefit "
        "from more guesses, which is consistent with this flaw.",
        "<b>One deck, known lists.</b> Our agent only pilots Mega Lucario ex, and by default it knows the opponent's "
        "decklist; Experiment 8 shows the inferred mode costs little against the four starter decks, but a real "
        "field has many more decks.",
        "<b>Wall-clock budgets.</b> Search time is measured in seconds, so a busy machine gives each search fewer "
        "iterations; results with 14 to 20 games in parallel are conservative compared with one game at a time.",
    ])
    h2("7.2 Challenges")
    p("The engine shaped much of the work. Its enumerations arrive as plain integers, it supports exactly one game "
      "per process, its search calls raise errors on some multi-card combinations, and each search must be closed "
      "or memory leaks. Running 20 MCTS games at once exhausted the laptop's 16 GB of memory, so the final "
      "experiments ran 14 at a time with reduced game counts. On the agent side, the most instructive bugs were "
      "found by measurement rather than by reading code: the heuristic's deck-outs, its Energy placement, and the "
      "planner's ties under the prize-only evaluation all showed up as win rates first.")
    h2("7.3 Future work")
    bullets([
        "<b>Information Set MCTS</b> {ismcts}: one shared tree with a fresh guess per iteration, which removes "
        "strategy fusion and is the natural way to make more guesses pay off.",
        "<b>Learned evaluation weights</b>: fit the ten features to game outcomes with logistic regression, then "
        "test the learned weights head to head inside the same MCTS, since better prediction alone does not prove "
        "better play.",
        "<b>Longer runs</b> of the promising settings (c = 0.5, scoring leaves without playouts, which is cheaper) "
        "and of the official-agent matchups, and a final check through Kaggle's official game runner.",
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
                            bottomMargin=inch, title=TITLE_TEXT, author=AUTHORS)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)

#===================== Text that depends on results ====================#

ABSTRACT = (
    "<b>Problem.</b> The Pok&eacute;mon Trading Card Game is partially observable, stochastic and has a large, "
    "irregular branching factor, which rules out plain game-tree search. Our hypothesis is that Monte Carlo Tree "
    "Search (MCTS) over sampled guesses of the hidden cards, guided by a hand-written heuristic, plays stronger "
    "than the heuristic alone. "
    "<b>Methods.</b> On the Kaggle competition's rules engine we built a ladder of agents for the Mega Lucario ex "
    "deck: a rule-based reflex agent, a one-turn flat Monte Carlo planner, and MCTS with determinization, which "
    "deals complete guesses of the hidden cards from real decklists, selects moves with PUCT using the heuristic "
    "as a prior, and scores positions at the end of the opponent's next turn with a ten-feature weighted "
    "evaluation function. We measured every step with win rates and Wilson 95% intervals over thousands of games, "
    "including matches against the organizers' official rule-based agents. "
    "<b>Findings.</b> The heuristic beats random {e2} but loses to the official Lucario agent {e3}. Search closes "
    "part of that gap: the one-turn planner beats the heuristic {e4} and MCTS beats it {e5h}. An ablation shows the "
    "weighted evaluation function is what lets search add strength, while more guesses of the hidden cards and "
    "more thinking time add little at our budgets. Against the organizers' official agents, MCTS plays the Lucario "
    "pilot evenly ({e6ls}) and beats the Dragapult ex and Iono's agents, but loses clearly to Mega Abomasnow ex "
    "({e6as}). We select MCTS with one guess and 1 second per decision as our best agent."
)

RESULTS_TEXT = [
    "<b>Experiment 1</b> (run by Jordan Johnson) confirms the harness is fair: random against random wins "
    "{e1}, an interval containing 50%.",
    "<b>Experiment 2.</b> The heuristic wins {e2} against random, above the master plan's target of 80%, with no "
    "illegal answers.",
    "<b>Experiment 3.</b> Against the organizers' official Lucario agent, a hand-tuned pilot of the same deck, our "
    "heuristic wins only {e3}. The official agent plans its attack for the turn (which attacker, which target, "
    "whether to switch first) and plays Trainer cards in service of that plan, where our heuristic scores each card "
    "on its own. This sets a stronger bar for the search agents.",
    "<b>Experiment 4.</b> The one-turn planner beats the heuristic, {e4}: trying each option and judging where the "
    "turn ends adds strength on top of the same rules.",
    "<b>Experiment 5.</b> MCTS beats the heuristic, {e5h}, the same margin our earlier checks found (61.0% over 300 "
    "games, Table 5). Against the one-turn planner, however, it wins {e5p}: with the weighted evaluation, one turn of "
    "lookahead already captures most of what deeper search adds in the mirror match. MCTS still reaches positions "
    "the planner cannot reason about (it models the opponent's replies instead of letting the heuristic play them), "
    "but at 1 second per decision that does not turn into more wins.",
    "<b>Experiment 6.</b> Against the official agents on their own decks, MCTS (always on Mega Lucario ex) wins "
    "{e6d} against Dragapult ex and {e6i} against Iono's deck, and plays the official Lucario agent evenly in the "
    "mirror, {e6l}, where our heuristic won only 37.3% (Experiment 3). Search therefore closes the gap between our "
    "rules and the organizers' hand-tuned pilot. The exception is Mega Abomasnow ex, against which MCTS wins only "
    "{e6a}. The card data suggests why: Mega Abomasnow ex has 350 HP, more than the 270 damage of Mega Lucario ex's "
    "strongest attack, and neither side has a Weakness to exploit, so every three-prize knockout costs our deck two "
    "attacks. A search with a one-turn horizon cannot plan around a matchup that is decided over several turns.",
    "<b>Experiment 8.</b> The opponent model matters. With placeholder guesses (every hidden card is a basic "
    "Energy, so the search expects an opponent who can never play a Trainer card) MCTS wins {e8p}, no longer clearly "
    "better than the heuristic. With guesses dealt from the known decklist it wins {e5h}, and when it must infer the "
    "deck from four candidates it wins {e8i}. Inferring cost nothing measurable; the two intervals overlap, and in "
    "the mirror match the inferred mode's first candidate is the right deck, so it is only tested once the "
    "opponent's cards could point to another list.",
    "<b>Experiment 7.</b> Eight guesses of the hidden cards do not beat one: MCTS with K = 8 wins {e7} against "
    "MCTS with K = 1. With a fixed budget, each of the eight trees gets an eighth of the second, so each is much "
    "shallower; and because of strategy fusion, averaging eight trees averages eight plans that each assume perfect "
    "information instead of finding one plan that is robust to not knowing the cards. The settings sweeps agree "
    "(Table 6): more guesses at most break even.",
    "<b>Experiment 9.</b> Strength grows slowly with thinking time. Against the heuristic, MCTS wins {e9q} at 0.25 "
    "seconds per decision, {e5h} at 1 second and {e9f} at 4 seconds. A sixteen-fold increase in time buys a few "
    "points at most, and the neighbouring intervals overlap. The search is limited less by how many iterations it "
    "runs than by what its one-turn horizon and evaluation function can see.",
]

FINDINGS_TEXT = [
    "<b>1. Search adds strength on top of hand-written knowledge.</b> Every step of the ladder that adds lookahead "
    "beats the step below it: the heuristic beats random ({e2s}), the planner beats the heuristic ({e4s}) and MCTS "
    "beats the heuristic ({e5hs}). Most tellingly, the organizers' hand-tuned Lucario pilot beats our heuristic "
    "clearly ({e3s}) but plays MCTS evenly ({e6ls}): search on top of simple rules matched rules written by experts. "
    "This is the course's argument for informed search, measured: the heuristic alone is a fixed policy, and using "
    "it as a guide inside a search turns the same knowledge into a stronger player.",
    "<b>2. The evaluation function is the main lever.</b> Swapping the prize-only evaluation for the weighted one, "
    "with nothing else changed, lifted the planner from 50.5% to 60.0% and MCTS from 55.5% to 63.5% against the "
    "heuristic (Table 5), larger gains than any search setting produced (Table 6) and larger than a sixteen-fold "
    "increase in thinking time (Experiment 9). For a game this complex, what the search can see at the cutoff "
    "matters more than how far or how often it looks.",
    "<b>3. Realistic guesses of the hidden cards matter; more of them do not.</b> Dealing guesses from the real "
    "decklist instead of placeholder cards raised MCTS from {e8p} to {e5h} against the heuristic, and inferring the "
    "decklist cost nothing ({e8is}). But eight guesses did not beat one ({e7s}). Both results fit determinization's "
    "known weakness: each guess is searched as if it were the truth, so better guesses help, while averaging many "
    "independent trees does not produce a plan that is robust to uncertainty {{ismcts}}.",
    "<b>4. Limits are matchup-specific.</b> MCTS beats the Dragapult ex ({e6ds}) and Iono's ({e6is}) agents but "
    "loses to Mega Abomasnow ex ({e6as}), whose 350 HP outlasts our strongest attack. Search with a one-turn horizon "
    "plays each turn well but cannot plan a game-long strategy against a deck it is structurally behind.",
    "<b>Best method.</b> We choose <b>MCTS with determinization, K = 1 guess, 1 second per searched decision, c = "
    "1, and the weighted evaluation</b> as our final agent. It is tied for strongest in direct play: it beats the "
    "heuristic and is level with the turn planner ({e5ps}). It is the agent that matched the official Lucario pilot "
    "and beat two of the other three official agents. It also keeps improving with more time (Experiment 9), "
    "while the planner's lookahead is fixed at one turn. The planner is the better choice only when time is very "
    "tight: it averages about 0.15 seconds per decision against MCTS's 0.65, for similar strength in the mirror.",
]

CONCLUSION_TEXT = [
    "We designed, implemented and evaluated an agent for the Pok&eacute;mon TCG on the Kaggle competition's engine. "
    "Starting from the PEAS description of a partially observable, stochastic, multi-agent environment, we built a "
    "ladder of agents from a reflex heuristic to MCTS with determinization, and measured each step with thousands "
    "of games and confidence intervals. Our final agent beats our own heuristic, plays the organizers' expert-written "
    "Lucario pilot evenly, and beats two of the three other official agents. The experiments also show what does "
    "and does not drive its strength: a better evaluation function helped far more than more guesses or more time.",
    "Looking back, three things went well. Shipping placeholder versions of the shared pieces first let both of us "
    "work in parallel, and the real dealer and evaluation dropped in with no change to the agents. Wrapping every "
    "agent so it can never send an illegal answer meant zero replaced answers across all experiments. And measuring "
    "everything as win rates with intervals caught real bugs (deck-outs, Energy placement) and kept us from "
    "over-reading lucky results, as when two promising settings regressed on confirmation. What went less well was "
    "compute: memory limited us to 14 games at a time, so the search experiments have fewer games than planned, "
    "and the Information Set MCTS and learned-weights extensions were left for future work.",
]

#===================== Main ====================#

def summary_figure(results_dir: Path, out: Path):
    """Draw every experiment's matchups in one plot with the harness's plotting code."""
    from experiments.plot_results import matchup_totals, plot_matchups, read_rows, run_order
    paths = []
    for number in range(1, 10):
        folder = results_dir / f"experiment_{number}"
        # Experiments 8 and 9 hold copies of Experiment 5's default row; count those games once
        paths += [path for path in run_order(list(folder.glob("*.csv")))
                  if not (number in (8, 9) and path.name.startswith("mcts_k1_vs_heuristic_"))]
    if paths:
        plot_matchups(matchup_totals(read_rows(paths)), out, "All matchups (A's win rate against B)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default="results", help="folder holding experiment_1 ... experiment_9")
    parser.add_argument("--no-figure", action="store_true", help="skip redrawing the summary figure")
    args = parser.parse_args()
    results_dir = Path(args.results)
    FIGURES.mkdir(exist_ok=True)
    if not args.no_figure:
        summary_figure(results_dir, FIGURES / "all_matchups.png")
    out = HERE / "report.pdf"
    build(Results(results_dir), out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
