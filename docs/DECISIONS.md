# Decisions (version of the game we build)

"When you characterize the task environment, let the rules of your game decide."
Every rule-level choice of the project is fixed here, with its reason.

| # | Decision | Reason |
|---|---|---|
| D1 | **Standard starting position**; Black moves first | Same as Assignments 1-3; lets us check the engine against earlier numbers (44 moves, perft(3) = 98,912) |
| D2 | Official move rules: 1-3 marbles in line; in-line or broadside; sumito only 3v2, 3v1, 2v1 with an empty cell or the edge behind; no pushing with equal numbers (pac); no broadside push; no suicide | Official Abalone rules, as described in Lemmens (2005) Sec. 3.1 |
| D3 | Win: first to push off **6** opponent marbles | Official rule |
| D4 | **Draw by threefold repetition** (same board and side to move, 3rd time) | The official rules have no draw rule; a defensive player can avoid losing forever. Repetition ends loops (Lemmens 2005 reports drawn games caused by move loops) |
| D5 | **Ply limit** (default 200 plies). At the limit: more captures wins, equal = draw | Makes experiments finite and comparable. Lemmens (2005) notes computer games last longer than human ones (~130 vs 87 moves) |
| D6 | No legal move: draw | Not covered by the rules (Lemmens 2005, Sec. 3.2); practically unreachable |
| D7 | Demo: fixed time per move (planned 2 s); experiments: shorter fixed time (stated per table) | With a clock the environment is semi-dynamic (Ch2); time-bounded search = iterative deepening (Ch6.3.2) |
| D8 | Experiment conditions: same start, colours alternate, fixed seeds, same time and ply limit; main metric W/D/L, 95 % Wilson interval for the score rate (win = 1, draw = 0.5) | Assignment 4 asks for "games actually played under the same conditions"; lessons from Assignment 3 (define ±, do not mix conditions) |
| D9 | Performance measure = **winning**. The evaluation function is the agent's internal utility, not the performance measure | Ch2.4.5: utility is the internalisation of the performance measure |
| D10 | Evaluation = weighted linear sum of five "mine - theirs" features (material, centre, cohesion, wedge, edge threat), see `apex/ai/eval.py` | Ch6.3.1; features from Lemmens (2005) and Ozcan & Hulagu (2004), threat from Lemmens' reported weakness; differences make it zero-sum symmetric, as negamax requires |
| D11 | Start weights centre 3, cohesion 2, wedge 6 (Lemmens 2005, Table 2, modus 1); threat 15 (ours); material 1000 | Material exceeds the largest possible positional swing (738), so a marble is never traded for position; the other weights are starting points, replaced by learned weights (E4) |
| D12 | Quiescence extends only ejecting moves (captures), at most 4 extra plies; terminal scores are +/-(1,000,000 - ply) | Captures are the "noisy" moves that swing the evaluation (Ch6.3.2); scoring by ply makes the agent prefer faster wins and slower losses |
| D13 | Alpha-beta lives in `apex/ai/alphabeta.py`; the two-ply AND-OR agent stays unchanged as a baseline | Keeps the teammate's tested code intact; the AND-OR agent is a fair intermediate opponent |
| D14 | Transposition table: an entry decides a node only if it was searched to exactly the same depth; values that depend on a repetition draw below the node are not stored | Found by experiments/verify_search.py: with "same or deeper" entries the full agent returned a different value than plain alpha-beta in 3 of 12 positions at depth 8 (deeper entries mix in another horizon). Exact depth: 0 mismatches, and identical node counts at depth 4 (no cost). The repetition rule depends on the path (graph-history interaction), so such values are path-dependent |
| D15 | `max_plies=None` = no move limit. Human games will use no limit (threefold repetition still applies); experiments keep 200 | Near a move limit the agent correctly sees "the side ahead wins" and may stall instead of finishing; in games against people that rule only exists for experiments |
| D16 | Evaluation feature "progress" = (pushed off)^2 - (lost)^2, weight 100 | A 1-for-1 trade brings the side ahead closer to six; without it a leading agent sees trades as neutral. Largest non-final trade gain 800 < one marble, so a net marble is never given away. Measured: small gain (8W 1D 1L vs 7W 2D 1L) |
| D17 | Evaluation on bitboards (11 x 11 padded grid, one shift per direction); GameState keeps one bitboard per colour | 4x faster evaluation with identical values (tested against the original version) |
| D18 | Principal variation search (exact) and late move reduction (quiet moves from the 4th on, depth >= 3, one ply shallower first, re-searched if better); both behind flags | Ch6.3.3 names late move reduction as forward pruning: deeper in the same time, not exact; checked with the tactics suite and matches; exactness tests switch it off |
| D19 | Keep the hand weights (Lemmens modus 1 + threat 15 + progress 100 + material 1000); "rim" stays at weight 0. Agent frozen | Learned weights predict the winner better (74% vs 64% on held-out games) but lose more games inside the search (results/learning_matches.json): a static predictor and a leaf evaluation for search are different jobs |
