"""JUPITER 1.0 longitudinal player/team history reconstruction."""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

def _dt(v: Any):
    if not isinstance(v,str) or not v: return None
    try:
        d=datetime.fromisoformat(v.replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError: return None

def reconstruct_player_career(facts: Iterable[Mapping[str,Any]], *,
    player_id: str, as_of_utc: str,
    roster_events: Iterable[Mapping[str,Any]]=(),
    role_events: Iterable[Mapping[str,Any]]=()) -> dict[str,Any]:
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    rows=[]; seen=set()
    for f in facts:
        if str(f.get("player_id"))!=str(player_id): continue
        game=_dt(f.get("game_date_utc")); ing=_dt(f.get("ingested_at_utc"))
        pub=_dt(f.get("source_published_at") or f.get("source_updated_at") or f.get("ingested_at_utc"))
        if not game or not ing or not pub or game>=cutoff or ing>cutoff or pub>cutoff: continue
        gid=str(f.get("game_id") or "")
        if not gid or gid in seen: continue
        seen.add(gid); rows.append(dict(f,_game=game))
    rows.sort(key=lambda x:x["_game"])
    by_team=defaultdict(list); by_season=defaultdict(list); team_dates=defaultdict(list)
    chronological_stints=[]; current=[]; current_team=None
    for r in rows:
        by_team[str(r["team_id"])].append(r)
        by_season[str(r.get("season_id") or "UNKNOWN")].append(r)
        team_dates[str(r["team_id"])].append(r["_game"])
    def stat_summary(items):
        stat_keys=sorted({k for r in items for k in (r.get("stats") or {})})
        summary={}
        total_minutes=sum((r.get("minutes_seconds") or 0)/60 for r in items)
        for stat in stat_keys:
            values=[(r.get("stats") or {}).get(stat) for r in items]
            known=[float(v) for v in values if isinstance(v,(int,float)) and not isinstance(v,bool)]
            summary[stat]={"total":sum(known) if known else None,
                "observations":len(known),"games":len(items),
                "per_observed_game":sum(known)/len(known) if known else None,
                "per36":(sum(known)/total_minutes*36 if len(known)==len(items) and total_minutes>0 else None)}
        return summary
    def segment(items):
        mins=sum((r.get("minutes_seconds") or 0)/60 for r in items)
        return {"games":len(items),"minutes":mins,
          "first_game":items[0]["_game"].isoformat(),"last_game":items[-1]["_game"].isoformat(),
          "mean_minutes_per_game":mins/len(items) if items else None,
          "started_games":sum(r.get("started") is True for r in items)}
    for r in rows:
        team_key=str(r["team_id"])
        if current and team_key != current_team:
            chronological_stints.append({"team_id":current_team, **segment(current)})
            current=[]
        current_team=team_key
        current.append(r)
    if current:
        chronological_stints.append({"team_id":current_team, **segment(current)})
    roster=[]
    for e in roster_events:
        if str(e.get("player_id"))!=str(player_id): continue
        eff=_dt(e.get("effective_at") or e.get("valid_from"))
        pub=_dt(e.get("published_at") or e.get("observed_at") or e.get("ingested_at"))
        if eff and pub and eff<=cutoff and pub<=cutoff: roster.append(dict(e))
    roles=[]
    for e in role_events:
        if str(e.get("player_id"))!=str(player_id): continue
        eff=_dt(e.get("effective_at") or e.get("valid_from"))
        pub=_dt(e.get("published_at") or e.get("observed_at") or e.get("ingested_at"))
        if eff and pub and eff<=cutoff and pub<=cutoff: roles.append(dict(e))
    return {"player_id":str(player_id),"as_of_utc":cutoff.isoformat(),
      "career_games":len(rows),"career_minutes":sum((r.get("minutes_seconds") or 0)/60 for r in rows),
      "team_totals_by_franchise":{k:segment(v) for k,v in sorted(by_team.items())},
      "team_stints":{k:segment(v) for k,v in sorted(by_team.items())},
      "chronological_team_stints":chronological_stints,
      "season_stints":{k:segment(v) for k,v in sorted(by_season.items())},
      "season_stat_history":{k:stat_summary(v) for k,v in sorted(by_season.items())},
      "team_stat_history":{k:stat_summary(v) for k,v in sorted(by_team.items())},
      "career_stat_history":stat_summary(rows),
      "team_timeline":[{"team_id":k,"first_game":min(v).isoformat(),"last_game":max(v).isoformat(),
                       "games":len(v)} for k,v in sorted(team_dates.items())],
      "verified_roster_events":sorted(roster,key=lambda e:str(e.get("effective_at") or e.get("valid_from"))),
      "verified_role_events":sorted(roles,key=lambda e:str(e.get("effective_at") or e.get("valid_from"))),
      "history_semantics":"GAME_OBSERVED_STINTS_PLUS_EXPLICIT_EVENTS",
      "unknown_gaps_are_not_INFERRED_TRADES":True}

def reconstruct_team_history(facts: Iterable[Mapping[str,Any]], *,
    team_id: str, as_of_utc: str,
    team_events: Iterable[Mapping[str,Any]]=()) -> dict[str,Any]:
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    rows=[]; seen=set()
    for f in facts:
        if str(f.get("team_id"))!=str(team_id): continue
        game=_dt(f.get("game_date_utc")); ing=_dt(f.get("ingested_at_utc"))
        pub=_dt(f.get("source_published_at") or f.get("source_updated_at") or f.get("ingested_at_utc"))
        if not game or not ing or not pub or game>=cutoff or ing>cutoff or pub>cutoff: continue
        key=(str(f.get("game_id")),str(f.get("player_id")))
        if key in seen: continue
        seen.add(key); rows.append(dict(f,_game=game))
    by_season=defaultdict(list); by_player=defaultdict(float); game_teams=defaultdict(set)
    for r in rows:
        by_season[str(r.get("season_id") or "UNKNOWN")].append(r)
        by_player[str(r["player_id"])]+=float(r.get("minutes_seconds") or 0)/60
        game_teams[str(r["game_id"])].add(str(r["team_id"]))
    events=[]
    for e in team_events:
        eff=_dt(e.get("effective_at") or e.get("valid_from"))
        pub=_dt(e.get("published_at") or e.get("observed_at") or e.get("ingested_at"))
        if str(e.get("team_id"))==str(team_id) and eff and pub and eff<=cutoff and pub<=cutoff:
            events.append(dict(e))
    seasons={}
    for season,items in sorted(by_season.items()):
        players=defaultdict(float)
        for r in items: players[str(r["player_id"])]+=float(r.get("minutes_seconds") or 0)/60
        total=sum(players.values())
        seasons[season]={"player_game_rows":len(items),"games":len({r["game_id"] for r in items}),
          "players":len(players),"minutes":total,
          "top_minute_shares":[{"player_id":p,"minutes":m,"share":m/total if total else None}
             for p,m in sorted(players.items(),key=lambda kv:(-kv[1],kv[0]))[:15]]}
    return {"team_id":str(team_id),"as_of_utc":cutoff.isoformat(),
      "team_game_count":len({r["game_id"] for r in rows}),"player_game_rows":len(rows),
      "season_history":seasons,
      "career_minute_leaders":[{"player_id":p,"minutes":m} for p,m in sorted(by_player.items(),key=lambda kv:(-kv[1],kv[0]))[:25]],
      "verified_team_events":events,
      "coverage":"ONLY_SUPPLIED_PLAYER_GAME_FACTS","regime_changes":"ONLY_EXPLICITLY_SOURCED_EVENTS"}
