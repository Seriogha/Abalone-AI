"""Experiment E2: did Chapter 6's promise hold in our game?

Fixed-depth searches on the same fixed positions (sampled from seeded random
games), with the search parts switched on one by one:

    minimax          no pruning (reference)
    alphabeta        + alpha-beta pruning            (Ch6.2.3)
    +ordering        + move ordering and killer moves (Ch6.2.4)
    +tt              + transposition table           (Ch6.2.4)
    +pvs             + principal variation search    (exact)
    +lmr             + late move reduction           (Ch6.3.3 forward pruning, not exact)

Quiescence is off in all four so that every row searches the same tree.
For every position the value must be identical in all rows up to +pvs (they do
not change the minimax value); the script checks it. +lmr is forward pruning
and may change the value by design.
Theory for comparison: minimax ~ b^d nodes, alpha-beta with perfect ordering
~ b^(d/2) (Knuth & Moore 1975), with b = measured mean branching factor.

    python -m experiments.bench_search --positions 10 --depth 3 --seed 1
"""

import argparse
import json
import random
import statistics
import time

from apex.ai.alphabeta import AlphaBetaAgent
from apex.core.game import GameState

OFF = dict(use_pvs=False, use_lmr=False)
CONFIGS = [
    ("minimax", dict(OFF, use_alphabeta=False, use_tt=False, use_ordering=False, use_killers=False)),
    ("alphabeta", dict(OFF, use_tt=False, use_ordering=False, use_killers=False)),
    ("+ordering", dict(OFF, use_tt=False)),
    ("+tt", dict(OFF)),
    ("+pvs", dict(use_lmr=False)),
    ("+lmr", dict()),                  # forward pruning: not exact, excluded from the value check
]


def sample_positions(n, seed):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        g = GameState(max_plies=400)
        for _ in range(rng.randint(10, 60)):
            moves = g.legal_moves()
            if g.winner() is not None or not moves:
                break
            g.make(rng.choice(moves))
        if g.winner() is None and g.legal_moves():
            out.append(g.copy())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions", type=int, default=10)
    ap.add_argument("--depth", type=int, default=3, help="max depth for all configs")
    ap.add_argument("--minimax-depth", type=int, default=3, help="max depth for plain minimax (slow)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="results/e2_search.json")
    args = ap.parse_args()

    pos = sample_positions(args.positions, args.seed)
    b = statistics.mean(len(g.legal_moves()) for g in pos)
    rows, mismatches = [], 0
    for d in range(1, args.depth + 1):
        values = {}
        for name, flags in CONFIGS:
            if name == "minimax" and d > args.minimax_depth:
                continue
            nodes, secs = [], []
            for i, g in enumerate(pos):
                agent = AlphaBetaAgent(max_depth=d, use_quiescence=False, **flags)
                t0 = time.perf_counter()
                _, info = agent.choose(g)
                secs.append(time.perf_counter() - t0)
                nodes.append(info["nodes"])
                if name != "+lmr":
                    values.setdefault(i, set()).add(info["score"])
            row = {"depth": d, "config": name, "mean_nodes": round(statistics.mean(nodes)),
                   "mean_seconds": round(statistics.mean(secs), 3),
                   "theory_minimax_b^d": round(b ** d), "theory_best_ab_b^(d/2)": round(b ** (d / 2))}
            rows.append(row)
            print(row)
        mismatches += sum(1 for v in values.values() if len(v) > 1)
    summary = {"positions": args.positions, "seed": args.seed, "mean_branching": round(b, 1),
               "value_mismatches": mismatches, "rows": rows}
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}))
    with open(args.out, "w") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
