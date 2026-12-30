"""Immutable live CLV capture for verified NEPTUNE Polymarket totals."""
import json
from datetime import datetime, timezone
from pathlib import Path
from engine.clv_measurement import append_once, calculate_metrics, create_entry_record, parse_utc, select_closing_snapshot, select_entry_snapshot
from engine.polymarket_clv_adapter import adapt_polymarket_observation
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
        gid=str(g.get("id") or "")
        try: tip=parse_utc(g["date"])
        except (KeyError,TypeError,ValueError): counts["quarantined"]+=1; continue
        if not g.get("marketMatched") or not g.get("market_id"):
            # A full-game market disappears from the active feed after tipoff.
            # Recover its canonical identity from our own immutable pregame snapshots.
            if tip <= now:
                prior=[x for x in _read(sp) if x.get("game_id")==gid and x.get("source")==SOURCE]
                prior_ids={x.get("market_id") for x in prior if x.get("market_id")}
                if len(prior_ids)==1:
                    old_market_id=next(iter(prior_ids))
                    close=select_closing_snapshot(prior,game_id=gid,market_id=old_market_id,source=SOURCE,tipoff_at=tip.isoformat())
                    if close:
                        rec={"record_type":"closing_record","record_id":f"closing:{gid}:{old_market_id}","game_id":gid,"market_id":old_market_id,"source":SOURCE,"closing_line":close.get("market_line"),"closing_over_odds":None,"closing_under_odds":None,"closing_captured_at":close["captured_at"],"closing_source":"neptune_last_valid_snapshot_before_tipoff","tipoff_at":tip.isoformat().replace("+00:00","Z")}
                        if append_once(lp,rec): counts["closings_appended"]+=1
            continue
        counts["matched_markets_seen"]+=1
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
                line=selected.get("market_line")
                prior_ledger=_read(lp)
                entry_time=selected.get("captured_at")
                entry_forecast=next((x for x in reversed(prior_ledger) if x.get("record_type")=="forecast_record" and x.get("game_id")==gid and x.get("market_id")==snap["market_id"] and x.get("source")==SOURCE and x.get("forecast_captured_at")==entry_time),None)
                proj=entry_forecast.get("projected_total") if entry_forecast else None
                side="over" if isinstance(proj,(int,float)) and isinstance(line,(int,float)) and proj>line else ("under" if isinstance(proj,(int,float)) and isinstance(line,(int,float)) and proj<line else None)
                entry=create_entry_record(selected,record_id=f"entry:{gid}:{snap['market_id']}",game_id=gid,market_id=snap["market_id"],source=SOURCE,tipoff_at=tip.isoformat(),created_at=now.isoformat(),entry_source="neptune_first_valid_snapshot_in_window",side=side)
                if entry and append_once(lp,entry): counts["entries_appended"]+=1
        else:
            close=select_closing_snapshot(snapshots,game_id=gid,market_id=snap["market_id"],source=SOURCE,tipoff_at=tip.isoformat())
            if close:
                rec={"record_type":"closing_record","record_id":f"closing:{gid}:{snap['market_id']}","game_id":gid,"market_id":snap["market_id"],"source":SOURCE,"closing_line":close.get("market_line"),"closing_over_odds":None,"closing_under_odds":None,"closing_captured_at":close["captured_at"],"closing_source":"neptune_last_valid_snapshot_before_tipoff","tipoff_at":tip.isoformat().replace("+00:00","Z")}
                if append_once(lp,rec): counts["closings_appended"]+=1
    ledger=_read(lp)
    # A canonical identity must resolve to exactly one provider market. Legacy
    # snapshots created before provider IDs were included in the hash can map
    # one canonical ID to several distinct Gamma markets; quarantine those
    # historical rows from derived CLV metrics without rewriting the ledger.
    providers_by_market={}
    for row in _read(sp):
        if row.get("market_id") and row.get("provider_market_id"):
            providers_by_market.setdefault(row["market_id"],set()).add(str(row["provider_market_id"]))
    valid_market_ids={mid for mid, provider_ids in providers_by_market.items() if len(provider_ids)==1}
    entries=[x for x in ledger if x.get("record_type")=="entry_record" and x.get("market_id") in valid_market_ids]
    forecasts={(x.get("game_id"),x.get("market_id"),x.get("source"),x.get("forecast_captured_at")):x for x in ledger if x.get("record_type")=="forecast_record"}
    closes={(x.get("game_id"),x.get("market_id"),x.get("source")):x for x in ledger if x.get("record_type")=="closing_record"}
    rows=[]
    for e in entries:
        c=closes.get((e.get("game_id"),e.get("market_id"),e.get("source")))
        forecast=forecasts.get((e.get("game_id"),e.get("market_id"),e.get("source"),e.get("entry_captured_at")))
        projected=forecast.get("projected_total") if forecast else None
        metrics=calculate_metrics(entry_line=e.get("entry_line"),closing_line=c.get("closing_line") if c else None,side=e.get("side"),projected_total=projected)
        rows.append({"game_id":e.get("game_id"),"market_id":e.get("market_id"),"source":SOURCE,"projected_total":projected,"entry_line":e.get("entry_line"),"closing_line":c.get("closing_line") if c else None,"entry_captured_at":e.get("entry_captured_at"),"closing_captured_at":c.get("closing_captured_at") if c else None,"side":e.get("side"),**metrics})
    obs=[x for x in rows if x["line_movement_raw"] is not None]; fav=[x for x in rows if x["clv_favorable"] is not None]
    report={"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),"status":"observations_available" if obs else "collecting","entries":len(entries),"closing_observations":len(closes),"line_movement_observations":len(obs),"clv_favorable_observations":len(fav),"mean_line_movement_raw":round(sum(x["line_movement_raw"] for x in obs)/len(obs),4) if obs else None,"mean_clv_favorable":round(sum(x["clv_favorable"] for x in fav)/len(fav),4) if fav else None,"rows":rows,"note":"Same-game, same-canonical-market, same-provider comparisons only; missing observations remain null."}
    (data_dir/"clv_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    counts.update({"status":"connected","ledger_entries":len(entries),"closing_observations":len(closes),"line_movement_observations":len(obs),"clv_favorable_observations":len(fav),"report":"data/clv_report.json"})
    return counts
