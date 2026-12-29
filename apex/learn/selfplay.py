"""Self-play data for learning the evaluation weights (Ch23 + Ch19).

Apex plays against itself. To see many different positions, each move is random
with probability `epsilon` (exploration, Ch23.3). Every `every` plies the
position's feature differences (side to move's point of view, apex/ai/eval.py)
are recorded. When the game ends, every recorded position is labelled 1 if the
side to move at that position won the game and 0 if it lost (draws are dropped).

Using the final outcome as the label of every earlier position is direct utility
estimation (Ch23.2): each game is a sample of the reward-to-go of the positions
it visited.

    python -m apex.learn.selfplay --games 300 --depth 1 --epsilon 0.15 --workers 4 \\
        --out data/selfplay_d1.jsonl
"""

import argparse
import json
import random
import time
from concurrent.futures import ProcessPoolExecutor

from apex.ai.alphabeta import AlphaBetaAgent
from apex.ai.eval import features
from apex.core.game import GameState


def play(args):
    game_id, depth, epsilon, every, max_plies, seed = args
    rng = random.Random(seed * 100_003 + game_id)
    agent = AlphaBetaAgent(max_depth=depth)
    g = GameState(max_plies=max_plies)
    records = []
    while g.winner() is None:
        moves = g.legal_moves()
        if not moves:
            break
        if g.ply >= 6 and g.ply % every == 0:
            records.append({"ply": g.ply, "to_move": g.to_move, "f": features(g, g.to_move)})
        if rng.random() < epsilon:
            g.make(rng.choice(moves))
        else:
            g.make(agent.choose(g)[0])
    w = g.winner() or 0                 # None (no legal move) counts as a draw
    rows = []
    if w != 0:
        for r in records:
            rows.append({"game": game_id, "ply": r["ply"], "y": 1 if r["to_move"] == w else 0, **r["f"]})
    return {"game": game_id, "winner": w, "end": g.end_reason() or "no_moves", "plies": g.ply,
            "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=300)
    ap.add_argument("--start", type=int, default=0, help="first game id (to add more games later)")
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--epsilon", type=float, default=0.15)
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--max-plies", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default="data/selfplay.jsonl")
    args = ap.parse_args()
    jobs = [(k, args.depth, args.epsilon, args.every, args.max_plies, args.seed)
            for k in range(args.start, args.start + args.games)]
    t0 = time.time()
    results = (ProcessPoolExecutor(args.workers).map(play, jobs) if args.workers > 1
               else map(play, jobs))
    n_rows = 0
    with open(args.out, "a") as f:
        for res in results:
            for row in res["rows"]:
                f.write(json.dumps(row) + "\n")
            n_rows += len(res["rows"])
            print(f"game {res['game']:4d} winner {res['winner']:+d} end {res['end']:10s} "
                  f"plies {res['plies']:3d} rows {len(res['rows'])}", flush=True)
    print(json.dumps({"games": args.games, "rows": n_rows, "minutes": round((time.time() - t0) / 60, 1)}))


if __name__ == "__main__":
    main()
