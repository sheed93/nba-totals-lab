"""How far may JUPITER move away from the market price? Zero until it is proven.

Same rule as NEPTUNE: the weight that would have made JUPITER's gaps with the
market most useful, and only the lower end of its 95 % interval is trusted. The
last tight quote before tip-off is used, whole games are drawn again together.
"""
from __future__ import annotations

import random
from collections import defaultdict

from .markets import chance_of, finished, last_lines, middle

MIN_GAMES = 200


def _weight(rows):
    spread = sum((chance - price) ** 2 for price, chance, _ in rows)
    return sum((chance - price) * (happened - price) for price, chance, happened in rows) / spread if spread else 0.0


def _entry(rows, samples):
    games = defaultdict(list)
    for game, *row in rows:
        games[game].append(row)
    blocks, rng = [games[game] for game in sorted(games)], random.Random(1)
    entry = {"games": len(blocks), "lines": len(rows), "games_required": MIN_GAMES, "trust": 0.0, "status": "COLLECTING"}
    if len(blocks) < MIN_GAMES:
        return entry
    draws = sorted(_weight([row for block in rng.choices(blocks, k=len(blocks)) for row in block]) for _ in range(samples))
    low, high = draws[int(samples * 0.025)], draws[int(samples * 0.975) - 1]
    entry.update(weight=round(_weight([row for block in blocks for row in block]), 3), interval_95=[round(low, 3), round(high, 3)],
                 trust=round(min(1.0, max(0.0, low)), 3), status="PROVEN" if low > 0 else "NOT_PROVEN")
    return entry


def report(quotes, players, teams, samples=1000):
    groups = defaultdict(list)
    for row, happened in last_lines(finished(quotes, players, teams)):
        groups[f"{row['kind']}.{row['stat']}"].append((row["game_id"], middle(row), chance_of(row), happened))
    return {name: _entry(rows, samples) for name, rows in sorted(groups.items())}
