"""End-to-end: PGN -> games table -> expectation model -> sequences -> analyses -> report."""

import time

import pandas as pd

from . import analysis as A
from .games import (calibration_table, expected_score, fit_expectation, games_frame,
                    player_games, points_per_rating_point)
from .pgn import iter_games, open_text
from .report import write_all
from .sessions import add_sequence_features


def load_games(pgn, cache=None, limit=None):
    if cache and cache.exists() and limit is None:
        return pd.read_pickle(cache)
    with open_text(pgn) as fh:
        g = games_frame(iter_games(fh, limit=limit))
    if cache and limit is None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        g.to_pickle(cache)
    return g


def build(g):
    params = fit_expectation(g)
    pg = player_games(g)
    pg["expected"] = expected_score(pg, params)
    pg["residual"] = (pg["score"] - pg["expected"]).where(pg["valid"])
    d = add_sequence_features(pg)   # sorted copy with sequence columns; pg itself is no longer needed
    del pg
    return params, d


def run(pgn, out, cache=None, limit=None):
    t0 = time.time()
    g = load_games(pgn, cache, limit)
    params, d = build(g)
    pg = d
    ppp = points_per_rating_point(params)
    pairs = A.outcome_pairs(d)

    cal = calibration_table(pg)
    big = cal[cal["games"] >= 1000]
    expectation = pd.DataFrame([{"speed": k, "white_advantage_a": a, "slope_b": b,
                                 "pp_per_rating_point": ppp[k],
                                 "games": int(g[g["valid"] & (g["speed"] == k)].shape[0])}
                                for k, (a, b) in sorted(params.items())])
    tables = {
        "tilt_table": A.tilt_table(pairs),
        "streaks": A.streak_table(pairs),
        "rematch": A.rematch_table(pairs),
        "keep_playing": A.keep_playing_table(d),
        "warmup": A.warmup_table(d),
        "bad_day_check": A.bad_day_check(pairs),
        "robustness": A.robustness(pairs),
        "fade_robustness": A.fade_robustness(pairs, ppp.get("Blitz")),
        "expectation": expectation,
        "calibration": cal,
    }
    summary = {
        "games_read": int(len(g)),
        "games_valid": int(g["valid"].sum()),
        "players": int(pg.loc[pg["valid"], "player"].nunique()),
        "expectation_params": {k: {"a": a, "b": b} for k, (a, b) in params.items()},
        "pp_per_rating_point": ppp,
        "effects": A.tilt_effects(pairs, ppp.get("Blitz")),
        "calibration_max_abs_gap_pp": float(100 * (big["actual"] - big["expected"]).abs().max()) if len(big) else float("nan"),
        "seconds": round(time.time() - t0, 1),
    }
    write_all(out, summary, tables)
    return summary
