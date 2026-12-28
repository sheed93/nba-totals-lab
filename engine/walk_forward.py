"""Leakage-safe chronological NBA totals backtest from archived ESPN box scores."""
from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from quant_pipeline import ALIASES, ESPN, fetch_game, possessions, canonical_code, is_regular_season_event
from model_comparison import rolling_mean, adjusted_efficiency, forecast_metrics

ARCHIVE = ROOT / "data" / "game_history.json"
REPORT = ROOT / "data" / "walk_forward_report.json"
WINDOWS = (5, 10, 15)
METHODS = ("blend", "additive", "multiplicative")


def _team_row(event, stats, code):
    home = code == event["homeCode"]
    opponent = event["awayCode"] if home else event["homeCode"]
    own, opp = stats.get(code, {}), stats.get(opponent, {})
    pace, opp_pace = possessions(own), possessions(opp)
    points = event["homeScore"] if home else event["awayScore"]
    opp_points = event["awayScore"] if home else event["homeScore"]
    if not pace or not opp_pace:
        return None
    return {"date": event["date"], "home": home, "points": points,
            "opp_points": opp_points, "pace": pace,
            "ortg": points / pace * 100, "drtg": opp_points / opp_pace * 100}


def update_archive(events):
    """Fetch only missing completed ESPN summaries; retain raw box-score inputs."""
    ARCHIVE.parent.mkdir(exist_ok=True)
    try:
        archive = json.loads(ARCHIVE.read_text()) if ARCHIVE.exists() else {}
    except Exception:
        archive = {}
    games = archive.get("games", {})
    # Re-apply the season filter to previously archived rows as well as new rows.
    games = {key: value for key, value in games.items()
             if is_regular_season_event(value.get("event", {}))}
    completed = [e for e in events if e.get("completed") and e.get("date")
                 and is_regular_season_event(e)
                 and e.get("homeCode") in ALIASES and e.get("awayCode") in ALIASES]
    missing = [e for e in completed if str(e["id"]) not in games]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for event, stats in pool.map(fetch_game, missing):
            if stats and event.get("homeCode") in stats and event.get("awayCode") in stats:
                games[str(event["id"])] = {"event": event, "stats": stats}
    archive = {"generated_at": datetime.now(timezone.utc).isoformat(),
               "source": "ESPN completed-game summaries; raw team box scores",
               "games": games}
    ARCHIVE.write_text(json.dumps(archive, separators=(",", ":")) + "\n")
    return archive


