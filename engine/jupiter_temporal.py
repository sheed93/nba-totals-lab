"""JUPITER 1.0 candidate core: point-in-time player and team intelligence.

Dependency-free reference implementation. It deliberately refuses to manufacture
injury, role, roster, age or calibration facts. Production use requires validated
source adapters and walk-forward gates described in JUPITER_MODEL_BLUEPRINT.md.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import math
import random
from statistics import mean, pstdev
from typing import Any, Iterable, Mapping, Sequence

MODEL_VERSION = "jupiter-1.0.0-candidate"
STATS = ("points", "rebounds", "assists", "three_pointers_made",
         "steals", "blocks", "turnovers")


def _dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        try:
            return datetime.fromisoformat(value[:10]).replace(tzinfo=timezone.utc)
        except ValueError:
            return None


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)
        return out if math.isfinite(out) else None
    except (TypeError, ValueError):
        return None


def eligible_as_of(record: Mapping[str, Any], cutoff: str | datetime) -> bool:
    """Both real-world validity and publication must be known at cutoff."""
    t = _dt(cutoff)
    valid = _dt(record.get("effective_at") or record.get("valid_from") or record.get("game_end_at"))
    observed = _dt(record.get("published_at") or record.get("observed_at") or record.get("ingested_at"))
    return bool(t and valid and observed and valid <= t and observed <= t)


def filter_as_of(records: Iterable[Mapping[str, Any]], cutoff: str | datetime) -> list[dict[str, Any]]:
    return [dict(r) for r in records if eligible_as_of(r, cutoff)]


def age_on_date(birth_date: str | date | None, on_date: str | date) -> float | None:
    born, target = _dt(birth_date), _dt(on_date)
    if not born or not target or born > target:
        return None
    return round((target - born).days / 365.2425, 3)


def age_curve_features(age: float | None, role: str | None = None) -> dict[str, Any]:
    """Expose age as a feature; never impose a hard-coded decline penalty."""
    if age is None or age < 16 or age > 60:
        return {"age": age, "career_stage": "unknown", "age_adjustment": None,
                "status": "NO_VALIDATED_AGE_CURVE"}
    stage = ("early_development" if age < 23 else "prime_candidate" if age < 29
             else "experienced" if age < 33 else "late_career")
    return {"age": age, "career_stage": stage, "role": role,
            "age_adjustment": None, "status": "DESCRIPTIVE_ONLY_NEEDS_LEARNED_CURVE"}


def _ewma(values: Sequence[float], half_life: float = 5.0) -> float | None:
    if not values:
        return None
    weights = [0.5 ** (i / half_life) for i in range(len(values))]
    return sum(v*w for v, w in zip(values, weights)) / sum(weights)


def build_player_intelligence(
    game_logs: Iterable[Mapping[str, Any]], *, player_id: str,
    as_of: str | datetime, birth_date: str | date | None = None,
    role_stints: Iterable[Mapping[str, Any]] = (),
    availability_reports: Iterable[Mapping[str, Any]] = (),
    roster_stints: Iterable[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    cutoff = _dt(as_of)
    if cutoff is None:
        raise ValueError("as_of must be a valid date/time")
    rows = []
    seen = set()
    for raw in game_logs:
        if str(raw.get("player_id")) != str(player_id):
            continue
        end = _dt(raw.get("game_end_at") or raw.get("game_date"))
        published = _dt(raw.get("source_published_at") or raw.get("observed_at") or raw.get("ingested_at"))
        if not end or end >= cutoff or not published or published > cutoff:
            continue
        game_id = str(raw.get("game_id") or raw.get("game_date") or "")
        if not game_id or game_id in seen:
            continue
        mins = _num(raw.get("minutes"))
        if mins is None or not 0 <= mins <= 65:
            continue
        row = dict(raw)
        row["minutes"] = mins
        row["_end"] = end
        for stat in STATS:
            val = _num(row.get(stat))
            row[stat] = val if val is not None and val >= 0 else None
        rows.append(row)
        seen.add(game_id)
    rows.sort(key=lambda r: r["_end"], reverse=True)

    def summarize(subset: list[dict[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {"games": len(subset),
            "minutes_mean": mean([r["minutes"] for r in subset]) if subset else None,
            "stats_per_game": {}, "rates_per_36": {}, "volatility": {}}
        for stat in STATS:
            vals = [r[stat] for r in subset if r[stat] is not None]
            rates = [r[stat] / r["minutes"] * 36 for r in subset
                     if r[stat] is not None and r["minutes"] > 0]
            result["stats_per_game"][stat] = mean(vals) if vals else None
            result["rates_per_36"][stat] = mean(rates) if rates else None
            result["volatility"][stat] = pstdev(vals) if len(vals) > 1 else None
        return result

    windows = {str(n): summarize(rows[:n]) for n in (5, 10, 20)}
    season = summarize(rows)
    trends = {}
    for stat in STATS:
        recent = [r[stat] / r["minutes"] * 36 for r in rows[:10]
                  if r[stat] is not None and r["minutes"] > 0]
        previous = [r[stat] / r["minutes"] * 36 for r in rows[10:30]
                    if r[stat] is not None and r["minutes"] > 0]
        rmean, pmean = _ewma(recent), mean(previous) if previous else None
        trends[stat] = {"recent_per36_ewma": rmean, "prior_per36_mean": pmean,
                        "delta": (rmean-pmean) if rmean is not None and pmean is not None else None}
    roles = filter_as_of(role_stints, cutoff)
    active_roles = [r for r in roles if str(r.get("player_id")) == str(player_id)
                    and (_dt(r.get("valid_to")) is None or _dt(r.get("valid_to")) >= cutoff)]
    reports = [r for r in filter_as_of(availability_reports, cutoff)
               if str(r.get("player_id")) == str(player_id)]
    reports.sort(key=lambda r: _dt(r.get("published_at") or r.get("observed_at")), reverse=True)
    latest_availability = reports[0] if reports else None
    rosters = [r for r in filter_as_of(roster_stints, cutoff)
               if str(r.get("player_id")) == str(player_id)
               and (_dt(r.get("valid_to")) is None or _dt(r.get("valid_to")) >= cutoff)]
    return {
        "model_version": MODEL_VERSION, "player_id": str(player_id),
        "as_of": cutoff.isoformat(), "age": age_curve_features(age_on_date(birth_date, cutoff)),
        "games_available": len(rows), "latest_game": rows[0]["game_id"] if rows else None,
        "windows": windows, "season": season, "form_per36": trends,
        "role_stints_as_of": active_roles, "roster_stints_as_of": rosters,
        "availability_as_of": latest_availability,
        "availability_status": (latest_availability or {}).get("status", "UNKNOWN"),
        "data_quality": {"game_log_count": len(rows),
                         "status": "ADEQUATE_FOR_DESCRIPTIVE_FORM" if len(rows) >= 10 else "LOW_SAMPLE",
                         "injury_data": "OBSERVED" if latest_availability else "NOT_AVAILABLE",
                         "role_data": "OBSERVED" if active_roles else "NOT_AVAILABLE"},
    }


def team_roster_continuity(current_minutes: Mapping[str, float],
                           historical_minutes: Mapping[str, float]) -> dict[str, Any]:
    """Minute-share overlap in [0,1], weighted by the current projected rotation."""
    cur_total = sum(max(0.0, _num(v) or 0.0) for v in current_minutes.values())
    hist_total = sum(max(0.0, _num(v) or 0.0) for v in historical_minutes.values())
    if cur_total <= 0 or hist_total <= 0:
        return {"continuity": None, "status": "INSUFFICIENT_MINUTE_COVERAGE"}
    shared = sum(min(max(0.0, _num(v) or 0.0), max(0.0, _num(historical_minutes.get(p)) or 0.0))
                 for p, v in current_minutes.items())
    return {"continuity": round(shared / cur_total, 4),
            "shared_projected_minutes": round(shared, 2),
            "current_minutes_denominator": round(cur_total, 2),
            "historical_minutes_denominator": round(hist_total, 2),
            "status": "MEASURED_MINUTE_SHARE_OVERLAP"}


def return_ramp(last_played_at: str | datetime | None, as_of: str | datetime,
                normal_minutes: float | None, observed_return_minutes: float | None = None) -> dict[str, Any]:
    last, now = _dt(last_played_at), _dt(as_of)
    normal = _num(normal_minutes)
    observed = _num(observed_return_minutes)
    if not last or not now or last > now or normal is None or normal <= 0:
        return {"status": "INSUFFICIENT_RETURN_DATA", "minutes_cap": None}
    days = (now-last).total_seconds()/86400
    # Descriptive risk bands only; do not turn absence duration into a fake cap.
    band = "short_absence" if days <= 7 else "medium_absence" if days <= 21 else "long_absence"
    cap = min(normal, observed) if observed is not None and observed >= 0 else None
    return {"days_since_last_game": round(days, 1), "absence_band": band,
            "minutes_cap": cap, "normal_minutes_reference": normal,
            "status": "OBSERVED_CAP_ONLY" if cap is not None else "NO_VERIFIED_MINUTES_CAP"}


def simulate_game_total(home_points_mean: float, away_points_mean: float,
                        home_sd: float, away_sd: float, *,
                        pace_correlation: float = 0.25, simulations: int = 20000,
                        seed: int = 42) -> dict[str, Any]:
    """Joint normal scenario simulator; requires externally validated inputs.

    Correlated pace shock is shared by both teams. Output is a research distribution,
    not a calibrated market probability.
    """
    vals = [home_points_mean, away_points_mean, home_sd, away_sd, pace_correlation]
    if any(_num(v) is None for v in vals) or home_sd <= 0 or away_sd <= 0:
        raise ValueError("finite means, positive standard deviations required")
    if not -1 <= pace_correlation <= 1 or simulations < 1000:
        raise ValueError("correlation must be [-1,1] and simulations >= 1000")
    rng = random.Random(seed)
    totals = []
    residual = math.sqrt(max(0.0, 1-pace_correlation**2))
    for _ in range(simulations):
        z1, z2 = rng.gauss(0, 1), rng.gauss(0, 1)
        h = home_points_mean + home_sd*z1
        a = away_points_mean + away_sd*(pace_correlation*z1 + residual*z2)
        totals.append(max(0.0, h) + max(0.0, a))
    totals.sort()
    q = lambda p: totals[min(len(totals)-1, int(p*(len(totals)-1)))]
    return {"model_version": MODEL_VERSION, "simulations": simulations,
            "mean_total": round(mean(totals), 3), "median_total": round(q(.5), 3),
            "interval_80": [round(q(.1), 3), round(q(.9), 3)],
            "interval_95": [round(q(.025), 3), round(q(.975), 3)],
            "status": "UNCALIBRATED_RESEARCH_DISTRIBUTION",
            "input_warning": "Means, standard deviations and correlation must be estimated from point-in-time validated data."}


def calibration_metrics(predicted_probabilities: Sequence[float],
                        outcomes: Sequence[int]) -> dict[str, Any]:
    if len(predicted_probabilities) != len(outcomes) or not outcomes:
        raise ValueError("probabilities and outcomes must have equal non-zero length")
    pairs = []
    for p, y in zip(predicted_probabilities, outcomes):
        prob = _num(p)
        if prob is None or not 0 <= prob <= 1 or y not in (0, 1):
            raise ValueError("probabilities must be [0,1] and outcomes binary")
        pairs.append((prob, y))
    brier = mean((p-y)**2 for p, y in pairs)
    eps = 1e-12
    logloss = -mean(y*math.log(max(eps,p)) + (1-y)*math.log(max(eps,1-p)) for p,y in pairs)
    bins = []
    for lo in (0, .1, .2, .3, .4, .5, .6, .7, .8, .9):
        group = [(p,y) for p,y in pairs if lo <= p < lo+.1 or (lo == .9 and p == 1)]
        if group:
            bins.append({"lower": lo, "upper": round(lo+.1,1),
                         "count": len(group), "mean_probability": mean(p for p,_ in group),
                         "observed_frequency": mean(y for _,y in group)})
    return {"sample_size": len(pairs), "brier_score": round(brier,6),
            "log_loss": round(logloss,6), "reliability_bins": bins,
            "status": "DESCRIPTIVE_CALIBRATION_REQUIRES_CHRONOLOGICAL_HOLDOUT"}
