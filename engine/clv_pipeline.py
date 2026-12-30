"""Immutable live CLV capture for verified NEPTUNE Polymarket totals."""
import json
from datetime import datetime, timezone
from pathlib import Path
try:
    from engine.clv_measurement import append_once, calculate_metrics, create_entry_record, parse_utc, select_closing_snapshot, select_entry_snapshot
    from engine.polymarket_clv_adapter import adapt_polymarket_observation
except ModuleNotFoundError as exc:
    if exc.name != "engine":
        raise
    from clv_measurement import append_once, calculate_metrics, create_entry_record, parse_utc, select_closing_snapshot, select_entry_snapshot
    from polymarket_clv_adapter import adapt_polymarket_observation
CONTRACT={"market_type":"game_total","period":"full_game","scope":"combined_score","overtime_included":True,"settlement_rules":"polymarket_nba_full_game_total_nba_com_official_final_score_including_overtime_50_50_no_result_v1"}
SOURCE="polymarket"
def _read(path):
    if not path.exists(): return []
    rows=[]
    with path.open(encoding="utf-8") as f:
        for n,line in enumerate(f,1):
            if line.strip():
                try: rows.append(json.loads(line))
                except json.JSONDecodeError as exc: raise ValueError(f"Invalid JSONL {path}:{n}") from exc
    return rows
def capture_clv_observations(games,now,data_dir):
    now=parse_utc(now); data_dir=Path(data_dir); data_dir.mkdir(parents=True,exist_ok=True)
    sp=data_dir/"clv_market_snapshots.jsonl"; lp=data_dir/"clv_ledger.jsonl"
    counts={"matched_markets_seen":0,"snapshots_appended":0,"forecasts_appended":0,"entries_appended":0,"closings_appended":0,"quarantined":0}
    for g in games:
        if not g.get("marketMatched") or not g.get("market_id"): continue
        counts["matched_markets_seen"]+=1; gid=str(g.get("id") or "")
        try: tip=parse_utc(g["date"])
        except (KeyError,TypeError,ValueError): counts["quarantined"]+=1; continue
        market={"id":g["market_id"],"question":g.get("marketName"),"slug":str(g.get("marketUrl") or "").rsplit("/",1)[-1],"outcomes":g.get("marketOutcomes"),"outcomePrices":g.get("marketOutcomePrices")}
        adapted=adapt_polymarket_observation(market,game_id=gid,captured_at=now.isoformat(),market_line=g.get("marketLine"),market_contract=CONTRACT,acquisition_method="neptune_intraday_live_feed")
        if adapted.get("status")!="accepted": counts["quarantined"]+=1; continue
        snap=dict(adapted["snapshot"]); snap["record_id"]=f"snapshot:{gid}:{snap['market_id']}:{snap['captured_at']}"
        if append_once(sp,snap): counts["snapshots_appended"]+=1
        model=g.get("model") or {}
        if tip>now and model.get("available") and model.get("projected_total") is not None:
            forecast={"record_type":"forecast_record","record_id":f"forecast:{gid}:{snap['market_id']}:{now.isoformat()}","game_id":gid,"market_id":snap["market_id"],"source":SOURCE,"projected_total":float(model["projected_total"]),"model_version":str(model.get("model_version") or "venus-baseline"),"forecast_captured_at":now.isoformat().replace("+00:00","Z"),"tipoff_at":tip.isoformat().replace("+00:00","Z"),"market_line_at_forecast":g.get("marketLine"),"predicted_over_probability":model.get("over_probability_normal_pct")/100 if model.get("over_probability_normal_pct") is not None else None,"predicted_under_probability":model.get("under_probability_normal_pct")/100 if model.get("under_probability_normal_pct") is not None else None}
            if append_once(lp,forecast): counts["forecasts_appended"]+=1
        snapshots=_read(sp)
        if tip>now:
            selected=select_entry_snapshot(snapshots,game_id=gid,market_id=snap["market_id"],source=SOURCE,tipoff_at=tip.isoformat())
            if selected:
                line=selected.get("market_line"); proj=model.get("projected_total")
                side="over" if isinstance(proj,(int,float)) and isinstance(line,(int,float)) and proj>line else ("under" if isinstance(proj,(int,float)) and isinstance(line,(int,float)) and proj<line else None)
                entry=create_entry_record(selected,record_id=f"entry:{gid}:{snap['market_id']}",game_id=gid,market_id=snap["market_id"],source=SOURCE,tipoff_at=tip.isoformat(),created_at=now.isoformat(),entry_source="neptune_first_valid_snapshot_in_window",side=side)
                if entry and append_once(lp,entry): counts["entries_appended"]+=1
        else:
            close=select_closing_snapshot(snapshots,game_id=gid,market_id=snap["market_id"],source=SOURCE,tipoff_at=tip.isoformat())
            if close:
                rec={"record_type":"closing_record","record_id":f"closing:{gid}:{snap['market_id']}","game_id":gid,"market_id":snap["market_id"],"source":SOURCE,"closing_line":close.get("market_line"),"closing_over_odds":None,"closing_under_odds":None,"closing_captured_at":close["captured_at"],"closing_source":"neptune_last_valid_snapshot_before_tipoff","tipoff_at":tip.isoformat().replace("+00:00","Z")}
                if append_once(lp,rec): counts["closings_appended"]+=1
    ledger=_read(lp); entries=[x for x in ledger if x.get("record_type")=="entry_record"]; closes={(x.get("game_id"),x.get("market_id"),x.get("source")):x for x in ledger if x.get("record_type")=="closing_record"}
    rows=[]
    for e in entries:
        c=closes.get((e.get("game_id"),e.get("market_id"),e.get("source")))
        metrics=calculate_metrics(entry_line=e.get("entry_line"),closing_line=c.get("closing_line") if c else None,side=e.get("side"))
        rows.append({"game_id":e.get("game_id"),"market_id":e.get("market_id"),"source":SOURCE,"entry_line":e.get("entry_line"),"closing_line":c.get("closing_line") if c else None,"entry_captured_at":e.get("entry_captured_at"),"closing_captured_at":c.get("closing_captured_at") if c else None,"side":e.get("side"),**metrics})
    obs=[x for x in rows if x["line_movement_raw"] is not None]; fav=[x for x in rows if x["clv_favorable"] is not None]
    report={"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),"status":"observations_available" if obs else "collecting","entries":len(entries),"closing_observations":len(closes),"line_movement_observations":len(obs),"clv_favorable_observations":len(fav),"mean_line_movement_raw":round(sum(x["line_movement_raw"] for x in obs)/len(obs),4) if obs else None,"mean_clv_favorable":round(sum(x["clv_favorable"] for x in fav)/len(fav),4) if fav else None,"rows":rows,"note":"Same-game, same-canonical-market, same-provider comparisons only; missing observations remain null."}
    (data_dir/"clv_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    counts.update({"status":"connected","ledger_entries":len(entries),"closing_observations":len(closes),"line_movement_observations":len(obs),"clv_favorable_observations":len(fav),"report":"data/clv_report.json"})
    return counts