def evaluate_archive(archive):
    """For each target, use only strictly earlier games to build every feature."""
    histories = {code: [] for code in ALIASES}
    output = {(window, method): [] for window in WINDOWS for method in METHODS}
    common_output = {(window, method): [] for window in WINDOWS for method in METHODS}
    ordered = sorted(archive.get("games", {}).values(),
                     key=lambda x: x["event"].get("date") or "")
    # All games sharing a tipoff timestamp are forecast before any of them
    # update team histories. This prevents same-slate leakage.
    from itertools import groupby
    for _, batch_iter in groupby(ordered, key=lambda x: x["event"].get("date")):
        batch = list(batch_iter)
        for item in batch:
            event, stats = item["event"], item["stats"]
            home, away = event["homeCode"], event["awayCode"]
            actual = float(event["homeScore"]) + float(event["awayScore"])
            prior_h, prior_a = histories[home], histories[away]
            for window in WINDOWS:
                if len(prior_h) < window or len(prior_a) < window:
                    continue
                h = {k: rolling_mean(prior_h, k, window, minimum=window)
                     for k in ("pace", "ortg", "drtg")}
                a = {k: rolling_mean(prior_a, k, window, minimum=window)
                     for k in ("pace", "ortg", "drtg")}
                if any(v is None for v in (*h.values(), *a.values())):
                    continue
                league_values = [r["ortg"] for rows in histories.values()
                                 for r in rows if isinstance(r.get("ortg"), (int, float))]
                league = sum(league_values) / len(league_values) if league_values else None
                if not league:
                    continue
                pace = (h["pace"] + a["pace"]) / 2
                for method in METHODS:
                    home_eff = adjusted_efficiency(h["ortg"], a["drtg"], league, method)
                    away_eff = adjusted_efficiency(a["ortg"], h["drtg"], league, method)
                    if home_eff is None or away_eff is None:
                        continue
                    prediction = {
                        "game_id": str(event["id"]), "date": event["date"],
                        "home": home, "away": away, "actual_total": actual,
                        "projected_total": pace * (home_eff + away_eff) / 100
                    }
                    output[(window, method)].append(prediction)
                    # Fair model selection: score every window/method on the same
                    # targets, each of which has at least the maximum 15-game history.
                    if len(prior_h) >= max(WINDOWS) and len(prior_a) >= max(WINDOWS):
                        common_output[(window, method)].append(prediction)
        # Update histories only after every game in this timestamp batch
        # has been forecast, so no same-time result leaks into another forecast.
        for item in batch:
            event, stats = item["event"], item["stats"]
            for code in (event["homeCode"], event["awayCode"]):
                row = _team_row(event, stats, code)
                if row:
                    histories[code].insert(0, row)
    comparisons = {}
    for (window, method), rows in output.items():
        metrics = forecast_metrics(rows)
        comparisons[f"last_{window}_{method}"] = {
            **metrics, "window": window, "adjustment": method,
            "first_target": rows[0]["date"] if rows else None,
            "last_target": rows[-1]["date"] if rows else None
        }
    common_comparisons = {}
    for (window, method), rows in common_output.items():
        metrics = forecast_metrics(rows)
        common_comparisons[f"last_{window}_{method}"] = {
            **metrics, "window": window, "adjustment": method,
            "first_target": rows[0]["date"] if rows else None,
            "last_target": rows[-1]["date"] if rows else None
        }
    # Every model variant must share the exact same chronological test cohort.
    common_sizes = {v["sample_size"] for v in common_comparisons.values()}
    common_dates = { (v["first_target"], v["last_target"]) for v in common_comparisons.values() }
    common_is_comparable = len(common_sizes) <= 1 and len(common_dates) <= 1
    ranked = sorted(
        (v for v in common_comparisons.values()
         if common_is_comparable and v["sample_size"] >= 20 and v["mae"] is not None),
        key=lambda v: v["mae"]
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "evaluated" if ranked else "insufficient_sample",
        "methodology": "Walk-forward: each game is forecast using only strictly earlier completed games; at least the full selected window of prior games per team (5, 10 or 15). Pace and efficiency use exactly that rolling window. League ORtg is calculated from prior observations only.",
        "windows": list(WINDOWS), "minimum_prior_games_per_team": "equal_to_each_tested_window", "adjustments": list(METHODS),
        "games_archived": len(ordered), "comparisons": comparisons,
        "common_cohort": {
            "definition": "All nine window/adjustment combinations are evaluated on the same targets, each with at least 15 prior games per team.",
            "sample_size": next(iter(common_sizes)) if len(common_sizes) == 1 else 0,
            "first_target": next(iter(common_dates))[0] if len(common_dates) == 1 else None,
            "last_target": next(iter(common_dates))[1] if len(common_dates) == 1 else None,
            "comparable": common_is_comparable,
            "comparisons": common_comparisons
        },
        "best_by_mae": ranked[0] if ranked else None,
        "limitations": [
            "No historical Polymarket lines or prices are reconstructed; ROI, win rate and CLV are not evaluated.",
            "No venue split, rest adjustment, injury or lineup data in this research baseline.",
            "This is an initial ESPN-boxscore research comparison, not proof of betting profitability."
        ]
    }


def run(events):
    archive = update_archive(events)
    report = evaluate_archive(archive)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("Walk-forward:", report["status"], "archived:", report["games_archived"])
    return report


if __name__ == "__main__":
    from quant_pipeline import scoreboard_season, extract_events, SEASON_START
    end = datetime.now(timezone.utc).strftime("%Y%m%d")
    raw, failures = scoreboard_season(SEASON_START, end)
    run(extract_events({"events": raw}))
