# JUPITER — Historical Memory & Data Engineering

## Objective
Build a reliable, replayable NBA historical memory. More rows are useful only when
identity, timestamps, provenance, semantics and coverage are known.

## Storage layers — never mix them
1. Raw source archive: immutable source payload, provider, retrieval time, source
   publication/update time, request parameters, response hash and licensing metadata.
2. Identity layer: internal player/game/team UUIDs and verified provider crosswalks.
   Names and jersey numbers are attributes, never join keys.
3. Normalized facts: one versioned player-game observation per source record, with
   explicit nulls, seconds of playing time and source provenance.
4. Temporal events: roster stints, transactions, availability, injury reports,
   return/ramp, role changes, coaching and system periods.
5. Feature snapshots: derived as-of views with exact input fact IDs/hashes and model
   version. Never overwrite prior snapshots.
6. Prediction ledger: immutable predictions and market snapshots; outcomes settle
   independently.

## Player history grain
The atomic statistical observation is a player in one game. Player-season summaries
are derived aggregates, not replacements for game logs. Store regular season,
play-in and playoffs separately. Preserve DNP/inactive/zero-minute rows if the source
distinguishes them from missing records; absent player rows are not zero stats.

Core dimensions: internal player/game/team/opponent IDs; game date/end, season and
phase; source publish/update and ingestion timestamps; seconds, starts and verified
role; points, rebounds, assists, 3PM, steals, blocks and turnovers; advanced stats
only with documented definitions; provider record ID, raw payload hash, schema and
correction lineage.

## Temporal truth
A fact is eligible for a historical prediction only when the game/event was effective
before cutoff, the provider had published it by cutoff, and JUPITER had captured it by
cutoff. Later corrections create new observation versions and cannot rewrite what was
knowable at an earlier timestamp.

## Player life-cycle and form
Age is calculated on each game date from a verified birth date. Career stage remains
descriptive until learned curves are validated. Development, peak, decline, injury
absence and retirement/exit are distinct processes. Form tracks minutes/workload
separately from per-minute/per-possession production, using 5/10/20 windows and
longer baselines with shrinkage, sample counts and volatility. Injury status is a dated
observation. Absence duration alone never manufactures a minutes cap.

## Team continuity and eras
A trade preserves individual player history but changes team context. Team continuity
is measured by player-minute share overlap. Coach/system periods, roster regimes and
tactical context are separate timelines. Old franchise aggregates are not current-team
evidence.

## Quality and coverage
Each batch reports received/accepted/rejected/duplicate rows; conflicting versions;
unique players/games/teams/seasons; per-field non-null counts; source window and refresh;
identity failures; and regular-season/play-in/playoff scope. Audits must label their
scope as only the supplied rows and never claim league completeness without a verified
denominator.

## Provider onboarding
Before activation: document API/product, terms, license and storage rights; confirm
historical depth, granularity, corrections and cadence; measure season-by-season
coverage against an independent schedule; test pagination, limits and retries; verify
provider IDs; capture raw response and hashes; run schema, duplicate, missingness and
point-in-time replay checks. Keep adapters isolated from canonical facts.

## Current status
The repository has team-game history but no verified complete player-game archive.
The source registry is intentionally empty. No player history is fabricated.
engine/historical_store.py validates supplied records, filters them point-in-time,
surfaces conflicts and reports coverage only for rows supplied.

## Next milestones
A. Select a historical player-game source with suitable rights.
B. Implement one isolated adapter and ingest a pilot season.
C. Verify identities and coverage before expanding seasons.
D. Add transaction, injury snapshot, role/rotation and coach/system sources.
E. Learn player trajectories and age/form effects with walk-forward splits.
F. Activate joint simulations and calibration only after those gates pass.
