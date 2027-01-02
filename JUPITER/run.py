#!/usr/bin/env python3
"""JUPITER job: collect and settle when due, record the forecasts, then the market prices.

When the collection is incomplete, collect.py stops the job: no forecast is ever
made from missing games.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import collect  # noqa: E402
from jupiter import coach, confidence, daily, duel, intuition, journal, ledger, markets, publish, replay, store, ultimate  # noqa: E402
from jupiter.espn import read_injuries, upcoming_games  # noqa: E402
from jupiter.facts import parse_time, season_of  # noqa: E402


COLLECT_EVERY = timedelta(hours=3)


def collection_due(folder, now):
    file = folder / "quality.json"
    return not file.exists() or now - parse_time(json.loads(file.read_text(encoding="utf-8"))["generated_at"]) >= COLLECT_EVERY


def quote(folder, rows, now):
    """Record the market prices. A failure here never cancels the forecasts."""
    summary, quotes = {}, []
    for kind in markets.KINDS:
        try:
            found, summary[kind] = markets.read(kind, markets.fetch(collect.download, kind), rows, now)
            quotes += found
        except (OSError, KeyError, TypeError, ValueError) as error:
            summary[kind] = {"error": f"{type(error).__name__}: {error}"[:200]}
    written = markets.record(folder, quotes, now)
    (folder / "markets.json").write_text(json.dumps({"generated_at": now.isoformat(), "last_capture": summary},
                                                    ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Quotes: {len(quotes)} tight prices, {written} new or changed.",
          {kind: item.get("error") or (item["markets"], item["kept"]) for kind, item in summary.items()})
    return quotes


def injury_report(data):
    """{player_id: {"status", "return_date"}}: ESPN now, else NEPTUNE's archive, else None. Read only."""
    try:
        return read_injuries(json.loads(collect.download(f"{collect.ESPN}/injuries")))
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        print("ESPN injury report unavailable:", str(error)[:200])
    file, teams = data / "injury_reports.jsonl", {}
    if not file.exists():
        return None
    for line in file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            teams[row["team"]] = row["players"]  # The last report of each team wins.
    return {str(p["id"]): {"status": p["status"], "return_date": p.get("return_date")}
            for players in teams.values() for p in players if p.get("id")}


def main(folder=collect.OUT, data=collect.DATA, clock=lambda: datetime.now(timezone.utc).replace(microsecond=0)):
    due = collection_due(folder, clock())
    if due:
        collect.main(folder, data, clock())
    now = clock()
    season = season_of(now)
    facts = [f for year in (season - 1, season) for f in store.load(folder, "players", year)]
    games = {}
    for shift in range(-1, 3):  # ESPN days follow US Eastern time.
        board = collect.download(f"{collect.ESPN}/scoreboard?dates={now + timedelta(days=shift):%Y%m%d}")
        games.update({game["game_id"]: game for game in upcoming_games(json.loads(board))})
    reports = injury_report(data)
    rows = ledger.forecast(facts, sorted(games.values(), key=lambda g: (g["tipoff"], g["game_id"])), reports, now)
    written = ledger.record(folder, rows, now)
    print(f"Forecasts: {len(rows)} for {len({r['game_id'] for r in rows})} games, {written} new or moved.")
    quotes = quote(folder, rows, clock())
    players, teams, paused = store.load(folder, "players", season), store.load(folder, "teams", season), None
    board, moods, judged = None, {}, []
    try:
        spoken = coach.speak(folder, data, rows, quotes, collect.download, players, teams, clock())
        paused, board = spoken.get("paused"), spoken.pop("board", None)
        judged = spoken.pop("items", [])
        print("Coach:", spoken)
        try:
            moods, fresh = intuition.speak(folder, judged, coach.load(folder), clock())
            print("Intuitions:", [(night["day"], len(night["moods"])) for night in moods["live"]], fresh, "lines written.")
        except (OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:  # COACH goes on without them.
            print("Intuitions skipped:", type(error).__name__, error)
        try:
            now = clock()  # watch.py passes far more often: this is the safety net.
            nights = ultimate.calendar(ledger.load(folder))
            pools, lines = ultimate.look(judged, nights, now)
            print("Ultimate:", list(pools), ultimate.save(folder, pools, lines, now, ultimate.evening_nights(nights, now)), "lines written.")
        except (OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:  # On trial: it never stops the others.
            print("Ultimate skipped:", type(error).__name__, error)
    except (OSError, KeyError, TypeError, ValueError) as error:  # COACH never blocks the forecasts.
        print("Coach skipped:", type(error).__name__, error)
    try:
        print("Duo:", duel.record(folder, data, rows, teams, clock()), "new or moved.")
    except (OSError, KeyError, TypeError, ValueError) as error:  # Neither does DUO.
        print("Duo skipped:", type(error).__name__, error)
    if due:
        quotes = markets.load(folder)
        result = dict(ledger.evaluation(ledger.load(folder), players, teams, now),
                      market=markets.evaluation(quotes, players, teams), confidence=confidence.report(quotes, players, teams))
        (folder / "evaluation.json").write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"Settled games: {result['comparison']['games']}.")
    try:
        if due or not replay.load(folder, season):
            covered = {r["game_id"] for r in ledger.load(folder) if parse_time(r["recorded_at"]) < parse_time(r["tipoff"])}
            print("Recomputed for the site:", replay.update(folder, store.latest("players", facts).values(), season, covered), "games")
        print("Site:", publish.build(folder, data, reports, clock()))
        moods = dict(moods, **intuition.report(folder, players, teams, clock()))
        try:
            ultimate.publish(folder, ultimate.calendar(ledger.load(folder)), players, teams, clock())
        except (OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:
            print("Ultimate not judged:", type(error).__name__, error)
        (folder / "site" / "coach.json").write_text(json.dumps(dict(coach.report(folder, players, teams, clock(), paused), board=board, intuitions=moods), ensure_ascii=False,
                                                               separators=(",", ":")) + "\n", encoding="utf-8")
    except (OSError, KeyError, TypeError, ValueError) as error:  # The site shows its age; forecasts must be saved anyway.
        print("Site files not refreshed:", type(error).__name__, error)
    try:
        told = journal.build(folder, data, players, teams, season, clock())
        (folder / "site" / "journal.json").write_text(json.dumps(told, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"Journal: {len(told['games'])} games.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        print("Journal not refreshed:", type(error).__name__, error)
    try:
        full = daily.report(folder, players, teams, clock())
        (folder / "site" / "daily.json").write_text(json.dumps(full, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"Daily record: {len(full['nights'])} nights.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        print("Daily record not refreshed:", type(error).__name__, error)
    try:
        faced = duel.build(folder, data, players, teams, clock())
        (folder / "site" / "duel.json").write_text(json.dumps(faced, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"Duel: {len(faced['nights'])} nights, {len(faced['coming'])} coming games.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        print("Duel not refreshed:", type(error).__name__, error)
    try:  # VENUS reads what JUPITER has just read, and writes in its own folder only.
        for place in ("VENUS", "engine"):
            sys.path.append(str(Path(__file__).resolve().parents[1] / place))
        from vcoach import publish as venus_site
        print("Venus:", venus_site.run(data, rows, judged, clock()))
    except (ImportError, OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:  # It never stops JUPITER.
        print("Venus skipped:", type(error).__name__, error)


if __name__ == "__main__":
    main()
