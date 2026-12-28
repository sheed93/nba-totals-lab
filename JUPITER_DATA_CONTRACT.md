# JUPITER — Identity & Historical Data Contract 0.2

## 1. Identity policy

The internal `player_id` is an immutable UUID generated once when a player is first registered. It is the only player key used by JUPITER profiles, game logs, projections, form snapshots and ledgers.

Provider IDs are crosswalks, not canonical keys. A crosswalk is unique on `(provider, external_id)`. Names, jersey numbers, team abbreviations and positions are attributes or time-bounded aliases only; they must never be used as automatic identity keys.

### Provider strategy

| Provider | Role | Policy |
|---|---|---|
| Sportradar NBA | Preferred candidate for high-quality official NBA coverage, if licensing and budget permit | Use NBA league-specific player UUID as a strong provider crosswalk; retain SR ID as a separate namespace |
| NBA Stats | Candidate low-cost NBA-native reference | Preserve PERSON_ID as provider ID; do not assume it is a universal key or guaranteed feed availability |
| ESPN | Existing NEPTUNE ecosystem / supplementary cross-check | Store ESPN athlete ID as a separate provider crosswalk |
| Basketball Reference | Secondary historical verification only | Store its identifier only after an explicit verified mapping |

No single external vendor ID is assumed to transfer across products or leagues. Provider IDs are namespaced.

Sportradar documentation describes NBA player UUIDs as stable once created, while also warning that duplicate profiles can occur and that IDs are product-specific. It is therefore a strong candidate source, not a substitute for our internal identity key. NBA Stats PERSON_ID is another source identifier, not our internal key.

## 2. Registry record

```json
{
  "player_id": "immutable-internal-uuid",
  "display_name": "Player Name",
  "status": "active",
  "provider_ids": [
    {
      "provider": "sportradar",
      "external_id": "provider-player-uuid",
      "valid_from": null,
      "valid_to": null,
      "source": "verified_roster"
    }
  ],
  "name_aliases": [
    {"name": "Historical Display Name", "valid_from": "2020-10-01", "valid_to": null}
  ],
  "metadata": {},
  "merged_into": null
}
```

A confirmed duplicate is never silently deleted. Its record becomes a tombstone with `status=merged` and `merged_into`; provider mappings and aliases are transferred to the surviving record. Conflicting mappings stop the operation and require manual review.

## 3. Player-game fact contract

Every observed player-game row must carry:
- internal `player_id`
- stable internal `game_id`
- `game_date_utc` and NBA season identifier
- `team_id` and `opponent_team_id` as internal team IDs
- `is_home`, `started`, `minutes_seconds`
- observed box-score fields with explicit nullability
- `source_provider`, `source_record_id`, `source_updated_at`
- `ingested_at_utc`, `raw_payload_hash`, `schema_version`

Never use display name, jersey number or team abbreviation as a relational key. Never overwrite a raw observation in place; corrections are new versions with source timestamps and lineage.

## 4. Historical snapshots and leakage prevention

Every pregame feature or form snapshot has an immutable `as_of_utc`. A row is eligible only if its game ended before the cutoff and its source observation was available by the cutoff. The second condition prevents late corrections from leaking into historical replay.

Store at minimum:
- `valid_time`: when the fact was true in the real world
- `observed_time`: when the provider published/updated it
- `ingested_time`: when JUPITER captured it

Injury, availability, starting lineup and rotation information must be timestamped separately. A current injury label must never be retroactively applied to a historical prediction.

## 5. Intelligent player form — planned calculation contract

Form is not a single raw last-five average. Each snapshot should expose:
- season baseline
- rolling 5 / 10 / 20 game values
- exponentially weighted recent rate
- minutes trend and role/starting trend
- per-minute production trend, separated from workload trend
- volatility and consistency
- opponent/home-away splits with sample counts and shrinkage
- availability and data-quality flags
- comparison to the player's own baseline and league/role baseline

A form label (rising / stable / falling / volatile / insufficient data) must be derived from multiple measured signals, with confidence and sample size. Do not use narrative labels without the underlying metrics. A short sample must be shrunk toward season and role baselines.

## 6. Reproducibility and audit

Every derived profile, form snapshot and projection records:
- internal player and game IDs
- as-of cutoff and generation timestamp
- model and schema versions
- source snapshot IDs / hashes
- feature values and missingness
- calculation method and parameters

Raw source facts, normalized facts, features and predictions are separate layers. Rebuilds create new versioned outputs; they do not rewrite historical prediction records.

## 7. Operational gates

Do not activate a provider adapter until its identity mapping, coverage, update cadence, historical depth, licensing terms, rate limits and missing-data behavior are documented and tested. Do not call the current empty registry a populated player database. Do not publish betting probabilities from point estimates alone.


## 8. Team identity — JUPITER 0.3

The internal `team_id` is an immutable UUID for a franchise identity. Provider identifiers
are explicit, namespaced crosswalks; no abbreviation, display name, market name or city
is used as a relational key. The registry is intentionally empty until each mapping is
verified against a named source.

Team aliases are time-bounded and typed (for example franchise name, market name,
display name or abbreviation). A relocation or rebrand does not automatically create
a new franchise identity. The historical continuity decision must be documented from
an authoritative source before aliases are attached. Expansion franchises receive new
internal IDs. Where franchise continuity is disputed or a league/provider's historical
entity model differs, retain separate source mappings and require manual adjudication.

Team-season facts, game participation and rosters are separate temporal records. A
franchise identity must not be confused with a season-specific team label or a team's
roster at a particular date. Historical team IDs must never be inferred from current
abbreviations.

### Team registry and game linkage

`data/team_identity_registry.json` is the authoritative internal franchise crosswalk.
`schemas/team_identity.schema.json` defines an individual team record.
Player-game facts reference internal `team_id` and `opponent_team_id`; game records
will separately bind two franchise IDs, venue, scheduled/tipoff/end timestamps,
season, provider identifiers and source observation timestamps.

No real franchise rows are preloaded in this phase: this avoids inventing provider
mappings or silently choosing historical continuity rules. The next ingestion gate is
a verified 30-franchise seed with source evidence and provider IDs, followed by game
identity and team-season schemas.
