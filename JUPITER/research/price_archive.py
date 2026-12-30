"""One-off: last price before tip-off of this season's settled Polymarket markets."""
import sys, json, collections, urllib.parse, re, time, csv
from datetime import timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = ["engine", "JUPITER"]
from quant_pipeline import get_json, parse_array
from market_history import pregame_price
from jupiter import store, markets as M
from jupiter.facts import parse_time, team_code
G = "https://gamma-api.polymarket.com/markets/keyset?"
def pages(**q):
    cur = None
    for _ in range(900):
        for a in range(4):
            try: p = get_json(G + urllib.parse.urlencode({**q, "limit": 100, **({"after_cursor": cur} if cur else {})})); break
            except Exception: time.sleep(2 + 3 * a)
        yield from p["markets"]; nxt = p.get("next_cursor")
        if not nxt or nxt in ("LTE=", cur): return
        cur = nxt
f = Path("data/jupiter"); facts = store.latest("players", store.load(f, "players", 2027)); teams = store.latest("teams", store.load(f, "teams", 2027))
games = {}; names = collections.defaultdict(dict)
for t in teams.values():
    if t["is_home"]: games[t["opponent"], t["team"], (parse_time(t["tipoff"]) - timedelta(hours=8)).date().isoformat()] = t
for (g, p), x in facts.items():
    n = M.plain_name(x["player_name"]); names[g][n] = p if n not in names[g] else None
def collect(kind):
    group, stat = M.KINDS[kind]; out = []; bad = collections.Counter()
    for m in pages(tag_id=745, sports_market_types=kind, closed="true", end_date_min="2026-10-18T00:00:00Z"):
        s = re.match(r"nba-([a-z]+)-([a-z]+)-(\d{4}-\d\d-\d\d)-", m["slug"] or "")
        try: g = games.get((team_code(s[1]), team_code(s[2]), s[3])) if s else None
        except ValueError: g = None
        if not g: bad["match"] += 1; continue
        o = [x.lower() for x in parse_array(m["outcomes"])]; tk = parse_array(m["clobTokenIds"])
        if o[:1] not in (["over"], ["yes"]) or len(tk) != 2 or m.get("line") is None: bad["format"] += 1; continue
        if group == "team":
            c = re.search(r"-team-total-([a-z]+)-", m["slug"])
            try: who = team_code(c[1])
            except (ValueError, TypeError): bad["team"] += 1; continue
        else: who = names[g["game_id"]].get(M.plain_name(str(m["question"]).split(":")[0]))
        if not who: bad["name"] += 1; continue
        out.append(dict(game=g["game_id"], tip=g["tipoff"], kind=group, who=who, stat=stat, line=float(m["line"]), vol=round(float(m.get("volumeNum") or 0)), token=tk[0]))
    by = collections.defaultdict(list)
    for m in out: by[m["game"], m["who"]].append(m)
    keep = [m for v in by.values() for m in sorted(v, key=lambda m: -m["vol"])[:5 if group == "team" else 3]]
    print(kind, len(out), "gardes", len(keep), dict(bad), flush=True); return keep
def price(m):
    t = int(parse_time(m["tip"]).timestamp())
    for a in range(4):
        try:
            pts = get_json("https://data-api.polymarket.com/v2/prices-history?" + urllib.parse.urlencode({"token_id": m["token"], "start": t - 86400, "end": t, "bucket_seconds": 600})).get("data") or []
            m["p"] = pregame_price(pts, t); m["n"] = len(pts); e = [p for p in pts if p["timestamp"] <= t - 6 * 3600]
            m["p6"] = float(max(e, key=lambda p: p["timestamp"])["price"]) if e else ""; return m
        except Exception: time.sleep(1 + 2 * a)
    m["p"] = None; return m
with open("prices.csv", "w", newline="") as h:
    w = csv.writer(h); w.writerow("game_id kind subject_id stat line volume price price_6h points".split())
    for kind in ("team_totals", "points", "rebounds", "assists", "threes", "steals", "blocks"):
        t = time.time(); ms = collect(kind)
        with ThreadPoolExecutor(16) as pool: ms = list(pool.map(price, ms))
        ok = [m for m in ms if m["p"] is not None]
        for m in ok: w.writerow([m["game"], m["kind"], m["who"], m["stat"], m["line"], m["vol"], m["p"], m["p6"], m["n"]])
        h.flush(); print(" prix", len(ok), "sur", len(ms), round(time.time() - t), "s", flush=True)
