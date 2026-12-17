"""Tilt analyses. Everything uses residual = actual score - expected score (from the two
ratings), in percentage points, so 0 means the player scored what the ratings said.
"""

import numpy as np
import pandas as pd

from .stats import mean_cluster, ols_cluster

nan = float("nan")

RESULT_NAMES = {1.0: "win", 0.5: "draw", 0.0: "loss"}


def _pp(x):
    return 100.0 * x


def outcome_pairs(d):
    """Games that can be scored and whose previous game (same player) could be scored too."""
    cols = ["player", "residual", "prev_score", "same_session", "after_break", "rematch",
            "tournament", "speed",
            "loss_streak_before", "win_streak_before", "prev_rating_change", "session_pos",
            "earlier_n", "earlier_form"]
    return d.loc[d["valid"] & d["prev_valid"] & d["prev_score"].notna(), cols]


def tilt_table(pairs):
    """Mean residual of the next game by the previous result, same session vs after a break."""
    rows = []
    for gap_name, mask in [("same session", pairs["same_session"]), ("after a 6h+ break",
                                                                     pairs["after_break"])]:
        sub = pairs[mask]
        for res, name in RESULT_NAMES.items():
            s = sub[sub["prev_score"] == res]
            m, se, n = mean_cluster(_pp(s["residual"]), s["player"])
            rows.append({"next game": gap_name, "previous game": name, "mean_residual_pp": m,
                         "se": se, "games": n})
    return pd.DataFrame(rows)


def tilt_effects(pairs, pp_per_point=None):
    """Loss-vs-win gap in the next game, same session and after a break, and the difference."""
    sub = pairs[pairs["same_session"] | pairs["after_break"]]
    y = _pp(sub["residual"])
    loss = sub["prev_score"].eq(0.0).astype(float)
    draw = sub["prev_score"].eq(0.5).astype(float)
    brk = sub["after_break"].astype(float)
    X = pd.DataFrame({"const": 1.0, "loss": loss, "draw": draw, "break": brk,
                      "loss_x_break": loss * brk, "draw_x_break": draw * brk})
    f = ols_cluster(y, X, sub["player"])
    same, same_se = f.get("loss")
    inter, inter_se = f.get("loss_x_break")
    # after-break gap = loss + loss_x_break; its SE needs the covariance, so refit on that subset.
    b = sub[sub["after_break"]]
    if len(b) == 0 or not sub["same_session"].any():
        return {"same_session_loss_minus_win_pp": same if sub["same_session"].any() else nan,
                "same_session_se": same_se,
                "after_break_loss_minus_win_pp": nan, "after_break_se": nan, "tilt_that_fades_pp": nan,
                "tilt_that_fades_se": nan, "pairs_same_session": int(pairs["same_session"].sum()),
                "pairs_after_break": int(pairs["after_break"].sum()), "players": int(sub["player"].nunique()),
                "same_session_gap_in_rating_points": nan, "tilt_that_fades_in_rating_points": nan}
    fb = ols_cluster(_pp(b["residual"]), pd.DataFrame({"const": 1.0,
                                                       "loss": b["prev_score"].eq(0.0).astype(float),
                                                       "draw": b["prev_score"].eq(0.5).astype(float)}), b["player"])
    brk_gap, brk_se = fb.get("loss")
    out = {
        "same_session_loss_minus_win_pp": same, "same_session_se": same_se,
        "after_break_loss_minus_win_pp": brk_gap, "after_break_se": brk_se,
        "tilt_that_fades_pp": -inter, "tilt_that_fades_se": inter_se,
        "pairs_same_session": int(pairs["same_session"].sum()),
        "pairs_after_break": int(pairs["after_break"].sum()),
        "players": int(sub["player"].nunique()),
    }
    ok = bool(pp_per_point) and pp_per_point == pp_per_point          # too few games -> no conversion (nan)
    out["same_session_gap_in_rating_points"] = same / pp_per_point if ok else nan
    out["tilt_that_fades_in_rating_points"] = -inter / pp_per_point if ok else nan
    return out


def streak_table(pairs):
    """Next-game residual by the streak the player is on, inside a session."""
    s = pairs[pairs["same_session"]].copy()
    lk = s["loss_streak_before"].clip(upper=5).astype(int).astype(str).str.replace("5", "5+", regex=False)
    wk = s["win_streak_before"].clip(upper=5).astype(int).astype(str).str.replace("5", "5+", regex=False)
    s["state"] = np.select([s["prev_score"].eq(0.0), s["prev_score"].eq(1.0)], ["L" + lk, "W" + wk], "D")
    order = ["W5+", "W4", "W3", "W2", "W1", "D", "L1", "L2", "L3", "L4", "L5+"]
    rows = []
    for st in order:
        x = s[s["state"] == st]
        m, se, n = mean_cluster(_pp(x["residual"]), x["player"])
        rows.append({"streak_before": st, "mean_residual_pp": m, "se": se, "games": n})
    return pd.DataFrame(rows)


def rematch_table(pairs):
    """After a loss: immediate rematch against the same opponent vs a new opponent."""
    s = pairs[pairs["same_session"] & pairs["prev_score"].eq(0.0) & ~pairs["tournament"]]
    rows = []
    for name, mask in [("rematch, same opponent", s["rematch"]), ("new opponent", ~s["rematch"])]:
        x = s[mask]
        m, se, n = mean_cluster(_pp(x["residual"]), x["player"])
        rows.append({"game after a loss": name, "mean_residual_pp": m, "se": se, "games": n})
    return pd.DataFrame(rows)


