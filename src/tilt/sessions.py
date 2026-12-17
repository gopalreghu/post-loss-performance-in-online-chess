"""Orders each player's games and adds features about the game before.

Times are game start times (the only time in the headers).
- max length of the previous game = 2 x base time + increment x plies (both clocks run out)
- same session: same speed, starts within that max length + 10 min
- after a break: same speed, 6 hours to 3 days later
- loss streak: losses in a row right before this game, within the session
"""

import calendar

import numpy as np
import pandas as pd

SESSION_SLACK = 10 * 60          # seconds of break allowed between games of one session
BREAK_MIN = 6 * 3600             # "slept on it"
BREAK_MAX = 3 * 24 * 3600
DATA_START = calendar.timegm((2015, 1, 1, 2, 0, 0))   # earlier sessions may have started in December
DATA_END = calendar.timegm((2015, 1, 31, 22, 0, 0))   # later games may have a follow-up in February


def max_duration(base, inc, plies):
    return 2 * base + inc * plies


def add_sequence_features(pg):
    d = pg.sort_values(["player", "ts", "game_id"], kind="mergesort").reset_index(drop=True)
    same_player = d["player"].eq(d["player"].shift(1))

    for col in ["ts", "score", "speed", "opponent", "residual", "base", "inc", "plies", "rating_change"]:
        d[f"prev_{col}"] = d[col].shift(1).where(same_player)
    for col in ["valid", "tournament"]:
        d[f"prev_{col}"] = d[col].shift(1, fill_value=False).astype(bool) & same_player

    d["gap"] = d["ts"] - d["prev_ts"]
    bound = max_duration(d["prev_base"], d["prev_inc"], d["prev_plies"])
    same_speed = d["speed"].eq(d["prev_speed"])
    d["same_session"] = same_player & same_speed & (d["gap"] <= bound + SESSION_SLACK)
    d["after_break"] = same_player & same_speed & d["gap"].between(BREAK_MIN, BREAK_MAX)
    d["rematch"] = d["same_session"] & d["opponent"].eq(d["prev_opponent"])

    # Sessions: a new one starts whenever the link to the previous game is broken.
    new_session = ~d["same_session"]
    d["session_id"] = new_session.cumsum()
    d["session_pos"] = d.groupby("session_id").cumcount() + 1
    first_ts = d.groupby("session_id")["ts"].transform("min")
    d["session_len"] = d.groupby("session_id")["ts"].transform("size")
    d["session_censored"] = (first_ts < DATA_START)

    # Loss and win streaks just before this game, counted inside the session.
    d["loss_streak_before"] = _streak_before(d, d["score"].eq(0.0))
    d["win_streak_before"] = _streak_before(d, d["score"].eq(1.0))

    # Form earlier in the session: mean residual of all session games before the previous one.
    r = d["residual"].fillna(0.0)
    has = d["residual"].notna().astype(float)
    cum_r = r.groupby(d["session_id"]).cumsum() - r            # sum over games before this one
    cum_n = has.groupby(d["session_id"]).cumsum() - has
    prev_r = d["prev_residual"].where(d["same_session"]).fillna(0.0)
    prev_n = d["prev_residual"].where(d["same_session"]).notna().astype(float)
    d["earlier_n"] = cum_n - prev_n
    d["earlier_form"] = (cum_r - prev_r) / d["earlier_n"].where(d["earlier_n"] > 0)

    # Did the player keep playing (any rated game) within the bound + 10 minutes?
    next_same_player = d["player"].eq(d["player"].shift(-1))
    next_gap = d["ts"].shift(-1) - d["ts"]
    own_bound = max_duration(d["base"], d["inc"], d["plies"])
    d["kept_playing"] = next_same_player & (next_gap <= own_bound + SESSION_SLACK)
    d["kept_playing_censored"] = d["ts"] > DATA_END
    return d


def _streak_before(d, hit):
    """For each row: how many games in a row, ending with the previous game of the same
    session, satisfied `hit`. Resets at every new session and at every miss."""
    session = d["session_id"].to_numpy()
    h = hit.to_numpy()
    out = np.zeros(len(d), dtype=np.int32)
    run = 0
    for i in range(1, len(d)):
        if session[i] != session[i - 1]:
            run = 0
        else:
            run = run + 1 if h[i - 1] else 0
        out[i] = run
    return pd.Series(out, index=d.index)
