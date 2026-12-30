#!/usr/bin/env python3
"""Research collector: resolved Polymarket NBA total lines of the season.

Writes data/market_history.json: every closed full-game total with its line and,
when the provider still serves it, the last Over price before tip-off.
"""
from __future__ import annotations
import json, re, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from quant_pipeline import get_json, parse_array

OUT = Path(__file__).resolve().parents[1] / "data" / "market_history.json"
SLUG = re.compile(r"^nba-([a-z]+)-([a-z]+)-(\d{4}-\d{2}-\d{2})-total-(\d+)(?:pt(\d))?$")
SEASON_START = "2026-10-01"


def parse_market(market):
    """Return the research row for a full-game total of this season, else None."""
    match = SLUG.match(str(market.get("slug") or ""))
    if not match or match.group(3) < SEASON_START:
        return None
    away, home, date, whole, decimal = match.groups()
    outcomes = [str(x).lower() for x in parse_array(market.get("outcomes")) or []]
    tokens = parse_array(market.get("clobTokenIds")) or []
    if "over" not in outcomes or len(tokens) != len(outcomes):
        return None
    return {"away": away.upper(), "home": home.upper(), "date": date,
            "line": float(f"{whole}.{decimal or 0}"), "slug": market["slug"],
            "volume": float(market.get("volumeNum") or market.get("volume") or 0),
            "start": market.get("gameStartTime"), "token": tokens[outcomes.index("over")]}


def pregame_price(points, start):
    """Last Over price from a bucket closed by tip-off (epoch seconds).

    On resolved markets the provider appends the on-chain payout (0 or 1) with
    resolution_seconds 0. It is the result of the game, never a pregame price.
    """
    before = [p for p in points if p.get("resolution_seconds") and p["timestamp"] + p["resolution_seconds"] <= start]
    return float(max(before, key=lambda p: p["timestamp"])["price"]) if before else None


def fetch_price(row):
    token = row.pop("token")
    row["over_price"] = None
    try:
        start = int(datetime.fromisoformat(str(row["start"]).replace(" ", "T").replace("Z", "+00:00")
                                           .replace("+00", "+00:00").replace("+00:00:00", "+00:00")).timestamp())
        url = "https://data-api.polymarket.com/v2/prices-history?" + urllib.parse.urlencode(
            {"token_id": token, "start": start - 86400, "end": start, "bucket_seconds": 600})
        row["over_price"] = pregame_price(get_json(url).get("data") or [], start)
    except Exception as error:  # A missing price must not discard the line.
        row["price_error"] = f"{type(error).__name__} {getattr(error, 'code', '')} " + (error.read()[:200].decode(errors="replace") if hasattr(error, "read") else "")
    return row


def main_candidates(rows, per_game=6):
    """Keep the busiest lines of each game: the pregame main line is among them."""
    games = {}
    for row in rows:
        games.setdefault((row["away"], row["home"], row["date"]), []).append(row)
    return [r for lines in games.values() for r in sorted(lines, key=lambda x: -x["volume"])[:per_game]]


def closed_totals():
    cursor, rows = None, {}
    for _ in range(600):
        params = {"tag_id": 745, "sports_market_types": "totals", "closed": "true", "limit": 100}
        if cursor:
            params["after_cursor"] = cursor
        page = get_json("https://gamma-api.polymarket.com/markets/keyset?" + urllib.parse.urlencode(params))
        for market in page["markets"]:
            row = parse_market(market)
            if row:
                rows[row["slug"]] = row
        following = page.get("next_cursor")
        if not following or following in ("LTE=", "null", cursor):
            return list(rows.values())
        cursor = following
    raise RuntimeError("Closed market scan did not finish; nothing published.")


if __name__ == "__main__":
    markets = main_candidates(closed_totals())
    probe = fetch_price(dict(markets[-1]))
    print("probe:", probe["line"], probe["over_price"], probe.get("price_error"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        markets = list(pool.map(fetch_price, markets))
    if not markets:
        raise RuntimeError("No closed totals found.")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "markets": markets},
                              separators=(",", ":")) + "\n")
    print(len(markets), "lines,", sum(m["over_price"] is not None for m in markets), "with a pregame price")
