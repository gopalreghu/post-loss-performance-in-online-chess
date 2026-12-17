import io
from pathlib import Path

from tilt.pgn import count_plies, iter_games, open_text

FIXTURE = Path(__file__).parent / "fixtures" / "sample_2015-01.pgn"


def test_count_plies_basic():
    assert count_plies("1. e4 e5 2. Nf3 Nc6 3. Bb5 1-0") == 5
    assert count_plies("1. e4 { [%clk 0:03:00] } 1... e5 { [%clk 0:03:00] } 1/2-1/2") == 2
    assert count_plies("1. d4 Nf6 2. c4?! e6 $1 0-1") == 4
    assert count_plies("1. e4 *") == 1
    assert count_plies("") == 0


def test_iter_games_reads_every_game_with_headers_and_plies():
    with open_text(FIXTURE) as fh:
        games = list(iter_games(fh))
    assert len(games) == 405
    assert all("Event" in g and "Plies" in g for g in games)
    by_id = {g["Site"].rsplit("/", 1)[-1]: g for g in games}
    assert by_id["rrGvnmkP"]["Plies"] == 2          # the fixture keeps a shortened move text: "1. e4 e5 1-0"
    assert all(g["Plies"] >= 0 for g in games)


def test_iter_games_counts_last_game_and_limit():
    text = (
        '[Event "Rated Blitz game"]\n[White "a"]\n[Black "b"]\n\n1. e4 e5 1-0\n\n'
        '[Event "Rated Blitz game"]\n[White "b"]\n[Black "a"]\n\n1. d4 d5 2. c4 0-1\n'
    )
    games = list(iter_games(io.StringIO(text)))
    assert [g["Plies"] for g in games] == [2, 3]
    assert len(list(iter_games(io.StringIO(text), limit=1))) == 1
