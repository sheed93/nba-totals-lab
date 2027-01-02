#!/usr/bin/env python3
"""ORBIT learns: one pass over VENUS (with NEPTUNE's pipeline), JUPITER and LUNA.

Reads everything, writes only in data/orbit: site/orbit.json (the state of the moment) and
memory.jsonl (one line each time something changes, never modified). It changes no model.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / name) for name in ("ORBIT", "VENUS", "engine", "JUPITER")]
from orbit import health, observe, sources  # noqa: E402

VERSION = "orbit-learning-1.0"


def remember(folder, health_, notes, ideas, now):
    """Write down what changed since the last pass. Returns the whole memory."""
    file = folder / "memory.jsonl"
    memory = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()] if file.exists() else []
    last = {entry["id"]: entry["state"] for entry in memory}
    states = {f"health_{name}": (name, state["status"], "Santé", "") for name, state in health_.items()}
    states |= {n["id"]: (name, f"{n['tone']}:{n['level']}", n["title"], n["text"]) for name, found in notes.items() for n in found}
    states |= {f"idea_{i['id']}": (i["target"], i["decision"], i["title"], i["question"]) for i in ideas}
    fresh = [{"at": now.isoformat(), "id": key, "project": name, "before": last.get(key), "state": state, "title": title, "text": text}
             for key, (name, state, title, text) in states.items() if last.get(key) != state]
    if fresh:
        with file.open("a", encoding="utf-8") as handle:
            handle.writelines(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n" for entry in fresh)
    return memory + fresh, len(fresh)


def main(data=ROOT / "data", now=None):
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    folder = data / "orbit"
    (folder / "site").mkdir(parents=True, exist_ok=True)
    study, evidence = sources.read(ROOT / "VENUS" / "site" / "study.json"), sources.read(ROOT / "ORBIT" / "evidence.json")
    try:
        games, problem = sources.live_games(data, now), None
    except (OSError, ValueError, KeyError, TypeError) as error:  # The rest of ORBIT goes on.
        games, problem = [], f"{type(error).__name__}: {error}"[:200]
    state = health.check(data, now)
    notes, ideas = observe.every(data, games, study), observe.ideas(games, evidence)
    memory, fresh = remember(folder, state, notes, ideas, now)
    told = {"version": VERSION, "generated_at": now.isoformat(), "games": len(games), "problem": problem, "health": state, "notes": notes, "ideas": ideas, "evidence_on": evidence["made_on"],
            "decide": [i["id"] for i in ideas if i["decision"] in ("DECIDE", "CHECK", "REVIEW")], "memory": [m for m in memory if m["before"] is not None][-30:]}
    (folder / "site" / "orbit.json").write_text(json.dumps(told, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("ORBIT:", {name: s["status"] for name, s in state.items()}, {name: len(n) for name, n in notes.items()}, {i["id"]: i["decision"] for i in ideas}, f"{len(games)} live games, {fresh} changes.", problem or "")
    return told


if __name__ == "__main__":
    main()
