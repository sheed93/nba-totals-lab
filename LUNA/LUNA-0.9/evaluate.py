#!/usr/bin/env python3
"""LUNA 0.9: does announced context reduce the model's error on real games?

The rule below is fixed before any result is seen. Feature: average minutes of
players listed Out who played in one of their team's last 5 games and average at
least 20 minutes (long absences are already in the team's recent form).
Each game is corrected with a slope fitted only on earlier games. The gate stays
closed until 200 games are scored and the 95% interval of the gain is above zero.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import player_minutes  # noqa: E402
from calibration_engine import read_jsonl  # noqa: E402
from quant_pipeline import canonical_code  # noqa: E402
import luna_index  # noqa: E402
from live_context import load_history, parse_time, team_history  # noqa: E402

DATA = ROOT / "data"
WARMUP, REQUIRED = 50, 200


def missing_minutes(row, archive, minutes):
    """Minutes of recent regulars listed Out, both teams, using games before tip-off only."""
    tipoff = parse_time(row["tipoff"])
    total = 0.0
    for team, listed in row["absences"].items():
        usual = luna_index.regulars(team_history(team, tipoff, archive, minutes))
        total += sum(usual[player][0] for player, status in listed if status == "Out" and player in usual)
    return total


def scored_games(snapshots, ledger, archive, minutes):
    """(tipoff, missing minutes, actual - projected) using only what preceded tip-off."""
    latest = {}
    for row in snapshots:
        if parse_time(row["captured_at"]) < parse_time(row["tipoff"]):
            latest[row["game_id"]] = row
    predictions, actual = {}, {}
    for row in ledger:
        game_id = str(row.get("match_id"))
        if row.get("event_type") == "settlement" and row.get("actual_total") is not None:
            actual[game_id] = row["actual_total"]
        elif row.get("event_type") == "prediction" and row.get("projected_total") is not None:
            captured, tipoff = parse_time(row.get("captured_at")), parse_time(row.get("game_date"))
            if captured and tipoff and captured < tipoff:
                predictions[game_id] = row["projected_total"]
    return sorted((row["tipoff"], missing_minutes(row, archive, minutes), actual[game_id] - predictions[game_id])
                  for game_id, row in latest.items() if game_id in actual and game_id in predictions)


def evaluate(games):
    gains, base, corrected = [], [], []
    for index in range(WARMUP, len(games)):
        past = games[:index]
        mean_x = sum(g[1] for g in past) / index
        mean_y = sum(g[2] for g in past) / index
        spread = sum((g[1] - mean_x) ** 2 for g in past)
        slope = sum((g[1] - mean_x) * (g[2] - mean_y) for g in past) / spread if spread else 0.0
        _, feature, error = games[index]
        adjusted = error - slope * (feature - mean_x)
        base.append(abs(error))
        corrected.append(abs(adjusted))
        gains.append(abs(error) - abs(adjusted))
    report = {"games_settled": len(games), "games_scored": len(gains), "games_required": REQUIRED,
              "gate": "closed", "model_connected": False}
    if len(gains) > 1:
        mean = sum(gains) / len(gains)
        half = 1.96 * math.sqrt(sum((g - mean) ** 2 for g in gains) / (len(gains) - 1) / len(gains))
        report.update(model_mae=round(sum(base) / len(base), 3), context_mae=round(sum(corrected) / len(corrected), 3),
                      gain=round(mean, 3), ci_low=round(mean - half, 3), ci_high=round(mean + half, 3))
        if len(gains) >= REQUIRED and mean - half > 0:
            report["gate"] = "eligible_for_human_review"
    return report


def _settled(ledger, field):
    """Last settlement of each game that recorded `field` before tip-off."""
    return list({str(r["match_id"]): r for r in ledger if r.get("event_type") == "settlement"
                 and r.get(field) is not None and r.get("actual_total") is not None}.values())


def _verdict(gains):
    """The verdict is read on the first REQUIRED games only."""
    def interval(values):
        mean = sum(values) / len(values)
        half = 1.96 * math.sqrt(sum((g - mean) ** 2 for g in values) / (len(values) - 1) / len(values))
        return mean, mean - half, mean + half

    report = {"games": len(gains), "games_required": REQUIRED, "status": "waiting"}
    if len(gains) > 1:
        report.update({k: round(v, 3) for k, v in zip(("gain", "ci_low", "ci_high"), interval(gains))})
        if len(gains) >= REQUIRED:
            _, low, high = interval(gains[:REQUIRED])
            report["status"] = "helps" if low > 0 else "hurts" if high < 0 else "not proven"
    return report


def included_gain(ledger):
    """LUNA 1.0 is part of the projection since VENUS 2.0: error with and without it, on settled games."""
    return _verdict([abs(r["actual_total"] - r["projected_total"] + r["luna_effect"]) - abs(r["actual_total"] - r["projected_total"])
                     for r in _settled(ledger, "luna_effect")])


def next_gain(ledger):
    """LUNA 1.1 against 1.0: error of NEPTUNE's total minus error of the same total with 1.1. Rule fixed on 31.12.2026."""
    return _verdict([abs(r["actual_total"] - r["projected_total"]) - abs(r["actual_total"] - r["luna_1_1_total"])
                     for r in _settled(ledger, "luna_1_1_total")])


def learn_influence():
    """Extend the memory of LUNA 1.1. A failure here never blocks the evaluation."""
    try:
        import influence
        import venus
        print("LUNA 1.1 learned from", influence.update(DATA, venus.season_of(datetime.now(timezone.utc))), "games")
    except (OSError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:
        print("LUNA 1.1 not updated:", type(error).__name__, str(error)[:200])


def main():
    player_minutes.main()  # Keep minutes current for the games settled since the last run.
    archive, minutes = load_history(DATA)
    effect = luna_index.effect_study({"games": archive}, minutes)
    (DATA / "luna_effect.json").write_text(json.dumps(effect) + "\n", encoding="utf-8")
    learn_influence()
    ledger = read_jsonl(DATA / "predictions_ledger.jsonl")
    games = scored_games(read_jsonl(DATA / "luna_snapshots.jsonl"), ledger, archive, minutes)
    report = dict(evaluate(games), luna_1_0=included_gain(ledger), luna_1_1=next_gain(ledger))
    (DATA / "luna_evaluation.json").write_text(json.dumps(report) + "\n", encoding="utf-8")
    print("LUNA evaluation:", report)


if __name__ == "__main__":
    main()
