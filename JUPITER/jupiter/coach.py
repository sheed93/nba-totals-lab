"""COACH: which gaps between the market and our engines are worth a look tonight?

It listens to every voice (market, JUPITER with and without LUNA, NEPTUNE), then
applies experience: how much of a gap of this kind has come true so far. Its own
chance moves away from the market by that share only, and a pick needs a positive
margin at the price really payable, fees included.

Read only for the other engines. Paper only: nothing is ordered, no stake is given.
Every line is written before the game, once, and never modified.
"""
from __future__ import annotations

import csv
import json
import random
import re
import urllib.parse
from collections import Counter, defaultdict
from datetime import timedelta

from . import absences, markets, odds, projection, teams
from .facts import parse_time, team_code
from .markets import EASTERN
from .store import latest

VERSION = "coach-1.0"
# Share of a gap that came true on 85,812 archived prices of 2026-27 (see README). Those prices were
# often not tradable, so this is only a starting point: PATIENCE says how fast live results replace it.
PRIOR = {("props", "over"): 0.65, ("props", "under"): 0.0, ("defense", "over"): 0.65, ("defense", "under"): 0.40,
         ("team", "over"): 0.0, ("team", "under"): 0.0, ("total", "over"): 0.0, ("total", "under"): 0.0,
         ("winner", "over"): 0.0, ("winner", "under"): 0.0, ("spread", "over"): 0.0, ("spread", "under"): 0.0}
PATIENCE = 1.5                  # worth about 300 lines with a 7-point gap
MAX_GAP = 0.15                  # beyond it, a tight market more likely knows something we do not
PRICE_RANGE = (0.12, 0.88)      # middle of the quote
MAX_CHOICES, MAX_WATCH = 20, 8  # per US day
PER_GAME, PER_STAT, WATCH_PER_GROUP = 3, 7, 3
TOP, TOP_BACKED, BOARD_PER_GROUP = 15, 10, 20  # the board of the site
GAME_GROUPS = ("total", "winner", "spread")
CHECKPOINTS = (300, 600)        # settled choices; fixed on 31.12.2026 before the first one
STALE = timedelta(hours=9)      # collection age beyond which COACH stays silent
GAME_KINDS = ("totals", "spreads", "moneyline")
NICKNAMES = {"ATL": "Hawks", "BOS": "Celtics", "BKN": "Nets", "CHA": "Hornets", "CHI": "Bulls", "CLE": "Cavaliers", "DAL": "Mavericks",
             "DEN": "Nuggets", "DET": "Pistons", "GSW": "Warriors", "HOU": "Rockets", "IND": "Pacers", "LAC": "Clippers", "LAL": "Lakers",
             "MEM": "Grizzlies", "MIA": "Heat", "MIL": "Bucks", "MIN": "Timberwolves", "NOP": "Pelicans", "NYK": "Knicks", "OKC": "Thunder",
             "ORL": "Magic", "PHI": "76ers", "PHX": "Suns", "POR": "Trail Blazers", "SAC": "Kings", "SAS": "Spurs", "TOR": "Raptors",
             "UTA": "Jazz", "WAS": "Wizards"}
KEY = ("game_id", "subject_id", "stat")
COLUMNS = ("list", "group") + KEY + ("name", "team", "opponent", "tipoff", "line", "side", "bid", "ask", "cost", "market", "jupiter",
                                    "without_luna", "neptune", "coach", "edge", "weight", "liquidity", "version")


def group_of(kind, stat):
    return "team" if kind == "team" else "defense" if stat in ("steals", "blocks") else "props"


# ---------- candidates ----------

def _forecasts(rows, now):
    """{(game, kind, subject): {version: row}} and {game: (home, away, tipoff)} for the games of the next hours."""
    voices, games = defaultdict(dict), {}
    for row in rows:
        if now < parse_time(row["tipoff"]) <= now + markets.HORIZON:
            voices[row["game_id"], row["kind"], row["subject_id"]][row["model_version"]] = row
            home, away = (row["team"], row["opponent"]) if int(row["is_home"]) else (row["opponent"], row["team"])
            games[row["game_id"]] = home, away, row["tipoff"]
    return voices, games


