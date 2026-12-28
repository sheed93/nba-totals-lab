"""Deterministic, resumable historical backfill planning for JUPITER 1.2.
Planning is offline: it creates auditable work units but never calls vendor APIs.
"""
from __future__ import annotations
from datetime import date
import hashlib, json
from typing import Iterable, Mapping, Any

RESOURCES = ("schedule", "team_game_score", "period_scores", "player_game_boxscore", "availability", "transactions")
STATUSES = {"PLANNED", "READY", "FETCHED", "EMPTY", "FAILED", "BLOCKED", "REVIEW_REQUIRED"}

def _stable_hash(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()

def build_backfill_plan(*, provider: str, seasons: Iterable[str], resources: Iterable[str] = RESOURCES,
                        competitions: Iterable[str] = ("NBA",), start_date: str | None = None,
                        end_date: str | None = None, page_size: int = 100,
                        license_reference: str | None = None, adapter_version: str | None = None) -> dict[str, Any]:
    """Create deterministic work units per provider/competition/season/resource."""
    provider = str(provider).strip().lower()
    if not provider: raise ValueError("provider_required")
    season_list = sorted({str(s).strip() for s in seasons if str(s).strip()})
    resource_list = sorted({str(r).strip() for r in resources if str(r).strip()})
    competition_list = sorted({str(c).strip() for c in competitions if str(c).strip()})
    if not season_list or not resource_list or not competition_list:
        raise ValueError("seasons_resources_competitions_required")
    unknown = sorted(set(resource_list) - set(RESOURCES))
    if unknown: raise ValueError("unsupported_resources:" + ",".join(unknown))
    if isinstance(page_size, bool) or not isinstance(page_size, int) or page_size < 1 or page_size > 1000:
        raise ValueError("invalid_page_size")
    for label, value in (("start_date", start_date), ("end_date", end_date)):
        if value is not None:
            try: date.fromisoformat(value)
            except (TypeError, ValueError) as exc: raise ValueError("invalid_" + label) from exc
    if start_date and end_date and start_date > end_date: raise ValueError("start_date_after_end_date")
    tasks = []
    for season in season_list:
        for competition in competition_list:
            for resource in resource_list:
                identity = {"provider": provider, "competition": competition, "season_id": season,
                    "resource": resource, "start_date": start_date, "end_date": end_date,
                    "page_size": page_size, "adapter_version": adapter_version}
                blockers = ([] if license_reference else ["LICENSE_REFERENCE_REQUIRED"]) + ([] if adapter_version else ["VERIFIED_ADAPTER_VERSION_REQUIRED"])
                tasks.append({**identity, "task_id": _stable_hash(identity),
                    "request_fingerprint": _stable_hash({**identity, "license_reference": license_reference}),
                    "license_reference": license_reference, "status": "PLANNED" if not blockers else "BLOCKED",
                    "blockers": blockers, "cursor_in": None, "cursor_out": None, "pages_completed": 0,
                    "records_received": 0, "records_accepted": 0, "records_quarantined": 0})
    return {"plan_version": "jupiter-backfill-plan-1.2", "provider": provider, "task_count": len(tasks),
        "ready_count": sum(t["status"] == "PLANNED" for t in tasks),
        "blocked_count": sum(t["status"] == "BLOCKED" for t in tasks), "tasks": tasks, "network_requests_made": 0}

def apply_task_receipt(task: Mapping[str, Any], receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Apply an auditable connector receipt with strict state/count validation."""
    out = dict(task)
    if out.get("status") not in {"PLANNED", "READY", "FAILED"}: raise ValueError("task_not_runnable")
    required = ("status", "pages_completed", "records_received", "records_accepted", "records_quarantined", "cursor_out")
    for key in required:
        if key not in receipt: raise ValueError("receipt_missing:" + key)
    if receipt["status"] not in {"FETCHED", "EMPTY", "FAILED", "REVIEW_REQUIRED"}: raise ValueError("invalid_receipt_status")
    counts = [receipt[k] for k in required[1:5]]
    if any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in counts): raise ValueError("invalid_receipt_count")
    if receipt["records_accepted"] + receipt["records_quarantined"] > receipt["records_received"]:
        raise ValueError("receipt_counts_exceed_received")
    if receipt["status"] == "EMPTY" and receipt["records_received"] != 0: raise ValueError("empty_receipt_has_records")
    out.update({k: receipt[k] for k in required})
    out["last_error"] = receipt.get("error")
    return out

def summarize_backfill(plan: Mapping[str, Any]) -> dict[str, Any]:
    tasks = list(plan.get("tasks", []))
    counts = {status: sum(t.get("status") == status for t in tasks) for status in sorted(STATUSES)}
    return {"plan_version": plan.get("plan_version"), "task_count": len(tasks), "status_counts": counts,
        "records_received": sum(int(t.get("records_received", 0)) for t in tasks),
        "records_accepted": sum(int(t.get("records_accepted", 0)) for t in tasks),
        "records_quarantined": sum(int(t.get("records_quarantined", 0)) for t in tasks),
        "complete": bool(tasks) and all(t.get("status") in {"FETCHED", "EMPTY"} for t in tasks),
        "network_requests_made_by_planner": 0}
