# Post-Loss Performance in Online Chess: results

Data: Lichess rated games, January 2015 (1,491,779 games read, 1,388,009 usable,
39,700 players). "Expected" is what the two ratings predict, fitted on this month's games.
A residual of -1.0 means the player scored 1 percentage point less than the ratings predicted.
± values are 95% intervals, with standard errors clustered by player. Each game counts once for each of its two
players, so the "games" columns can add up to more than the number of games.

## 1. The game after a loss

| next game | previous game | mean_residual_pp | se | games |
|---|---|---|---|---|
| same session | win | +1.10 | 0.05 | 932,147 |
| same session | draw | +0.53 | 0.17 | 73,175 |
| same session | loss | -0.40 | 0.07 | 859,894 |
| after a 6h+ break | win | -0.66 | 0.16 | 83,643 |
| after a 6h+ break | draw | +1.10 | 0.54 | 7,449 |
| after a 6h+ break | loss | -0.14 | 0.14 | 100,704 |

- Same session: the game right after a loss scores -1.49 points
  (± 0.19) compared with the game right after a win. That is like playing
  about 13 rating points
  weaker
  (at 0.114 points of expected score per rating point, blitz).
- After a 6h+ break: the same comparison is +0.53
  (± 0.43). Ratings drop after a loss, so if nothing else changed the
  next game should go slightly better than the new rating predicts, and that's what happens after a break.
- The part that goes away with a break (same-session gap minus after-break gap):
  -2.02 (± 0.47), about
  18 rating points.

![tilt](tilt_after_loss.png)

### Bad-day check

| model | loss_minus_win_pp | se | games |
|---|---|---|---|
| loss vs win, no control | -1.26 | 0.13 | 1,111,979 |
| loss vs win, controlling for earlier games today | -1.21 | 0.13 | 1,111,979 |
| (each 1 pt of earlier-session form carries over as) | +0.02 | 0.00 | 1,111,979 |

Games 4+ of a session, controlling for how the player did in the earlier games of that session
(everything before the previous game). If the effect were only "having a bad day", that control
would absorb it. What's left is the best estimate of the effect of the loss itself, although the
earlier-games control is noisy so some bad-day effect may still be in there.

## 2. Streaks

| streak_before | mean_residual_pp | se | games |
|---|---|---|---|
| W5+ | +2.54 | 0.24 | 50,609 |
| W4 | +1.68 | 0.22 | 42,587 |
| W3 | +1.52 | 0.16 | 90,574 |
| W2 | +1.29 | 0.10 | 208,724 |
| W1 | +0.77 | 0.06 | 539,653 |
| D | +0.53 | 0.17 | 73,175 |
| L1 | -0.16 | 0.07 | 526,374 |
| L2 | -0.44 | 0.12 | 186,571 |
| L3 | -0.78 | 0.18 | 75,447 |
| L4 | -1.16 | 0.27 | 33,962 |
| L5+ | -2.11 | 0.60 | 37,540 |

Win streaks are followed by better-than-expected games and loss streaks by
worse ones. Part of this is within-day form (see the bad-day check), and none of it survives a 6h+ break.

![streaks](streaks.png)

## 3. Revenge rematches

| game after a loss | mean_residual_pp | se | games |
|---|---|---|---|
| rematch, same opponent | -0.90 | 0.10 | 398,024 |
| new opponent | +0.35 | 0.09 | 369,327 |

After a loss, an immediate rematch against the same opponent goes worse than a game against someone
new. Losing to someone is evidence they are stronger than their rating says, so part of this comes from the
opponent being underrated. The robustness table also drops rematches for this reason.

## 4. Playing again after a loss

| history | kept_playing_after_loss_pct | kept_playing_after_win_pct | loss_minus_win_pts | se | games |
|---|---|---|---|---|---|
| no loss just before | 70.3% | 75.1% | -4.77 | 0.20 | 1,614,992 |
| 1 loss just before | 74.7% | 80.8% | -6.12 | 0.22 | 459,638 |
| 2 losses in a row before | 78.7% | 83.4% | -4.66 | 0.27 | 161,694 |
| 3+ losses in a row before | 84.2% | 85.9% | -1.68 | 0.30 | 127,584 |

Each row compares players with the same history going into the game, where only the last result differs.
"Kept playing" = started another rated game within 10 minutes of the latest time this game could have
ended. Arena tournaments are left out (the site pairs those players automatically).

![keep playing](keep_playing.png)

## 5. Warm-up: the first game of a session

| game number in session | mean_residual_pp | se | games |
|---|---|---|---|
| 1 | -0.90 | 0.06 | 774,633 |
| 2-5 | +0.30 | 0.05 | 1,008,600 |
| 6-10 | +0.58 | 0.09 | 335,818 |
| 11-20 | +0.53 | 0.12 | 199,186 |
| 21-50 | +0.58 | 0.18 | 109,092 |
| 51+ | +0.88 | 0.28 | 31,379 |

The first game of a session scores -0.90 points (± 0.11)
against the ratings. Later positions aren't a fair comparison because they only include players who chose to
keep going, and players keep going more often after a win.

![warm-up](warmup.png)

## 6. Robustness

Same-session loss-vs-win gap:

| sample | loss_minus_win_pp | se | games |
|---|---|---|---|
| all same-session pairs | -1.49 | 0.09 | 1,865,216 |
| bullet only | -0.83 | 0.20 | 579,524 |
| blitz only | -1.40 | 0.13 | 803,640 |
| classical only | -2.45 | 0.14 | 482,052 |
| casual games only (no arenas) | -1.34 | 0.09 | 1,659,420 |
| arena tournaments only | -2.71 | 0.29 | 205,796 |
| no rematches | -1.18 | 0.11 | 1,031,071 |
| established ratings (previous rating change within 25) | -1.20 | 0.09 | 1,761,894 |

The part that disappears with a break:

| sample | same_session_gap_pp | after_break_gap_pp | tilt_that_fades_pp | se |
|---|---|---|---|---|
| all pairs | -1.49 | +0.53 | -2.02 | 0.24 |
| no rematches | -1.18 | +0.53 | -1.71 | 0.24 |
| casual games only (no arenas) | -1.34 | +0.54 | -1.89 | 0.24 |
| established ratings | -1.20 | +0.62 | -1.82 | 0.24 |

## Expectation model (fitted)

| speed | white_advantage_a | slope_b | pp_per_rating_point | games |
|---|---|---|---|---|
| Blitz | 0.0698 | 1.8271 | 0.1141 | 601,133 |
| Bullet | 0.0617 | 1.9253 | 0.1202 | 371,251 |
| Classical | 0.0655 | 1.7943 | 0.1120 | 415,625 |

Calibration (actual vs expected by 50-point rating-difference bin) is in `calibration.csv`. The
largest gap between actual and expected in any bin with 1,000+ games is
1.06 points.

## Limits

- The 2015 files record only start times, so "session" uses the longest a game could have lasted
  (both clocks run out) plus 10 minutes. Some "same session" games had a longer real break.
- Tilt and a bad day can't be fully separated with results alone. Section 1 shows how
  much of the effect survives a control for earlier games in the session.
- Times are UTC and players' time zones are unknown, so time of day is not studied.
- One month of games. New accounts' ratings are still settling, which is why the established-ratings
  check is shown.
