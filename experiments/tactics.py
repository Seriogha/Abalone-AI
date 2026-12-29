"""Step 2: tactics suite. Positions whose correct answer is PROVEN, and a test of Apex on them.

Building the suite (--build):
  1. Sample middle-game positions from fast, varied games (greedy vs greedy with
     random moves mixed in, seeded).
  2. Referee: for EVERY legal move, search the reply tree to a fixed depth with
     quiescence, scoring only marbles (material) and game results. This judges a
     move only by what the rules make inevitable, independent of Apex's own
     evaluation weights.
  3. Keep positions where something is really at stake: the best move wins at least
     one marble more than the worst move, and fewer than a third of the moves are best.
  4. The answer is the set of moves with the referee's best value.
  Categories: "win" (forced win of the game), "gain" (best line wins material),
  "save" (best line loses nothing while other moves lose material),
  "limit" (every move loses material; pick the least bad).

Running the suite (--run): Apex chooses a move (fixed depth and/or seconds per move);
it passes a position when its move is in the answer set.

    python -m experiments.tactics --build --count 15 --seed 1
    python -m experiments.tactics --run --depth 3
    python -m experiments.tactics --run --seconds 1
"""

import argparse
import json
import random
import time

from apex.ai.agents import GreedyAgent
from apex.ai.alphabeta import AlphaBetaAgent, INF, WIN
from apex.core.board import BLACK, WHITE
from apex.core.game import GameState
from apex.core.moves import to_str

SUITE = "experiments/tactics_suite.json"
MATERIAL_ONLY = {"material": 1000, "progress": 0, "centre": 0, "cohesion": 0, "wedge": 0, "rim": 0, "threat": 0}


def referee_values(g, depth):
    """Exact value of every legal move: material-only negamax of the given depth
    (plus capture quiescence), from the side to move."""
    ref = AlphaBetaAgent(max_depth=depth, weights=MATERIAL_ONLY)
    ref._reset(None)
    values = []
    for m in g.legal_moves():
        g.make(m)
        try:
            v = -ref._negamax(g, depth - 1, -INF, INF, 1)
        finally:
            g.unmake()
        values.append((m, v))
    return values


def category(best, worst):
    if best > WIN - 1000:
        return "win"
    if best >= 1000:
        return "gain"
    if best == 0 and worst <= -1000:
        return "save"
    return "limit"


def sample_positions(seed):
    """Endless stream of varied middle-game positions."""
    rng = random.Random(seed)
    while True:
        g = GameState(max_plies=None)
        greedy = GreedyAgent(seed=rng.randrange(10 ** 6))
        target = rng.randint(20, 120)
        for _ in range(target):
            if g.winner() is not None or not g.legal_moves():
                break
            if rng.random() < 0.3:
                g.make(rng.choice(g.legal_moves()))
            else:
                g.make(greedy.choose(g)[0])
        if g.winner() is None and g.legal_moves():
            yield g


def encode(g):
    return {"board": g.board, "to_move": g.to_move,
            "lost": {"black": g.lost[BLACK], "white": g.lost[WHITE]}}


def decode(d):
    return GameState(d["board"], d["to_move"], {BLACK: d["lost"]["black"], WHITE: d["lost"]["white"]},
                     max_plies=None)


def build(count, seed, depth, out):
    suite, seen = [], 0
    for g in sample_positions(seed):
        seen += 1
        vals = referee_values(g, depth)
        best = max(v for _, v in vals)
        worst = min(v for _, v in vals)
        answers = [m for m, v in vals if v == best]
        if best - worst < 1000 or len(answers) * 3 >= len(vals):
            continue
        greedy_move = GreedyAgent(seed=0).choose(g)[0]
        suite.append({**encode(g), "category": category(best, worst), "referee_depth": depth,
                      "best_value": best, "worst_value": worst, "moves": len(vals),
                      "answers": [to_str(m) for m in answers],
                      "greedy_solves": to_str(greedy_move) in {to_str(m) for m in answers}})
        print(f"position {len(suite):2d}: {suite[-1]['category']:5s} answers {len(answers):2d}/{len(vals)} "
              f"best {best:+d} worst {worst:+d} greedy_solves={suite[-1]['greedy_solves']}", flush=True)
        with open(out, "w") as f:                    # saved after every position
            json.dump({"seed": seed, "referee_depth": depth, "sampled": seen, "positions": suite}, f, indent=1)
        if len(suite) == count:
            break


def run(suite_file, depth=None, seconds=None):
    data = json.load(open(suite_file))
    rows = []
    for i, p in enumerate(data["positions"]):
        g = decode(p)
        agent = AlphaBetaAgent(max_depth=depth) if depth else AlphaBetaAgent()
        t0 = time.perf_counter()
        move, info = agent.choose(g, seconds or 60.0)
        ok = to_str(move) in set(p["answers"])
        rows.append({"position": i, "category": p["category"], "solved": ok, "move": to_str(move),
                     "depth": info["depth"], "seconds": round(time.perf_counter() - t0, 2)})
        print(rows[-1], flush=True)
    solved = sum(r["solved"] for r in rows)
    summary = {"mode": f"depth {depth}" if depth else f"{seconds} s per move",
               "solved": solved, "positions": len(rows),
               "by_category": {c: f"{sum(r['solved'] for r in rows if r['category'] == c)}/"
                                  f"{sum(r['category'] == c for r in rows)}"
                               for c in sorted({r['category'] for r in rows})}}
    print(json.dumps(summary))
    return summary, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--count", type=int, default=15)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--referee-depth", type=int, default=4)
    ap.add_argument("--depth", type=int, default=None)
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--suite", default=SUITE)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.build:
        build(args.count, args.seed, args.referee_depth, args.suite)
    if args.run:
        summary, rows = run(args.suite, args.depth, args.seconds)
        if args.out:
            json.dump({"summary": summary, "rows": rows}, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()
