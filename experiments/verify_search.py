"""Verification: do the search enhancements ever change the minimax value?

Plain alpha-beta (no TT, no ordering, no killers) returns the minimax value
(Ch6.2.3; tests/test_alphabeta.py checks that against plain minimax). This script
compares it with the full agent (TT + ordering + killers) on positions where
problems would show up first:

  * small positions (6 marbles, both sides one capture from losing), so the
    search can go DEEP (default depth 8) where transpositions of different
    lengths and in-search repetitions appear;
  * a game history that already contains a repetition (root seen twice), so
    the threefold-repetition rule can trigger inside the search.

Before the TT fix (entries of a different depth were allowed to decide a node)
this found 3 mismatches in 12 positions at depth 8. Quiescence is off so both
configurations search exactly the same tree.

    python -m experiments.verify_search --depth 8 --positions 12 --seed 2
"""

import argparse
import json
import random
import time

from apex.ai.alphabeta import AlphaBetaAgent
from apex.core.board import BLACK, WHITE, CENTER_DIST, N_CELLS
from apex.core.game import GameState


def _back(g, move):
    for r in g.legal_moves():
        if len(r.cells) == 1 and r.m == 0 and r.cells[0] == move.dest and r.dest == move.cells[0]:
            return r
    return None


def small_positions(n, seed):
    """6-marble positions whose history repeats the root once (root seen twice)."""
    rng = random.Random(seed)
    inner = [i for i in range(N_CELLS) if CENTER_DIST[i] <= 3]
    out = []
    while len(out) < n:
        cells = rng.sample(inner, 6)
        board = [0] * N_CELLS
        for c in cells[:3]:
            board[c] = BLACK
        for c in cells[3:]:
            board[c] = WHITE
        g = GameState(board, lost={BLACK: 5, WHITE: 5}, max_plies=400)
        singles = lambda: [m for m in g.legal_moves() if len(m.cells) == 1 and m.m == 0]
        a = rng.choice(singles())
        g.make(a)
        b = rng.choice(singles())
        g.make(b)
        ra = _back(g, a)
        if ra is None:
            continue
        g.make(ra)
        rb = _back(g, b)
        if rb is None:
            continue
        g.make(rb)
        if g.winner() is None and g.legal_moves():
            out.append(g)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=8)
    ap.add_argument("--positions", type=int, default=12)
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--out", default="results/verify_search.json")
    args = ap.parse_args()
    plain = dict(use_tt=False, use_ordering=False, use_killers=False, use_quiescence=False)
    full = dict(use_quiescence=False)
    rows, mismatches = [], 0
    t0 = time.time()
    for i, g in enumerate(small_positions(args.positions, args.seed)):
        a = AlphaBetaAgent(max_depth=args.depth, **plain).choose(g)[1]
        b = AlphaBetaAgent(max_depth=args.depth, **full).choose(g)[1]
        same = a["score"] == b["score"]
        mismatches += not same
        rows.append({"position": i, "plain_value": a["score"], "full_value": b["score"],
                     "plain_nodes": a["nodes"], "full_nodes": b["nodes"], "same": same})
        print(rows[-1], flush=True)
    summary = {"depth": args.depth, "positions": args.positions, "seed": args.seed,
               "mismatches": mismatches, "minutes": round((time.time() - t0) / 60, 1)}
    print(json.dumps(summary))
    with open(args.out, "w") as f:
        json.dump({"summary": summary, "rows": rows}, f, indent=1)


if __name__ == "__main__":
    main()
