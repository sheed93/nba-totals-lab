"""Polymarket quotes on team points and player statistics, beside JUPITER's chances.

Only real two-sided quotes are kept: the price to buy "over" is the ask, the
price to buy "under" is one minus the bid. The middle of a wide spread cannot be
traded, so it is never used as a price. Research only: nothing is ever ordered.
"""
from __future__ import annotations

import csv
import json
import random
import re
import unicodedata
import urllib.parse
from collections import defaultdict
from datetime import timedelta
from statistics import median
from zoneinfo import ZoneInfo

from . import absences, odds, projection
from .facts import parse_time, team_code
from .scoring import mean
from .store import latest

API = "https://gamma-api.polymarket.com/markets/keyset?"
KINDS = {"team_totals": ("team", "points"), "points": ("player", "points"), "rebounds": ("player", "rebounds"),
         "assists": ("player", "assists"), "threes": ("player", "three_pointers_made"),
         "steals": ("player", "steals"), "blocks": ("player", "blocks")}
HORIZON = timedelta(hours=12)
MAX_SPREAD, MIN_CHANCE = 0.10, 0.05
FEE = 0.05                      # Taker fee per share: FEE x price x (1 - price), read on 30.12.2026.
MIN_EDGE = 0.05                 # Paper rule, fixed on 30.12.2026 before the first quote.
CHECKPOINTS = (200, 400)        # games with at least one paper position
MODEL = {"team": projection.MODEL_VERSION, "player": absences.MODEL_VERSION}
EASTERN = ZoneInfo("America/New_York")
KEY = ("game_id", "kind", "subject_id", "stat", "line")
COLUMNS = KEY + ("tipoff", "bid", "ask", "chance_2_0", "chance_3_0", "listed", "liquidity", "volume", "market_id")
NICKNAMES = {"nicolas claxton": "nic claxton", "alexandre sarr": "alex sarr"}


