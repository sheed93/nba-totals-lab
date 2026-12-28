"""Persistent append-only SQLite archive for JUPITER 1.0.

Stores immutable raw payloads, ingestion manifests, normalized fact versions and
sourced timeline events. SQLite is the local reference backend; production object
storage/managed DB can implement the same logical contract later.
"""
from __future__ import annotations
import hashlib, json, sqlite3
from pathlib import Path
from typing import Any, Iterable, Mapping
from engine.source_contracts import validate_ingestion_manifest
from engine.historical_store import validate_player_game_fact, coverage_report
from engine.jupiter_memory import validate_timeline_event, build_memory_snapshot
from engine.jupiter_periods import validate_team_game_score, build_game_scorecards, point_in_time_team_game_scores
from engine.jupiter_schedule import validate_schedule_observation, schedule_coverage

def _parse_archive_time(value: Any):
    from datetime import datetime, timezone
    if not isinstance(value,str) or not value: return None
    try:
        parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)

def _json(value: Any) -> str:
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,default=str)

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

class JupiterArchive:
    """Append-only local archive. Rows cannot be updated/deleted after insertion."""
    def __init__(self, database_path: str | Path):
        self.path=str(database_path)
        Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        self._initialize()

    def _connect(self):
        db=sqlite3.connect(self.path,timeout=30)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _initialize(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS raw_payloads(
              payload_sha256 TEXT PRIMARY KEY, payload BLOB NOT NULL,
              byte_count INTEGER NOT NULL, stored_at_utc TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS ingestion_batches(
              batch_id TEXT PRIMARY KEY, provider TEXT NOT NULL, resource TEXT NOT NULL,
              fetched_at_utc TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
              manifest_json TEXT NOT NULL,
              FOREIGN KEY(payload_sha256) REFERENCES raw_payloads(payload_sha256));
            CREATE TABLE IF NOT EXISTS player_game_facts(
              fact_hash TEXT PRIMARY KEY, batch_id TEXT NOT NULL,
              player_id TEXT NOT NULL, game_id TEXT NOT NULL,
              source_provider TEXT NOT NULL, source_record_id TEXT NOT NULL,
              fact_json TEXT NOT NULL,
              FOREIGN KEY(batch_id) REFERENCES ingestion_batches(batch_id));
            CREATE TABLE IF NOT EXISTS timeline_events(
              event_hash TEXT NOT NULL, batch_id TEXT NOT NULL,
              event_id TEXT NOT NULL, source_provider TEXT NOT NULL,
              source_record_id TEXT NOT NULL, event_json TEXT NOT NULL,
              PRIMARY KEY(event_hash,batch_id),
              FOREIGN KEY(batch_id) REFERENCES ingestion_batches(batch_id));
            CREATE INDEX IF NOT EXISTS idx_facts_player_game ON player_game_facts(player_id,game_id);
            CREATE INDEX IF NOT EXISTS idx_facts_game ON player_game_facts(game_id);
            CREATE INDEX IF NOT EXISTS idx_events_event_id ON timeline_events(event_id);
            CREATE TABLE IF NOT EXISTS team_game_scores(
              score_hash TEXT PRIMARY KEY, batch_id TEXT NOT NULL, game_id TEXT NOT NULL,
              team_id TEXT NOT NULL, score_json TEXT NOT NULL,
              FOREIGN KEY(batch_id) REFERENCES ingestion_batches(batch_id));
            CREATE TABLE IF NOT EXISTS quarantined_rows(
              quarantine_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, row_index INTEGER,
              reason TEXT NOT NULL, row_json TEXT NOT NULL,
              FOREIGN KEY(batch_id) REFERENCES ingestion_batches(batch_id));
            CREATE INDEX IF NOT EXISTS idx_team_scores_game ON team_game_scores(game_id);
            CREATE TABLE IF NOT EXISTS schedule_observations(
              schedule_hash TEXT PRIMARY KEY, batch_id TEXT NOT NULL, game_id TEXT NOT NULL,
              source_provider TEXT NOT NULL, season_id TEXT NOT NULL, schedule_json TEXT NOT NULL,
              FOREIGN KEY(batch_id) REFERENCES ingestion_batches(batch_id));
            CREATE INDEX IF NOT EXISTS idx_schedule_provider_game ON schedule_observations(source_provider,game_id);
            """)
            for table in ("raw_payloads","ingestion_batches","player_game_facts","timeline_events","team_game_scores","quarantined_rows","schedule_observations"):
                db.executescript(f"""
                CREATE TRIGGER IF NOT EXISTS {table}_no_update
                BEFORE UPDATE ON {table} BEGIN SELECT RAISE(ABORT,'JUPITER_ARCHIVE_APPEND_ONLY'); END;
                CREATE TRIGGER IF NOT EXISTS {table}_no_delete
                BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT,'JUPITER_ARCHIVE_APPEND_ONLY'); END;
                """)

    def ingest_batch(self, *, manifest: Mapping[str,Any], raw_payload: bytes,
        facts: Iterable[Mapping[str,Any]], events: Iterable[Mapping[str,Any]]=(),
        schedule_observations: Iterable[Mapping[str,Any]]=(), team_game_scores: Iterable[Mapping[str,Any]]=(), quarantine_rows: Iterable[Mapping[str,Any]]=(),
        source_record_count: int | None=None) -> dict[str,Any]:
        checked=validate_ingestion_manifest(manifest)
        if not isinstance(raw_payload,bytes): raise TypeError("raw_payload_must_be_bytes")
        digest=_sha(raw_payload)
        if digest!=checked["raw_payload_sha256"].lower(): raise ValueError("raw_payload_hash_mismatch")
        fact_rows=[validate_player_game_fact(f) for f in facts]
        event_rows=[validate_timeline_event(e) for e in events]
        score_rows=[validate_team_game_score(s) for s in team_game_scores]
        schedule_rows=[validate_schedule_observation(s) for s in schedule_observations]
        quarantine=list(quarantine_rows)
        observed_count=len(fact_rows) if source_record_count is None else source_record_count
        if isinstance(observed_count,bool) or not isinstance(observed_count,int) or observed_count<len(fact_rows):
            raise ValueError("invalid_source_record_count")
        if checked["record_count"]!=observed_count:
            raise ValueError("manifest_record_count_mismatch")
        if checked["status"] not in {"FETCHED","EMPTY"}:
            raise ValueError("batch_status_not_ingestable")
        if any(str(f["raw_payload_hash"]).lower()!=digest for f in fact_rows):
            raise ValueError("fact_raw_payload_hash_mismatch")
        if any(str(s["raw_payload_hash"]).lower()!=digest for s in score_rows):
            raise ValueError("team_score_raw_payload_hash_mismatch")
        if any(str(s["raw_payload_hash"]).lower()!=digest for s in schedule_rows):
            raise ValueError("schedule_raw_payload_hash_mismatch")
        fact_rows=[dict(f,batch_id=checked["batch_id"]) for f in fact_rows]
        event_rows=[dict(e,batch_id=checked["batch_id"]) for e in event_rows]
        manifest_json=_json(checked)
        stored_at=checked["fetched_at_utc"]
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing=db.execute("SELECT payload FROM raw_payloads WHERE payload_sha256=?",(digest,)).fetchone()
            if existing is None:
                db.execute("INSERT INTO raw_payloads VALUES(?,?,?,?)",(digest,raw_payload,len(raw_payload),stored_at))
            elif bytes(existing["payload"])!=raw_payload:
                raise ValueError("raw_payload_hash_collision")
            db.execute("INSERT INTO ingestion_batches VALUES(?,?,?,?,?,?)",
              (checked["batch_id"],checked["provider"],checked["resource"],
               checked["fetched_at_utc"],digest,manifest_json))
            for f in fact_rows:
                fh=hashlib.sha256(_json(f).encode()).hexdigest()
                db.execute("INSERT INTO player_game_facts VALUES(?,?,?,?,?,?,?)",
                  (fh,checked["batch_id"],str(f["player_id"]),str(f["game_id"]),
                   str(f["source_provider"]),str(f["source_record_id"]),_json(f)))
            for e in event_rows:
                db.execute("INSERT INTO timeline_events VALUES(?,?,?,?,?,?)",
                  (e["event_hash"],checked["batch_id"],str(e["event_id"]),
                   str(e["source_provider"]),str(e["source_record_id"]),_json(e)))
            for s in schedule_rows:
                schedule=dict(s,batch_id=checked["batch_id"])
                sh=hashlib.sha256(_json(schedule).encode()).hexdigest()
                db.execute("INSERT INTO schedule_observations VALUES(?,?,?,?,?,?)",
                  (sh,checked["batch_id"],str(s["game_id"]),str(s["source_provider"]),
                   str(s["season_id"]),_json(schedule)))
            for s in score_rows:
                score=dict(s,batch_id=checked["batch_id"])
                sh=hashlib.sha256(_json(score).encode()).hexdigest()
                db.execute("INSERT INTO team_game_scores VALUES(?,?,?,?,?)",
                  (sh,checked["batch_id"],str(s["game_id"]),str(s["team_id"]),_json(score)))
            for i,q in enumerate(quarantine):
                qid=hashlib.sha256((checked["batch_id"]+":"+str(i)+":"+_json(q)).encode()).hexdigest()
                db.execute("INSERT INTO quarantined_rows VALUES(?,?,?,?,?)",
                  (qid,checked["batch_id"],q.get("row_index",q.get("index",i)),
                   str(q.get("reason","UNSPECIFIED")), _json(q)))
        return {"batch_id":checked["batch_id"],"payload_sha256":digest,
          "fact_count":len(fact_rows),"source_record_count":observed_count,"event_count":len(event_rows),
          "team_game_score_count":len(score_rows),"schedule_observation_count":len(schedule_rows),"quarantined_row_count":len(quarantine),
          "status":"ARCHIVED_IMMUTABLY"}

    def read_snapshot(self, *, as_of_utc: str) -> dict[str,Any]:
        with self._connect() as db:
            facts=[json.loads(r["fact_json"]) for r in db.execute(
                "SELECT fact_json FROM player_game_facts ORDER BY fact_hash")]
            events=[json.loads(r["event_json"]) for r in db.execute(
                "SELECT event_json FROM timeline_events ORDER BY event_hash")]
            manifests=[r["batch_id"] for r in db.execute(
                "SELECT batch_id FROM ingestion_batches ORDER BY batch_id")]
        return build_memory_snapshot(facts,events=events,as_of_utc=as_of_utc,
            source_manifest_ids=manifests)

    def read_scorecards(self, *, as_of_utc: str) -> dict[str,Any]:
        with self._connect() as db:
            rows=[json.loads(r["score_json"]) for r in db.execute(
                "SELECT score_json FROM team_game_scores ORDER BY game_id,team_id,score_hash")]
        return build_game_scorecards(point_in_time_team_game_scores(rows,as_of_utc=as_of_utc))

    def coverage_audit(self, *, as_of_utc: str) -> dict[str,Any]:
        snapshot=self.read_snapshot(as_of_utc=as_of_utc)
        with self._connect() as db:
            score_rows=[json.loads(r["score_json"]) for r in db.execute(
                "SELECT score_json FROM team_game_scores ORDER BY game_id,team_id,score_hash")]
        eligible_scores=point_in_time_team_game_scores(score_rows,as_of_utc=as_of_utc)
        scorecards=build_game_scorecards(eligible_scores)
        complete=sum(1 for g in scorecards["games"] if g["status"]=="COMPLETE")
        partial=scorecards["game_count"]-complete
        return {"as_of_utc":as_of_utc,
            "player_game_coverage":coverage_report(snapshot["facts"]),
            "team_score_observations":len(eligible_scores),
            "scorecard_game_count":scorecards["game_count"],
            "complete_scorecards":complete,"partial_or_review_scorecards":partial,
            "expected_game_denominator":None,
            "league_completeness":"NOT_ESTABLISHED_NO_VERIFIED_SCHEDULE_DENOMINATOR",
            "status":"EMPTY" if not snapshot["facts"] and not eligible_scores else "SCOPED_COVERAGE_AUDIT"}

    def read_schedule_observations(self) -> list[dict[str,Any]]:
        with self._connect() as db:
            rows=db.execute("SELECT schedule_json FROM schedule_observations ORDER BY game_id,source_provider,schedule_hash")
            return [json.loads(r["schedule_json"]) for r in rows]

    def schedule_coverage_report(self, *, as_of_utc: str, schedule_provider: str,
                                 season_id: str | None=None) -> dict[str,Any]:
        with self._connect() as db:
            scores=[json.loads(r["score_json"]) for r in db.execute(
                "SELECT score_json FROM team_game_scores")]
        return schedule_coverage(self.read_schedule_observations(),scores,
            as_of_utc=as_of_utc,provider=schedule_provider,season_id=season_id)

    def source_coverage_report(self, *, as_of_utc: str) -> dict[str,Any]:
        """Report observed provider/resource coverage without inventing expected totals."""
        from datetime import datetime, timezone
        try:
            cutoff=datetime.fromisoformat(as_of_utc.replace("Z","+00:00"))
        except (AttributeError,ValueError):
            raise ValueError("invalid_as_of_utc")
        if cutoff.tzinfo is None:
            raise ValueError("timezone_required:as_of_utc")
        cutoff_text=cutoff.isoformat()
        with self._connect() as db:
            batches=[dict(r) for r in db.execute(
                "SELECT batch_id,provider,resource,fetched_at_utc,manifest_json FROM ingestion_batches ORDER BY provider,resource,batch_id")]
            facts=[json.loads(r["fact_json"]) for r in db.execute(
                "SELECT fact_json FROM player_game_facts")]
            scores=[json.loads(r["score_json"]) for r in db.execute(
                "SELECT score_json FROM team_game_scores")]
            quarantines=[dict(r) for r in db.execute(
                "SELECT q.batch_id,q.reason FROM quarantined_rows q")]
        eligible_batches=[]
        eligible_ids=set()
        for batch in batches:
            fetched=_parse_archive_time(batch["fetched_at_utc"])
            if fetched is None or fetched>cutoff: continue
            manifest=json.loads(batch["manifest_json"])
            eligible_batches.append((batch,manifest)); eligible_ids.add(batch["batch_id"])
        groups={}
        for batch,manifest in eligible_batches:
            key=(batch["provider"],batch["resource"])
            item=groups.setdefault(key,{"provider":key[0],"resource":key[1],
                "batch_count":0,"manifest_record_count":0,"accepted_player_game_facts":0,
                "team_game_score_observations":0,"quarantined_rows":0,
                "first_fetch_at_utc":None,"last_fetch_at_utc":None,
                "first_game_date_utc":None,"last_game_date_utc":None,
                "batch_statuses":{}})
            item["batch_count"]+=1
            item["manifest_record_count"]+=int(manifest.get("record_count",0))
            item["batch_statuses"][manifest.get("status","UNKNOWN")]=item["batch_statuses"].get(manifest.get("status","UNKNOWN"),0)+1
            fetched=batch["fetched_at_utc"]
            item["first_fetch_at_utc"]=min(filter(None,[item["first_fetch_at_utc"],fetched]),default=fetched)
            item["last_fetch_at_utc"]=max(filter(None,[item["last_fetch_at_utc"],fetched]),default=fetched)
        batch_to_group={b["batch_id"]:(b["provider"],b["resource"]) for b,m in eligible_batches}
        def add_game_date(item,value):
            parsed=_parse_archive_time(value)
            if parsed is None or parsed>cutoff: return
            iso=parsed.isoformat()
            item["first_game_date_utc"]=min(filter(None,[item["first_game_date_utc"],iso]),default=iso)
            item["last_game_date_utc"]=max(filter(None,[item["last_game_date_utc"],iso]),default=iso)
        for fact in facts:
            batch_id=str(fact.get("batch_id") or "")
            if batch_id not in batch_to_group: continue
            ingested=_parse_archive_time(fact.get("ingested_at_utc"))
            published=_parse_archive_time(fact.get("source_published_at") or fact.get("source_updated_at") or fact.get("ingested_at_utc"))
            game_at=_parse_archive_time(fact.get("game_date_utc"))
            if not ingested or not published or not game_at or max(ingested,published,game_at)>cutoff: continue
            item=groups[batch_to_group[batch_id]]
            item["accepted_player_game_facts"]+=1
            add_game_date(item,fact.get("game_date_utc"))
        for score in scores:
            batch_id=str(score.get("batch_id") or "")
            if batch_id not in batch_to_group: continue
            ingested=_parse_archive_time(score.get("ingested_at_utc"))
            published=_parse_archive_time(score.get("source_published_at") or score.get("source_updated_at") or score.get("ingested_at_utc"))
            game_at=_parse_archive_time(score.get("game_date_utc"))
            if not ingested or not published or not game_at or max(ingested,published,game_at)>cutoff: continue
            item=groups[batch_to_group[batch_id]]
            item["team_game_score_observations"]+=1
            add_game_date(item,score.get("game_date_utc"))
        for row in quarantines:
            batch_id=str(row.get("batch_id") or "")
            if batch_id in batch_to_group:
                groups[batch_to_group[batch_id]]["quarantined_rows"]+=1
        reports=sorted(groups.values(),key=lambda x:(x["provider"],x["resource"]))
        return {"as_of_utc":cutoff.isoformat(),"provider_resources":reports,
            "provider_count":len({x["provider"] for x in reports}),
            "resource_count":len(reports),
            "expected_game_denominator":None,
            "completeness":"NOT_ESTABLISHED_WITHOUT_VERIFIED_SCHEDULE_DENOMINATOR",
            "policy":"OBSERVED_COVERAGE_ONLY_NO_INFERRED_COMPLETENESS"}

    def audit(self) -> dict[str,Any]:
        with self._connect() as db:
            counts={table:db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("raw_payloads","ingestion_batches","player_game_facts","timeline_events","team_game_scores","quarantined_rows","schedule_observations")}
            payloads=db.execute("SELECT payload_sha256,payload FROM raw_payloads").fetchall()
        corrupt=[r["payload_sha256"] for r in payloads if _sha(bytes(r["payload"]))!=r["payload_sha256"]]
        return {"counts":counts,"corrupt_payload_hashes":corrupt,
          "integrity":"OK" if not corrupt else "CORRUPTION_DETECTED",
          "mutation_policy":"APPEND_ONLY_UPDATE_DELETE_BLOCKED"}
