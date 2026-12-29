"""Turn a decision record into plain sentences: why this move, compared with what.

Input is the compact decision record of apex/ui/session.py (compact_info). For Apex
the "analysis" entries hold the exact value of its best candidates and the evaluation
at the end of each candidate's expected line, so two candidates can be compared feature
by feature: the features that differ most are the reasons. Other agents are explained
by how they choose (two-ply max-min, one-ply greedy, random).
"""

from apex.ai.alphabeta import WIN
from apex.ui.theme import T

MARBLE = 900          # a difference this large comes from marbles, not from position


def _join(parts):
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return T("and_join", a=", ".join(parts[:-1]), b=parts[-1])


def reasons(mine, other, limit=2):
    """Feature differences between two candidates, as (positive phrases, negative phrases, rows)."""
    fa, fb = mine.get("breakdown") or {}, other.get("breakdown") or {}
    rows = []
    for k in fa:
        d = fa[k]["points"] - fb.get(k, {"points": 0})["points"]
        if d:
            rows.append((k, d))
    rows.sort(key=lambda kv: -abs(kv[1]))
    pos = [T("why_" + k + "_pos") for k, d in rows if d > 0][:limit]
    neg = [T("why_" + k + "_neg") for k, d in rows if d < 0][:1]
    return pos, neg, rows[:3]


def explain(info, move_text, name, label=None, kind="apex"):
    """{'text': paragraph, 'rows': [(feature, points)], 'candidates': [(move, value, chosen)]}.

    label(m) turns a move into readable text; name is "Apex" or the agent's name, or
    the hint wording for the human ("This move")."""
    out = {"text": "", "rows": [], "candidates": []}
    if not info:
        return out
    if kind == "random":
        out["text"] = T("x_random", name=name, move=move_text)
        return out
    if kind in ("greedy", "and_or"):
        out["text"] = T("x_" + kind, name=name, move=move_text, n=info.get("nodes", 0))
        out["candidates"] = [(ml, sc, k == 0) for k, (ml, sc) in enumerate((info.get("root") or [])[:3])]
        return out
    x = "h_" if kind == "hint" else "x_"
    analysis = info.get("analysis") or []
    out["candidates"] = [(a["move"], a["value"], k == 0) for k, a in enumerate(analysis)]
    score = info.get("score")
    if score is not None and score > WIN - 1000:
        out["text"] = T(x + "forced_win", name=name, move=move_text, n=(WIN - score + 1) // 2)
        return out
    if score is not None and score < -(WIN - 1000):
        out["text"] = T(x + "forced_loss", name=name, move=move_text)
        return out
    if len(analysis) < 2:
        out["text"] = T(x + "only", name=name, move=move_text)
        return out
    mine, other = analysis[0], max(analysis[1:], key=lambda a: a["value"])
    gap = mine["value"] - other["value"]
    other_text = label(other["move"]) if label else str(other["move"])
    if gap < 0 and kind != "hint":
        out["text"] = T("x_lmr", name=name, move=move_text, other=other_text, gap=-gap)
        return out
    if gap <= 0:
        out["text"] = T(x + "tie", name=name, move=move_text)
        return out
    pos, neg, rows = reasons(mine, other)
    out["rows"] = rows
    text = T(x + "because", name=name, move=move_text, why=_join(pos)) if pos else \
        T(x + "plain", name=name, move=move_text)
    text += " " + T("x_gap", other=other_text, gap=gap)
    if neg:
        text += " " + T("x_but", why=neg[0])
    out["text"] = text
    return out