def plain_name(name):
    """Letters only, no accent, no suffix: 'Luka Dončić' and 'Trey Murphy III' match ESPN's spelling."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower().replace("-", " ")
    words = [w for w in re.sub(r"[^a-z ]", "", text).split() if w not in ("jr", "sr", "ii", "iii", "iv")]
    return NICKNAMES.get(" ".join(words), " ".join(words))


def fetch(download, kind, limit=30):
    """Every open market of one type. Fails rather than returning a truncated list."""
    markets, cursor = [], None
    for _ in range(limit):
        query = {"tag_id": 745, "sports_market_types": kind, "closed": "false", "limit": 100}
        if cursor:
            query["after_cursor"] = cursor
        page = json.loads(download(API + urllib.parse.urlencode(query)))
        markets += page["markets"]
        following = page.get("next_cursor")
        if not following or following in ("LTE=", cursor):
            return markets
        cursor = following
    raise ValueError(f"too many {kind} markets")


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def read(kind, markets, forecasts, now, horizon=HORIZON):
    """(quotes, summary) for the coming games. `forecasts`: ledger rows just computed."""
    group, stat = KINDS[kind]
    games, people, chances, listed = {}, defaultdict(dict), {}, {}
    for row in forecasts:
        tipoff = parse_time(row["tipoff"])
        if now < tipoff <= now + horizon:
            home, away = (row["team"], row["opponent"]) if row["is_home"] else (row["opponent"], row["team"])
            games[away, home, tipoff.astimezone(EASTERN).date().isoformat()] = row["game_id"], row["tipoff"]
        if row["kind"] == group:
            subject = row["game_id"], row["subject_id"]
            chances[(*subject, row["model_version"])], listed[subject] = row, row["listed"]
            if group == "player":
                name = plain_name(row["name"])
                same = people[row["game_id"]].setdefault(name, row["subject_id"])
                if same != row["subject_id"]:
                    people[row["game_id"]][name] = None  # Two players share the name: neither is used.
    quotes, spreads, seen, unknown = [], [], 0, set()
    for market in markets:
        found = re.match(r"nba-([a-z]+)-([a-z]+)-(\d{4}-\d{2}-\d{2})-", str(market.get("slug")))
        try:
            game = games.get((team_code(found[1]), team_code(found[2]), found[3])) if found else None
        except ValueError:
            game = None
        if not game:
            continue
        seen += 1
        bid, ask, line = (_number(market.get(name)) for name in ("bestBid", "bestAsk", "line"))
        first = json.loads(market.get("outcomes") or "[]")[:1]
        if None in (bid, ask, line) or not 0 < bid < ask < 1 or not market.get("acceptingOrders") \
                or [str(x).lower() for x in first] not in (["over"], ["yes"]):
            continue
        spreads.append(ask - bid)
        if ask - bid > MAX_SPREAD + 1e-9 or not MIN_CHANCE <= (bid + ask) / 2 <= 1 - MIN_CHANCE:
            continue
        if group == "team":
            code = re.search(r"-team-total-([a-z]+)-", market["slug"])
            subject = team_code(code[1]) if code else None
        else:
            name = str(market.get("question")).split(":")[0]
            subject = people[game[0]].get(plain_name(name))
            if not subject:
                unknown.add(name)
        rows = {version: chances.get((game[0], subject, version)) for version in odds.PLAYER}
        chance = {version: odds.over(group, stat, odds.value(row, stat), line, version) if row else None
                  for version, row in rows.items()}
        if chance[MODEL[group]] is None:
            continue
        shown = ["" if chance[v] is None else round(chance[v], 3) for v in (projection.MODEL_VERSION, absences.MODEL_VERSION)]
        quotes.append(dict(zip(COLUMNS, (game[0], group, subject, stat, line, game[1], bid, ask, *shown,
                                         listed[game[0], subject], round(_number(market.get("liquidityNum")) or 0),
                                         round(_number(market.get("volumeNum")) or 0), str(market["id"])))))
    return quotes, {"markets": seen, "two_sided": len(spreads), "kept": len(quotes),
                    "median_spread": round(median(spreads), 3) if spreads else None, "without_forecast": sorted(unknown)}


def load(folder):
    rows = []
    for file in sorted(folder.glob("quotes_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def record(folder, quotes, now):
    """Append the quotes whose price, chance or status changed. One file per day of games."""
    files = defaultdict(list)
    for quote in quotes:
        if parse_time(quote["tipoff"]) <= now:
            raise ValueError("a quote cannot be recorded after tip-off")
        day = parse_time(quote["tipoff"]).astimezone(EASTERN).date().isoformat()
        files[folder / f"quotes_{day}.csv"].append(quote)
    written, watched = 0, COLUMNS[COLUMNS.index("tipoff"):COLUMNS.index("liquidity")]
    for file, rows in files.items():
        last = {}
        if file.exists():
            with file.open(encoding="utf-8", newline="") as handle:
                last = {tuple(r[k] for k in KEY): tuple(r[k] for k in watched) for r in csv.DictReader(handle)}
        lines = [[row[k] for k in COLUMNS] + [now.isoformat()] for row in rows
                 if last.get(tuple(str(row[k]) for k in KEY)) != tuple(str(row[k]) for k in watched)]
        if lines:
            folder.mkdir(parents=True, exist_ok=True)
            fresh = not file.exists()
            with file.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                if fresh:
                    writer.writerow(COLUMNS + ("recorded_at",))
                writer.writerows(lines)
        written += len(lines)
    return written


def cost(price):
    """Price of one share, taker fee included."""
    return price + FEE * price * (1 - price)


def best_side(chance, bid, ask):
    """(edge, side, cost) of the better side at the real price."""
    over, under = cost(ask), cost(1 - bid)
    return max((chance - over, "over", over), (1 - chance - under, "under", under))


def positions(quotes):
    """Paper rule: the first time the edge reaches MIN_EDGE, one position per player or team and statistic.

    When several lines qualify at the same moment, the largest edge is kept. A
    player announced out or uncertain is left aside.
    """
    chosen = {}
    for row in sorted(quotes, key=lambda r: r["recorded_at"]):
        if row["listed"] or parse_time(row["recorded_at"]) >= parse_time(row["tipoff"]):
            continue
        key = tuple(row[k] for k in KEY[:4])
        chance = row["chance_2_0" if row["kind"] == "team" else "chance_3_0"]
        edge, side, price = best_side(float(chance), float(row["bid"]), float(row["ask"]))
        held = chosen.get(key)
        if edge >= MIN_EDGE and (not held or (held["recorded_at"] == row["recorded_at"] and edge > held["edge"])):
            chosen[key] = dict(row, edge=edge, side=side, cost=price)
    return list(chosen.values())


def _gain(rows, samples=1000):
    """Mean gain per one-dollar share; games are drawn again as a whole."""
    games, rng = defaultdict(list), random.Random(1)
    for row in rows:
        games[row["game_id"]].append(row["gain"])
    blocks = [(sum(g), len(g)) for _, g in sorted(games.items())]
    draws = sorted(sum(b[0] for b in pick) / sum(b[1] for b in pick)
                   for pick in (rng.choices(blocks, k=len(blocks)) for _ in range(samples)))
    return {"positions": len(rows), "games": len(blocks), "won": sum(r["won"] for r in rows),
            "announced_edge": round(mean(r["edge"] for r in rows), 4), "mean_gain": round(mean(r["gain"] for r in rows), 4),
            "gain_95": [round(draws[int(samples * 0.025)], 4), round(draws[int(samples * 0.975) - 1], 4)]}


def finished(quotes, players, teams):
    """(quote, result) for finished regular-season games; the result is None when the player did not play."""
    players, teams = latest("players", players), latest("teams", teams)
    tipoffs = {game: row["tipoff"] for (game, _), row in teams.items() if row["stage"] == "REGULAR"}
    pairs = []
    for row in quotes:
        game = row["game_id"]
        if game not in tipoffs or parse_time(row["recorded_at"]) >= parse_time(tipoffs[game]):
            continue
        if row["kind"] == "team":
            actual = teams[game, row["subject_id"]]["totals"][row["stat"]]
        else:
            fact = players.get((game, row["subject_id"]))
            actual = fact["stats"][row["stat"]] if fact and fact["status"] == "PLAYED" else None
        pairs.append((row, actual))
    return pairs


def chance_of(row):
    return float(row["chance_2_0" if row["kind"] == "team" else "chance_3_0"])


def middle(row):
    return (float(row["bid"]) + float(row["ask"])) / 2


def last_lines(pairs):
    """(quote, happened) for the last tight quote of each line; announced players are left out."""
    last = {}
    for row, actual in sorted(pairs, key=lambda pair: pair[0]["recorded_at"]):
        last[tuple(row[k] for k in KEY)] = row, actual
    return [(row, actual > float(row["line"])) for row, actual in last.values() if actual is not None and not row["listed"]]


def evaluation(quotes, players, teams):
    """Settle the paper positions, and compare the last tight quote with JUPITER's chance."""
    pairs = finished(quotes, players, teams)
    results = {tuple(row[k] for k in KEY): actual for row, actual in pairs}
    held, not_played = [], 0
    for row in positions([row for row, _ in pairs]):
        actual = results[tuple(row[k] for k in KEY)]
        if actual is None:
            not_played += 1
            continue
        won = (actual > float(row["line"])) == (row["side"] == "over")
        held.append(dict(row, won=won, gain=won - row["cost"]))
    order = sorted({(r["tipoff"], r["game_id"]) for r in held})
    checkpoints = {}
    for size in CHECKPOINTS:
        if len(order) < size:
            checkpoints[str(size)] = {"status": "WAITING", "games_left": size - len(order)}
        else:
            first = {game for _, game in order[:size]}
            low = _gain([r for r in held if r["game_id"] in first])["gain_95"][0]
            checkpoints[str(size)] = {"status": "SHOWN" if low > 0 else "NOT_SHOWN"}
    compared = defaultdict(list)
    for row, happened in last_lines(pairs):
        compared[f"{row['kind']}.{row['stat']}"].append((middle(row), chance_of(row), happened))
    return {"rule": {"min_edge": MIN_EDGE, "max_spread": MAX_SPREAD, "fee": FEE}, "checkpoints": checkpoints,
            "not_played": not_played, "all": _gain(held) if held else None,
            "by_statistic": {name: _gain(rows) for name in sorted({f"{r['kind']}.{r['stat']}" for r in held})
                             if (rows := [r for r in held if f"{r['kind']}.{r['stat']}" == name])},
            "last_quote": {name: {"lines": len(rows), "market_brier": odds.brier([(m, y) for m, _, y in rows]),
                                  "jupiter_brier": odds.brier([(c, y) for _, c, y in rows])}
                           for name, rows in sorted(compared.items())}}
