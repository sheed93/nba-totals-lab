"""Compare two sets of errors. Games are drawn again as a whole: players of one game are not independent."""
from __future__ import annotations

import random


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def summarize(errors, samples=1000, names=("engine_mae", "season_average_mae")):
    """errors: {statistic: {game: [(error, reference error)]}} -> mean errors and 95 % interval of the gap."""
    rng, report = random.Random(1), {}
    for name, games in errors.items():
        blocks = [(sum(a - b for a, b in rows), len(rows)) for rows in games.values()]
        draws = sorted(sum(b[0] for b in pick) / sum(b[1] for b in pick)
                       for pick in (rng.choices(blocks, k=len(blocks)) for _ in range(samples)))
        rows = [row for block in games.values() for row in block]
        report[name] = {"rows": len(rows), "games": len(games), names[0]: round(mean(r[0] for r in rows), 3),
                        names[1]: round(mean(r[1] for r in rows), 3),
                        "difference_95": [round(draws[int(samples * 0.025)], 3), round(draws[int(samples * 0.975) - 1], 3)]}
    return report
