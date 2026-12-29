# Two-ply AND-OR search

Implemented in `apex/ai/search.py` as `TwoPlyAndOrAgent`, inheriting the
existing greedy heuristic and seeded random tie-breaking. Its interface is
`choose(state, time_limit=1.0) -> (move, info)`.

## Mutable state and traversal

`GameState` in `apex/core/game.py` stores a 61-element board list, side to
move, loss counts, ply/max_plies, incremental Zobrist hash, repetition counts,
and undo history. Move generation comes exclusively from the engine.

Search traverses the same state with `make(move)` and `unmake()`. Each
successful make is paired with an unmake in `finally`, including both plies,
so evaluation failures also restore the caller's board, turn, counts, hash,
ply, repetition data, and existing undo history. No per-node board copies
are needed. The GUI makes one separate state copy for each worker request;
the search then uses make/unmake inside that copy.

## OR choice and AND replies

Let `me` be the side to move at the root. For each legal own move:

1. Make the own move and count the visited successor.
2. If already terminal, score that result immediately.
3. Otherwise generate every legal opponent reply; no replies means a draw.
4. Make each reply, evaluate from `me`'s perspective, and unmake it.
5. Take the minimum reply score, then unmake the own move.

Select the own move with the maximum minimum score. Own moves are OR choices;
opponent replies are AND branches whose worst outcome must be considered.
This is bounded two-ply max-min evaluation, not a complete contingent-plan
solver or a guarantee of winning. Terminal branches can stop before ply two.
There is no alpha-beta pruning, search transposition table, or quiescence.

## Evaluation and ending rules

The nonterminal score is exactly `GreedyAgent.score(state, me)`:

```text
100 * (lost[-me] - lost[me])
+ sum(4 - CENTER_DIST[i] for our marbles)
- sum(4 - CENTER_DIST[i] for opponent marbles)
```

Touching pairs are not included. The AND-OR agent checks terminal results
before this heuristic: root-player win = +infinity, loss = -infinity,
draw = 0. These overrides belong to AND-OR; the greedy baseline is unchanged.

`GameState.winner()` checks six lost marbles first, then threefold repetition,
then the ply limit (default 200). At the limit, more captures wins; a tie draws.
The AND-OR agent separately checks no legal moves as a draw, including at
the evaluation horizon, matching the arena and GUI policy. At a terminal or
no-move root it returns `None` with SearchInfo.

## Capture layers and cycles

The conceptual layer is `(state.lost[BLACK], state.lost[WHITE])`. Before a
six-capture loss, each count is 0..5, giving 36 possible layer pairs. A capture
increases one count; no legal forward move can return to the previous layer.
`unmake()` is a search operation, not an available reverse move in the game.

Layer membership does not imply a position is active: repetition, no moves,
or the ply limit can end a game while both loss counts remain below six.
Noncapture moves can cycle within a layer; repetition history therefore
matters to search. Layers are conceptual, not separate stored board objects.

The Zobrist hash encodes occupancy and side to move, not loss counts, ply,
or repetition history. It supports the engine's repetition bookkeeping.
A future search cache must account for these context-dependent results;
hash equality alone is not sufficient for reusing an evaluation.

## Statistics and limits

SearchInfo contains sorted root move scores, chosen move plus worst reply
(`pv`), elapsed seconds, visited successor count (`nodes`), and depth 2 for
a completed nonempty search. Cutoff/TT fields remain zero; the root is not
counted. At the standard opening there are 44 own moves and 1,936 replies:
1,980 visited successors. Actual branching varies; 3,650 is not a fixed limit.
Leaf no-move checks incur additional move-generation work without adding
visited successors to `nodes`.

The `time_limit` argument is compatible with the baseline interface but is
not enforced. Two plies can miss later threats or dead ends. Local search
for heuristic weights, deeper search, and learned evaluation remain future
work; see [PLAN.md](../PLAN.md).