def from_quotes(quotes, voices):
    """Player and team lines already read by markets.read, with the best engine for each."""
    out = []
    for quote in quotes:
        kind, stat, line = quote["kind"], quote["stat"], float(quote["line"])
        known = voices.get((quote["game_id"], kind, quote["subject_id"]), {})
        best = teams.MODEL_VERSION if kind == "team" else absences.MODEL_VERSION
        row, plain = known.get(best), known.get(projection.MODEL_VERSION)
        if not row or not plain or quote["listed"]:
            continue
        out.append({"group": group_of(kind, stat), "game_id": quote["game_id"], "subject_id": quote["subject_id"], "stat": stat, "line": line,
                    "name": row["name"], "team": row["team"], "opponent": row["opponent"], "tipoff": row["tipoff"],
                    "bid": float(quote["bid"]), "ask": float(quote["ask"]), "liquidity": quote["liquidity"], "neptune": None,
                    "jupiter": odds.over(kind, stat, odds.value(row, stat), line, best),
                    "without_luna": odds.over(kind, stat, odds.value(plain, stat), line, projection.MODEL_VERSION)})
    return out


def fetch_game_markets(download, limit=20):
    """Totals, spreads and winners still open, in one list."""
    out = []
    for kind in GAME_KINDS:
        cursor = None
        for _ in range(limit):
            query = {"tag_id": 745, "sports_market_types": kind, "closed": "false", "limit": 100}
            if cursor:
                query["after_cursor"] = cursor
            page = json.loads(download(markets.API + urllib.parse.urlencode(query)))
            out += [dict(market, kind=kind) for market in page["markets"]]
            following = page.get("next_cursor")
            if not following or following in ("LTE=", cursor):
                break
            cursor = following
        else:
            raise ValueError(f"too many {kind} markets")
    return out


def from_games(found, voices, games, feed):
    """Total, spread and winner lines. The first outcome is always the one priced."""
    slugs = {(away, home, parse_time(tipoff).astimezone(EASTERN).date().isoformat()): game for game, (home, away, tipoff) in games.items()}
    neptune = {str(g.get("id")): (g.get("model") or {}) for g in feed.get("games", [])}
    out = []
    for market in found:
        match = re.match(r"nba-([a-z]+)-([a-z]+)-(\d{4}-\d{2}-\d{2})(-|$)", str(market.get("slug")))
        try:
            game = slugs.get((team_code(match[1]), team_code(match[2]), match[3])) if match else None
        except ValueError:
            game = None
        bid, ask, line = (markets._number(market.get(name)) for name in ("bestBid", "bestAsk", "line"))
        names = json.loads(market.get("outcomes") or "[]")
        if not game or bid is None or ask is None or not 0 < bid < ask < 1 or not market.get("acceptingOrders") \
                or ask - bid > markets.MAX_SPREAD + 1e-9 or len(names) != 2:
            continue
        home, away, tipoff = games[game]
        means = {}
        for version in (teams.MODEL_VERSION, projection.MODEL_VERSION):
            pair = [voices.get((game, "team", code), {}).get(version) for code in (home, away)]
            if all(pair):
                means[version] = [float(row["points"]) for row in pair]
        if len(means) != 2:
            continue
        kind, best = market["kind"], teams.MODEL_VERSION
        item = {"game_id": game, "tipoff": tipoff, "bid": bid, "ask": ask, "liquidity": round(markets._number(market.get("liquidityNum")) or 0),
                "neptune": None}
        if kind == "totals":
            if str(names[0]).lower() != "over" or line is None or line % 1 != 0.5:
                continue
            model = neptune.get(game, {})
            if model.get("available") and model.get("projected_total"):
                item["neptune"] = odds.total_over(float(model["projected_total"]), line, projection.MODEL_VERSION)
            item.update(group="total", subject_id="GAME", stat="total", line=line, name=f"{away}-{home}", team=away, opponent=home,
                        jupiter=odds.total_over(sum(means[best]), line, best),
                        without_luna=odds.total_over(sum(means[projection.MODEL_VERSION]), line, projection.MODEL_VERSION))
        else:
            side = next((code for code in (home, away) if NICKNAMES[code] == names[0]), None)
            if not side or {names[0], names[1]} != {NICKNAMES[home], NICKNAMES[away]} or (kind == "spreads" and (line is None or line % 1 != 0.5)):
                continue
            needed = 0.0 if kind == "moneyline" else -line  # "Celtics -5.5" must win by more than 5.5

            def chance(version):
                if side == home:
                    return odds.margin_over(*means[version], needed, version)
                return 1 - odds.margin_over(*means[version], -needed, version)

            item.update(group="winner" if kind == "moneyline" else "spread", subject_id=side, stat="winner" if kind == "moneyline" else "margin",
                        line=needed, name=side, team=side, opponent=away if side == home else home,
                        jupiter=chance(best), without_luna=chance(projection.MODEL_VERSION))
        out.append(item)
    return out


