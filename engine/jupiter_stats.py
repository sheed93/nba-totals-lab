"""JUPITER 1.0 descriptive player statistics from normalized player-game facts.

All rates are computed from summed numerators/denominators over a window. Missing
inputs stay unavailable. This module does not estimate opponent-adjusted or
possession-based metrics unless their required inputs are explicitly supplied.
"""
from __future__ import annotations
from datetime import datetime, timezone
from math import sqrt
from statistics import mean, pstdev
from typing import Any, Iterable, Mapping, Sequence

COUNT_STATS = (
    "points", "rebounds", "offensive_rebounds", "defensive_rebounds",
    "assists", "steals", "blocks", "turnovers", "personal_fouls",
    "three_pointers_made", "three_pointers_attempted",
    "field_goals_made", "field_goals_attempted",
    "free_throws_made", "free_throws_attempted", "plus_minus",
)
NONNEGATIVE_STATS = set(COUNT_STATS) - {"plus_minus"}

def _dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        out = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return out if out.tzinfo else out.replace(tzinfo=timezone.utc)
    except ValueError:
        return None

def _finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and abs(out) != float("inf") else None

def _ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator

def _sum_known(rows: Sequence[Mapping[str, Any]], key: str) -> tuple[float | None, int]:
    values = [_finite((r.get("stats") or {}).get(key)) for r in rows]
    known = [v for v in values if v is not None]
    return (sum(known) if known else None, len(known))

def _sample_sd(values: Sequence[float]) -> float | None:
    return pstdev(values) if len(values) > 1 else None

def validate_boxscore_fact(fact: Mapping[str, Any]) -> list[str]:
    """Return quality warnings; invalid required identity/minutes raises."""
    for key in ("player_id", "game_id", "team_id", "game_date_utc"):
        if fact.get(key) in (None, ""):
            raise ValueError("missing_fact_field:" + key)
    if _dt(fact.get("game_date_utc")) is None:
        raise ValueError("invalid_game_date_utc")
    seconds = fact.get("minutes_seconds")
    if isinstance(seconds, bool) or not isinstance(seconds, int) or not 0 <= seconds <= 3900:
        raise ValueError("invalid_minutes_seconds")
    stats = fact.get("stats") or {}
    if not isinstance(stats, Mapping):
        raise ValueError("stats_must_be_object")
    warnings = []
    for key, value in stats.items():
        number = _finite(value)
        if value is not None and number is None:
            raise ValueError("invalid_stat:" + str(key))
        if number is not None and key in NONNEGATIVE_STATS and number < 0:
            raise ValueError("negative_stat:" + str(key))
    fgm, fga = _finite(stats.get("field_goals_made")), _finite(stats.get("field_goals_attempted"))
    tpm, tpa = _finite(stats.get("three_pointers_made")), _finite(stats.get("three_pointers_attempted"))
    ftm, fta = _finite(stats.get("free_throws_made")), _finite(stats.get("free_throws_attempted"))
    if fgm is not None and fga is not None and fgm > fga: warnings.append("FGM_EXCEEDS_FGA")
    if tpm is not None and tpa is not None and tpm > tpa: warnings.append("3PM_EXCEEDS_3PA")
    if ftm is not None and fta is not None and ftm > fta: warnings.append("FTM_EXCEEDS_FTA")
    if fgm is not None and tpm is not None and tpm > fgm: warnings.append("3PM_EXCEEDS_FGM")
    if fga is not None and tpa is not None and tpa > fga: warnings.append("3PA_EXCEEDS_FGA")
    return warnings