def keep_playing_table(d):
    """Play-again rate after k losses in a row, last game lost vs won.
    Same history on both sides so heavy and casual players don't get mixed. No arena games or draws.
    """
    s = d[d["valid"] & ~d["tournament"] & ~d["kept_playing_censored"] & d["score"].isin([0.0, 1.0])].copy()
    s["prior"] = s["loss_streak_before"].clip(upper=3)
    rows = []
    for k, label in [(0, "no loss just before"), (1, "1 loss just before"), (2, "2 losses in a row before"),
                     (3, "3+ losses in a row before")]:
        x = s[s["prior"] == k]
        lose = x["score"].eq(0.0)
        m_l, se_l, n_l = mean_cluster(_pp(x.loc[lose, "kept_playing"].astype(float)), x.loc[lose, "player"])
        m_w, se_w, n_w = mean_cluster(_pp(x.loc[~lose, "kept_playing"].astype(float)), x.loc[~lose, "player"])
        f = ols_cluster(_pp(x["kept_playing"].astype(float)),
                        pd.DataFrame({"const": 1.0, "lost": lose.astype(float)}), x["player"])
        diff, dse = f.get("lost")
        rows.append({"history": label, "kept_playing_after_loss_pct": m_l, "kept_playing_after_win_pct": m_w,
                     "loss_minus_win_pts": diff, "se": dse, "games": n_l + n_w})
    return pd.DataFrame(rows)


POS_BUCKETS = [(1, 1, "1"), (2, 5, "2-5"), (6, 10, "6-10"), (11, 20, "11-20"), (21, 50, "21-50"),
               (51, 10**9, "51+")]


def warmup_table(d):
    """Residual by position in the session (casual games, sessions fully inside January).
    Only game 1 is really comparable, later games are self-selected.
    """
    s = d[d["valid"] & ~d["tournament"] & ~d["session_censored"]]
    rows = []
    for lo, hi, name in POS_BUCKETS:
        x = s[s["session_pos"].between(lo, hi)]
        m, se, n = mean_cluster(_pp(x["residual"]), x["player"])
        rows.append({"game number in session": name, "mean_residual_pp": m, "se": se, "games": n})
    return pd.DataFrame(rows)


def bad_day_check(pairs):
    """Bad-day control. Games 4+ of a session: loss-vs-win gap with and without controlling for
    how the player did in the earlier games of the session (everything before the previous game).
    """
    s = pairs[pairs["same_session"] & (pairs["session_pos"] >= 4) & pairs["earlier_n"].ge(2)]
    y = _pp(s["residual"])
    base = pd.DataFrame({"const": 1.0, "loss": s["prev_score"].eq(0.0).astype(float),
                         "draw": s["prev_score"].eq(0.5).astype(float)})
    f0 = ols_cluster(y, base, s["player"])
    ctrl = base.copy()
    ctrl["earlier_form_pp"] = _pp(s["earlier_form"])
    f1 = ols_cluster(y, ctrl, s["player"])
    rows = []
    for name, f in [("loss vs win, no control", f0),
                    ("loss vs win, controlling for earlier games today", f1)]:
        c, se = f.get("loss")
        rows.append({"model": name, "loss_minus_win_pp": c, "se": se, "games": int(len(s))})
    c, se = f1.get("earlier_form_pp")
    rows.append({"model": "(each 1 pt of earlier-session form carries over as)",
                 "loss_minus_win_pp": c, "se": se,
                 "games": int(len(s))})
    return pd.DataFrame(rows)


def robustness(pairs):
    def gap(sub):
        sub = sub[sub["same_session"]]
        f = ols_cluster(_pp(sub["residual"]), pd.DataFrame({
            "const": 1.0, "loss": sub["prev_score"].eq(0.0).astype(float),
            "draw": sub["prev_score"].eq(0.5).astype(float)}), sub["player"])
        c, se = f.get("loss")
        return c, se, int(len(sub))

    variants = [
        ("all same-session pairs", pairs),
        ("bullet only", pairs[pairs["speed"] == "Bullet"]),
        ("blitz only", pairs[pairs["speed"] == "Blitz"]),
        ("classical only", pairs[pairs["speed"] == "Classical"]),
        ("casual games only (no arenas)", pairs[~pairs["tournament"]]),
        ("arena tournaments only", pairs[pairs["tournament"]]),
        ("no rematches", pairs[~pairs["rematch"]]),
        ("established ratings (previous rating change within 25)",
         pairs[pairs["prev_rating_change"].abs() <= 25]),
    ]
    rows = []
    for name, sub in variants:
        c, se, n = gap(sub)
        rows.append({"sample": name, "loss_minus_win_pp": c, "se": se, "games": n})
    return pd.DataFrame(rows)


def fade_robustness(pairs, pp_per_point=None):
    variants = [
        ("all pairs", pairs),
        ("no rematches", pairs[~pairs["rematch"]]),
        ("casual games only (no arenas)", pairs[~pairs["tournament"]]),
        ("established ratings", pairs[pairs["prev_rating_change"].abs() <= 25]),
    ]
    rows = []
    for name, sub in variants:
        e = tilt_effects(sub, pp_per_point)
        rows.append({"sample": name, "same_session_gap_pp": e["same_session_loss_minus_win_pp"],
                     "after_break_gap_pp": e["after_break_loss_minus_win_pp"],
                     "tilt_that_fades_pp": e["tilt_that_fades_pp"], "se": e["tilt_that_fades_se"]})
    return pd.DataFrame(rows)
