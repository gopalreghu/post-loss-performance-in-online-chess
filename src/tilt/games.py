"""Games table (one row per game and player) and the rating-based expected score."""

import calendar
import math

import numpy as np
import pandas as pd

SCORES = {"1-0": 1.0, "1/2-1/2": 0.5, "0-1": 0.0}
KEEP_TERMINATIONS = {"Normal", "Time forfeit"}   # drops Abandoned and Rules infraction
SPEEDS = ("Bullet", "Blitz", "Classical")         # Lichess's own labels in January 2015
MAX_ABS_DIFF = 400                                # bigger rating gaps are left out of the study


def _int(v):
    if v is None:
        return None
    v = str(v).strip()
    if v.startswith(("+", "-")) and v[1:].isdigit():
        return int(v)
    return int(v) if v.isdigit() else None


def _epoch(date, time):
    """'2015.01.03', '18:04:12' -> seconds since 1970 (UTC)."""
    try:
        y, mo, d = (int(x) for x in date.split("."))
        h, mi, s = (int(x) for x in time.split(":"))
        return calendar.timegm((y, mo, d, h, mi, s))
    except (AttributeError, ValueError):
        return None


def speed_of(event):
    for s in SPEEDS:
        if event and event.startswith(f"Rated {s}"):
            return s
    return None   # correspondence, casual or unknown


def parse_time_control(tc):
    if not tc or "+" not in tc:
        return None, None
    a, b = tc.split("+", 1)
    return (int(a), int(b)) if a.isdigit() and b.isdigit() else (None, None)


def game_row(h):
    """One game -> flat dict. 'valid' marks games that may be used as outcomes."""
    we, be = _int(h.get("WhiteElo")), _int(h.get("BlackElo"))
    base, inc = parse_time_control(h.get("TimeControl"))
    speed = speed_of(h.get("Event"))
    result = h.get("Result")
    valid = (
        result in SCORES
        and h.get("Termination") in KEEP_TERMINATIONS
        and we is not None and be is not None
        and speed is not None and base is not None
        and abs(we - be) <= MAX_ABS_DIFF
        and h.get("White") and h.get("Black") and h.get("White") != h.get("Black")
    )
    return {
        "game_id": (h.get("Site") or "").rsplit("/", 1)[-1],
        "white": h.get("White"),
        "black": h.get("Black"),
        "white_elo": we,
        "black_elo": be,
        "white_score": SCORES.get(result),
        "white_rating_change": _int(h.get("WhiteRatingDiff")),
        "black_rating_change": _int(h.get("BlackRatingDiff")),
        "ts": _epoch(h.get("UTCDate"), h.get("UTCTime")),
        "speed": speed,
        "base": base,
        "inc": inc,
        "tournament": "tournament" in (h.get("Event") or ""),
        "termination": h.get("Termination"),
        "plies": int(h.get("Plies", 0)),
        "valid": bool(valid),
    }


def games_frame(headers):
    """All rated, timed games with two named players and a start time.
    Invalid ones are kept (valid=False) so the previous-game links stay right.
    """
    cols = {}
    for h in headers:
        r = game_row(h)
        if r["speed"] is None or r["ts"] is None or not r["white"] or not r["black"]:
            continue
        for k, v in r.items():
            cols.setdefault(k, []).append(v)
    if not cols:
        return pd.DataFrame(columns=list(game_row({}).keys()))
    names = pd.Index(pd.unique(pd.Series(cols["white"] + cols["black"])))
    white = pd.Categorical(cols.pop("white"), categories=names)
    black = pd.Categorical(cols.pop("black"), categories=names)
    g = pd.DataFrame(cols)
    del cols
    g.insert(1, "white", white)
    g.insert(2, "black", black)
    g["ts"] = g["ts"].astype("int64")
    g["speed"] = g["speed"].astype("category")
    g["termination"] = g["termination"].astype("category")
    for c in ("white_elo", "black_elo", "white_rating_change", "black_rating_change", "base", "inc"):
        g[c] = pd.to_numeric(g[c], downcast="float") if g[c].isna().any() else g[c].astype("int32")
    return g


def player_games(g):
    """Two rows per game: one from White's side, one from Black's side."""
    common = ["game_id", "ts", "speed", "base", "inc", "tournament", "termination", "plies", "valid"]
    w = g[common].copy()
    w["player"], w["opponent"] = g["white"], g["black"]
    w["white"] = 1
    w["elo"], w["opp_elo"] = g["white_elo"], g["black_elo"]
    w["score"] = g["white_score"]
    w["rating_change"] = g["white_rating_change"]
    b = g[common].copy()
    b["player"], b["opponent"] = g["black"], g["white"]
    b["white"] = 0
    b["elo"], b["opp_elo"] = g["black_elo"], g["white_elo"]
    b["score"] = 1.0 - g["white_score"]
    b["rating_change"] = g["black_rating_change"]
    pg = pd.concat([w, b], ignore_index=True)
    if not isinstance(pg["player"].dtype, pd.CategoricalDtype):
        names = pd.Index(pd.unique(pd.concat([g["white"], g["black"]], ignore_index=True).astype(str)))
        pg["player"] = pd.Categorical(pg["player"].astype(str), categories=names)
        pg["opponent"] = pd.Categorical(pg["opponent"].astype(str), categories=names)
    pg["diff"] = pg["elo"].astype("float64") - pg["opp_elo"].astype("float64")
    return pg


# expected score
def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def fit_expectation(g):
    """Per speed: P(White scores) = sigmoid(a + b * (WhiteElo - BlackElo) / 400).
    Fractional logit fitted with Newton steps, draws = 0.5.
    """
    out = {}
    v = g[g["valid"]]
    for speed, d in v.groupby("speed", observed=True):
        x = ((d["white_elo"] - d["black_elo"]) / 400.0).to_numpy(float)
        y = d["white_score"].to_numpy(float)
        X = np.column_stack([np.ones_like(x), x])
        beta = np.array([0.0, math.log(10)])
        for _ in range(50):
            p = _sigmoid(X @ beta)
            grad = X.T @ (y - p)
            H = (X * (p * (1 - p))[:, None]).T @ X
            step = np.linalg.solve(H, grad)
            beta += step
            if np.max(np.abs(step)) < 1e-10:
                break
        out[speed] = (float(beta[0]), float(beta[1]))
    return out


def expected_score(pg, params):
    speed = pg["speed"].astype(str)
    a = speed.map({k: v[0] for k, v in params.items()}).to_numpy(float)
    b = speed.map({k: v[1] for k, v in params.items()}).to_numpy(float)
    diff = pg["diff"].to_numpy(float) / 400.0
    white = pg["white"].to_numpy(float)
    # White's expectation uses +a; Black's is one minus White's.
    p_white_side = _sigmoid(a + b * np.where(white == 1, diff, -diff))
    return np.where(white == 1, p_white_side, 1.0 - p_white_side)


def calibration_table(pg, bin_width=50):
    """Actual vs expected score by rating-difference bin (player's side, valid games)."""
    v = pg[pg["valid"]].copy()
    v["bin"] = (v["diff"] // bin_width) * bin_width
    t = v.groupby(["speed", "bin"], observed=True).agg(games=("score", "size"), actual=("score", "mean"),
                                         expected=("expected", "mean")).reset_index()
    return t[t["games"] >= 200]


def points_per_rating_point(params):
    """Slope of expected score (in percentage points) per rating point, at equal ratings."""
    out = {}
    for s, (a, b) in params.items():
        p = 1.0 / (1.0 + math.exp(-a))
        out[s] = 100.0 * b / 400.0 * p * (1 - p)
    return out
