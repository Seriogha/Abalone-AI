"""The final agent: negamax alpha-beta search (Ch6) on the evaluation of eval.py.

How one move is chosen (choose):
  1. Iterative deepening (Ch3 IDS, Ch6.3.2): search depth 1, 2, 3, ... and keep
     the best move of the deepest COMPLETED depth. When the time limit is hit,
     the unfinished depth is thrown away, so the deadline is always respected.
  2. Each depth is a negamax alpha-beta search. Negamax is minimax written for a
     zero-sum game: max(a, b) = -min(-a, -b), so one function serves both sides.
     Alpha-beta returns exactly the minimax value but skips branches that cannot
     change it (Ch6.2.3); tests/test_alphabeta.py checks the equality.
  3. Leaves are scored by eval.evaluate from the side to move. Terminal positions
     get +/- (WIN - ply): a quicker win scores higher, a slower loss scores higher.
  4. Quiescence (Ch6.3.2, horizon effect): at depth 0, if a marble can be pushed
     off, the search continues with ejecting moves only (bounded depth).
  5. Move ordering (Ch6.2.4): TT move, ejections, pushes, killer moves, then quiet
     moves toward the centre with larger groups first (Lemmens 2005, Sec. 5.1).
  5b. Principal variation search: after the first move, the others are tested with a
     null window ("better than the best so far?") and searched fully only if they are.
     Same value as alpha-beta, fewer positions.
  5c. Late move reduction (Ch6.3.3 forward pruning, "late move reduction"): from the
     4th move on, quiet moves (no push, not a killer) are first searched one ply
     shallower, at depth 3 and more; if one looks better than the best so far it is
     searched again at full depth. Reaches deeper in the same time, but the result is
     no longer the exact minimax value: checked by the tactics suite and by matches.
  6. Transposition table (Zobrist 1970; Ch6.2.4): stores value, bound type,
     depth and best move per position. The hash covers the board and side to
     move; the number of lost marbles follows from the board (14 - marbles left).
     Two rules keep the TT from changing the minimax value (verified by
     experiments/verify_search.py at depth 8):
       - an entry decides a node only if it was searched to exactly the same
         depth (a deeper entry would mix in a different horizon);
       - values that depend on a repetition draw below the node are not stored,
         because the repetition rule depends on the path (graph-history interaction).

Every enhancement is a flag in SearchConfig, so the ablation experiment (E3)
switches parts off without changing code. SearchInfo (agents.new_info) records
everything the developer mode shows.
"""

import time
from dataclasses import dataclass, field, replace

from apex.ai.agents import Agent, new_info
from apex.ai.eval import DEFAULT_WEIGHTS, evaluate, explain
from apex.core.board import CENTER_DIST
from apex.core.moves import INLINE, is_capture, is_push, to_str

WIN = 1_000_000
INF = 10 * WIN
EXACT, LOWER, UPPER = 0, 1, 2
MAX_DEPTH = 30


class SearchTimeout(Exception):
    pass


@dataclass
class SearchConfig:
    max_depth: int = None        # None = time mode (depth 1, 2, ... until the deadline)
    use_alphabeta: bool = True   # False = plain negamax-minimax (reference / ablation)
    use_tt: bool = True
    use_ordering: bool = True
    use_killers: bool = True
    use_quiescence: bool = True
    use_pvs: bool = True         # principal variation search: same value, fewer positions
    use_lmr: bool = True         # late move reduction (Ch6.3.3 forward pruning): deeper, not exact
    q_depth: int = 4             # max extra plies of ejecting moves
    weights: dict = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))


def _quiet_order_score(move):
    """Lemmens 2005, Sec. 5.1: larger groups first, moves toward the centre first."""
    if move.kind == INLINE:
        gain = CENTER_DIST[move.cells[-1]] - CENTER_DIST[move.dest]
    else:
        gain = sum(CENTER_DIST[c] for c in move.cells) - sum(CENTER_DIST[t] for t in move.dest)
    return 10 * len(move.cells) + gain


