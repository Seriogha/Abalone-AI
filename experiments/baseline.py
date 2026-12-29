"""Step 0: measure the agent before (and after) every change to its logic.

Two measurements, both reproducible from the command line:

  speed     On K fixed middle-game positions (seeded), give Apex T seconds and
            record the depth it completes, the positions searched, positions/s.
            (Time-based, so it depends on the machine: compare runs on one machine.)
  strength  Apex at a FIXED depth (machine independent, identical on every run)
            against each opponent, N games, colours alternating. Besides W/D/L it
            records HOW games end: wins by six captures vs. wins on the move limit
            ("finishing power"), game length and captures.

    python -m experiments.baseline --games 10 --depth 3 --positions 20 --workers 4 \\
        --out results/baseline_v1.json
"""

import argparse
import json
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

from apex.ai.alphabeta import AlphaBetaAgent
from apex.core.board import BLACK, WHITE
from apex.core.game import GameState
from experiments.arena import make_agent, play_game, wilson


def midgame_positions(n, seed):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        g = GameState(max_plies=400)
        for _ in range(rng.randint(20, 60)):
            moves = g.legal_moves()
            if g.winner() is not None or not moves:
                break
            g.make(rng.choice(moves))
        if g.winner() is None and g.legal_moves():
            out.append(g.copy())
    return out


def speed(positions, seconds):
    rows = []
    for g in positions:
        _, info = AlphaBetaAgent().choose(g, time_limit=seconds)
        rows.append({"depth": info["depth"], "nodes": info["nodes"],
                     "nps": round(info["nodes"] / max(info["time"], 1e-9))})
    depths = [r["depth"] for r in rows]
    return {"seconds_per_move": seconds, "positions": len(rows),
            "mean_depth": round(statistics.mean(depths), 2),
            "depth_counts": {d: depths.count(d) for d in sorted(set(depths))},
            "mean_positions_per_s": round(statistics.mean(r["nps"] for r in rows))}


def _one_game(args):
    k, apex_spec, opp_spec, seed, max_plies = args
    apex = make_agent(apex_spec, seed + k)
    opp = make_agent(opp_spec, seed + 1000 + k)
    apex_color = BLACK if k % 2 == 0 else WHITE
    t0 = time.perf_counter()
    res = play_game(apex if apex_color == BLACK else opp, opp if apex_color == BLACK else apex,
                    1.0, max_plies)
    own_lost = res["lost_black"] if apex_color == BLACK else res["lost_white"]
    opp_lost = res["lost_white"] if apex_color == BLACK else res["lost_black"]
    outcome = "D" if res["winner"] == 0 else ("W" if res["winner"] == apex_color else "L")
    return {"game": k, "apex_color": "black" if apex_color == BLACK else "white",
            "outcome": outcome, "end": res["end"], "plies": res["plies"],
            "captured": opp_lost, "lost": own_lost, "seconds": round(time.perf_counter() - t0, 1)}


def strength(apex_spec, opp_spec, games, seed, max_plies, workers):
    jobs = [(k, apex_spec, opp_spec, seed, max_plies) for k in range(games)]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            rows = list(ex.map(_one_game, jobs))
    else:
        rows = [_one_game(j) for j in jobs]
    w = sum(r["outcome"] == "W" for r in rows)
    d = sum(r["outcome"] == "D" for r in rows)
    l = sum(r["outcome"] == "L" for r in rows)
    by_six = sum(r["outcome"] == "W" and r["end"] == "six" for r in rows)
    for r in rows:
        print(f"  {opp_spec:7s} game {r['game']:2d} apex={r['apex_color']:5s} {r['outcome']} "
              f"end={r['end']:9s} plies={r['plies']:3d} captured={r['captured']} lost={r['lost']}")
    return {"apex": apex_spec, "opponent": opp_spec, "games": games, "W": w, "D": d, "L": l,
            "score_rate": round((w + 0.5 * d) / games, 3), "wilson95": wilson(w + 0.5 * d, games),
            "wins_by_six": by_six, "wins_by_six_share_of_wins": round(by_six / w, 3) if w else None,
            "mean_plies": round(statistics.mean(r["plies"] for r in rows), 1),
            "mean_captured": round(statistics.mean(r["captured"] for r in rows), 2),
            "mean_lost": round(statistics.mean(r["lost"] for r in rows), 2),
            "games_detail": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=10, help="games per opponent")
    ap.add_argument("--depth", type=int, default=3, help="fixed Apex depth for the strength test")
    ap.add_argument("--opponents", default="and_or,greedy")
    ap.add_argument("--positions", type=int, default=20, help="positions for the speed test")
    ap.add_argument("--seconds", type=float, default=1.0, help="time per move in the speed test")
    ap.add_argument("--max-plies", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--skip-speed", action="store_true")
    ap.add_argument("--out", default="results/baseline.json")
    args = ap.parse_args()

    report = {"settings": vars(args)}
    if not args.skip_speed:
        report["speed"] = speed(midgame_positions(args.positions, args.seed), args.seconds)
        print("speed:", json.dumps(report["speed"]))
    report["strength"] = []
    for opp in args.opponents.split(","):
        s = strength(f"apex:d{args.depth}", opp, args.games, args.seed, args.max_plies, args.workers)
        report["strength"].append(s)
        print("strength:", json.dumps({k: v for k, v in s.items() if k != "games_detail"}))
    with open(args.out, "w") as f:
        json.dump(report, f, indent=1)


if __name__ == "__main__":
    main()
