# JUPITER 1.0 — Longitudinal player and team memory

## Player career reconstruction
`reconstruct_player_career` builds a time-bounded career record from normalized player-game facts. It reports career games/minutes, season aggregates, franchise-level aggregates and chronological team stints. Explicit roster and role events are retained separately with effective and publication timestamps.

A change in team ID observed in player-game rows establishes that games were played for different teams; it does not by itself prove the date or reason for a trade. Missing periods do not create inferred trades, waivers, injuries or retirement.

## Team history
`reconstruct_team_history` rebuilds season-by-season player-game coverage, total rotation minutes and player minute shares. Explicit coach/system/franchise events may be added only when sourced and timestamped. Historical team identity is franchise-aware; historical rosters are not treated as today's roster.

## Point-in-time policy
Game time, source publication/update time and ingestion time must all be no later than the requested cutoff. Future or late-arriving records are excluded. Events are filtered by both effective and publication/observation time.

## Limits
The reconstruction describes only supplied, validated facts. It does not prove full league or career completeness. A player may have an unobserved team stint or a missing season; those gaps remain visible as unknown.
