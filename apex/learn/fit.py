"""Learn the evaluation weights from self-play data (Ch19: logistic regression).

Model: P(side to move wins | position) = sigmoid(b + sum_i beta_i * x_i), where x_i
are the feature differences of apex/ai/eval.py. Training: batch gradient descent on
the log loss with L2 regularization (Ch19.4.3), features standardized on the training
set. The data are split BY GAME into training and validation sets: positions of one
game are strongly correlated, so a split by position would leak and look too good.

Compared on the validation set (log loss, accuracy):
  * constant model (the base rate),
  * material only,
  * the hand-set weights (Lemmens' modus 1 + ours): one scale factor fitted on eval(),
  * all features with learned weights.

The learned betas are turned into evaluation weights with material fixed at 1000
(eval weight_i = 1000 * (beta_i / std_i) / (beta_material / std_material)).

    python -m apex.learn.fit --data data/selfplay_d2.jsonl --out results/learned_weights.json
"""

import argparse
import json
import random

import numpy as np

from apex.ai.eval import DEFAULT_WEIGHTS, FEATURES


def load(path):
    rows = [json.loads(line) for line in open(path)]
    X = np.array([[r[f] for f in FEATURES] for r in rows], dtype=float)
    y = np.array([r["y"] for r in rows], dtype=float)
    games = np.array([r["game"] for r in rows])
    return X, y, games


def split_by_game(games, val_share, seed):
    ids = sorted(set(games.tolist()))
    random.Random(seed).shuffle(ids)
    val_ids = set(ids[: max(1, int(len(ids) * val_share))])
    val = np.array([g in val_ids for g in games])
    return ~val, val


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_logistic(X, y, l2=1e-3, lr=0.5, steps=3000):
    """Batch gradient descent on mean log loss + l2/2 * |beta|^2 (bias not regularized)."""
    n, k = X.shape
    beta, b = np.zeros(k), 0.0
    for _ in range(steps):
        p = sigmoid(X @ beta + b)
        grad_beta = X.T @ (p - y) / n + l2 * beta
        grad_b = float(np.mean(p - y))
        beta -= lr * grad_beta
        b -= lr * grad_b
    return beta, b


def metrics(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"log_loss": round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 4),
            "accuracy": round(float(np.mean((p >= 0.5) == (y == 1))), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/selfplay_d2.jsonl")
    ap.add_argument("--val-share", type=float, default=0.2)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="results/learned_weights.json")
    args = ap.parse_args()

    X, y, games = load(args.data)
    tr, va = split_by_game(games, args.val_share, args.seed)
    mu, sd = X[tr].mean(axis=0), X[tr].std(axis=0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    out = {"data": args.data, "positions": int(len(y)), "games": int(len(set(games.tolist()))),
           "train_positions": int(tr.sum()), "val_positions": int(va.sum()),
           "win_rate_side_to_move_train": round(float(y[tr].mean()), 4), "models": {}}

    base = np.full(va.sum(), y[tr].mean())
    out["models"]["constant"] = metrics(base, y[va])

    mi = FEATURES.index("material")
    bm, b0 = fit_logistic(Z[tr][:, [mi]], y[tr], args.l2)
    out["models"]["material_only"] = metrics(sigmoid(Z[va][:, [mi]] @ bm + b0), y[va])

    hand = X @ np.array([DEFAULT_WEIGHTS[f] for f in FEATURES], dtype=float)
    hs = hand.std() or 1.0
    bh, bh0 = fit_logistic((hand / hs)[tr][:, None], y[tr], args.l2)
    out["models"]["hand_weights"] = metrics(sigmoid((hand / hs)[va][:, None] @ bh + bh0), y[va])

    beta, b = fit_logistic(Z[tr], y[tr], args.l2)
    out["models"]["learned"] = metrics(sigmoid(Z[va] @ beta + b), y[va])

    raw = beta / sd                                   # weight per raw feature unit
    scale = 1000.0 / raw[mi]
    learned = {f: round(float(raw[i] * scale), 2) for i, f in enumerate(FEATURES)}
    out["learned_eval_weights"] = learned
    out["standardized_betas"] = {f: round(float(beta[i]), 4) for i, f in enumerate(FEATURES)}
    out["hand_eval_weights"] = dict(DEFAULT_WEIGHTS)
    print(json.dumps(out, indent=1))
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
