#!/usr/bin/env python3
"""Lightweight intraday NEPTUNE refresh.

Uses the latest validated team cache plus a narrow ESPN date window and Polymarket
Gamma. It deliberately does not rebuild season history, team box-score cache, or
walk-forward archives; those remain the responsibility of the daily full pipeline.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import quant_pipeline as qp
from injury_reports import record_reports
from model_factory import probabilities as mixture_probabilities

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ET = ZoneInfo("America/New_York")
MAX_CACHE_AGE_HOURS = 36


def _load_cache(now):
    if not qp.CACHE.exists():
        raise RuntimeError("Team ratings cache missing; run the full daily pipeline first.")
    cache = json.loads(qp.CACHE.read_text(encoding="utf-8"))
    generated = datetime.fromisoformat(str(cache.get("generated_at", "")).replace("Z", "+00:00"))
    age_hours = (now - generated).total_seconds() / 3600
    if not cache.get("teams") or cache.get("stats_parser_version") not in (6, qp.STATS_VERSION):
        raise RuntimeError("Team ratings cache schema/version is not validated.")
    if age_hours > MAX_CACHE_AGE_HOURS:
        raise RuntimeError(f"Team ratings cache stale ({age_hours:.1f}h); full refresh required.")
    return cache, age_hours


def _scoreboard_window(now):
    today = now.astimezone(ET).date()
    labels = [(today + timedelta(days=offset)).strftime("%Y%m%d") for offset in (-1, 0, 1)]
    events, failures = {}, []
    for label in labels:
        try:
            board = qp.scoreboard(label)
            for event in board.get("events", []) or []:
                event_id = str(event.get("id") or "")
                if event_id:
                    events[event_id] = event
        except Exception as exc:
            failures.append({"date": label, "error": str(exc)[:180]})
    if not events:
        raise RuntimeError("No ESPN events available in the intraday date window.")
    return qp.extract_events({"events": list(events.values())}), labels, failures


def build_intraday(now=None):
    now = now or datetime.now(timezone.utc)
    cache, cache_age = _load_cache(now)
    events, requested_dates, scoreboard_failures = _scoreboard_window(now)

    source_status = {
        "espn": {
            "status": "partial" if scoreboard_failures else "connected",
            "events": len(events),
            "dates_requested": requested_dates,
            "failures": scoreboard_failures,
        },
        "team_stats": {
            "status": "connected",
            "teams": len(cache.get("teams", {})),
            "cache_generated_at": cache.get("generated_at"),
            "cache_age_hours": round(cache_age, 2),
        },
        "polymarket": {"status": "unavailable"},
        "pipeline": {"mode": "intraday_lightweight", "season_rebuild": False, "walk_forward_rebuild": False},
    }

    markets = []
    try:
        markets = qp.fetch_polymarket_markets()
        source_status["polymarket"] = {
            "status": "connected",
            "markets_scanned": len(markets),
        }
    except Exception as exc:
        source_status["polymarket"] = {"status": "error", "error": str(exc)[:180]}

    # Research archive only: a failure here must never block the market refresh.
    try:
        source_status["injuries"] = record_reports(now)
    except Exception as exc:
        source_status["injuries"] = {"status": "error", "error": str(exc)[:180]}

    prior = {}
    if qp.BACKTEST.exists():
        try:
            prior = json.loads(qp.BACKTEST.read_text(encoding="utf-8"))
        except Exception:
            prior = {}
    try:
        qp.SIGMA = float(prior.get("sigma_shrunk") or 18.5)
    except (TypeError, ValueError):
        qp.SIGMA = 18.5
    readiness = bool((prior.get("readiness") or {}).get("ready"))
    calibration_curve = prior.get("calibration_curve") or []

    source_status["venus"] = qp.open_venus(events, now)
    print("VENUS:", source_status["venus"])
    games = []
    for raw_game in events:
        game = dict(raw_game)
        initial_market_status = "not_applicable_completed" if game.get("completed") else "not_found_in_scanned_markets"
        game.update({
            "marketLine": None, "overProbability": None, "marketName": None,
            "marketUrl": None, "volume": None, "market_id": None, "marketMatched": False,
            "marketMatchStatus": initial_market_status,
        })
        matched = qp.market_for(markets, game["homeCode"], game["awayCode"], game.get("date"), live=game.get("state") == "in") if markets else None
        if matched:
            game.update({
                "marketLine": matched.get("line"),
                "overProbability": matched.get("over_probability"),
                "marketName": matched.get("question"),
                "marketDescription": matched.get("market_description"),
                "marketSportsType": matched.get("sports_market_type"),
                "marketOutcomes": matched.get("outcomes"),
                "marketOutcomePrices": matched.get("outcome_prices"),
                "marketUrl": matched.get("url"),
                "volume": matched.get("volume"),
                "market_id": matched.get("market_id"),
                "marketDate": matched.get("market_date"),
                "marketCandidateCount": matched.get("candidate_count"),
                "marketAlternativeIds": matched.get("alternative_market_ids", []),
                "marketOtherPrices": matched.get("other_prices"),
                "marketSelectionMethod": matched.get("selection_method"),
                "marketUpdatedAt": matched.get("market_updated_at"),
                "priceSource": matched.get("price_source"),
                "priceSourceTimestampUtc": matched.get("price_source_timestamp_utc"),
                "marketMatched": True,
                "marketMatchStatus": "identity_date_unique_price_verified" if matched.get("over_probability") is not None else "identity_date_unique_price_missing",
            })
        model = qp.project(game, cache["teams"], events, cache.get("league_avg_total")) if not game.get("completed") else {
            "available": False, "reason": "Match déjà terminé."
        }
        if model.get("available") and game.get("marketLine") is not None:
            probs = mixture_probabilities(model, game["marketLine"])
            raw_pct = probs.get("over_prob") * 100 if probs.get("over_prob") is not None else None
            model["over_probability_normal_pct"] = raw_pct
            model["probability_status"] = probs.get("probability_status", "UNAVAILABLE")
            if readiness and raw_pct is not None:
                band = next((b for b in calibration_curve
                    if b.get("observed_rate") is not None and b.get("count", 0) >= 5
                    and int(b["range"].split("-")[0]) <= raw_pct
                    < int(b["range"].split("-")[1].replace("%", ""))), None)
                if band:
                    model["over_probability_normal_pct"] = round(float(band["observed_rate"]) * 100, 2)
                    model["probability_status"] = "empirically_calibrated"
            model["under_probability_normal_pct"] = round(100 - model["over_probability_normal_pct"], 2)
            model["edge_points"] = round(model["projected_total"] - game["marketLine"], 2)
        else:
            model["probability_status"] = "unavailable"
        game["model"] = model
        game["homeBackToBack"] = model.get("home_rest_days") == 1 if model.get("home_rest_days") is not None else None
        game["awayBackToBack"] = model.get("away_rest_days") == 1 if model.get("away_rest_days") is not None else None
        games.append(game)

    market_audit = [
        {
            "espn_event_id": game.get("id"),
            "game_date": game.get("date"),
            "home": game.get("homeCode"),
            "away": game.get("awayCode"),
            "status": game.get("marketMatchStatus"),
            "market_id": game.get("market_id"),
            "market_date": game.get("marketDate"),
            "captured_at_utc": now.isoformat(),
            "market_updated_at": game.get("marketUpdatedAt"),
            "price_source": game.get("priceSource"),
            "price_source_timestamp_utc": game.get("priceSourceTimestampUtc"),
            "price_timestamp_status": "source_timestamp_unavailable" if game.get("priceSource") else "price_unavailable",
            "candidate_count": game.get("marketCandidateCount"),
            "alternative_market_ids": game.get("marketAlternativeIds", []),
            "selection_method": game.get("marketSelectionMethod"),
            "market_name": game.get("marketName"),
            "market_description": game.get("marketDescription"),
            "sports_market_type": game.get("marketSportsType"),
            "outcomes": game.get("marketOutcomes"),
            "outcome_prices": game.get("marketOutcomePrices"),
            "market_line": game.get("marketLine"),
            "over_price_pct": game.get("overProbability"),
            "volume_24h": game.get("volume"),
        }
        for game in games
    ]
    matched_count = sum(game.get("marketMatched") is True for game in games)
    price_verified_count = sum(game.get("marketMatchStatus") == "identity_date_unique_price_verified" for game in games)
    completed_excluded_count = sum(game.get("marketMatchStatus") == "not_applicable_completed" for game in games)
    unmatched_or_ambiguous_count = sum(game.get("marketMatchStatus") == "not_found_in_scanned_markets" for game in games)
    source_status["polymarket"].update({
        "matched_fixtures": matched_count,
        "price_verified_fixtures": price_verified_count,
        "unmatched_or_ambiguous_fixtures": unmatched_or_ambiguous_count,
        "completed_fixtures_excluded": completed_excluded_count,
        "coverage_total_fixtures": len(games),
    })
    qp.flag_unmatched(source_status["polymarket"], markets, games)

    pregame_games = [game for game in games if game.get("state") == "pre" and not game.get("completed")]
    report = qp.capture_ledger(pregame_games, now)
    thresholds = report.get("edge_thresholds") or {}
    for game in games:
        model = game.get("model", {})
        edge = model.get("edge_points")
        if report.get("readiness", {}).get("ready") and isinstance(edge, (int, float)):
            absolute = abs(edge)
            model["tier"] = (
                "S-TIER" if absolute >= (thresholds.get("s") or 1e9)
                else "A-TIER" if absolute >= (thresholds.get("a") or 1e9)
                else "B-TIER" if absolute >= (thresholds.get("b") or 1e9)
                else None
            )
        else:
            model["tier"] = "MODE CALIBRATION"

    snapshot = {
        "schema_version": 3,
        "generated_at": now.isoformat(),
        "timezone": "UTC",
        "sources": source_status,
        "games": games,
        "market_audit": market_audit,
        "team_ratings": cache.get("teams", {}),
        "backtest": report,
        "model": {
            "pregame_projection": "venus_2_memory_form_luna",
            "probability": "regulation_overtime_mixture_prior_or_validated_calibration",
            "pipeline_mode": "intraday_lightweight",
            "note": "Intraday refresh uses the validated team cache; season archive and walk-forward are refreshed only by the full daily pipeline.",
        },
    }
    DATA.mkdir(exist_ok=True)
    qp.OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Intraday feed: {len(games)} games; identity/date-verified market matches: {matched_count}; price-verified: {price_verified_count}")
    for item in market_audit:
        if item["market_id"]:
            print("MARKET_AUDIT", json.dumps(item, ensure_ascii=False, sort_keys=True))
    return snapshot


if __name__ == "__main__":
    build_intraday()