# ---------- experience ----------

def load(folder):
    rows = []
    for file in sorted(folder.glob("coach_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def settle(rows, players, team_rows):
    """(row, won) for the finished games; won is None when the player did not play."""
    players, seen = latest("players", players), latest("teams", team_rows)
    starts = {game: row["tipoff"] for (game, _), row in seen.items()}
    out = []
    for row in rows:
        game = row["game_id"]
        if game not in starts or parse_time(row["recorded_at"]) >= parse_time(starts[game]):
            continue
        if row["group"] in ("props", "defense"):
            fact = players.get((game, row["subject_id"]))
            value = fact["stats"][row["stat"]] if fact and fact["status"] == "PLAYED" else None
        else:
            points = {team: r["totals"]["points"] for (g, team), r in seen.items() if g == game}
            if len(points) != 2:
                continue
            if row["group"] == "total":
                value = sum(points.values())
            elif row["group"] == "team":
                value = seen[game, row["subject_id"]]["totals"][row["stat"]]
            else:
                value = 2 * points[row["subject_id"]] - sum(points.values())
        out.append((row, None if value is None else (value > float(row["line"])) == (row["side"] == "over"), value))
    return out


def experience(settled):
    """{(group, side): {"weight", "prior", "lines", "live"}}: the archive first, then what really happened."""
    first = {}
    for row, won, _ in sorted(settled, key=lambda item: item[0]["recorded_at"]):
        if won is not None:
            first.setdefault(tuple(row[k] for k in KEY), (row, won))
    sums = defaultdict(lambda: [0.0, 0.0, 0])
    for row, won in first.values():
        gap = min(MAX_GAP, abs(float(row["jupiter"]) - float(row["market"])))
        price = float(row["market"]) if row["side"] == "over" else 1 - float(row["market"])
        cell = sums[row["group"], row["side"]]
        cell[0] += gap * (won - price)
        cell[1] += gap * gap
        cell[2] += 1
    out = {}
    for key, prior in PRIOR.items():
        top, bottom, lines = sums[key]
        weight = (PATIENCE * prior + top) / (PATIENCE + bottom)
        out[key] = {"weight": round(min(1.0, max(0.0, weight)), 3), "prior": prior, "lines": lines,
                    "live": round(top / bottom, 2) if lines >= 50 and bottom else None}
    return out


# ---------- decision ----------

def judge(item, learned):
    """Add COACH's chance and margin to a candidate, for the side JUPITER prefers."""
    middle = (item["bid"] + item["ask"]) / 2
    gap = item["jupiter"] - middle
    side = "over" if gap > 0 else "under"
    weight = learned[item["group"], side]["weight"]
    price = markets.cost(item["ask"] if side == "over" else 1 - item["bid"])
    bounded = max(-MAX_GAP, min(MAX_GAP, gap))
    chance, raw = middle + weight * bounded, middle + bounded
    mine, own = (chance, raw) if side == "over" else (1 - chance, 1 - raw)
    return dict(item, side=side, market=middle, cost=price, coach=chance, weight=weight, edge=mine - price, raw_edge=own - price)


def choose(items, taken=()):
    """(choices, watch): the best margins first, then the largest gaps experience does not support yet."""
    counts = {"CHOICE": 0, "WATCH": 0}
    games, stats, people, groups = Counter(), Counter(), set(), Counter()
    for row in taken:
        counts[row["list"]] = counts.get(row["list"], 0) + 1
        if row["list"] == "CHOICE":
            games[row["game_id"]] += 1
            stats[row["stat"]] += 1
            people.add((row["game_id"], row["subject_id"]))
        elif row["list"] == "WATCH":
            groups[row["group"]] += 1
            people.add((row["game_id"], row["group"]))
    usable = [i for i in items if PRICE_RANGE[0] <= i["market"] <= PRICE_RANGE[1]]
    choices, watch = [], []
    for item in sorted(usable, key=lambda i: (-i["edge"], i["game_id"], i["subject_id"], i["stat"])):
        if item["edge"] <= 0 or counts["CHOICE"] >= MAX_CHOICES:
            break
        person = item["game_id"], item["subject_id"]
        if person in people or games[item["game_id"]] >= PER_GAME or stats[item["stat"]] >= PER_STAT:
            continue
        choices.append(item)
        people.add(person)
        games[item["game_id"]] += 1
        stats[item["stat"]] += 1
        counts["CHOICE"] += 1
    for item in sorted(usable, key=lambda i: (-i["raw_edge"], i["game_id"], i["subject_id"], i["stat"])):
        if item["raw_edge"] <= 0 or counts["WATCH"] >= MAX_WATCH:
            break
        if item["group"] in ("props", "defense") or (item["game_id"], item["group"]) in people or groups[item["group"]] >= WATCH_PER_GROUP:
            continue
        watch.append(item)
        people.add((item["game_id"], item["group"]))
        groups[item["group"]] += 1
        counts["WATCH"] += 1
    return choices, watch


def _day(tipoff):
    return parse_time(tipoff).astimezone(EASTERN).date().isoformat()


def _line(kind, item, now):
    text = {k: "" if item.get(k) is None else round(item[k], 4) if isinstance(item[k], float) else item[k] for k in COLUMNS if k in item or k in ("neptune",)}
    return [dict(text, list=kind, version=VERSION)[k] for k in COLUMNS] + [now.isoformat()]


def record(folder, items, now):
    """Write tonight's new choices, watched lines, and one reference line per subject and statistic to learn from."""
    old = load(folder)
    by_day = defaultdict(list)
    for row in old:
        by_day[_day(row["tipoff"])].append(row)
    seen = {tuple(row[k] for k in KEY) for row in old}
    held = {tuple(row[k] for k in KEY) for row in old if row["list"] != "SEEN"}
    files, written = defaultdict(list), Counter()
    for day in sorted({_day(i["tipoff"]) for i in items}):
        today = [i for i in items if _day(i["tipoff"]) == day]
        for item in today:
            if parse_time(item["tipoff"]) <= now:
                raise ValueError("COACH cannot speak after tip-off")
        fresh = [i for i in today if tuple(i[k] for k in KEY) not in held]
        for kind, chosen in zip(("CHOICE", "WATCH"), choose(fresh, by_day[day])):
            files[day] += [_line(kind, item, now) for item in chosen]
            written[kind] += len(chosen)
        main = {}
        for item in today:
            key = tuple(item[k] for k in KEY)
            if key not in seen and (key not in main or abs(item["market"] - 0.5) < abs(main[key]["market"] - 0.5)):
                main[key] = item
        files[day] += [_line("SEEN", item, now) for item in main.values()]
        written["SEEN"] += len(main)
    for day, lines in files.items():
        if lines:
            file = folder / f"coach_{day}.csv"
            new = not file.exists()
            with file.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                if new:
                    writer.writerow(COLUMNS + ("recorded_at",))
                writer.writerows(lines)
    return dict(written)


# ---------- the board: every kind of forecast, for the site ----------

def _view(item):
    """One line of the board. On a total NEPTUNE speaks first: it is the more accurate of the two (see README)."""
    lead = "neptune" if item["group"] == "total" and item["neptune"] is not None else "jupiter"
    gap = max(-MAX_GAP, min(MAX_GAP, item[lead] - item["market"]))
    side = "over" if gap > 0 else "under"
    price = markets.cost(item["ask"] if side == "over" else 1 - item["bid"])
    raw = item["market"] + gap if side == "over" else 1 - item["market"] - gap
    backed = side == item["side"] and item["edge"] > 0
    return {k: item[k] for k in ("group", "game_id", "subject_id", "stat", "name", "team", "opponent", "tipoff", "line", "bid", "ask", "market",
                                 "jupiter", "without_luna", "neptune", "coach", "weight", "liquidity")} | {
        "side": side, "likely": raw >= 0.5, "cost": price, "lead": lead, "backed": backed, "margin": item["edge"] if backed else raw - price, "raw": raw - price}


def main_totals(items):
    """{game: line}: the total the market finds the most balanced, used while NEPTUNE has no line yet."""
    best = {}
    for item in items:
        if item["group"] == "total" and (item["game_id"] not in best or abs(item["market"] - 0.5) < abs(best[item["game_id"]]["market"] - 0.5)):
            best[item["game_id"]] = item
    return {game: item["line"] for game, item in sorted(best.items()) if abs(item["market"] - 0.5) <= 0.1}


def board(items):
    """{"lines": best line of each subject and statistic, "top": positions of the 15 to show first}.

    First what experience supports, then the widest gaps of every other kind, in turn. A view of the
    moment: only the recorded choices are judged.
    """
    best = {}
    for item in items:
        if PRICE_RANGE[0] <= item["market"] <= PRICE_RANGE[1]:
            view = _view(item)
            key = tuple(view[k] for k in KEY)
            if view["raw"] > 0 and (key not in best or (view["backed"], view["margin"]) > (best[key]["backed"], best[key]["margin"])):
                best[key] = view
    ranked = sorted(best.values(), key=lambda v: (not v["backed"], not v["likely"], -v["margin"], v["game_id"], v["subject_id"], v["stat"]))
    lines, kept = [], Counter()
    for view in ranked:
        kept[view["group"], view["backed"]] += 1
        if kept[view["group"], view["backed"]] <= BOARD_PER_GROUP:
            lines.append(view)
    top, games, stats, people = [], Counter(), Counter(), set()
    for place, view in enumerate(lines):
        person = view["game_id"], view["subject_id"]
        if not view["backed"] or len(top) >= TOP_BACKED or person in people or games[view["game_id"]] >= PER_GAME or stats[view["stat"]] >= PER_STAT:
            continue
        top.append(place)
        people.add(person)
        games[view["game_id"]] += 1
        stats[view["stat"]] += 1
    def family(view):  # The winner and the margin of a game tell the same story; so do two lines on its total.
        return (view["game_id"], "margin" if view["group"] in ("winner", "spread") else view["group"]) if view["group"] in GAME_GROUPS else (view["game_id"], view["subject_id"])

    # The side the engine finds likely first: a cheap long shot is not what "best" should mean.
    told = {family(lines[i]) for i in top}
    waiting = {group: sorted((i for i, v in enumerate(lines) if v["group"] == group and not v["backed"]), key=lambda i: (not lines[i]["likely"], i))
               for group in ("total", "team", "winner", "spread", "props", "defense")}
    while len(top) < TOP and any(waiting.values()):
        for places in waiting.values():
            while places:
                place = places.pop(0)
                if family(lines[place]) not in told:
                    told.add(family(lines[place]))
                    top.append(place)
                    break
            if len(top) >= TOP:
                break
    top.sort(key=lambda i: (not lines[i]["backed"], not lines[i]["likely"], -lines[i]["margin"]))
    return {"lines": [{k: round(v, 4) if isinstance(v, float) else v for k, v in view.items()} for view in lines], "top": top, "totals": main_totals(items)}


# ---------- record of results ----------

def _score(rows, samples=1000):
    """Mean gain per one-dollar share at the recorded price; whole games are drawn again together."""
    if not rows:
        return None
    games, rng = defaultdict(list), random.Random(1)
    for row, won, _ in rows:
        games[row["game_id"]].append(won - float(row["cost"]))
    blocks = [(sum(g), len(g)) for _, g in sorted(games.items())]
    draws = sorted(sum(b[0] for b in pick) / sum(b[1] for b in pick) for pick in (rng.choices(blocks, k=len(blocks)) for _ in range(samples)))
    total = sum(b[0] for b in blocks)
    return {"settled": len(rows), "won": sum(won for _, won, _ in rows), "games": len(blocks), "mean_gain": round(total / len(rows), 4),
            "announced_edge": round(sum(float(r["edge"]) for r, _, _ in rows) / len(rows), 4),
            "gain_95": [round(draws[int(samples * 0.025)], 4), round(draws[int(samples * 0.975) - 1], 4)]}


def report(folder, players, team_rows, now, paused=None):
    """Everything the site shows about COACH."""
    rows = load(folder)
    settled = settle(rows, players, team_rows)
    learned = experience(settled)
    done = {kind: [s for s in settled if s[0]["list"] == kind and s[1] is not None] for kind in ("CHOICE", "WATCH")}
    order = sorted(done["CHOICE"], key=lambda s: (s[0]["tipoff"], s[0]["recorded_at"], s[0]["game_id"], s[0]["subject_id"]))
    checks = {}
    for size in CHECKPOINTS:
        part = _score(order[:size]) if len(order) >= size else None
        checks[str(size)] = {"status": "WAITING", "left": size - len(order)} if not part else {"status": "SHOWN" if part["gain_95"][0] > 0 else "NOT_SHOWN"}
    results = {(s[0]["list"], *(s[0][k] for k in KEY)): s for s in settled}
    shown = []
    for row in rows:
        if row["list"] == "SEEN" or parse_time(row["tipoff"]) < now - timedelta(days=5):
            continue
        end = results.get((row["list"], *(row[k] for k in KEY)))
        item = {k: (float(row[k]) if row[k] != "" else None) if k in ("line", "bid", "ask", "cost", "market", "jupiter", "without_luna", "neptune",
                                                                    "coach", "edge", "weight", "liquidity") else row[k]
                for k in COLUMNS if k != "version"}
        shown.append(dict(item, recorded_at=row["recorded_at"], day=_day(row["tipoff"]),
                          result=None if not end else "VOID" if end[1] is None else "WON" if end[1] else "LOST", actual=end[2] if end else None))
    return {"version": VERSION, "generated_at": now.isoformat(), "paused": paused, "lines": shown,
            "experience": [dict(value, group=key[0], side=key[1]) for key, value in learned.items()],
            "score": {"choices": _score(done["CHOICE"]), "watch": _score(done["WATCH"]), "checkpoints": checks,
                      "void": sum(s[1] is None for s in settled if s[0]["list"] == "CHOICE")}}


def speak(folder, data, rows, quotes, download, players, team_rows, now):
    """One pass: read every voice, record the new lines. Returns a short summary."""
    checked = json.loads((folder / "quality.json").read_text(encoding="utf-8"))["generated_at"]
    if now - parse_time(checked) > STALE:
        return {"paused": "les données de matchs ont plus de 9 heures"}
    voices, games = _forecasts(rows, now)
    items = from_quotes(quotes, voices)
    note = {}
    try:
        try:
            feed = json.loads((data / "market_feed.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            feed = {}
        items += from_games(fetch_game_markets(download), voices, games, feed)
    except (OSError, KeyError, TypeError, ValueError) as error:  # Players and teams do not depend on it.
        note["game_markets"] = f"{type(error).__name__}: {error}"[:200]
    learned = experience(settle(load(folder), players, team_rows))
    items = [judge(item, learned) for item in items if item["jupiter"] is not None and item["without_luna"] is not None]
    return dict(note, candidates=len(items), groups=dict(Counter(i["group"] for i in items)), written=record(folder, items, now), board=dict(board(items), generated_at=now.isoformat()), items=items)
