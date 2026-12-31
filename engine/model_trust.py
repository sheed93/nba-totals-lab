#!/usr/bin/env python3
"""How much of the model's disagreement with the market has been borne out?

Replays the production model on past games (only earlier games are visible),
compares it with the pregame market line and writes data/model_trust.json.
`trust` is the lower 95% bound of the fitted weight, so it stays at zero until
the model's gaps are demonstrably informative.
"""
from __future__ import annotations
import json, random, statistics
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import quant_pipeline as Q
import venus

DATA = Path(__file__).resolve().parents[1] / "data"
MIN_GAMES = 200
BUCKETS = (("0 à 3 pts", 0, 3), ("3 à 6 pts", 3, 6), ("6 pts et plus", 6, 999))


def eastern_day(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York")).date().isoformat()


def main_lines(markets):
    """One line per game: the one priced closest to even money before tip-off."""
    def key_of(market):
        return (Q.canonical_code(market["away"]), Q.canonical_code(market["home"]), market["date"])

    # A settled-looking price means the provider answered with an after-tip-off
    # quote: none of that game's prices can then be trusted to pick the line.
    leaked = {key_of(m) for m in markets if m.get("over_price") is not None and not 0.03 < m["over_price"] < 0.97}
    lines = {}
    for market in markets:
        price = market.get("over_price")
        if price is None or not 0.35 <= price <= 0.65:
            continue
        key = key_of(market)
        if key in leaked:
            continue
        if key not in lines or abs(price - 0.5) < abs(lines[key]["over_price"] - 0.5):
            lines[key] = market
    return lines


def replay(archive, lines, folder=None):
    """Return (projection - line, actual - line, projection, line, actual) per game.

    With `folder` (data/jupiter), VENUS 2.0 is replayed; who sat out is then read from the box score.
    """
    memory = venus.Replay(folder, Q.venus_season(archive)) if folder else None
    games = archive["games"]
    events = sorted((g["event"] for g in games.values()), key=lambda e: e["date"])
    original, Q.fetch_game = Q.fetch_game, lambda ev: (ev, games.get(str(ev["id"]), {}).get("stats", {}))
    rows, caches = [], {}
    try:
        for event in events:
            day = eastern_day(event["date"])
            market = lines.get((Q.canonical_code(event["awayCode"]), Q.canonical_code(event["homeCode"]), day))
            if not market:
                continue
            if day not in caches:
                prior = [e for e in events if eastern_day(e["date"]) < day]
                caches[day] = (Q.build_team_cache(prior, None), prior)
            cache, prior = caches[day]
            model = Q.project_form(event, cache["teams"], prior, cache.get("league_avg_total"))
            if not model.get("available"):
                continue
            if memory:
                model = Q.with_memory(model, memory.forecast(str(event["id"]), Q.canonical_code(event["homeCode"]), Q.canonical_code(event["awayCode"]), venus.day_of(event["date"])))
            actual, line = event["homeScore"] + event["awayScore"], market["line"]
            rows.append((model["projected_total"] - line, actual - line, model["projected_total"], line, actual))
    finally:
        Q.fetch_game = original
    return rows


def weight(rows):
    spread = sum(r[0] ** 2 for r in rows)
    return sum(r[0] * r[1] for r in rows) / spread if spread else 0.0


def summarize(rows, samples=3000):
    report = {"games": len(rows), "trust": 0.0, "model_version": Q.MODEL_VERSION}
    if not rows:
        return report
    rng = random.Random(1)
    boot = sorted(weight(rng.choices(rows, k=len(rows))) for _ in range(samples))
    low, high = boot[int(samples * 0.025)], boot[int(samples * 0.975) - 1]
    buckets = []
    for label, start, end in BUCKETS:
        decided = [r for r in rows if start <= abs(r[0]) < end and r[1] != 0]
        buckets.append({"label": label, "games": len(decided), "won": sum((r[0] > 0) == (r[1] > 0) for r in decided)})
    report.update(weight=round(weight(rows), 3), ci_low=round(low, 3), ci_high=round(high, 3),
                  line_mae=round(statistics.mean(abs(r[4] - r[3]) for r in rows), 2),
                  model_mae=round(statistics.mean(abs(r[4] - r[2]) for r in rows), 2),
                  buckets=buckets,
                  trust=round(min(1.0, max(0.0, low)), 3) if len(rows) >= MIN_GAMES else 0.0)
    return report


if __name__ == "__main__":
    lines = main_lines(json.loads((DATA / "market_history.json").read_text())["markets"])
    archive = json.loads((DATA / "game_history.json").read_text())
    report = summarize(replay(archive, lines, DATA / "jupiter"))
    report["generated_at"] = datetime.now(timezone.utc).isoformat()
    (DATA / "model_trust.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(report, ensure_ascii=False))
