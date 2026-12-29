#!/usr/bin/env python3
"""Append-only ledger analytics and conservative readiness governance."""
from __future__ import annotations
import json, math, os
from pathlib import Path
from datetime import datetime, timezone

try:
    import fcntl
except ImportError:  # pragma: no cover - exercised on non-POSIX platforms
    fcntl = None

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
LEDGER=DATA/"predictions_ledger.jsonl"
SNAPSHOTS=DATA/"market_snapshots.jsonl"
REPORT=DATA/"backtest_report.json"

def read_jsonl(path):
    rows=[]
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                try: rows.append(json.loads(line))
                except (ValueError,TypeError): continue
    return rows

def append_once(path, row, key_fields):
    """Append one unique record while serializing cooperating local writers.

    POSIX fcntl locks coordinate processes sharing this filesystem only.
    Separate GitHub runners are coordinated by workflow concurrency and
    non-fast-forward push rejection followed by recomputation from latest main.
    """
    if fcntl is None:
        raise RuntimeError(
            "Atomic JSONL append requires POSIX fcntl; no unsafe fallback is enabled."
        )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            existing = read_jsonl(path)
            key = tuple(row.get(k) for k in key_fields)
            if any(tuple(item.get(k) for k in key_fields) == key for item in existing):
                return False
            encoded = json.dumps(
                row, ensure_ascii=False, separators=(",", ":")
            ) + "\\n"
            with path.open("a", encoding="utf-8") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            return True
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

def evaluate_model_readiness(settled):
    # Keep the evidence domains separate: a large forecast sample must not hide
    # a tiny market/CLV or probability-calibration sample.
    n=len(settled)
    clvs=[x["clv_points"] for x in settled if isinstance(x.get("clv_points"),(int,float))]
    briers=[(x["probability_over"]-x["outcome_over"])**2 for x in settled if isinstance(x.get("probability_over"),(int,float)) and x.get("outcome_over") in (0,1)]
    errors=[abs(x["actual_total"]-x["projected_total"]) for x in settled if isinstance(x.get("actual_total"),(int,float)) and isinstance(x.get("projected_total"),(int,float))]
    mae=sum(errors)/len(errors) if errors else None
    bias=sum(x["actual_total"]-x["projected_total"] for x in settled if isinstance(x.get("actual_total"),(int,float)) and isinstance(x.get("projected_total"),(int,float)))/len(errors) if errors else None
    brier=sum(briers)/len(briers) if briers else None
    clv=sum(clvs)/len(clvs) if clvs else None
    min_forecasts=n>=20; min_clv=len(clvs)>=20; min_prob=len(briers)>=20
    gates={"min_forecast_matches":min_forecasts,"min_clv_observations":min_clv,
           "positive_clv":clv is not None and clv>0,"mae_below_15":mae is not None and mae<15,
           "min_probability_observations":min_prob,"brier_below_0_25":brier is not None and brier<0.25}
    ready=all(gates.values())
    return {"ready":ready,"settled_matches":n,"clv_observations":len(clvs),
            "probability_observations":len(briers),"required_matches":20,
            "progress_pct":min(100,round(n/20*100,1)),
            "mae":round(mae,3) if mae is not None else None,
            "mean_bias":round(bias,3) if bias is not None else None,
            "clv_mean":round(clv,3) if clv is not None else None,
            "brier_score":round(brier,4) if brier is not None else None,
            "gating":gates,"status":"validated" if ready else "calibration"}

def _group_diagnostics(rows, key_fn, minimum=5):
    groups={}
    for row in rows:
        key=key_fn(row)
        if key is None: continue
        groups.setdefault(str(key),[]).append(row)
    result=[]
    for key,items in sorted(groups.items(),key=lambda pair:pair[0]):
        errors=[float(x["signed_error"]) for x in items if isinstance(x.get("signed_error"),(int,float))]
        if not errors: continue
        result.append({"segment":key,"sample_size":len(errors),
          "mae":round(sum(abs(x) for x in errors)/len(errors),3),
          "rmse":round((sum(x*x for x in errors)/len(errors))**0.5,3),
          "mean_bias":round(sum(errors)/len(errors),3),
          "reliable_sample":len(errors)>=minimum})
    return sorted(result,key=lambda x:(x["mae"],-x["sample_size"]))

