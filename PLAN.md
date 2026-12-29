# Implementation plan (Assignment 4, demo 4 Nov 2026)

The root `apex` package is the shared foundation. Preserve its mutable engine,
dependencies, and ending rules while extending the agent. See
[DESIGN.md](docs/DESIGN.md) for the current architecture,
[search_design.md](docs/search_design.md) for the two-ply search, and
[ASSG4_ROADMAP.md](docs/ASSG4_ROADMAP.md) for how each part maps to the
Assignment 4 brief and the course chapters.

Priorities follow the Assignment 4 brief: Chapters 1-4 and 6 must be *at work*
in the final agent, the demo needs a diagnostic flow (user | developer mode),
progress since Assignment 3 must be shown with games played under the same
conditions, and losses must be shown when a part is switched off.
Items marked **(required)** are graded parts of the brief, not optional extras.

## Completed

- [x] Flatten the project into `apex/`, `tests/`, and `experiments/` at the root.
- [x] Board: 61 indexed axial cells, standard opening, neighbor lookup tables.
- [x] Rules: single/group inline and broadside moves, Sumito, captures, no suicide.
- [x] Mutable GameState: make/unmake, undo records, incremental Zobrist hashing.
- [x] Ending rules: six captures, threefold repetition, configured ply limit;
      arena, GUI, and AND-OR agent handle no legal moves as a draw.
- [x] Baselines: seeded RandomAgent and one-step GreedyAgent.
- [x] Two-ply AND-OR: maximize worst reply, terminal overrides, try/finally
      state restoration, seeded tie-breaking, SearchInfo.
- [x] GUI: manual play, legal directions, asynchronous AI on a state copy,
      autoplay, undo/restart, move glows.
- [x] Experiments: perft benchmark (perft(3) = 98,912 / 51,436 distinct,
      identical to Assignment 3), seeded arena, alternating colours, W/D/L + Wilson 95%.
- [x] Evaluation `apex/ai/eval.py`: material, centre, cohesion, wedge, edge threat;
      every feature with its rule and literature basis; zero-sum symmetric;
      breakdown for the developer mode; material weight > every positional swing.
- [x] Arena: `and_or`, `apex`, `apex:dN` (fixed depth) and ablation variants
      `apex-noab`, `apex-nott`, `apex-noorder`, `apex-nokiller`, `apex-noqs`.
- [x] `AlphaBetaAgent` in `apex/ai/alphabeta.py` (search.py untouched): negamax
      alpha-beta, iterative deepening with an enforced deadline, fixed-depth mode,
      transposition table, move ordering, killer moves, quiescence on ejections;
      every part behind a SearchConfig flag; SearchInfo with depth timeline, root
      scores, PV and the evaluation breakdown at the end of the PV.
- [x] GUI: "Alpha-beta" added to the agent list of the original app (appended last).
- [x] Studio UI `python -m apex.ui.studio` (original app kept): a player per side
      (Human / Apex / AND-OR / Greedy / Random), Apex thinking mode (0.5-5 s per move
      or fixed depth 1-4), marble animations (pushes, marbles leaving the board),
      move arrows for human input, pause / step / undo, and the developer view:
      candidates and choice drawn on the board before the move is played, marbles in
      danger ringed, expected continuation numbered, depth timeline, candidate scores
      (bounds marked "at most"), evaluation breakdown bars, search counters.
      Logic in `studio_game.py` (tested without a display), drawing in `studio.py`.
- [x] E2 benchmark `experiments/bench_search.py`: 6 positions, 0 value mismatches;
      depth 3 mean nodes: minimax 430,332 / alpha-beta 25,020 / +ordering 9,698 / +TT 6,683.
- [x] Tests: 51 (studio logic +5; rules, board, two-ply search, GUI controller, evaluation, alpha-beta
      = minimax, deadline, restoration, takes a winning capture, defends the 6th marble).
- [x] Spot checks (0.5 s per move, 200-ply limit): apex 4-0 vs greedy;
      apex 6-0 vs and_or, but all six won on the ply-limit rule (capture lead), none by six.

## Current priority: agent logic first (UI later)

Method: measure -> change one thing -> test -> measure again. Every result goes here.

Targets ("done" means all of these hold):
| Area | Step 0 baseline | Target |
|---|---|---|
| Correctness | 51 tests; TT/repetition interaction untested | all known edge cases tested (Step 1) |
| Tactics | not measured (suite built in Step 2: 15 positions) | all 15 in 1 s (now 14/15 in 1 s and at depth 3; 15/15 at depth 4) |
| Finishing vs and_or (depth 3, 10 games) | 7W 2D 1L; wins by six 1 of 7 (14%); 8 of 10 games hit the move limit | >= 90% score, >= half of the wins by six (Step 3) |
| Finishing vs greedy (depth 3, 10 games) | 10W, all by six, mean 113 plies | keep |
| Speed (1 s, 20 mid-game positions, sandbox) | mean depth 3.3 (14 x 3, 6 x 4) | depth 4 in 1 s (now 3.45: 11 x 3, 9 x 4) |
| Robustness | not measured | 50 AI-vs-AI games without errors (Step 6) |

