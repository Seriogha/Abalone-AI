# Architecture (final)

| Package | Responsibility |
|---|---|
| `apex/core/` | Board geometry (axial coordinates, neighbour tables, bitboard layout), legal moves (in-line, broadside, sumito), GameState (make/unmake, Zobrist hash, bitboards, six captures, threefold repetition, optional ply limit) |
| `apex/ai/` | `alphabeta.py` final agent (frozen), `eval.py` evaluation, `agents.py` Random/Greedy and the SearchInfo record, `search.py` two-ply AND-OR baseline (`docs/search_design.md`) |
| `apex/learn/` | `selfplay.py` data, `fit.py` logistic regression |
| `apex/ui/` | `app.py` window, canvas scaling, scene changes; `scenes.py` all screens; `session.py` game logic without drawing (players, background worker process, reveal/step, undo, hint, stats, replay JSON); `board_view.py` board drawing and animations; `widgets.py` glass controls; `fx.py` easing, synthesized sounds, nacre background, frosted glass; `theme.py` colours, fonts, settings, English/Turkish strings |
| `experiments/` | Benchmarks, arena, baseline, tactics suite, verification (each writes to `results/`) |
| `tests/` | Rules, board, search (alpha-beta = minimax, TT, deadline, tactics), evaluation, UI logic, headless render of every screen |

Flow of one AI move in the app: Session asks the worker process (`session.think`) -> the agent returns
(move, SearchInfo) -> in the developer view the decision is revealed on the board (candidates, choice) ->
the move is applied, BoardView animates it, a sound plays when the marbles land -> the panel shows the
decision (timeline, candidates, evaluation breakdown, counters); every move is logged for the result card and
the replay. Rules and design decisions: `docs/DECISIONS.md`.
