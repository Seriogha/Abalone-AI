# Assignment 4 roadmap

DESIGN.md describes what is implemented now. This file describes the target of
Assignment 4: what the brief asks, which course chapter each part comes from,
which experiment supports each claim, and the questions we expect.
(It restores the chapter mapping, experiment plan and Q&A of the earlier design note.)

## 1. The final agent in one sentence

A utility-based agent (Ch2) whose performance measure is **winning**; it models
Abalone as a formal search problem (Ch3), treats every opponent reply as an AND
node (Ch4), and chooses moves with **negamax alpha-beta + iterative deepening +
transposition table + move ordering + quiescence** within a time limit (Ch6),
scoring leaf positions with a **weighted linear evaluation** (Ch6.3) whose weights
are finally **learned from self-play** (Ch19 logistic regression; Ch23 outcome
labels = direct utility estimation; Ch4.1 local search as comparison).

## 2. The brief, sentence by sentence

| # | Brief | What we deliver |
|---|---|---|
| R1 | 11 min incl. Q&A, ~10 min talk | Timed rehearsal, 9.5-10 min |
| R2 | Everything in one zip; only its content usable | Code, requirements, results, logs, slides, references; demo runs from the zip |
| R3 | Demo comes with a presentation | Slides + live demo |
| R4 | Open with the latest summary page | Layered summary page = slide 1 |
| R5 | Chapters 1-4 and 6 at work | eval.py, search.py, game model |
| R6 | Ch19/22/23 basics; literature review counts | docs/LITERATURE.md, one slide |
| R7 | Own model counts in favour | Learned evaluation weights (E4) |
| R8 | Progress since Assg3, games under the same conditions | E1 |
| R9 | What is lost when a part is switched off | E3 ablation |
| R10-11 | Game on stage, adversarial live demo | GUI, agent vs opponent |
| R12-14 | Moves considered, their worth, why chosen; user / developer mode | Developer panel fed by SearchInfo |
| R16 | Source or calculation behind every number | Every number: command + seed + file in results/ |

## 3. What we take from each chapter, and why

| Chapter | In the project | Why | Code |
|---|---|---|---|
| Ch1 | Acting rationally | We build a rational agent, not a human imitation | - |
| Ch2 | PEAS; fully observable, multi-agent competitive, deterministic (strategic), sequential, semi-dynamic with a clock, discrete, known; utility-based. **Performance measure = winning, evaluation = internal utility** | Environment type drives design; fixes the Assg1 mix-up of measure and utility | DECISIONS D9 |
| Ch3 | State, ACTIONS, RESULT, terminal test, abstraction; redundant paths; IDS | Search needs a correct formulation; 48% repeats at depth 3 justify the TT | core/ |
| Ch4 | Opponent reply = AND node; captures irreversible (36 layers); plateaus and local maxima; weight tuning = local search | The "complex world" side of the game; continues Assg3 | ai/search.py, learn/ |
| Ch6 | Minimax -> alpha-beta; ID + deadline; TT (Zobrist); ordering + killer; evaluation; quiescence (horizon effect); why not MCTS | The agent's decision core. Literature: alpha-beta beats MCTS in Abalone | ai/search.py, ai/eval.py |
| Ch19 | Weight learning as supervised learning: feature differences -> P(win), logistic regression, gradient descent, train/validation split by game, L2 | "Own model" (brief) | learn/fit.py |
| Ch22 | Literature: neural evaluation (AlphaGo/AlphaZero; Claussen 2022 tried AlphaZero on Abalone and lacked compute) | Sourced discussion is enough (brief) | LITERATURE.md |
| Ch23 | Self-play outcomes as labels = direct utility estimation; TD-Gammon; optional TD(0) | The RL side of learning | learn/selfplay.py |

## 4. Evaluation (implemented: apex/ai/eval.py)

