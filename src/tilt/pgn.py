"""Reads games from a Lichess monthly dump: header tags plus a ply count (moves are counted, not parsed)."""

import bz2
import gzip
import io
import re
import shutil
import subprocess
from pathlib import Path

_HEADER = re.compile(r'^\[(\w+)\s+"(.*)"\]\s*$')
_COMMENT = re.compile(r"\{[^}]*\}")


def open_text(path):
    path = Path(path)
    name = path.name.lower()
    if name.endswith(".zst"):
        try:
            import zstandard  # pip install zstandard
        except ImportError:
            zstd = shutil.which("zstd")
            if not zstd:
                raise SystemExit(
                    "Reading .zst needs the 'zstandard' package (pip install zstandard) "
                    "or the zstd command-line tool."
                )
            proc = subprocess.Popen([zstd, "-dc", str(path)], stdout=subprocess.PIPE)
            return io.TextIOWrapper(proc.stdout, encoding="utf-8", errors="replace")
        fh = open(path, "rb")
        # Lichess files have many zstd frames, read_across_frames=True is needed
        reader = zstandard.ZstdDecompressor().stream_reader(fh, read_size=1 << 20, read_across_frames=True)
        return io.TextIOWrapper(io.BufferedReader(reader, 1 << 20), encoding="utf-8", errors="replace")
    if name.endswith(".bz2"):
        return io.TextIOWrapper(bz2.open(path, "rb"), encoding="utf-8", errors="replace")
    if name.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def count_plies(movetext):
    """Number of half-moves in a PGN move text.

    Skips move numbers, results, NAGs and {comments}. SAN moves never start with a digit,
    so what's left is exactly the moves.
    """
    text = _COMMENT.sub(" ", movetext)
    n = 0
    for tok in text.split():
        c = tok[0]
        if c.isdigit() or c in "*$(":
            continue
        n += 1
    return n


def iter_games(stream, limit=None):
    """Yield one dict per game: every header tag, plus 'Plies' counted from the move text."""
    headers = None
    moves = []
    count = 0

    def finish():
        headers["Plies"] = count_plies(" ".join(moves))
        return headers

    for line in stream:
        if line.startswith("["):
            m = _HEADER.match(line)
            if not m:
                continue
            key, value = m.group(1), m.group(2)
            if key == "Event":
                if headers is not None:
                    yield finish()
                    count += 1
                    if limit is not None and count >= limit:
                        return
                headers, moves = {}, []
            if headers is not None:
                headers[key] = value
        elif headers is not None:
            s = line.strip()
            if s:
                moves.append(s)
    if headers is not None and (limit is None or count < limit):
        yield finish()
