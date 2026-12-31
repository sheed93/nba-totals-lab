"""Pre-game NBA totals baseline with an overtime-mixture predictive distribution.

The overtime component is an explicit modelling assumption, not a fitted NBA
parameter until estimated from a sufficiently large historical sample.
"""
from __future__ import annotations
import math
from statistics import NormalDist

_NORMAL = NormalDist()

# Version recorded with every production projection; readiness only counts this one.
MODEL_VERSION = "venus-2.0-memory"

def _valid(x):
    return isinstance(x, (int, float)) and math.isfinite(x)

def overtime_probability(expected_margin: float | None, baseline: float = 0.06) -> float:
    """Higher OT mass for closer expected games; bounded to [0.02, 0.12].

    The curve is a transparent prior: p=baseline at |margin| ~= 18 points.
    Replace its parameters only through chronological historical fitting.
    """
    if not _valid(expected_margin):
        return float(baseline)
    p = 0.02 + 0.10 * math.exp(-abs(float(expected_margin)) / 18.0)
    return min(0.12, max(0.02, p))

def mixture_cdf(x: float, mean: float, sigma: float,
                p_ot: float = 0.06, ot_points_mean: float = 10.5,
                ot_points_std: float = 5.5) -> float:
    """Exact CDF of (1-p_ot) N(mean,sigma) + p_ot N(mean+OT, sqrt variances)."""
    vals = (x, mean, sigma, p_ot, ot_points_mean, ot_points_std)
    if not all(_valid(v) for v in vals) or sigma <= 0 or ot_points_std < 0 or not 0 <= p_ot <= 1:
        raise ValueError("Invalid mixture distribution parameters")
    reg = _NORMAL.cdf((x - mean) / sigma)
    ot_sigma = math.sqrt(sigma * sigma + ot_points_std * ot_points_std)
    overtime = _NORMAL.cdf((x - (mean + ot_points_mean)) / ot_sigma)
    return min(1.0, max(0.0, (1.0-p_ot)*reg + p_ot*overtime))


def mixture_quantile(probability: float, mean: float, sigma: float,
                     p_ot: float = 0.06, ot_points_mean: float = 10.5,
                     ot_points_std: float = 5.5) -> float:
    """Invert the mixture CDF by bisection (deterministic, no sampling noise)."""
    if not _valid(probability) or not 0 < probability < 1:
        raise ValueError("probability must be strictly between 0 and 1")
    lo = mean - 8.0 * sigma
    hi = mean + ot_points_mean + 8.0 * math.sqrt(sigma*sigma + ot_points_std*ot_points_std)
    for _ in range(100):
        mid = (lo + hi) / 2.0
        if mixture_cdf(mid, mean, sigma, p_ot, ot_points_mean, ot_points_std) < probability:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0

def project_total(*, home_ortg, away_ortg, home_drtg, away_drtg,
                  home_pace, away_pace, league_ortg=115.0,
                  home_rest_delta=0.0, away_rest_delta=0.0,
                  predictive_std=18.5, data_freshness_utc=None,
                  model_version="venus-1.0"):
    required=(home_ortg,away_ortg,home_drtg,away_drtg,home_pace,away_pace,league_ortg)
    if not all(_valid(v) and v>0 for v in required):
        return {"available":False,"reason":"missing_or_invalid_pre_game_ratings"}
    pace=(home_pace+away_pace)/2
    home_eff=home_ortg*away_drtg/league_ortg
    away_eff=away_ortg*home_drtg/league_ortg
    rest=(home_rest_delta if _valid(home_rest_delta) else 0.0)+(away_rest_delta if _valid(away_rest_delta) else 0.0)
    home_points=pace*home_eff/100+(home_rest_delta if _valid(home_rest_delta) else 0.0)
    away_points=pace*away_eff/100+(away_rest_delta if _valid(away_rest_delta) else 0.0)
    total=home_points+away_points
    margin=home_points-away_points
    sigma=predictive_std if _valid(predictive_std) and predictive_std>0 else 18.5
    p_ot=overtime_probability(margin)
    return {"available":True,"projected_total":round(total,3),"predictive_mean":round(total,3),
            "predictive_std":round(sigma,3),"expected_pace":round(pace,3),
            "expected_margin":round(margin,3),"p_ot":round(p_ot,6),
            "ot_points_mean":10.5,"ot_points_std":5.5,
            "home_adjusted_efficiency":round(home_eff,3),"away_adjusted_efficiency":round(away_eff,3),
            "over_prob":None,"under_prob":None,"ci_80_low":round(mixture_quantile(0.10,total,sigma,p_ot),3),
            "ci_80_high":round(mixture_quantile(0.90,total,sigma,p_ot),3),"model_version":model_version,
            "data_freshness_utc":data_freshness_utc,"rest_adjustment_points":round(rest,3),
            "probability_status":"OT_MIXTURE_PRIOR_NOT_EMPIRICALLY_CALIBRATED"}

def probabilities(projection: dict, market_line: float):
    if not projection.get("available") or not _valid(market_line):
        return {"over_prob":None,"under_prob":None,"probability_status":"UNAVAILABLE"}
    mu=float(projection["predictive_mean"]); sigma=float(projection["predictive_std"])
    p_ot=float(projection.get("p_ot",0.06))
    cdf=mixture_cdf(float(market_line),mu,sigma,p_ot,
                    float(projection.get("ot_points_mean",10.5)),
                    float(projection.get("ot_points_std",5.5)))
    over=1.0-cdf
    return {"over_prob":round(over,8),"under_prob":round(cdf,8),
            "p_ot":p_ot,"probability_status":"OT_MIXTURE_PRIOR_NOT_EMPIRICALLY_CALIBRATED"}
