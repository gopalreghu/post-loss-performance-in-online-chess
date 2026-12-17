"""Write the results: Markdown report, JSON summary, CSV tables and four charts."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def _style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=12)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED, labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color="#999999", linewidth=1)


def _f(x, d=2):
    return "n/a" if x is None or pd.isna(x) else f"{x:+.{d}f}"


def chart_tilt(tt, path):
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    groups = ["win", "draw", "loss"]
    for i, (gap, color) in enumerate([("same session", ORANGE), ("after a 6h+ break", BLUE)]):
        sub = tt[tt["next game"] == gap].set_index("previous game").loc[groups]
        xs = [g + (i - 0.5) * 0.36 for g in range(3)]
        ax.bar(xs, sub["mean_residual_pp"], width=0.32, color=color, label=f"next game: {gap}")
        ax.errorbar(xs, sub["mean_residual_pp"], yerr=1.96 * sub["se"], fmt="none", ecolor=TEXT,
                    elinewidth=1, capsize=3)
    ax.set_xticks(range(3), [f"after a {g}" for g in groups])
    _style(ax, "Next game vs. what the ratings predicted", "score above / below expected (pct points)")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_streak(st, path):
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    st = st[st["games"] > 0]
    colors = [BLUE if s.startswith("W") else (ORANGE if s.startswith("L") else "#999999") for s in st["streak_before"]]
    ax.bar(range(len(st)), st["mean_residual_pp"], width=0.6, color=colors)
    ax.errorbar(range(len(st)), st["mean_residual_pp"], yerr=1.96 * st["se"], fmt="none",
                ecolor=TEXT, elinewidth=1, capsize=3)
    ax.set_xticks(range(len(st)), st["streak_before"])
    ax.set_xlabel("streak going into the game (W = wins in a row, L = losses in a row, D = drew last game)", color=MUTED, fontsize=9)
    _style(ax, "Does a losing streak make the next game worse?", "score above / below expected (pct points)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_keep(kp, path):
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    kp = kp[kp["games"] > 0].reset_index(drop=True)
    ys = range(len(kp))
    for i, (col, color, label) in enumerate([("kept_playing_after_win_pct", BLUE, "this game was a win"),
                                              ("kept_playing_after_loss_pct", ORANGE,
                                               "this game was a loss")]):
        yy = [y + (i - 0.5) * 0.36 for y in ys]
        ax.barh(yy, kp[col], height=0.32, color=color, label=label)
        for y, v in zip(yy, kp[col]):
            ax.text(v + 0.8, y, f"{v:.0f}%", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(list(ys), kp["history"])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_title("Same history, different result: who starts another game right away?", loc="left",
                 fontsize=11, color=TEXT, pad=12)
    ax.set_xlabel("% who started another rated game within 10 minutes (casual games)", color=MUTED,
                  fontsize=9)
    ax.tick_params(colors=MUTED, labelsize=9)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_warmup(mt, path):
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    mt = mt[mt["games"] > 0]
    xs = range(len(mt))
    ax.plot(xs, mt["mean_residual_pp"], color=BLUE, linewidth=2, marker="o", markersize=6)
    ax.fill_between(xs, mt["mean_residual_pp"] - 1.96 * mt["se"], mt["mean_residual_pp"] + 1.96 * mt["se"],
                    color=BLUE, alpha=0.15, linewidth=0)
    ax.set_xticks(list(xs), mt["game number in session"])
    ax.set_xlabel("game number within a session (later games: only players who chose to keep going)",
                  color=MUTED, fontsize=9)
    _style(ax, "Warm-up: the first game of a session goes worst", "score above / below expected (pct points)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def write_all(out, s, tables):
    out.mkdir(parents=True, exist_ok=True)
    for name, t in tables.items():
        t.to_csv(out / f"{name}.csv", index=False)
    (out / "summary.json").write_text(json.dumps(s, indent=2, default=float))
    chart_tilt(tables["tilt_table"], out / "tilt_after_loss.png")
    chart_streak(tables["streaks"], out / "streaks.png")
    chart_keep(tables["keep_playing"], out / "keep_playing.png")
    chart_warmup(tables["warmup"], out / "warmup.png")
    (out / "RESULTS.md").write_text(markdown(s, tables))


def _md(t, fmt):
    cols = list(t.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in t.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(fmt[c](v) if c in fmt else (f"{v:,}" if isinstance(v, (int,)) else str(v)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _rp(v):
    """Rating-point size of an effect; 'n/a' when the sample is too small to convert."""
    return "n/a" if v is None or v != v else f"{abs(v):.0f}"


def markdown(s, t):
    e = s["effects"]
    pp = lambda v: _f(v)
    se = lambda v: f"{v:.2f}"
    n = lambda v: f"{int(v):,}"
    pct = lambda v: f"{v:.1f}%"
    bd = t["bad_day_check"]
    first = t["warmup"].iloc[0]
    return f"""# Post-Loss Performance in Online Chess: results

