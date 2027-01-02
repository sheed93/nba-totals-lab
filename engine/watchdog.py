#!/usr/bin/env python3
"""Decide whether each NEPTUNE pipeline needs to be started again, and do it.

GitHub starts scheduled workflows far less often than asked. The only action
this can take is dispatching an existing workflow on main: it never edits code
or data, and it stops after two failures in a row (a person or ORBIT decides).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen

# Workflow file -> longest acceptable silence, in hours.
PIPELINES = {
    "intraday_markets.yml": 1,
    "settlement_monitor.yml": 1,
    "luna-context.yml": 2,
    "jupiter_data.yml": 1,
    "auto_sync.yml": 26,
    "luna-evaluation.yml": 26,
    "orbit_learning.yml": 26,
    "market_history.yml": 8 * 24,
}


def decide(runs, max_silence, now):
    """runs: newest first. Return (action, reason); action is ok, wait, run, retry or escalate."""
    def age(run):
        return (now - datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))).total_seconds() / 3600

    if any(run["status"] != "completed" and age(run) < 1 for run in runs):
        return "wait", "une exécution est en cours"
    results = [run["conclusion"] for run in runs if run["conclusion"] in ("success", "failure")]
    if results[:2] == ["failure", "failure"]:
        return "escalate", "deux échecs de suite"
    if results[:1] == ["failure"]:
        return "retry", "dernier passage en échec"
    if not runs:
        return "run", "jamais exécuté"
    if age(runs[0]) > max_silence:
        return "run", f"silencieux depuis {age(runs[0]):.1f} h"
    return "ok", f"dernier passage il y a {age(runs[0]):.1f} h"


def api(path, payload=None):
    request = Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                               "Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=30) as response:
        body = response.read()
    return json.loads(body) if body else {}


def main(call=api, now=None):
    now = now or datetime.now(timezone.utc)
    lines, broken = ["| Automatisation | Décision | Raison |", "|---|---|---|"], False
    for workflow, max_silence in PIPELINES.items():
        try:
            runs = call(f"actions/workflows/{workflow}/runs?branch=main&per_page=10")["workflow_runs"]
            action, reason = decide(runs, max_silence, now)
            if action in ("run", "retry"):
                call(f"actions/workflows/{workflow}/dispatches", {"ref": "main"})
        except (OSError, KeyError, ValueError) as exc:
            action, reason, broken = "erreur", str(exc)[:160], True
        lines.append(f"| {workflow} | {action} | {reason} |")
    report = "\n".join(lines)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(report + "\n")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