Log:
- Step 0 (done): `experiments/baseline.py`; results in results/baseline_v1_speed.json and
  results/baseline_v1_strength.json. Finding: at a fixed depth of 3 Apex is not yet clearly
  stronger than the two-ply AND-OR agent (score 0.80, 95% interval 0.49-0.94, one loss).
- Step 1 (done): correctness.
  * Found with `experiments/verify_search.py`: at depth 8 the full agent returned a different
    value than alpha-beta without TT in 3 of 12 positions. Cause: TT entries searched to a
    greater depth decided shallower nodes. Fix: exact-depth entries only (no measurable cost)
    and no storing of repetition-dependent values (D14). After: 0 mismatches in 11 of 12
    positions completed (the 12th was interrupted), including the 3 that failed before.
  * `max_plies=None` = no move limit, for human games (D15); `GameState.end_reason()`.
  * 6 new tests (tests/test_search_correctness.py): exact-depth TT rule, repetition history,
    forced win in 3 plies through the TT, tiny deadline, no move limit, end reasons. 57 tests.
- Step 2 (done): tactics suite `experiments/tactics.py` + `tactics_suite.json`. A referee
  (material-only negamax, depth 4, quiescence) proves the answer of each of 15 positions
  (1 win, 9 gain, 2 save, 3 limit-the-loss; greedy fails 5). Apex: 14/15 at depth 3 and in 1 s,
  15/15 at depth 4 (the missed one only differs at ply 4). Now a regression test.
- Step 3 (in progress): finishing power.
  * Diagnosis: example game, Apex 4-1 up at ply 117, then 83 plies without a capture; it does
    not shuffle (42 of its last 50 moves distinct). The 2-ply defender avoids every 1-move
    threat; breaking it needs ~5-ply plans, so depth is the main lever.
  * Attempt 1, progress term (trades favour the side ahead, D16): 8W 1D 1L (before 7W 2D 1L),
    still 1 win by six, same 32 captures. Kept (principled, small gain), not the fix.
- Step 4 (done, pulled forward because depth is the lever):
  * Bitboard evaluation (D17): 4x faster (31,551 -> 124,496 evaluations/s), identical values
    on 400 random positions (test keeps the old version as reference).
  * Finding: with the evaluation replaced by a constant the search is only ~55% faster;
    the Python search machinery (move generation, make/unmake, ordering) is now the limit.
  * PVS (exact, tested) and late move reduction (Ch6.3.3 forward pruning, D18): mean nodes at
    depth 4 on 6 positions 25,565 -> 16,643; mean depth in 1 s 3.3 -> 3.45; tactics still 15/15
    at depth 4. 62 tests.
- Step 3/4 result: Apex at depth 4 vs and_or (10 games): 8W 1D 1L, 2 wins by six, 34 captured / 6 lost
  (depth 3: 7W 2D 1L, 1 by six, 32 / 9). Clearly stronger, but finishing by six stays rare; Lemmens (2005)
  reports the same for program-vs-program Abalone (long games, loop draws). Accepted as a finding.
- Step 5 (done): learning, Ch19 + Ch23. `apex/learn/selfplay.py` (Apex depth 2, 15% random moves,
  256 games, 19,286 positions labelled with the final outcome) and `apex/learn/fit.py` (logistic
  regression, gradient descent, L2, split by game). Validation (3,650 positions): constant 0.693 log
  loss / 43.8%; material only 0.531 / 64.0%; hand weights 0.521 / 64.0%; learned 0.457 / 74.3%.
  In play (depth 3 vs and_or): hand weights 8W 1D 1L; learned ratios scaled to rule D11: 4W 1D 5L;
  learned as fitted: 1W 1D 3L (5 games). Better predictor, worse player: the "threat" feature means
  "the side to move captures next", which quiescence already sees, so it is counted twice.
  Decision D19: keep the hand weights. Candidate feature "rim" added with weight 0.
- AGENT FROZEN (1 Nov): eval.py DEFAULT_WEIGHTS + alphabeta.py defaults. From now on only bug fixes;
  all presentation experiments use this version.


## Remaining work to the demo (Wed 4 Nov, online)