def diagnostic_breakdowns(settled):
    """Descriptive slices only; never auto-adjust coefficients from these correlations."""
    rows=[x for x in settled if isinstance(x.get("signed_error"),(int,float))]
    def pace_band(x):
        v=x.get("expected_pace")
        if not isinstance(v,(int,float)): return None
        return "<=96" if v<=96 else "96-100" if v<=100 else "100-104" if v<=104 else ">104"
    def rest_band(x):
        h=x.get("home_rest_days"); a=x.get("away_rest_days")
        if not isinstance(h,(int,float)) or not isinstance(a,(int,float)): return None
        if h<=1 or a<=1: return "B2B / 1 jour"
        if h>=3 and a>=3: return "3+ jours les deux"
        return "Repos mixte"
    def edge_band(x):
        v=x.get("edge_points")
        if not isinstance(v,(int,float)): return None
        v=abs(v)
        return "<=3" if v<=3 else "3-6" if v<=6 else "6-10" if v<=10 else ">10"
    return {
      "by_team":_group_diagnostics(rows,lambda x:x.get("home")),
      "by_model_version":_group_diagnostics(rows,lambda x:x.get("model_version")),
      "by_pace_band":_group_diagnostics(rows,pace_band),
      "by_rest_context":_group_diagnostics(rows,rest_band),
      "by_edge_band":_group_diagnostics(rows,edge_band),
      "minimum_sample_for_interpretation":5,
      "warning":"Segments descriptifs; petits échantillons instables et aucune causalité démontrée. Aucune correction automatique n'est appliquée."
    }

