"""Transparent rolling-window and opponent-adjustment comparison helpers."""
from __future__ import annotations
import math


def rolling_mean(rows, field, window, minimum=1):
    """Average the newest-first window; rows must predate the forecast."""
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer")
    values = [r.get(field) for r in rows[:window]
              if isinstance(r.get(field), (int, float)) and math.isfinite(r[field])]
    return sum(values) / len(values) if len(values) >= minimum else None


def adjusted_efficiency(team_ortg, opponent_drtg, league_ortg, method="multiplicative"):
    values = (team_ortg, opponent_drtg, league_ortg)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in values):
        return None
    if method == "multiplicative":
        return team_ortg * opponent_drtg / league_ortg
    if method == "additive":
        return team_ortg + opponent_drtg - league_ortg
    if method == "blend":
        return (team_ortg + opponent_drtg) / 2.0
    raise ValueError("unknown adjustment method")


def forecast_metrics(predictions):
    errors = []
    for row in predictions:
        p, a = row.get("projected_total"), row.get("actual_total")
        if (isinstance(p, (int, float)) and math.isfinite(p)
                and isinstance(a, (int, float)) and math.isfinite(a)):
            errors.append(float(p) - float(a))
    if not errors:
        return {"sample_size": 0, "mae": None, "rmse": None, "mean_bias": None}
    return {"sample_size": len(errors), "mae": sum(abs(e) for e in errors) / len(errors),
            "rmse": math.sqrt(sum(e * e for e in errors) / len(errors)),
            "mean_bias": sum(errors) / len(errors)}