Data: Lichess rated games, January 2015 ({s['games_read']:,} games read, {s['games_valid']:,} usable,
{s['players']:,} players). "Expected" is what the two ratings predict, fitted on this month's games.
A residual of -1.0 means the player scored 1 percentage point less than the ratings predicted.
± values are 95% intervals, with standard errors clustered by player. Each game counts once for each of its two
players, so the "games" columns can add up to more than the number of games.

## 1. The game after a loss

{_md(t['tilt_table'], {'mean_residual_pp': pp, 'se': se, 'games': n})}

- Same session: the game right after a loss scores {_f(e['same_session_loss_minus_win_pp'])} points
  (± {1.96*e['same_session_se']:.2f}) compared with the game right after a win. That is like playing
  about {_rp(e['same_session_gap_in_rating_points'])} rating points
  {'weaker' if e['same_session_gap_in_rating_points'] < 0 else 'stronger'}
  (at {s['pp_per_rating_point']['Blitz']:.3f} points of expected score per rating point, blitz).
- After a 6h+ break: the same comparison is {_f(e['after_break_loss_minus_win_pp'])}
  (± {1.96*e['after_break_se']:.2f}). Ratings drop after a loss, so if nothing else changed the
  next game should go slightly better than the new rating predicts, and that's what happens after a break.
- The part that goes away with a break (same-session gap minus after-break gap):
  {_f(e['tilt_that_fades_pp'])} (± {1.96*e['tilt_that_fades_se']:.2f}), about
  {_rp(e['tilt_that_fades_in_rating_points'])} rating points.

![tilt](tilt_after_loss.png)

### Bad-day check

{_md(bd, {'loss_minus_win_pp': pp, 'se': se, 'games': n})}

Games 4+ of a session, controlling for how the player did in the earlier games of that session
(everything before the previous game). If the effect were only "having a bad day", that control
would absorb it. What's left is the best estimate of the effect of the loss itself, although the
earlier-games control is noisy so some bad-day effect may still be in there.

## 2. Streaks

{_md(t['streaks'], {'mean_residual_pp': pp, 'se': se, 'games': n})}

Win streaks are followed by better-than-expected games and loss streaks by
worse ones. Part of this is within-day form (see the bad-day check), and none of it survives a 6h+ break.

![streaks](streaks.png)

## 3. Revenge rematches

{_md(t['rematch'], {'mean_residual_pp': pp, 'se': se, 'games': n})}

After a loss, an immediate rematch against the same opponent goes worse than a game against someone
new. Losing to someone is evidence they are stronger than their rating says, so part of this comes from the
opponent being underrated. The robustness table also drops rematches for this reason.

## 4. Playing again after a loss

{_md(t['keep_playing'], {'kept_playing_after_loss_pct': pct, 'kept_playing_after_win_pct': pct,
                          'loss_minus_win_pts': pp, 'se': se, 'games': n})}

Each row compares players with the same history going into the game, where only the last result differs.
"Kept playing" = started another rated game within 10 minutes of the latest time this game could have
ended. Arena tournaments are left out (the site pairs those players automatically).

![keep playing](keep_playing.png)

## 5. Warm-up: the first game of a session

{_md(t['warmup'], {'mean_residual_pp': pp, 'se': se, 'games': n})}

The first game of a session scores {_f(first['mean_residual_pp'])} points (± {1.96*first['se']:.2f})
against the ratings. Later positions aren't a fair comparison because they only include players who chose to
keep going, and players keep going more often after a win.

![warm-up](warmup.png)

## 6. Robustness

Same-session loss-vs-win gap:

{_md(t['robustness'], {'loss_minus_win_pp': pp, 'se': se, 'games': n})}

The part that disappears with a break:

{_md(t['fade_robustness'], {'same_session_gap_pp': pp, 'after_break_gap_pp': pp, 'tilt_that_fades_pp': pp, 'se': se})}

## Expectation model (fitted)

{_md(t['expectation'], {'white_advantage_a': lambda v: f'{v:.4f}', 'slope_b': lambda v: f'{v:.4f}',
                        'pp_per_rating_point': lambda v: f'{v:.4f}', 'games': n})}

Calibration (actual vs expected by 50-point rating-difference bin) is in `calibration.csv`. The
largest gap between actual and expected in any bin with 1,000+ games is
{s['calibration_max_abs_gap_pp']:.2f} points.

## Limits

- The 2015 files record only start times, so "session" uses the longest a game could have lasted
  (both clocks run out) plus 10 minutes. Some "same session" games had a longer real break.
- Tilt and a bad day can't be fully separated with results alone. Section 1 shows how
  much of the effect survives a control for earlier games in the session.
- Times are UTC and players' time zones are unknown, so time of day is not studied.
- One month of games. New accounts' ratings are still settling, which is why the established-ratings
  check is shown.
"""