def build_report():
    rows=read_jsonl(LEDGER)
    settled=[r for r in rows if r.get("event_type")=="settlement" and r.get("actual_total") is not None]
    # One settled record per match; latest append-only settlement event wins.
    by_match={}
    for r in settled: by_match[r["match_id"]]=r
    settled=list(by_match.values())
    readiness=evaluate_model_readiness(settled)
    prior_sigma=18.5; prior_weight=10.0
    residuals=[x["actual_total"]-x["projected_total"] for x in settled if isinstance(x.get("projected_total"),(int,float))]
    rmse=(sum(x*x for x in residuals)/len(residuals))**0.5 if residuals else None
    predictions=[x for x in rows if x.get("event_type")=="prediction"]
    snapshots=read_jsonl(SNAPSHOTS)
    snapshot_matches=len({x.get("match_id") for x in snapshots if x.get("match_id")})
    market_observations=[x for x in snapshots if x.get("market_line") is not None]
    prediction_matches=len({x.get("match_id") for x in predictions if x.get("match_id")})
    empirical_sigma=(sum((x-sum(residuals)/len(residuals))**2 for x in residuals)/max(1,len(residuals)-1))**0.5 if len(residuals)>=2 else None
    sigma=((prior_weight*prior_sigma**2+len(residuals)*(empirical_sigma or prior_sigma)**2)/(prior_weight+len(residuals)))**0.5
    bins=[]
    for lo,hi in [(0.50,0.55),(0.55,0.60),(0.60,0.65),(0.65,1.001)]:
        group=[x for x in settled if isinstance(x.get("probability_over"),(int,float)) and lo<=x["probability_over"]<hi and x.get("outcome_over") in (0,1)]
        bins.append({"range":f"{int(lo*100)}-{int(min(hi,1)*100)}%","count":len(group),"predicted_mean":round(sum(x["probability_over"] for x in group)/len(group),4) if group else None,"observed_rate":round(sum(x["outcome_over"] for x in group)/len(group),4) if group else None})
    wins=losses=pushes=0; pnl=0.0; q_pnl=0.0; q_stakes=0.0
    for x in settled:
        if x.get("result")=="WIN": wins+=1
        elif x.get("result")=="LOSS": losses+=1
        elif x.get("result")=="PUSH": pushes+=1
        p=x.get("entry_price_over"); y=x.get("outcome_over")
        # Forecasts without a matched market still count for model accuracy,
        # but must never enter market-side ROI calculations.
        line=x.get("market_line"); projection=x.get("projected_total")
        if not isinstance(line,(int,float)) or not isinstance(projection,(int,float)):
            continue
        direction=1 if projection>line else -1
        chosen_price=p if direction==1 else (1-p if isinstance(p,(int,float)) else None)
        chosen_win=(y==1) if direction==1 else (y==0)
        if isinstance(chosen_price,(int,float)) and 0<chosen_price<1 and y in (0,1):
            pnl += (1/chosen_price-1) if chosen_win else -1
            prob_over=x.get("probability_over")
            chosen_prob=prob_over if direction==1 else (1-prob_over if isinstance(prob_over,(int,float)) else None)
            if isinstance(chosen_prob,(int,float)):
                kelly=max(0.0,min(1.0,(chosen_prob-chosen_price)/(1-chosen_price)))
                stake=kelly*0.25
                q_stakes+=stake
                q_pnl+=stake*((1/chosen_price-1) if chosen_win else -1)
    nbet=wins+losses
    edges=sorted(abs(x["edge_points"]) for x in settled if isinstance(x.get("edge_points"),(int,float)))
    def quantile(q):
        if not edges:return None
        return round(edges[min(len(edges)-1,max(0,math.ceil(q*len(edges))-1))],3)
    edge_thresholds={"s":quantile(.90),"a":quantile(.75),"b":quantile(.50)}
    residual_rows=[x for x in settled if isinstance(x.get("signed_error"),(int,float))]
    b2b_res=[x["signed_error"] for x in residual_rows if x.get("home_back_to_back") is True or x.get("away_back_to_back") is True]
    rest_res=[x["signed_error"] for x in residual_rows if x.get("home_back_to_back") is False and x.get("away_back_to_back") is False]
    rest_impact=(sum(b2b_res)/len(b2b_res)-sum(rest_res)/len(rest_res)) if b2b_res and rest_res else None
    report={"generated_at":datetime.now(timezone.utc).isoformat(),"status":readiness["status"],"sample_size":len(settled),"edge_thresholds":edge_thresholds,
      "settled_matches":len(settled),"prediction_count":len(predictions),"prediction_match_count":prediction_matches,"snapshot_count":len(snapshots),"snapshot_match_count":snapshot_matches,"market_observation_count":len(market_observations),"model_mae":readiness["mae"],"model_rmse":round(rmse,3) if rmse is not None else None,"mean_bias":readiness["mean_bias"],
      "clv_mean":readiness["clv_mean"],"brier_score":readiness["brier_score"],
      "market_win_rate":round(wins/nbet*100,2) if nbet else None,
      "flat_roi_pct":round(pnl/nbet*100,2) if nbet else None,"theoretical_roi":round(pnl/nbet*100,2) if nbet else None,
      "quarter_kelly_roi_pct":round(q_pnl/q_stakes*100,2) if q_stakes>0 else None,"calibration_curve":bins,"sigma_empirical":round(empirical_sigma,3) if empirical_sigma is not None else None,
      "sigma_shrunk":round(sigma,3),"b2b_sample_size":len(b2b_res),"rested_sample_size":len(rest_res),"b2b_mean_residual":round(sum(b2b_res)/len(b2b_res),3) if b2b_res else None,"rested_mean_residual":round(sum(rest_res)/len(rest_res),3) if rest_res else None,"b2b_residual_difference":round(rest_impact,3) if rest_impact is not None else None,"readiness":readiness,"diagnostics":diagnostic_breakdowns(settled),
      "observatory":{"prediction_events":len(predictions),"prediction_matches":prediction_matches,
        "settled_matches":len(settled),"snapshot_events":len(snapshots),
        "snapshot_matches":snapshot_matches,"market_observations":len(market_observations),
        "predictions_without_market":sum(1 for x in predictions if x.get("market_available") is False),
        "predictions_without_probability":sum(1 for x in predictions if x.get("probability_over") is None),
        "last_prediction_at":max((str(x.get("captured_at")) for x in predictions if x.get("captured_at")),default=None),
        "last_snapshot_at":max((str(x.get("captured_at")) for x in snapshots if x.get("captured_at")),default=None),
        "last_settlement_at":max((str(x.get("settled_at")) for x in settled if x.get("settled_at")),default=None),
        "data_policy":"append_only; prediction-time values immutable; missing values remain null"},
      "recent_ledger":settled[-15:][::-1],
      "note":"Mesures prospectives issues des enregistrements append-only. Les seuils de validation exigent désormais au moins 20 règlements, 20 observations CLV et 20 observations probabilistes distinctes. ROI hypothétique, non assimilable à un rendement réel."}
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report

if __name__=="__main__": print(json.dumps(build_report(),indent=2))
