"""Move-generator benchmark (experiment E0: engine correctness and speed).

perft(d) = number of move sequences of length d from the start position.
It also counts distinct positions at depth d (transpositions, Ch3/Ch6).

    python -m experiments.bench_movegen --depth 3
"""

import argparse
import json
import time

from apex.core.game import GameState


def perft(g, depth, leaves):
    if depth == 0:
        leaves.add(g.hash)
        return 1
    total = 0
    for m in g.legal_moves():
        g.make(m)
        total += perft(g, depth - 1, leaves)
        g.unmake()
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=3)
    args = ap.parse_args()
    g = GameState()
    rows = []
    for d in range(1, args.depth + 1):
        leaves = set()
        t0 = time.perf_counter()
        n = perft(g, d, leaves)
        dt = time.perf_counter() - t0
        rows.append({"depth": d, "sequences": n, "distinct": len(leaves),
                     "repeat_share": round(1 - len(leaves) / n, 4),
                     "seconds": round(dt, 2), "nodes_per_s": round(n / dt)})
        print(rows[-1])
    with open("results/e0_perft.json", "w") as f:
        json.dump(rows, f, indent=2)


if __name__ == "__main__":
    main()
