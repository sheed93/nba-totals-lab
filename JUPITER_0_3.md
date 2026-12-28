# JUPITER 0.3 — Team identity foundation

## Delivered
- Immutable internal UUID per franchise identity.
- Provider crosswalks unique within a provider namespace.
- Typed, time-bounded aliases for franchise names, market names, display names and abbreviations.
- Exact-ID resolution only; labels never resolve identities.
- Validation of UUIDs, provider collisions and temporal ranges.
- Empty registry by design; no fabricated NBA IDs or franchise continuity decisions.

## Historical continuity policy
A relocation or rebrand is not automatically a new franchise. Attach historical labels
to one franchise only after a documented continuity decision. Expansion franchises
receive new IDs. Ambiguous historical cases require manual review.

## Files
- `engine/team_identity.py`
- `tests/test_team_identity.py`
- `data/team_identity_registry.json`
- `schemas/team_identity.schema.json`
- `JUPITER_DATA_CONTRACT.md`

## Not yet activated
No live provider adapter and no 30-team seed are included. Before seeding, verify each
franchise and every provider identifier against an authoritative source, record source
and retrieval metadata, then run registry collision and historical continuity audits.

## Next milestone: JUPITER 0.4
1. Seed exactly 30 current NBA franchise identities from verified records.
2. Add stable game identity and a game schema.
3. Add team-season and franchise-history records separately.
4. Build ingestion adapters only after coverage, historical depth, cadence, licensing,
   rate limits and correction behavior are assessed.
