"""JUPITER 1.1: sourced team-period scores and match totals."""
from __future__ import annotations
from typing import Any, Iterable, Mapping\nfrom datetime import datetime, timezone

def validate_team_game_score(row: Mapping[str, Any]) -> dict[str, Any]:
    required=("game_id","team_id","game_date_utc","source_provider","source_record_id","ingested_at_utc","raw_payload_hash")
    missing=[k for k in required if row.get(k) in (None,"")]
    if missing: raise ValueError("missing_required_fields:"+",".join(missing))
    for key in ("game_date_utc","ingested_at_utc"):
        try:
            parsed=datetime.fromisoformat(str(row[key]).replace("Z","+00:00"))
            if parsed.tzinfo is None: raise ValueError()
        except (ValueError,TypeError):
            raise ValueError("invalid_timestamp:"+key)
    digest=str(row["raw_payload_hash"])
    if len(digest)!=64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
        raise ValueError("invalid_raw_payload_hash")
    periods=row.get("period_points")
    if not isinstance(periods,list) or not periods: raise ValueError("period_points_must_be_nonempty_list")
    normalized=[]; seen=set()
    for p in periods:
        if not isinstance(p,Mapping): raise ValueError("period_must_be_object")
        number=p.get("period_number"); points=p.get("points")
        if isinstance(number,bool) or not isinstance(number,int) or number<1: raise ValueError("invalid_period_number")
        if number in seen: raise ValueError("duplicate_period_number")
        if isinstance(points,bool) or not isinstance(points,int) or points<0: raise ValueError("invalid_period_points")
        seen.add(number); normalized.append({"period_number":number,"points":points})
    normalized.sort(key=lambda x:x["period_number"])
    final=row.get("final_points")
    if final is not None and (isinstance(final,bool) or not isinstance(final,int) or final<0): raise ValueError("invalid_final_points")
    out=dict(row); out["period_points"]=normalized; out["final_points"]=final
    return out

def _sum_periods(periods, numbers):
    values={p["period_number"]:p["points"] for p in periods}
    return sum(values[n] for n in numbers) if all(n in values for n in numbers) else None

def point_in_time_team_game_scores(records: Iterable[Mapping[str,Any]], *, as_of_utc: str) -> list[dict[str,Any]]:
    try:
        cutoff=datetime.fromisoformat(as_of_utc.replace("Z","+00:00"))
        if cutoff.tzinfo is None: cutoff=cutoff.replace(tzinfo=timezone.utc)
    except (ValueError,AttributeError):
        raise ValueError("invalid_as_of_utc")
    selected=[]
    for raw in records:
        row=validate_team_game_score(raw)
        game=datetime.fromisoformat(row["game_date_utc"].replace("Z","+00:00"))
        ingested=datetime.fromisoformat(row["ingested_at_utc"].replace("Z","+00:00"))
        published=row.get("source_published_at") or row["ingested_at_utc"]
        published_at=datetime.fromisoformat(str(published).replace("Z","+00:00"))
        if game.tzinfo is None: game=game.replace(tzinfo=timezone.utc)
        if ingested.tzinfo is None: ingested=ingested.replace(tzinfo=timezone.utc)
        if published_at.tzinfo is None: published_at=published_at.replace(tzinfo=timezone.utc)
        if game < cutoff and ingested <= cutoff and published_at <= cutoff: selected.append(row)
    return selected

def build_game_scorecards(records: Iterable[Mapping[str,Any]]) -> dict[str,Any]:
    grouped={}; rejected=[]
    for i,raw in enumerate(records):
        try: row=validate_team_game_score(raw)
        except (ValueError,TypeError) as exc:
            rejected.append({"row_index":i,"reason":str(exc)}); continue
        grouped.setdefault(str(row["game_id"]),[]).append(row)
    games=[]
    for game_id,rows in sorted(grouped.items()):
        teams=[]; seen=set(); warnings=[]
        for r in rows:
            tid=str(r["team_id"])
            if tid in seen: warnings.append("DUPLICATE_TEAM_GAME_SCORE"); continue
            seen.add(tid); periods=r["period_points"]
            if r.get("final_points") is not None and r["final_points"] < sum(p["points"] for p in periods):
                warnings.append("FINAL_SCORE_BELOW_RECORDED_PERIOD_SUM")
            first=_sum_periods(periods,(1,2)); second=_sum_periods(periods,(3,4))
            teams.append({"team_id":tid,"opponent_team_id":r.get("opponent_team_id"),
                "is_home":r.get("is_home"),"first_half_points":first,"second_half_points":second,
                "regulation_period_points":periods,"final_points":r.get("final_points"),
                "status":"SCORED" if r.get("final_points") is not None else "FINAL_SCORE_MISSING"})
        home=[t for t in teams if t["is_home"] is True]; away=[t for t in teams if t["is_home"] is False]
        if len(teams)!=2: warnings.append("GAME_REQUIRES_EXACTLY_TWO_TEAM_ROWS")
        if len(home)!=1 or len(away)!=1: warnings.append("HOME_AWAY_ASSIGNMENT_INCOMPLETE_OR_CONFLICTING")
        complete=len(teams)==2 and all(t["final_points"] is not None for t in teams)
        total=sum(t["final_points"] for t in teams) if complete else None
        margin=(home[0]["final_points"]-away[0]["final_points"]) if len(home)==len(away)==1 and all(t["final_points"] is not None for t in (home[0],away[0])) else None
        half_complete=len(teams)==2 and all(t["first_half_points"] is not None and t["second_half_points"] is not None for t in teams)
        games.append({"game_id":game_id,"teams":teams,"combined_final_points":total,
            "home_minus_away_margin":margin,
            "combined_first_half_points":sum(t["first_half_points"] for t in teams) if half_complete else None,
            "combined_second_half_points":sum(t["second_half_points"] for t in teams) if half_complete else None,
            "status":"COMPLETE" if complete and not warnings else "PARTIAL_OR_REVIEW",
            "warnings":sorted(set(warnings))})
    return {"games":games,"game_count":len(games),"rejected_rows":rejected,
        "league_completeness":"NOT_ESTABLISHED",
        "status":"EMPTY" if not games else "SCORECARDS_BUILT_WITH_COVERAGE_CHECKS"}