class AlphaBetaAgent(Agent):
    name = "alphabeta"

    def __init__(self, seed=None, config=None, **overrides):
        base = config or SearchConfig()
        self.config = replace(base, **overrides) if overrides else base

    # ------------------------------------------------------------ helpers
    def _terminal_score(self, winner, to_move, ply):
        if winner == 0:
            return 0
        return WIN - ply if winner == to_move else -(WIN - ply)

    def _order(self, moves, ply, tt_move):
        cfg = self.config
        if not cfg.use_ordering:
            if tt_move is not None and tt_move in moves:      # TT move first is part of the TT
                moves.remove(tt_move)
                moves.insert(0, tt_move)
            return moves
        killers = self.killers.get(ply, ()) if cfg.use_killers else ()

        def key(m):
            if m == tt_move:
                return 10_000_000
            if m.m:
                return (1_000_000 if m.after == -1 else 500_000) + 1000 * m.m
            if m in killers:
                return 100_000
            return _quiet_order_score(m)

        moves.sort(key=key, reverse=True)
        return moves

    def _tick(self):
        self.nodes += 1
        if self.deadline is not None and (self.nodes & 511) == 0 \
                and time.perf_counter() > self.deadline:
            raise SearchTimeout

    # ------------------------------------------------------------- search
    def _quiescence(self, state, alpha, beta, ply, qdepth):
        self._tick()
        self.qnodes += 1
        w = state.winner()
        if w is not None:
            return self._terminal_score(w, state.to_move, ply)
        stand = evaluate(state, state.to_move, self.config.weights)
        if qdepth == 0 or stand >= beta:
            return stand
        alpha = max(alpha, stand)
        noisy = [m for m in state.legal_moves() if is_capture(m)]
        noisy.sort(key=lambda m: m.m, reverse=True)
        for m in noisy:
            state.make(m)
            try:
                v = -self._quiescence(state, -beta, -alpha, ply + 1, qdepth - 1)
            finally:
                state.unmake()
            if v >= beta:
                return v
            alpha = max(alpha, v)
        return alpha

    def _negamax(self, state, depth, alpha, beta, ply):
        self._tick()
        self.pv[ply] = []
        w = state.winner()
        if w is not None:
            if w == 0 and state.seen.get(state.hash, 0) >= 3:
                self.rep_draws += 1            # path-dependent result (repetition rule)
            return self._terminal_score(w, state.to_move, ply)
        cfg = self.config
        rep_before = self.rep_draws
        alpha_orig = alpha
        tt_move = None
        if cfg.use_tt:
            entry = self.tt.get(state.hash)
            if entry is not None:
                e_depth, e_value, e_flag, e_move = entry
                tt_move = e_move
                # Only an entry searched to exactly this depth may decide the value.
                # Deeper entries (same position reached by a shorter path) would make
                # the result differ from fixed-depth minimax; measured cost of this
                # rule: none (identical node counts at depth 4). The entry's best move
                # is still used for move ordering whatever its depth.
                if e_depth == depth and ply > 0:
                    # mate scores are stored relative to the node: convert back
                    if e_value > WIN - 1000:
                        e_value -= ply
                    elif e_value < -(WIN - 1000):
                        e_value += ply
                    if e_flag == EXACT:
                        self.tt_hits += 1
                        return e_value
                    if e_flag == LOWER:
                        alpha = max(alpha, e_value)
                    else:
                        beta = min(beta, e_value)
                    if alpha >= beta:
                        self.tt_hits += 1
                        return e_value
        if depth == 0:
            if cfg.use_quiescence:
                return self._quiescence(state, alpha, beta, ply, cfg.q_depth)
            return evaluate(state, state.to_move, cfg.weights)
        moves = state.legal_moves()
        if not moves:
            return 0                                  # no legal move = draw (D6)
        self._order(moves, ply, tt_move)
        best, best_move = -INF, None
        killers = self.killers.get(ply, ()) if cfg.use_killers else ()
        null_window = cfg.use_alphabeta and cfg.use_pvs
        for idx, m in enumerate(moves):
            state.make(m)
            try:
                if idx == 0 or not null_window:
                    v = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1)
                else:
                    # PVS: is this move better than the best so far? Ask with a null window.
                    # LMR: late, quiet moves are asked one ply shallower first.
                    r = 1 if (cfg.use_lmr and depth >= 3 and idx >= 3 and not m.m
                              and m not in killers) else 0
                    v = -self._negamax(state, depth - 1 - r, -alpha - 1, -alpha, ply + 1)
                    if v > alpha and (r or v < beta):
                        v = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1)
            finally:
                state.unmake()
            if v > best:
                best, best_move = v, m
                self.pv[ply] = [m] + self.pv.get(ply + 1, [])
            if cfg.use_alphabeta:
                if v > alpha:
                    alpha = v
                if alpha >= beta:
                    self.cutoffs += 1
                    if cfg.use_killers and not m.m:
                        ks = self.killers.setdefault(ply, [])
                        if m not in ks:
                            ks.insert(0, m)
                            del ks[2:]
                    break
        # A value that depends on a repetition draw somewhere below depends on the
        # path to this node (graph-history interaction): do not store it.
        if cfg.use_tt and self.rep_draws == rep_before:
            flag = UPPER if best <= alpha_orig else LOWER if best >= beta else EXACT
            stored = best
            if stored > WIN - 1000:
                stored += ply
            elif stored < -(WIN - 1000):
                stored -= ply
            self.tt[state.hash] = (depth, stored, flag, best_move)
        return best

    def _root(self, state, depth, root_moves):
        """Search one depth at the root; returns [(move, score)] best first.

        Only the best move's score is exact; with alpha-beta the others are
        upper bounds ("at most this good"), which the developer panel shows as such.
        """
        alpha, beta = -INF, INF
        scored = []
        self.pv[0] = []
        for m in root_moves:
            state.make(m)
            try:
                v = -self._negamax(state, depth - 1, -beta, -alpha, 1)
            finally:
                state.unmake()
            scored.append((m, v))
            if v > alpha or not self.pv[0]:
                if v > alpha:
                    alpha = v
                self.pv[0] = [m] + self.pv.get(1, [])
            if not self.config.use_alphabeta:
                alpha = -INF                      # plain minimax: every root move exact
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def _reset(self, deadline):
        """Fresh search: empty tables and counters (one call per choose)."""
        self.tt, self.killers, self.pv = {}, {}, {}
        self.nodes = self.qnodes = self.cutoffs = self.tt_hits = self.rep_draws = 0
        self.deadline = deadline

    # ------------------------------------------------------------- public
    def choose(self, state, time_limit=1.0):
        cfg = self.config
        t0 = time.perf_counter()
        info = new_info(self.name)
        info.update(qnodes=0, score=None, root_exact=[], config={
            k: v for k, v in vars(cfg).items() if k != "weights"})
        if state.winner() is not None:
            return None, info
        root_moves = state.legal_moves()
        if not root_moves:
            return None, info
        fixed = cfg.max_depth is not None
        self._reset(None if fixed else t0 + time_limit)
        max_depth = cfg.max_depth if fixed else MAX_DEPTH
        if cfg.use_ordering:
            self._order(root_moves, 0, None)
        best_move, best_score, best_scored, best_pv = root_moves[0], None, [], [root_moves[0]]
        for depth in range(1, max_depth + 1):
            try:
                scored = self._root(state, depth, list(root_moves))
            except SearchTimeout:
                break
            best_move, best_score = scored[0]
            best_scored, best_pv = scored, list(self.pv.get(0, [best_move]))
            root_moves = [m for m, _ in scored]          # next depth: best moves first
            info["iterations"].append({
                "depth": depth, "best": to_str(best_move), "score": best_score,
                "nodes": self.nodes, "time": round(time.perf_counter() - t0, 3)})
            info["depth"] = depth
            if abs(best_score) > WIN - 1000:              # forced win/loss found
                break
        # expected line (PV) and the evaluation at its end, from our point of view
        me = state.to_move
        made = 0
        try:
            for m in best_pv:
                if state.winner() is not None or m not in state.legal_moves():
                    break
                state.make(m)
                made += 1
            breakdown = explain(state, me, cfg.weights)
            breakdown["terminal"] = state.winner()
        finally:
            for _ in range(made):
                state.unmake()
        info.update(
            nodes=self.nodes, qnodes=self.qnodes, cutoffs=self.cutoffs,
            tt_hits=self.tt_hits, time=time.perf_counter() - t0, score=best_score,
            root_moves=best_scored, pv=best_pv[:made] or [best_move],
            root_exact=[i == 0 or not cfg.use_alphabeta for i in range(len(best_scored))],
            eval_breakdown=breakdown)
        return best_move, info
