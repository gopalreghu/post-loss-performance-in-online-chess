"""Session building, and the estimators on simulated players with and without tilt."""
import numpy as np
import pandas as pd

from tilt import analysis as A
from tilt.sessions import add_sequence_features


def frame(rows):
    cols = ["player", "opponent", "ts", "speed", "base", "inc", "plies", "score", "valid", "tournament",
            "rating_change", "game_id"]
    d = pd.DataFrame(rows, columns=cols)
    d["residual"] = d["score"] - 0.5
    return d


def test_session_split_streaks_rematch_and_keep_playing():
    # 3+0 blitz: bound = 2*180 + 0 = 360 s, plus 600 s slack = 960 s
    rows = [
        ["p", "x", 100_000, "Blitz", 180, 0, 40, 0.0, True, False, -8, "g1"],
        ["p", "x", 100_500, "Blitz", 180, 0, 40, 0.0, True, False, -8, "g2"],   # rematch, same session
        ["p", "y", 101_200, "Blitz", 180, 0, 40, 1.0, True, False, 8, "g3"],    # same session (700 s gap)
        ["p", "z", 103_000, "Blitz", 180, 0, 40, 1.0, True, False, 8, "g4"],    # new session (1800 s gap)
        ["p", "z", 103_100, "Bullet", 60, 0, 40, 1.0, True, False, 8, "g5"],    # speed change -> new session
        ["p", "q", 103_100 + 7 * 3600, "Bullet", 60, 0, 40, 0.0, True, False, -8, "g6"],  # after a break
    ]
    d = add_sequence_features(frame(rows))
    assert d["same_session"].tolist() == [False, True, True, False, False, False]
    assert d["after_break"].tolist() == [False, False, False, False, False, True]
    assert d["rematch"].tolist() == [False, True, False, False, False, False]
    assert d["session_pos"].tolist() == [1, 2, 3, 1, 1, 1]
    assert d["loss_streak_before"].tolist() == [0, 1, 2, 0, 0, 0]
    assert d["win_streak_before"].tolist() == [0, 0, 0, 0, 0, 0]
    assert d["kept_playing"].tolist() == [True, True, False, True, False, False]


def simulate(tilt_pp, players=1500, games=60, seed=1):
    """Players with fixed true strength = rating, so the expectation is exact.
    Inside a session, a game right after a loss is won with probability lowered by tilt_pp."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(players):
        t = 1_000_000 + p * 10_000_000
        prev = None
        for k in range(games):
            new_session = k % 10 == 0
            t += (8 * 3600) if new_session else 400
            exp = rng.uniform(0.3, 0.7)
            pw = exp - (tilt_pp / 100 if (prev == 0.0 and not new_session) else 0.0)
            score = 1.0 if rng.random() < pw else 0.0
            rows.append({"player": f"p{p}", "opponent": f"o{rng.integers(1_000_000)}", "ts": t,
                         "speed": "Blitz",
                         "base": 60, "inc": 0, "plies": 40, "score": score, "valid": True,
                         "tournament": False,
                         "rating_change": 5, "game_id": f"{p}-{k}", "residual": score - exp})
            prev = score
    return add_sequence_features(pd.DataFrame(rows))


def test_no_false_tilt_when_there_is_none():
    d = simulate(0.0)
    e = A.tilt_effects(A.outcome_pairs(d))
    assert abs(e["same_session_loss_minus_win_pp"]) < 3 * e["same_session_se"] + 0.3
    assert abs(e["tilt_that_fades_pp"]) < 3 * e["tilt_that_fades_se"] + 0.3


def test_recovers_planted_tilt():
    d = simulate(6.0)
    e = A.tilt_effects(A.outcome_pairs(d))
    assert -7.5 < e["same_session_loss_minus_win_pp"] < -4.5
    assert abs(e["after_break_loss_minus_win_pp"]) < 3 * e["after_break_se"] + 0.3
    assert e["tilt_that_fades_pp"] < -4.0
