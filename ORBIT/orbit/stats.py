"""Honest comparisons: whole games are drawn again, and the more ideas are tried the stricter the proof."""
from __future__ import annotations

import random


def gain(blocks, level=0.95, samples=2000):
    """`blocks`: {game: [error with the idea - error without]}. Mean and interval; below zero the idea helps."""
    cells = [(sum(v), len(v)) for v in blocks.values() if v]
    if len(cells) < 2:
        return None
    rng, lines = random.Random(1), sum(n for _, n in cells)
    draws = []
    for _ in range(samples):
        pick = rng.choices(cells, k=len(cells))
        draws.append(sum(a for a, _ in pick) / sum(n for _, n in pick))
    draws.sort()
    edge = max(0, int(samples * (1 - level) / 2))
    return {"mean": round(sum(a for a, _ in cells) / lines, 4), "low": round(draws[edge], 4), "high": round(draws[-1 - edge], 4), "games": len(cells), "lines": lines}


def wilson(won, size):
    """95 % interval of a share."""
    if not size:
        return None
    p, z = won / size, 1.96
    down, middle, half = 1 + z * z / size, p + z * z / 2 / size, z * (p * (1 - p) / size + z * z / 4 / size / size) ** 0.5
    return [round((middle - half) / down, 4), round((middle + half) / down, 4)]
