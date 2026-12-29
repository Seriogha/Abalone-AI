"""Arena: plays matches under identical, recorded conditions (experiments E1-E4).

Same conditions for every game in a match: standard start, same time per move,
same ply limit, colours alternate (half the games as Black, half as White),
seeds fixed and logged. Results are reported as W/D/L for agent A with a 95%
Wilson interval for the score rate (win = 1, draw = 0.5).

    python -m experiments.arena --a greedy --b random --games 20 --time 0.5
    python -m experiments.arena --a apex --b and_or --games 10 --time 0.5
    python -m experiments.arena --a apex --b apex-nott --games 20      (ablation)
    python -m experiments.arena --a apex:d3 --b greedy                 (fixed depth 3)

Agent names: random, greedy, and_or, apex, and the ablation variants
apex-noab (plain minimax), apex-nott, apex-noorder, apex-nokiller, apex-noqs.
A suffix ":dN" fixes the search depth instead of using the time limit.
"""

import argparse
import json
import math
import time

from apex.core.board import BLACK, WHITE
from apex.core.game import GameState
from apex.core.moves import to_str
from apex.ai.agents import RandomAgent, GreedyAgent
from apex.ai.search import TwoPlyAndOrAgent
from apex.ai.alphabeta import AlphaBetaAgent

AGENTS = {
    "random": RandomAgent,
    "greedy": GreedyAgent,
    "and_or": TwoPlyAndOrAgent,
}

# Alpha-beta and its ablation variants (experiment E3): one part switched off each.
APEX = {
    "apex": {},
    "apex-noab": dict(use_alphabeta=False),
    "apex-nott": dict(use_tt=False),
    "apex-noorder": dict(use_ordering=False, use_killers=False),
    "apex-nokiller": dict(use_killers=False),
    "apex-noqs": dict(use_quiescence=False),
}


def make_agent(spec, seed):
    name, _, depth = spec.partition(":")
    if name in APEX:
        flags = dict(APEX[name])
        if depth:
            flags["max_depth"] = int(depth.lstrip("d"))
        agent = AlphaBetaAgent(seed=seed, **flags)
        agent.name = spec
        return agent
    return AGENTS[name](seed=seed)


def play_game(black, white, time_limit=0.5, max_plies=200, log_moves=False):
    g = GameState(max_plies=max_plies)
    players = {BLACK: black, WHITE: white}
    moves_log = []
    while True:
        w = g.winner()
        if w is not None:
            break
        if not g.legal_moves():
            w = 0
            break
        mv, info = players[g.to_move].choose(g, time_limit)
        if log_moves:
            moves_log.append({"ply": g.ply, "move": to_str(mv), "depth": info["depth"],
                              "nodes": info["nodes"], "time": round(info["time"], 3)})
        g.make(mv)
    reason = ("six" if max(g.lost.values()) >= 6 else
              "repetition" if g.seen.get(g.hash, 0) >= 3 else
              "ply_limit" if g.ply >= max_plies else "no_moves")
    return {"winner": w, "plies": g.ply, "lost_black": g.lost[BLACK],
            "lost_white": g.lost[WHITE], "end": reason, "moves": moves_log}


def wilson(score, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = score / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(centre - half, 3), round(centre + half, 3))


def match(spec_a, spec_b, games=20, time_limit=0.5, max_plies=200, seed=1, out=None):
    w = d = l = 0
    records = []
    t0 = time.time()
    for k in range(games):
        a = make_agent(spec_a, seed + k)
        b = make_agent(spec_b, seed + 1000 + k)
        a_color = BLACK if k % 2 == 0 else WHITE
        res = play_game(a if a_color == BLACK else b, b if a_color == BLACK else a,
                        time_limit, max_plies)
        res.update(game=k, a_color="black" if a_color == BLACK else "white")
        records.append(res)
        if res["winner"] == 0:
            d += 1
        elif res["winner"] == a_color:
            w += 1
        else:
            l += 1
        print(f"game {k:3d}  A={res['a_color']:5s}  winner={res['winner']:+d}  "
              f"plies={res['plies']:3d}  lost B/W={res['lost_black']}/{res['lost_white']}  end={res['end']}")
    score = w + 0.5 * d
    summary = {"a": spec_a, "b": spec_b, "games": games, "time_per_move": time_limit,
               "max_plies": max_plies, "seed": seed, "W": w, "D": d, "L": l,
               "score_rate": round(score / games, 3), "wilson95": wilson(score, games),
               "minutes": round((time.time() - t0) / 60, 2)}
    print(json.dumps(summary))
    if out:
        with open(out, "w") as f:
            json.dump({"summary": summary, "games": records}, f, indent=1)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default="greedy")
    ap.add_argument("--b", default="random")
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--time", type=float, default=0.5)
    ap.add_argument("--max-plies", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    match(args.a, args.b, args.games, args.time, args.max_plies, args.seed, args.out)
