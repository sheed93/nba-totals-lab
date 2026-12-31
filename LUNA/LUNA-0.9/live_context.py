#!/usr/bin/env python3
"""LUNA 0.9: build validated context packages for upcoming games from announced absences.

Descriptive only. No numerical effect is estimated and nothing feeds the model.
data/luna_context.json holds the latest packages; data/luna_snapshots.jsonl is the
append-only record of what was known before each game, used by evaluate.py.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "LUNA" / "LUNA-0.8"), str(ROOT / "LUNA" / "LUNA-1.0"), str(ROOT / "JUPITER")]

import build_shadow_handoff as adapter  # noqa: E402
import injury_reports  # noqa: E402
import lens  # noqa: E402
import luna_index  # noqa: E402
from calibration_engine import read_jsonl  # noqa: E402
from quant_pipeline import canonical_code  # noqa: E402

DATA = ROOT / "data"
HORIZON = timedelta(hours=36)
STATUSES = {"Out": "decrease", "Day-To-Day": "unknown"}
CONFIDENCE = 0.7  # Ordinal: one established source, not corroborated (LUNA 0.1 rubric).


def parse_time(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def known_reports(rows, cutoff):
    """Last report of each team captured at or before the cutoff."""
    latest = {}
    for row in rows:
        captured = parse_time(row.get("captured_at"))
        if captured and captured <= cutoff:
            latest[row["team"]] = (captured, row["players"])
    return latest


def build_package(game, reports, cutoff):
    home, away = canonical_code(game["homeCode"]), canonical_code(game["awayCode"])
    signals, influences = [], []
    for team in (home, away):
        captured, players = reports[team]
        linked = []
        for player in players:
            status = player.get("status")
            if status not in STATUSES:
                continue
            key = player.get("id") or player["name"]
            signal_id = f"SIG-{game['id']}-{team}-{key}"
            published = parse_time(player.get("reported_at"))
            signals.append({
                "signal_id": signal_id,
                "module": "Player Condition",
                "signal_type": "availability_status",
                "information_class": "fact",
                "subject_id": str(key),
                "claim": f"ESPN lists {player['name']} ({team}) as {status}.",
                "direction": STATUSES[status],
                "observed_at_utc": stamp(captured),
                "published_at_utc": stamp(published) if published and published <= captured else None,
                "valid_from_utc": None,
                "valid_until_utc": None,
                "qualification_status": "qualified",
                "confidence": CONFIDENCE,
                "source_event_refs": [f"espn:injuries:{team}:{key}:{stamp(captured)}"],
            })
            linked.append(signal_id)
        if linked:
            influences.append({
                "influence_id": f"INF-{game['id']}-{team}",
                "mechanism": "Rotation minutes may be redistributed when listed players do not play.",
                "scope_id": team,
                "target_variable": "replacement_minutes_share",
                "unit": "share_0_to_1",
                "linked_signal_ids": linked,
                "status": "not_estimable",
                "direction": "unknown",
                "uncertainty": "unquantified",
                "evidence_confidence": CONFIDENCE,
                "validation_maturity": "not_validated",
                "not_estimable_reason": "No validated estimate of who receives the minutes.",
            })
    return {
        "package_id": f"luna-{game['id']}",
        "package_revision": 1,
        "schema_version": "0.6.0",
        "mapping_version": "1.0",
        "created_at_utc": stamp(cutoff),
        "information_cutoff_utc": stamp(cutoff),
        "game": {"game_id": str(game["id"]), "scheduled_start_utc": stamp(parse_time(game["date"])),
                 "home_team_id": home, "away_team_id": away},
        "status": "ready_with_warnings",
        "coverage": {
            "modules_assessed": ["Player Condition"],
            "modules_with_usable_evidence": ["Player Condition"] if signals else [],
            "known_gaps": ["Single source (ESPN), not corroborated.", "Only player availability is assessed."],
        },
        "summary": f"{len(signals)} listed player(s) for {away} at {home}. No numerical effect is asserted.",
        "signals": signals,
        "influences": influences,
        "quality": {"freshness_state": "fresh", "evidence_quality": "moderate",
                    "uncertainty_state": "high", "validation_maturity": "not_validated"},
        "exclusions": [],
    }


def absences(package):
    """Compact, comparable view of a package: who is listed, per team."""
    teams = {package["game"]["home_team_id"]: [], package["game"]["away_team_id"]: []}
    for signal in package["signals"]:
        team = signal["signal_id"].split("-")[2]
        status = signal["claim"].rsplit(" as ", 1)[1].rstrip(".")
        teams[team].append([signal["subject_id"], status])
    return {team: sorted(players) for team, players in teams.items()}


def team_history(team, before, archive, minutes):
    """A team's player lines from games that started before the cutoff, oldest first."""
    games = sorted((when, key) for key, game in archive.items()
                   if (when := parse_time(game["event"]["date"])) and when < before and key in minutes)
    return [minutes[key][team] for _, key in games if team in minutes[key]]


