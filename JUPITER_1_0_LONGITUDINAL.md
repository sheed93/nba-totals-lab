# JUPITER 1.0 — Longitudinal player, team and game memory

## Player career reconstruction
`reconstruct_player_career` builds a time-bounded career record from normalized player-game facts. It reports career games/minutes, per-season and per-team statistical histories, observation counts, chronological team stints and franchise-level aggregates. Explicit roster and role events are retained separately with effective and publication timestamps.

A change in team ID observed in player-game rows establishes that games were played for different teams; it does not by itself prove the date or reason for a trade. Missing periods do not create inferred trades, waivers, injuries or retirement. Career per-36 outputs are withheld when the statistic is not observed for every included game.

## Team history
`reconstruct_team_history` rebuilds season-by-season player-game coverage, total rotation minutes and player minute shares. Explicit coach/system/franchise events may be added only when sourced and timestamped. Historical team identity is franchise-aware; historical rosters are not treated as today's roster.

## Match reconstruction
`reconstruct_game_history` combines the two team boxscore reconstructions into a match-level record. Combined points and margin are withheld unless both team point totals are complete. Home/away labels are carried only when source facts provide consistent flags. Games with missing teams or conflicting metadata are marked for review.

## Point-in-time policy
Game time, source publication/update time and ingestion time must all be no later than the requested cutoff. Future or late-arriving records are excluded. Events are filtered by both effective and publication/observation time.

## Limits
The reconstruction describes only supplied, validated facts. It does not prove full league or career completeness. A player may have an unobserved team stint or a missing season; those gaps remain unknown.
