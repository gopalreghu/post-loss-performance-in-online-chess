import numpy as np
import pandas as pd

from tilt.games import (_epoch, expected_score, fit_expectation, game_row, games_frame, parse_time_control,
                        player_games, points_per_rating_point)


def header(**kw):
    h = {"Event": "Rated Blitz game", "Site": "https://lichess.org/abc", "White": "w", "Black": "b",
         "Result": "1-0", "UTCDate": "2015.01.02", "UTCTime": "10:00:00", "WhiteElo": "1500",
         "BlackElo": "1450", "WhiteRatingDiff": "+7", "BlackRatingDiff": "-7", "TimeControl": "300+0",
         "Termination": "Normal", "Plies": 40}
    h.update(kw)
    return h


def test_game_row_valid_and_fields():
    r = game_row(header())
    assert r["valid"] and r["speed"] == "Blitz" and r["white_score"] == 1.0
    assert r["white_rating_change"] == 7 and r["black_rating_change"] == -7
    assert r["ts"] == _epoch("2015.01.02", "10:00:00") == 1420192800


def test_game_row_exclusions():
    assert not game_row(header(Termination="Abandoned"))["valid"]
    assert not game_row(header(Result="*"))["valid"]
    assert not game_row(header(WhiteElo="2000", BlackElo="1500"))["valid"]   # gap over 400
    assert game_row(header(Event="Rated Correspondence game"))["speed"] is None
    assert parse_time_control("-") == (None, None)


def test_player_games_mirror_and_expected_sums_to_one():
    g = games_frame([header(), header(Site="https://lichess.org/x2", White="b", Black="w", Result="0-1",
                                      WhiteElo="1440", BlackElo="1510")])
    pg = player_games(g)
    assert len(pg) == 4
    params = {"Blitz": (0.07, 1.8)}
    pg["expected"] = expected_score(pg, params)
    per_game = pg.groupby("game_id")["expected"].sum()
    assert np.allclose(per_game, 1.0)
    # White with the higher rating is expected to score more than 0.5
    row = pg[(pg["game_id"] == "abc") & (pg["white"] == 1)].iloc[0]
    assert row["expected"] > 0.5
    assert set(pg["player"].astype(str)) == {"w", "b"}


def test_fit_expectation_recovers_known_parameters():
    rng = np.random.default_rng(0)
    n = 60000
    diff = rng.integers(-400, 401, n)
    a, b = 0.08, 1.9
    p = 1 / (1 + np.exp(-(a + b * diff / 400)))
    u = rng.random(n)
    score = np.where(u < p * 0.92, 1.0, np.where(u < p * 0.92 + 0.08, 0.5, 0.0))   # some draws
    g = pd.DataFrame({"white_elo": 1500 + diff, "black_elo": 1500, "white_score": score, "speed": "Blitz",
                      "valid": True})
    est = fit_expectation(g)["Blitz"]
    # draws shrink the curve a bit but the fit should still be close
    assert abs(est[0] - a) < 0.05
    assert abs(est[1] - b) < 0.2
    assert 0.10 < points_per_rating_point({"Blitz": est})["Blitz"] < 0.13
