"""Command line: python -m tilt --pgn <file> [--out reports] [--cache data/games.pkl] [--limit N]"""

import argparse
import json
from pathlib import Path

from .pipeline import run


def main():
    ap = argparse.ArgumentParser(description="Is tilt real? Lichess loss-streak study")
    ap.add_argument("--pgn", required=True, help=".pgn, .pgn.zst, .pgn.bz2 or .pgn.gz Lichess dump")
    ap.add_argument("--out", default="reports", help="folder for RESULTS.md, charts and tables")
    ap.add_argument("--cache", default="data/games.pkl", help="parsed-games cache (delete to re-parse)")
    ap.add_argument("--limit", type=int, default=None, help="only read the first N games (for a quick try)")
    a = ap.parse_args()
    s = run(Path(a.pgn), Path(a.out), Path(a.cache) if a.cache else None, a.limit)
    print(json.dumps({k: s[k] for k in ("games_read", "games_valid", "players", "effects",
                                        "seconds")}, indent=2, default=float))
    print(f"Report written to {Path(a.out) / 'RESULTS.md'}")


if __name__ == "__main__":
    main()
