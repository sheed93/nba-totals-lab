"""Chronological evaluation helpers; requires genuinely out-of-sample records."""
from __future__ import annotations

def evaluate(rows):
    ordered=sorted(rows,key=lambda r:r.get("prediction_timestamp_utc",""))
    if any(not r.get("prediction_timestamp_utc") for r in ordered):
        raise ValueError("Every prediction requires prediction_timestamp_utc")
    settled=[r for r in ordered if r.get("actual_total") is not None]
    errors=[float(r["actual_total"])-float(r["projected_total"]) for r in settled]
    mae=sum(abs(x) for x in errors)/len(errors) if errors else None
    rmse=(sum(x*x for x in errors)/len(errors))**0.5 if errors else None
    bias=sum(errors)/len(errors) if errors else None
    brier=[(r["over_probability"]-r["outcome_over"])**2 for r in settled
           if isinstance(r.get("over_probability"),(int,float)) and r.get("outcome_over") in (0,1)]
    return {"sample_size":len(settled),"mae":mae,"rmse":rmse,"mean_bias":bias,
            "brier_score":sum(brier)/len(brier) if brier else None,
            "chronological":True,"note":"No missing market history is synthesized."}
