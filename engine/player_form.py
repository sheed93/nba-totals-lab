"""JUPITER form snapshot 0.1 — descriptive, point-in-time, non-probabilistic."""
from __future__ import annotations

from datetime import date, datetime
import math
from typing import Any, Iterable, Mapping

from jupiter_engine import STAT_KEYS, normalize_game_log


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _pct_change(current: float | None, baseline: float | None) -> float | None:
    if current is None or baseline is None or abs(baseline) < 1e-9:
        return None
    return (current / baseline - 1.0) * 100.0


def _cv(values: list[float]) -> float | None:
    avg = _mean(values)
    if avg is None or abs(avg) < 1e-9 or len(values) < 3:
        return None
    variance = sum((x - avg) ** 2 for x in values) / len(values)
    return math.sqrt(variance) / abs(avg)


def build_form_snapshot(
    game_logs: Iterable[Mapping[str, Any]],
    *,
    player_id: str,
    as_of: str | date,
    recent_window: int = 5,
    baseline_window: int = 15,
) -> dict[str, Any]:
    """Compare recent production with the immediately preceding baseline window.

    Only games strictly before as_of are included. This is a descriptive trend
    report, not a probability model and not a betting signal.
    """
    cutoff = date.fromisoformat(as_of[:10]) if isinstance(as_of, str) else as_of
    if recent_window < 3 or baseline_window < 5:
        raise ValueError("recent_window must be >=3 and baseline_window >=5")

    rows = []
    seen = set()
    for raw in game_logs:
        row = normalize_game_log(raw)
        if not row or row["player_id"] != str(player_id):
            continue
        day = date.fromisoformat(row["game_date"])
        if day >= cutoff or row["minutes"] <= 0:
            continue
        key = (row["player_id"], row["game_date"])
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
    rows.sort(key=lambda r: r["game_date"], reverse=True)

    recent = rows[:recent_window]
    baseline = rows[recent_window:recent_window + baseline_window]
    metrics: dict[str, Any] = {}
    directions = []

    for key in ("minutes",) + STAT_KEYS:
        def values(group: list[dict[str, Any]], per_minute: bool = False) -> list[float]:
            result = []
            for row in group:
                value = row.get(key)
                if value is None:
                    continue
                result.append(value / row["minutes"] if per_minute and row["minutes"] > 0 else value)
            return result

        recent_raw, baseline_raw = values(recent), values(baseline)
        recent_rate, baseline_rate = values(recent, True), values(baseline, True)
        raw_change = _pct_change(_mean(recent_raw), _mean(baseline_raw))
        rate_change = _pct_change(_mean(recent_rate), _mean(baseline_rate))
        metric = {
            "recent_games_with_data": len(recent_raw),
            "baseline_games_with_data": len(baseline_raw),
            "recent_per_game": round(_mean(recent_raw), 3) if recent_raw else None,
            "baseline_per_game": round(_mean(baseline_raw), 3) if baseline_raw else None,
            "recent_per_minute": round(_mean(recent_rate), 6) if recent_rate else None,
            "baseline_per_minute": round(_mean(baseline_rate), 6) if baseline_rate else None,
            "per_game_change_pct": round(raw_change, 2) if raw_change is not None else None,
            "per_minute_change_pct": round(rate_change, 2) if rate_change is not None else None,
            "recent_cv": round(_cv(recent_raw), 4) if _cv(recent_raw) is not None else None,
        }
        metrics[key] = metric
        if key in {"minutes", "points", "rebounds", "assists"} and rate_change is not None:
            if rate_change >= 10:
                directions.append(1)
            elif rate_change <= -10:
                directions.append(-1)

    enough = len(recent) >= recent_window and len(baseline) >= 5
    if not enough:
        label = "INSUFFICIENT_DATA"
    elif len(directions) >= 2 and sum(directions) >= 2:
        label = "RISING"
    elif len(directions) >= 2 and sum(directions) <= -2:
        label = "FALLING"
    elif len(directions) >= 2 and abs(sum(directions)) <= 1:
        label = "MIXED_OR_STABLE"
    else:
        label = "NO_CLEAR_SIGNAL"

    return {
        "player_id": str(player_id),
        "as_of": cutoff.isoformat(),
        "recent_window": recent_window,
        "baseline_window": baseline_window,
        "recent_games": len(recent),
        "baseline_games": len(baseline),
        "metrics": metrics,
        "form_label": label,
        "form_status": "DESCRIPTIVE_UNCALIBRATED",
        "limitations": [
            "Does not yet adjust for opponent strength, role, lineup, injury or pace.",
            "Per-minute rates separate workload from efficiency but do not explain causality.",
            "Labels are exploratory and must not be used as betting probabilities.",
        ],
    }
