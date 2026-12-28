"""JUPITER 0.1 — auditable NBA player projection foundations.

This module is deliberately dependency-free and does not modify VÉNUS or NEPTUNE.
It builds strictly pre-game player profiles from normalized game logs, estimates
minutes, and creates transparent rate-based baselines. It does not claim calibrated
OVER/UNDER probabilities; those require a separate, chronologically validated
distribution model.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import math
from typing import Any, Iterable, Mapping

MODEL_VERSION = "jupiter-foundation-0.1"
STAT_KEYS = ("points", "rebounds", "assists", "three_pointers_made",
             "steals", "blocks", "turnovers")
WINDOWS = (5, 10, 20)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None


def normalize_game_log(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """Normalize one already-parsed player box-score row.

    Required: player_id, game_date, minutes. Stats are optional but remain None
    when absent; zero is preserved as a genuine observed value.
    """
    if not isinstance(row, Mapping):
        return None
    player_id = str(row.get("player_id") or "").strip()
    game_day = _date(row.get("game_date"))
    minutes = _number(row.get("minutes"))
    if not player_id or game_day is None or minutes is None or minutes < 0 or minutes > 65:
        return None
    out = {
        "player_id": player_id,
        "player_name": str(row.get("player_name") or ""),
        "game_date": game_day.isoformat(),
        "team_id": str(row.get("team_id") or ""),
        "opponent_id": str(row.get("opponent_id") or ""),
        "is_home": row.get("is_home") if isinstance(row.get("is_home"), bool) else None,
        "started": row.get("started") if isinstance(row.get("started"), bool) else None,
        "minutes": minutes,
    }
    for key in STAT_KEYS:
        value = _number(row.get(key))
        out[key] = value if value is not None and value >= 0 else None
    return out


def _mean(values: Iterable[float]) -> float | None:
    vals = list(values)
    return sum(vals) / len(vals) if vals else None


def _weighted_mean(values: list[float], half_life: float = 10.0) -> float | None:
    """Recency-weighted mean; values must be newest first."""
    if not values:
        return None
    weights = [0.5 ** (i / half_life) for i in range(len(values))]
    return sum(v * w for v, w in zip(values, weights)) / sum(weights)


def _recent(rows: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    return rows[:n]


def build_player_profile(
    game_logs: Iterable[Mapping[str, Any]],
    *,
    player_id: str,
    as_of: str | date,
) -> dict[str, Any]:
    """Build a point-in-time profile using games strictly before as_of.

    Duplicate player/game rows are removed deterministically. Logs are sorted
    newest-first after filtering. No future game can leak into the profile.
    """
    cutoff = _date(as_of)
    if cutoff is None:
        raise ValueError("as_of must be a valid ISO date")
    normalized = []
    seen: set[tuple[str, str]] = set()
    for raw in game_logs:
        row = normalize_game_log(raw)
        if not row or row["player_id"] != str(player_id):
            continue
        day = _date(row["game_date"])
        if day is None or day >= cutoff:
            continue
        key = (row["player_id"], row["game_date"])
        if key in seen:
            continue
        seen.add(key)
        normalized.append(row)
    normalized.sort(key=lambda r: r["game_date"], reverse=True)

    windows: dict[str, Any] = {}
    for n in WINDOWS:
        subset = _recent(normalized, n)
        windows[str(n)] = {
            "games": len(subset),
            "minutes_per_game": _mean(r["minutes"] for r in subset),
            "stats_per_game": {
                stat: _mean(r[stat] for r in subset if r[stat] is not None)
                for stat in STAT_KEYS
            },
        }

    season = {
        "games": len(normalized),
        "minutes_per_game": _mean(r["minutes"] for r in normalized),
        "stats_per_game": {
            stat: _mean(r[stat] for r in normalized if r[stat] is not None)
            for stat in STAT_KEYS
        },
    }
    rates = {}
    for stat in STAT_KEYS:
        pairs = [(r[stat] / r["minutes"], r["minutes"])
                 for r in normalized if r[stat] is not None and r["minutes"] > 0]
        rates[stat] = {
            "per_minute_season": _mean(rate for rate, _ in pairs),
            "per_36_season": 36 * _mean(rate for rate, _ in pairs) if pairs else None,
            "per_minute_recent_10": _weighted_mean(
                [r[stat] / r["minutes"] for r in normalized[:10]
                 if r[stat] is not None and r["minutes"] > 0]
            ),
        }

    return {
        "model_version": MODEL_VERSION,
        "player_id": str(player_id),
        "as_of": cutoff.isoformat(),
        "games_available": len(normalized),
        "latest_game_date": normalized[0]["game_date"] if normalized else None,
        "season": season,
        "windows": windows,
        "rates": rates,
        "recent_game_logs": normalized[:20],
        "data_status": "READY" if len(normalized) >= 10 else "LOW_SAMPLE",
    }


def estimate_minutes(
    profile: Mapping[str, Any],
    *,
    expected_role: str | None = None,
    expected_minutes_override: float | None = None,
) -> dict[str, Any]:
    """Estimate minutes from recent workload shrunk toward season workload.

    Role changes must be explicit inputs. This function never assumes that an
    absent teammate's minutes transfer one-for-one to another player.
    """
    season = profile.get("season") or {}
    windows = profile.get("windows") or {}
    season_min = _number(season.get("minutes_per_game"))
    last5 = _number((windows.get("5") or {}).get("minutes_per_game"))
    last10 = _number((windows.get("10") or {}).get("minutes_per_game"))
    last20 = _number((windows.get("20") or {}).get("minutes_per_game"))

    if expected_minutes_override is not None:
        override = _number(expected_minutes_override)
        if override is None or not 0 <= override <= 48:
            raise ValueError("expected_minutes_override must be between 0 and 48")
        projected = override
        method = "explicit_rotation_override"
    elif season_min is None:
        return {"available": False, "reason": "insufficient_minutes_history"}
    else:
        # Use a season anchor plus a modest recency blend. Sparse recent samples
        # naturally fall back to the available season value.
        recent = last10 if last10 is not None else last20
        if recent is None:
            projected, method = season_min, "season_only"
        else:
            recent_weight = min(0.55, (int(profile.get("games_available") or 0) / 20) * 0.55)
            projected = (1 - recent_weight) * season_min + recent_weight * recent
            method = "season_recent_shrinkage"

    projected = max(0.0, min(48.0, projected))
    return {
        "available": True,
        "projected_minutes": round(projected, 3),
        "season_minutes": round(season_min, 3) if season_min is not None else None,
        "last_5_minutes": round(last5, 3) if last5 is not None else None,
        "last_10_minutes": round(last10, 3) if last10 is not None else None,
        "last_20_minutes": round(last20, 3) if last20 is not None else None,
        "expected_role": expected_role,
        "method": method,
        "uncertainty_status": "NOT_CALIBRATED",
    }


def project_player_stats(
    profile: Mapping[str, Any],
    *,
    minutes_projection: Mapping[str, Any],
    context_multipliers: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Create transparent mean projections for the seven initial box-score stats.

    Recent per-minute rates are shrunk toward season rates using an 8-game prior.
    Optional contextual multipliers are accepted only when explicitly supplied,
    validated and bounded [0.80, 1.20]. No hidden matchup/injury assumptions.
    """
    if not minutes_projection.get("available"):
        return {"available": False, "reason": "minutes_projection_unavailable"}
    minutes = _number(minutes_projection.get("projected_minutes"))
    if minutes is None or not 0 <= minutes <= 48:
        return {"available": False, "reason": "invalid_minutes_projection"}

    multipliers = context_multipliers or {}
    projections = {}
    for stat in STAT_KEYS:
        rate_data = (profile.get("rates") or {}).get(stat) or {}
        season_rate = _number(rate_data.get("per_minute_season"))
        recent_rate = _number(rate_data.get("per_minute_recent_10"))
        if season_rate is None:
            projections[stat] = {
                "available": False,
                "reason": "no_observed_stat_history",
                "mean": None,
            }
            continue
        # Estimate sample count from valid observations; prior strength is
        # deliberately conservative until walk-forward tuning is possible.
        games = int(profile.get("games_available") or 0)
        recent_weight = min(0.60, games / (games + 8.0)) if recent_rate is not None else 0.0
        rate = (1 - recent_weight) * season_rate + recent_weight * recent_rate
        multiplier = _number(multipliers.get(stat))
        if multiplier is None:
            multiplier = 1.0
        if not 0.80 <= multiplier <= 1.20:
            raise ValueError(f"context multiplier for {stat} must be between 0.80 and 1.20")
        mean = max(0.0, minutes * rate * multiplier)
        projections[stat] = {
            "available": True,
            "mean": round(mean, 3),
            "rate_per_minute": round(rate, 6),
            "rate_per_36": round(rate * 36, 3),
            "context_multiplier": multiplier,
            "method": "minutes_x_shrunk_rate",
            "probabilities": None,
            "distribution_status": "NOT_CALIBRATED",
        }

    return {
        "available": True,
        "model_version": MODEL_VERSION,
        "player_id": profile.get("player_id"),
        "as_of": profile.get("as_of"),
        "minutes": dict(minutes_projection),
        "stats": projections,
        "status": "BASELINE_ONLY_NOT_FOR_BETTING",
    }


def project_player(
    game_logs: Iterable[Mapping[str, Any]],
    *,
    player_id: str,
    as_of: str | date,
    expected_role: str | None = None,
    expected_minutes_override: float | None = None,
    context_multipliers: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Convenience entry point for a strictly pre-game baseline projection."""
    profile = build_player_profile(game_logs, player_id=player_id, as_of=as_of)
    minutes = estimate_minutes(
        profile,
        expected_role=expected_role,
        expected_minutes_override=expected_minutes_override,
    )
    projection = project_player_stats(
        profile, minutes_projection=minutes,
        context_multipliers=context_multipliers,
    )
    return {"profile": profile, "projection": projection}