| Feature | Rule basis | Literature | Start weight |
|---|---|---|---|
| material | 6 pushed off wins; captures are irreversible | Lemmens f5/f6 | 1000 (> max positional swing 738) |
| centre | only edge marbles can be pushed off | Lemmens f1; Ozcan & Hulagu | 3 (Lemmens modus 1) |
| cohesion | pushes need superiority in line; equal lines block | Lemmens f2; Ozcan & Hulagu | 2 (Lemmens modus 1) |
| wedge | a wedged marble splits the opponent's line | Lemmens f3 | 6 (Lemmens modus 1) |
| threat | ejection only at the edge by an in-line sumito | Lemmens: his agent saw edge danger too late | 15 (ours; ablation decides) |

Checks: zero-sum symmetric (negamax condition); the threat pattern agrees with the
move generator on 150 random positions (26 with an ejecting move); about 42,000
evaluations per second in Python. Known limit (Ch6.3.1): a linear sum assumes the
features contribute independently.

## 5. Experiments (every number in the talk comes from here)

| ID | Question | Method | State |
|---|---|---|---|
| E0 | Is the engine correct and how fast? | 44 moves; perft(1..3); make/unmake fuzz | Done: perft(3) = 98,912 / 51,436 distinct (= Assg3) |
| E1 | Progress since Assg3? | Apex vs Assg3 agent (rebuilt), same conditions; also Greedy, Random, AND-OR | Needs alpha-beta + Assg3 agent |
| E2 | Did Ch6's promise hold? | 30-50 fixed positions, d = 1..5: minimax / alpha-beta / +ordering / +TT node counts vs b^d and b^(d/2) | Needs alpha-beta |
| E3 | What is lost when a part is off? | config flags: -TT, -ordering, -killer, -quiescence, -each feature | Needs alpha-beta |
| E4 | Do learned weights help? | learned vs hand vs Assg3 weights | Needs learn/ |

Reporting (DECISIONS D8): W/D/L, 95% Wilson interval for the score rate; command,
seed and conditions under every table. Spot check so far: two-ply AND-OR beat
Greedy 6-0 (6 games, ~0.26 s per move); not yet a recorded experiment.

## 6. Questions we expect

- **Why alpha-beta and not MCTS?** Three independent Abalone studies (Chorus 2009,
  Papadopoulos et al. 2012, Hauff 2024) found alpha-beta stronger; b ~ 60 and long
  games weaken random playouts (Ch6.4 drawback: one critical move can be missed).
- **Does alpha-beta change the result?** No: same value as minimax (Ch6.2.3); tested.
- **Why does a TT help?** Our own count: 48% of 3-move sequences from the opening
  reach an already-seen position (98,912 sequences, 51,436 positions).
- **Why trust the evaluation?** Admissibility does not apply here (no A*). Trust comes
  from rule-based features found in the literature, the ablation (E3), and learned
  weights evaluated in held-out games (E4).
- **Performance measure vs evaluation?** Measure = winning (external); evaluation =
  the agent's internal estimate of it (Ch2.4.5). Assg1 mixed them; corrected.
- **How do you show progress since Assg3?** The new engine reproduces Assg3's
  perft numbers exactly, so both play the same game; the Assg3 agent is rebuilt
  with its exact score and both play under the same conditions.
- **Why do games not run forever?** Threefold repetition = draw; 200-ply limit
  (D4, D5). Lemmens also reports loop draws between programs.
- **Horizon effect?** Quiescence continues with pushes only (Ch6.3.2).
- **Where do the weights come from?** Start: Lemmens modus 1 (+ our threat weight);
  material = design rule with a computed bound; final: learned from self-play (E4).
- **Why no deep learning?** Claussen (2022) applied AlphaZero to Abalone and could
  not reproduce its strength for lack of compute; AlphaZero used thousands of TPUs.
- **What does +/- mean?** 95% Wilson interval for score rates; +/-1.96 SE for means.
- **Why Python?** Team speed and readability; tables, make/unmake and incremental
  hashing keep it fast enough; the depth reached is shown, not hidden.
