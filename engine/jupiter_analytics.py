"""JUPITER 1.0 analytics orchestration over validated historical facts."""
from __future__ import annotations
from collections import defaultdict
from typing import Any, Iterable, Mapping, Sequence

from engine.historical_store import point_in_time_facts
from engine.jupiter_stats import build_player_stat_profile
from engine.team_game_stats import build_team_game_boxscores

def build_analytics_snapshot(
    facts: Iterable[Mapping[str, Any]], *, as_of_utc: str,
    season_id: str | None = None, player_windows: Sequence[int] = (5,10,20,30),
) -> dict[str, Any]:
    """Create a deterministic, read-only snapshot from point-in-time facts."""
    eligible=point_in_time_facts(facts,as_of_utc=as_of_utc)
    if season_id is not None:
        eligible=[r for r in eligible if str(r.get("season_id"))==str(season_id)]
    by_player=defaultdict(list)
    for row in eligible:
        by_player[str(row["player_id"])].append(row)
    players={
        pid: build_player_stat_profile(rows,player_id=pid,as_of_utc=as_of_utc,
            season_id=season_id,windows=player_windows)
        for pid,rows in sorted(by_player.items())
    }
    teams=build_team_game_boxscores(eligible)
    return {
        "snapshot_version":"jupiter-1.0.0-candidate",
        "as_of_utc":as_of_utc,"season_filter":season_id,
        "source_fact_count":len(eligible),
        "player_count":len(players),
        "player_profiles":players,
        "team_game_statistics":teams,
        "data_quality":{
            "historical_coverage":"ONLY_SUPPLIED_VALIDATED_FACTS",
            "league_completeness":"NOT_ESTABLISHED",
            "predictive_status":"DESCRIPTIVE_ONLY_NOT_CALIBRATED",
        },
    }
