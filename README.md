# Post-Loss Performance in Online Chess

Checks whether chess players do worse in the game right after a loss ("tilt"), using 1.49M rated games from the
Lichess open database (January 2015), 1.39M of them usable. Each result is compared with the expected score from the two players' ratings.

## Results

Actual minus expected score, in percentage points, with 95% CIs.

| comparison | result |
|---|---|
| next game in the same session, after a loss vs after a win | -1.49 (±0.19), about 13 rating points |
| same, but the next game is after a 6h+ break | +0.53 (±0.43) |
| difference between the two (tilt) | -2.02 (±0.47), about 18 rating points |
| controlling for earlier games in the session | -1.26 before, -1.21 after |
| after 5+ losses in a row | -2.11 (5+ wins in a row: +2.54) |
| rematch vs the person you just lost to | -0.90 (new opponent: +0.35) |
| plays again right away, last game lost vs won (same earlier history) | 70.3% vs 75.1% |
| same, players already on a 3+ loss streak | 84.2% vs 85.9% |
| first game of a session | -0.90 |

A loss carries over into the next game by about 13 rating points, and that's gone after a 6h+ break. Controlling for
earlier games in the session hardly changes it, so it's mostly the last game. Most players stop after a loss, but the
ones already on a 3+ loss streak play again almost as often after a loss as after a win.

![tilt](reports/tilt_after_loss.png)

More tables and robustness checks in [reports/RESULTS.md](reports/RESULTS.md).

## Method

- `src/tilt/pgn.py` - reads the .zst file in chunks, keeps the headers (players, ratings, result, start time, time
  control) and a move count
- `src/tilt/games.py` - logistic regression of score on rating difference for each speed, draws = 0.5. One rating
  point is worth 0.114 percentage points of expected score in blitz. Expected vs actual is within 1.1 points in every
  rating-difference bin with 1,000+ games
- `src/tilt/sessions.py` - the next game is in the same session if it's the same speed and starts before the longest
  the previous game could have lasted (2 x base + increment x moves) + 10 min. A break is 6h to 3 days
- `src/tilt/analysis.py` - loss vs win in the previous game, same session vs after a break. Ratings drop after losses,
  so a player who's just out of form would also look tilted. The after-break comparison is the control and only the
  difference counts as tilt. Also streaks, rematches, play-again rate, warm-up and a bad-day control
- `src/tilt/stats.py` - OLS with SEs clustered by player

On simulated players with no tilt the estimates come out around 0, and a planted 6-point tilt gets recovered. The
headline numbers also match a separate reimplementation that doesn't use the session code (-1.493 vs -1.494, +0.526
vs +0.526).

## Running

Python 3.10+

```powershell
cd post-loss-performance-in-online-chess
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q

# 405-game sample included in the repo, a few seconds
$env:PYTHONPATH="src"; python -m tilt --pgn tests/fixtures/sample_2015-01.pgn --out reports_sample --cache=

# full run: put the January 2015 file in data\ first (see data/README.md), ~2 min
$env:PYTHONPATH="src"; python -m tilt --pgn data/lichess_db_standard_rated_2015-01.pgn.zst --out reports
```

macOS/Linux: `source .venv/bin/activate` and `PYTHONPATH=src python -m tilt ...`. The first full run caches parsed
games to `data/games.pkl` and later runs take ~30s. Needs ~4 GB free RAM.

## Caveats

- 2015 games only have start times, so session length uses the longest a game could have lasted. Some "same session"
  games had a longer real gap.
- Results alone can't fully separate tilt from a bad day. The bad-day control only looks at a few earlier games.
- Losing to someone suggests they're underrated, which is part of why rematches go badly. The main result holds with
  rematches removed (-1.18).
- Times are UTC with no time zones, so no late-night analysis.

Games: [Lichess open database](https://database.lichess.org/) (CC0).