Workstreams (owner suggestion in brackets; C = Claude-prepared code, reviewed and committed by the team):

A. Agent strength (C). Apex wins on the ply limit instead of by six captures.
   A1 Diagnose with the developer view (where does it stall? plateaus, ties).
   A2 Learned weights: `apex/learn/selfplay.py` (positions + game outcome, split by game)
      and `apex/learn/fit.py` (logistic regression, gradient descent, L2) -> E4.
   A3 Optional: hill climbing on the weights (Ch4.1) as a comparison.
B. Assignment-3 agent rebuilt (C + Efe). Two-ply max-min with
   100 x captures + 2.5 x centre + 3.0 x touching pairs. Needs the exact Assg3
   definitions; if unavailable, rebuild from the Assg3 slides and validate against
   the numbers reported there (150 positions: helper terms median 19, 90th pct 44.5,
   max 92.5; reply-checking vs 1-step +4.38 captures per game).
C. Experiments (C writes, Server runs on the demo laptop: time-based results depend on the machine).
   E1 progress: apex vs assg3 / and_or / greedy / random, 20 games each, 0.5 s per move,
      plus a fixed-depth run (apex:d3) for exact reproducibility.
   E2 search: bench_search on 20 positions, depth 4 (minimax up to 3).
   E3 ablation: depth reached in a fixed time on 30 positions per variant,
      plus 20 games apex vs each apex-noX.
   E4 learned vs hand vs Assg3 weights, 20 games each.
   Arena needs `--workers` (parallel games) to fit the overnight window.
D. Report (C): `experiments/report.py` -> tables and figures in results/ for the slides.
E. UI polish (teammate who wrote the first GUI reviews on Windows; C implements):
   save a game log + replay mode (backup for the live demo), end-of-game summary,
   live switches in the developer view (TT / ordering / quiescence) to show the
   node count change, legibility check through Google Meet screen share.
F. Slides and talk (Server + Efe): layered summary page first, architecture, live demo
   script, E1-E4 results, Ch19/22/23 literature slide, Q&A list (docs/ASSG4_ROADMAP.md).
G. Zip and rehearsal (all): zip runs from a clean folder with README; two timed rehearsals.

Schedule:
| Day | Morning / afternoon | Evening / night |
|---|---|---|
| Sun 1 Nov | (done) eval, alpha-beta, studio UI | B definitions from Efe; start A2 data generation code |
| Mon 2 Nov | A2 learning, B Assg3 agent, arena --workers, report.py; E UI replay + live switches | Server starts E1-E4 overnight on the demo laptop |
| Tue 3 Nov | Results -> tables/figures; F slides + summary page; A1 fixes if needed | G zip, rehearsal 1 |
| Wed 4 Nov | Rehearsal 2, Meet screen-share test, upload zip | Demo |

## Cut lines if time runs out

Must: B (Assg3 agent), E1, E2, developer view (done), summary page, zip.
Should: E3, A2/E4, replay mode, live switches.
Could: A3 hill climbing, game-clock mode, Belgian Daisy, MCTS comparison.

## Final UI (2 Nov 2026)
The old pygame boards (`apex/ui/app.py` first version, `controller.py`, `studio*.py`) were replaced by one app,
`python -m apex`: intro, menu, setup (colour, opponent, Apex level), game (player / developer view, hint,
undo, pause menu, step), result card with statistics and evaluation chart, replay of the last game,
how-to-play pages, settings (English / Turkish, sound, animations, decision display time, coordinates,
danger rings, full screen). Theme: dark nacre ("abalone shell") with frosted glass panels; onyx and pearl
marbles. Sounds are synthesized at start-up (no audio files). The agent runs in a separate process, so the
window keeps animating while it thinks. The frozen agent was not changed. Tests: 58 (UI logic and a
headless render of every screen replace the old UI tests).
Remaining for the demo: slides with the summary page first, Meet screen-share test, two timed rehearsals.

## UI revision (2 Nov 2026, after the first user test)
- Sound fixed: waves of different lengths were added directly and failed on every machine; synthesis is now
  device-independent and tested. Changing the volume plays a sample. The animation setting was removed.
- Simpler choices: Play = you against Apex (Easy depth 1 / Medium depth 2 / Hard about 1 s);
  Watch = Apex (Hard) against the Assignment 3 agent, the greedy agent or itself.
- Moving: round direction buttons around the selected row (hover shows the resulting position),
  keys Q/E/A/D/Z/C; hints in violet; readable move labels ("E5-E7 E · pushes 2, 1 off").
- Developer view rewritten as five steps: options, search (with what plain minimax would need), best
  candidates with exact scores (top 3 re-searched on their own, full window, no LMR), why this move (gap to the
  runner-up and the evaluation features behind it), expected reply (violet ghosts). Experiment switches turn off
  alpha-beta, the TT, move ordering or quiescence for Apex's next moves.
