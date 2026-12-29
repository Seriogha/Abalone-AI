# Apex Abalone

An Abalone engine and desktop app, written in Python for the Introduction to Artificial Intelligence
course at Eskişehir Osmangazi University (Computer Engineering, Fall 2026). Team Apex Blades:
Server Ahıskalı and Efe Ağzıgüzel.

The agent plays with negamax alpha-beta search. What makes the app different from a plain game is the
developer view: before the agent moves, it shows which moves it compared, how it scored them and why
it picked one.

![Agent vs agent with the developer view on](docs/images/agent-vs-agent.gif)

## Running it

Python 3.10 or newer.

```
pip install -r requirements.txt
python -m apex              # start the app
python -m pytest -q         # 67 tests, about 40 seconds
```

From the menu you can play against Apex (Easy, Medium, Hard or Expert) or against the simpler baseline
agents, or let two agents play each other and watch.

To move, select one to three of your marbles in a row (click them or drag along the row), then click one
of the round direction buttons around them or press Q / E / A / D / Z / C.

| Key | Action |
|---|---|
| V | developer view on or off |
| U | undo |
| H | hint |
| Space / S | pause / next move (watch mode) |
| M | sound |
| F11 | full screen |
| Esc | menu |

Difficulty levels: Easy searches 1 move ahead, Medium 2, Hard gets about 1 second per move (usually
depth 3 to 5) and Expert about 3 seconds (usually depth 4 to 6). The interface is in English and Turkish.

![Main menu](docs/images/menu.jpg)

## Developer view

![Developer view: Apex's choice and its two best alternatives](docs/images/developer-view.jpg)

When Apex is about to move, its choice is drawn on the board in amber and the next best candidates in
blue. Marbles that can be pushed off next turn glow red, and after the move a dotted ring marks the reply
Apex expects.

The side panel starts with one plain sentence, for example: "Apex plays F7-E6 W because it keeps the
group together and brings marbles closer to the centre. The next best move scores 5 points less."
Below that are three cards, A (the chosen move), B and C (the two strongest alternatives), each with a
small board, its score and the expected reply. Clicking B or C shows which evaluation features made A
better. "The math" switch shows the minimax value and the weighted evaluation sum with the real numbers
of the selected move.

The left panel has switches that turn off parts of the search for Apex's next moves: alpha-beta pruning,
the transposition table, move ordering and quiescence. After the next decision the panel shows how many
positions were searched, so the cost of each part is visible while the game runs. With alpha-beta off,
depth 2 needs about 15 times more positions.

## How the agent works

- **Rules** (`apex/core/`): the 61-cell hexagonal board, inline and broadside moves of one to three
  marbles, pushes (sumito) and captures. The game ends when one side loses six marbles. We added a draw by
  threefold repetition, because the official rules have no draw rule and a defensive player could stall
  forever. Positions are hashed with Zobrist keys.
- **Search** (`apex/ai/alphabeta.py`): negamax with alpha-beta pruning and iterative deepening under a
  time limit, a transposition table, move ordering with killer moves, principal variation search, late
  move reductions, and a quiescence search that keeps looking at captures.
- **Evaluation** (`apex/ai/eval.py`): a weighted sum of features, each counted as ours minus the
  opponent's: material, closeness to the centre, how many marbles stand next to each other, wedges into
  the opponent's lines, capture threats, and a progress term that makes trading marbles worth it when
  ahead. Material has a weight large enough that the agent never gives up a marble for position.
- **Baselines** (`apex/ai/agents.py`, `apex/ai/search.py`): Random, Greedy and a two-ply minimax agent
  (our earlier version from the third assignment).
- **Learning** (`apex/learn/`): self-play games and a logistic regression fitted to them, used to test
  learned evaluation weights against the hand-tuned ones.
- **App** (`apex/ui/`): pygame. The whole interface is drawn on a 1600 x 900 canvas and scaled to the
  window, and the agent thinks in a background process so the window never freezes.

## Results

Every number below comes from a script in `experiments/`; the outputs are in `results/` and the exact
commands and seeds are in `PLAN.md`.

| What we measured | Result | File |
|---|---|---|
| Move generator matches our earlier engine | 44 legal moves at the start; perft(3) = 98,912 move sequences, 51,436 distinct positions | `experiments/bench_movegen.py` |
| Positions searched at depth 4 (mean) as each part is added | 227,680 → 44,048 with move ordering → 25,565 with the transposition table → 24,398 with PVS → 16,643 with LMR | `results/speed_v2.json` |
| A transposition table bug we found and fixed | 3 of 12 test positions gave a wrong value at depth 8 before the fix, 0 after | `results/verify_search.json` |
| 15 tactical positions with a proven best move | 15/15 solved at depth 4, 14/15 with 1 second per move | `results/tactics_*.json` |
| Against the two-ply minimax agent, depth 4, 10 games | 8 wins, 1 draw, 1 loss; 34 marbles taken, 6 lost | `results/step4_d4_vs_andor.json` |
| Against Greedy, depth 3, 10 games | 10-0, every game won by six marbles | `results/baseline_v1_strength.json` |
| Learned weights | better at predicting the winner (74% vs 64%) but weaker in play, so we kept the hand-tuned weights | `results/learned_weights.json`, `results/learning_matches.json` |

One known weakness: against the two-ply defender Apex usually gets ahead in marbles but rarely finishes
the game by six. Lemmens (2005) describes the same long, drawish games between Abalone programs.

![Playing against Apex](docs/images/play.jpg)

## Project layout

```
apex/
  core/         board, moves, game state
  ai/           alpha-beta search, evaluation, baseline agents
  learn/        self-play data and weight fitting
  ui/           the pygame app
experiments/    benchmarks, arena matches, tactics suite
results/        experiment outputs (JSON)
tests/          pytest suite
docs/           design notes, decisions, literature
data/           self-play games used for learning
```

`docs/DECISIONS.md` lists the design decisions and why we made them, `docs/DESIGN.md` describes the
architecture, `docs/LITERATURE.md` lists the papers we used, and `PLAN.md` is the step-by-step work log
with the commands behind every result.