def index_document(feed, packages, archive, minutes, study, now):
    feed_games = {str(game["id"]): game for game in feed.get("games") or []}
    entries = {}
    for package in packages:
        game_id = package["game"]["game_id"]
        listed, game = absences(package), feed_games[game_id]
        teams = []
        for side in ("away", "home"):
            team = package["game"][f"{side}_team_id"]
            view = luna_index.team_view(game[f"{side}Code"], listed[team], team_history(team, now, archive, minutes))
            teams.append(view)
        entries[game_id] = dict(luna_index.game_index(teams, study, (game.get("model") or {}).get("luna")), revision=package["package_revision"])
    connected = any(entry.get("included") for entry in entries.values())
    if connected:
        study = {"games": lens.MEASURED_ON, "version": lens.VERSION}
    return {"version": "1.0.0" if connected else "0.9.1", "model_connected": connected, "study": study, "games": entries}


def build(feed, report_rows, previous, now):
    """Return (context document, new snapshot rows). Every package must pass 0.7 and 0.8."""
    reports = known_reports(report_rows, now)
    last = {row["game_id"]: row for row in previous}
    games, changed = [], []
    for game in feed.get("games") or []:
        tipoff = parse_time(game.get("date"))
        if game.get("state") != "pre" or not tipoff or not now < tipoff <= now + HORIZON:
            continue
        if not {canonical_code(game["homeCode"]), canonical_code(game["awayCode"])} <= set(reports):
            continue  # A team without any report is unknown, not healthy.
        package = build_package(game, reports, now)
        before = last.get(package["game"]["game_id"])
        listed = absences(package)
        revision = before["revision"] if before else 1
        if not before or before["absences"] != listed:
            revision = before["revision"] + 1 if before else 1
            changed.append({"game_id": package["game"]["game_id"], "captured_at": stamp(now),
                            "tipoff": package["game"]["scheduled_start_utc"], "revision": revision,
                            "home": package["game"]["home_team_id"], "away": package["game"]["away_team_id"],
                            "absences": listed})
        package["package_revision"] = revision
        envelope = adapter.build_shadow_envelope(package)
        if envelope["feature_candidates"]:
            raise RuntimeError("LUNA 0.9 must never produce a numeric feature candidate.")
        games.append(package)
    return {"version": "0.9.0", "generated_at": stamp(now), "model_connected": False, "games": games}, changed


def load_history(folder):
    archive = json.loads((folder / "game_history.json").read_text(encoding="utf-8"))["games"]
    minutes = json.loads((folder / "player_minutes.json").read_text(encoding="utf-8"))
    return archive, {key: {canonical_code(t): p for t, p in value.items()} for key, value in minutes.items()}


def main():
    now = datetime.now(timezone.utc)
    injury_reports.record_reports(now)  # Fresh check; a failure stops the run without publishing.
    now = datetime.now(timezone.utc)
    feed = json.loads((DATA / "market_feed.json").read_text(encoding="utf-8"))
    snapshots = DATA / "luna_snapshots.jsonl"
    document, changed = build(feed, read_jsonl(injury_reports.REPORTS), read_jsonl(snapshots), now)
    (DATA / "luna_context.json").write_text(json.dumps(document, ensure_ascii=False) + "\n", encoding="utf-8")
    with snapshots.open("a", encoding="utf-8") as handle:
        for row in changed:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    archive, minutes = load_history(DATA)
    effect = DATA / "luna_effect.json"
    study = json.loads(effect.read_text(encoding="utf-8")) if effect.exists() else luna_index.effect_study({"games": archive}, minutes)
    if not effect.exists():
        effect.write_text(json.dumps(study) + "\n", encoding="utf-8")
    index = index_document(feed, document["games"], archive, minutes, study, now)
    (DATA / "luna_index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"LUNA context: {len(document['games'])} games, {len(changed)} changed.")


if __name__ == "__main__":
    main()