- All texts rewritten in plain English and Turkish. Tests: 59.
- Second user test: Expert (3 s) back; board turned when the human plays White (keys follow the screen);
  hint shown as the violet direction button of the selected marbles; the top-3 analysis now runs for every Apex
  move (at most about 0.5 s), so "Why this move" is always available; the panel names switched-off parts and the
  previous decision's position count (alpha-beta off at depth 2: 2,535 -> 39,342 positions on 4 positions);
  watch mode removed from the menu; new menu texts. Tests: 62.
- Third user test: new board (raised tray with a lit bevel and a thin nacre inlay, dimples lit from the top
  left, glossy onyx/pearl marbles resting in them with contact shadows); thinner glass edges; hint button toggles
  (press again to hide); "quiescence" shown as "Capture follow-up (quiescence)"; Apex's expected reply drawn as a
  dotted ring tagged "Apex expects" so it cannot be confused with the hint; experiment switches moved to the left
  panel and the developer panel clipped, so texts no longer overlap. Tests: 62.
- Final UI round: watch mode back (Apex at Hard against the Assignment 3, greedy or random agent, or itself);
  replay removed; menu reduced to title, "Introduction to Artificial Intelligence · Apex Blades" and the F11 hint;
  danger rings only in the developer view (setting removed); "Before Apex moves: Short / Long / On click", where
  On click holds the revealed decision until the board is clicked or Space is pressed. Tests: 63.
- Explanations: `apex/ui/explain.py` turns a decision into plain sentences (reasons = the evaluation features
  that differ most between the chosen move and the runner-up, both searched exactly); used by the developer
  panel and by the hint card. Play can be against Apex, the Assignment 3, greedy or random agent; each is
  explained by how it chooses. Pushes and captures sound different for you and for the opponent; direction
  buttons pop in one by one; moves slide with a slight lift and pushed marbles follow in a chain. Tests: 65.
- Agents renamed (Apex, Minimax-2, Greedy, Random); agent vs agent with a choice for each side; developer panel
  shows a simplified search tree (moves now -> best candidates and scores -> expected reply and the moves after
  it); (i) cards with looping animations for alpha-beta, the transposition table, move ordering and quiescence.
- Smooth drawing everywhere (`apex/ui/aa.py`): shapes are drawn at 4x and scaled down (cached masks for discs,
  rings and rounded rectangles; local supersampling for lines and arrows), so arrows, buttons, the search tree and
  the info cards match the rendered board. The search tree is interactive: clicking a candidate answers "Why not
  this move?" with the score gap and the features behind it, and highlights that candidate on the board.
- Developer panel without coordinates: candidates are letters A/B/C with board thumbnails (move arrow, expected
  reply dotted); sentences use the letters; the main board shows only A and the compared candidate. The four (i)
  cards were redone with step-by-step captions (Chapter 6 pruning tree, a transposition, unsorted vs sorted
  moves with the number searched in full, a capture that is a trap); "killer" is shown as "worked before".
- "The math" view in the developer panel (minimax value, Eval = Σ weight × feature with the real numbers, the
  root max); a test checks that the feature points add up to each candidate's value (36/36 in a wider check).
  Review fixes: thumbnail arrows in the letter colour, legend updated to A / B-C, a "Controls" page in How to play.
  Tests: 66.
- 16:9 canvas (1600 x 900), wider side panels; a textured table background (light pool, faint hexagon lattice,
  grain, vignette) instead of drifting colour blobs; danger shown again in both views as a pulsing red glow with a
  turning dashed ring; "The math" lists A, B and C side by side (value x weight = points, V = sum) plus the
  minimax-vs-alpha-beta count; the last decision's statistics moved under the experiment switches; a progress bar
  on Apex's card while it thinks; glyphs that some fonts lack (<=, star, arrow, minus) are drawn or replaced.
- Compare view explains its signs: "Why A?" (default) shows A against B and C; "Why not B?" says that the
  difference is A minus B (plus: A better, minus: B better). The math view folds features that are 0 for all
  three; hovering a feature name shows what it measures.
- Bug fix (developer view): B and C used to be taken from the root move list, whose order after the first move
  comes from alpha-beta bounds, so they were not the strongest alternatives. Now every legal move gets a short
  exact score, the best five are re-searched exactly (depth capped at 4, about a second at most; mean 0.65 s),
  and the two best are shown. When an alternative turns out better than A at full depth (1 of 14 positions in a
  check), the panel says so: the main search's late move reduction (forward pruning) had cut it short.