def _window_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    count = len(rows)
    minutes_values = [r["minutes_seconds"] / 60 for r in rows]
    total_minutes = sum(minutes_values)
    totals, observed = {}, {}
    for stat in COUNT_STATS:
        totals[stat], observed[stat] = _sum_known(rows, stat)
    games_with_minutes = sum(1 for r in rows if r["minutes_seconds"] > 0)
    per_game = {}
    per36 = {}
    volatility = {}
    for stat in COUNT_STATS:
        total = totals[stat]
        n = observed[stat]
        per_game[stat] = total / n if total is not None and n else None
        per36[stat] = (total / total_minutes * 36
                       if total is not None and total_minutes > 0 and n == count else None)
        vals = [_finite((r.get("stats") or {}).get(stat)) for r in rows]
        volatility[stat] = _sample_sd([v for v in vals if v is not None])
    def complete(stat: str) -> float | None:
        return totals[stat] if observed[stat] == count else None
    fgm, fga = complete("field_goals_made"), complete("field_goals_attempted")
    tpm, tpa = complete("three_pointers_made"), complete("three_pointers_attempted")
    ftm, fta = complete("free_throws_made"), complete("free_throws_attempted")
    points = complete("points")
    fg_pct = _ratio(fgm, fga)
    three_pct = _ratio(tpm, tpa)
    ft_pct = _ratio(ftm, fta)
    efg_pct = _ratio((fgm + .5*tpm) if fgm is not None and tpm is not None else None, fga)
    ts_pct = _ratio(points, 2*(fga + .44*fta) if fga is not None and fta is not None else None)
    three_rate = _ratio(tpa, fga)
    free_throw_rate = _ratio(fta, fga)
    assist_turnover = _ratio(totals["assists"], totals["turnovers"])
    return {
        "games": count, "games_with_minutes": games_with_minutes,
        "total_minutes": round(total_minutes, 3),
        "minutes_per_game": total_minutes/count if count else None,
        "totals": totals, "observations": observed,
        "per_game": per_game, "per36": per36, "volatility": volatility,
        "shooting": {"field_goal_pct": fg_pct, "three_point_pct": three_pct,
                     "free_throw_pct": ft_pct, "effective_field_goal_pct": efg_pct,
                     "true_shooting_pct": ts_pct, "three_point_attempt_rate": three_rate,
                     "free_throw_attempt_rate": free_throw_rate},
        "playmaking": {"assist_to_turnover_ratio": assist_turnover},
        "status": "DESCRIPTIVE_WINDOW",
    }

def build_player_stat_profile(
    facts: Iterable[Mapping[str, Any]], *, player_id: str, as_of_utc: str,
    season_id: str | None = None, windows: Sequence[int] = (5, 10, 20, 30),
) -> dict[str, Any]:
    """Build chronological, point-in-time descriptive statistics for one player."""
    cutoff = _dt(as_of_utc)
    if cutoff is None:
        raise ValueError("invalid_as_of_utc")
    if any(isinstance(n, bool) or not isinstance(n, int) or n <= 0 for n in windows):
        raise ValueError("windows_must_be_positive_integers")
    selected, seen, warnings = [], set(), []
    for raw in facts:
        if str(raw.get("player_id")) != str(player_id):
            continue
        game_at = _dt(raw.get("game_date_utc"))
        ingested = _dt(raw.get("ingested_at_utc"))
        published = _dt(raw.get("source_published_at") or raw.get("source_updated_at") or raw.get("ingested_at_utc"))
        if not game_at or not ingested or not published:
            continue
        if game_at >= cutoff or ingested > cutoff or published > cutoff:
            continue
        if season_id is not None and str(raw.get("season_id")) != str(season_id):
            continue
        game_id = str(raw.get("game_id") or "")
        if not game_id or game_id in seen:
            continue
        row_warnings = validate_boxscore_fact(raw)
        if row_warnings:
            warnings.extend({"game_id": game_id, "warning": w} for w in row_warnings)
        row = dict(raw)
        row["_game_at"] = game_at
        selected.append(row)
        seen.add(game_id)
    selected.sort(key=lambda r: (r["_game_at"], str(r["game_id"])), reverse=True)
    windows_out = {str(n): _window_metrics(selected[:n]) for n in sorted(set(windows))}
    full = _window_metrics(selected)
    # Compare the latest ten with the preceding twenty only when both samples exist.
    recent = selected[:10]
    prior = selected[10:30]
    trend = {}
    for stat in ("points", "rebounds", "assists", "three_pointers_made", "steals", "blocks", "turnovers"):
        r = _window_metrics(recent)["per36"].get(stat) if recent else None
        p = _window_metrics(prior)["per36"].get(stat) if prior else None
        trend[stat] = {"recent_10_per36": r, "prior_20_per36": p,
                       "delta_per36": r-p if r is not None and p is not None else None,
                       "status": "COMPARABLE_WINDOWS" if r is not None and p is not None else "INSUFFICIENT_HISTORY"}
    return {
        "model_version": "jupiter-1.0.0-candidate",
        "player_id": str(player_id), "as_of_utc": cutoff.isoformat(),
        "season_filter": season_id, "games_in_scope": len(selected),
        "latest_game_id": selected[0]["game_id"] if selected else None,
        "windows": windows_out, "scope_total": full,
        "trend": trend,
        "quality": {
            "status": "ADEQUATE_DESCRIPTIVE_SAMPLE" if len(selected) >= 20 else "LIMITED_SAMPLE" if selected else "NO_ELIGIBLE_GAMES",
            "sample_games": len(selected), "warnings": warnings,
            "league_completeness": "NOT_ESTABLISHED",
            "metrics_not_computed_without_inputs": [
                "usage_percentage", "offensive_rating", "defensive_rating",
                "rebound_percentage", "assist_percentage", "pace_adjusted_metrics",
                "opponent_adjusted_metrics",
            ],
        },
    }
