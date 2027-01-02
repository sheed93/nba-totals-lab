"""Is each project alive? Every project is read alone: one broken file never hides the others."""
from __future__ import annotations

import csv
import json

from jupiter.facts import parse_time

LATE, SILENT = 3, 8             # hours
# project: (files that must be recent, ledgers whose lines must be older than their game)
PROJECTS = {
    "VENUS": ((("prévisions", "market_feed.json"), ("site", "venus/site/index.json")), ("venus/coach_*.csv", "venus/intuitions_*.csv", "venus/bridge_*.csv")),
    "JUPITER": ((("site", "jupiter/site/index.json"), ("collecte", "jupiter/quality.json")), ("jupiter/coach_*.csv", "jupiter/intuitions_*.csv", "jupiter/duo_*.csv")),
    "LUNA": ((("absences", "luna_context.json"),), ()),
}
SLOWER = {"collecte": 3, "absences": 18}  # collected every three hours; rewritten only when an absence changes


def _age(file, now):
    return (now - parse_time(json.loads(file.read_text(encoding="utf-8"))["generated_at"])).total_seconds() / 3600


def _ledgers(data, patterns):
    """(lines read, problems). Only the three last files of each kind: the others were read on the days before."""
    lines, wrong = 0, []
    for pattern in patterns:
        for file in sorted(data.glob(pattern))[-3:]:
            with file.open(encoding="utf-8", newline="") as handle:
                for number, row in enumerate(csv.DictReader(handle), 2):
                    lines += 1
                    if None in row or None in row.values():
                        wrong.append(f"{file.name}, ligne {number} : colonnes manquantes")
                    elif row.get("tipoff") and parse_time(row["recorded_at"]) >= parse_time(row["tipoff"]):
                        wrong.append(f"{file.name}, ligne {number} : écrite après le début du match")
    return lines, wrong


def check(data, now):
    out = {}
    for name, (files, ledgers) in PROJECTS.items():
        try:
            ages = {label: round(max(0.0, _age(data / path, now) - SLOWER.get(label, 0)), 1) for label, path in files}
            lines, wrong = _ledgers(data, ledgers)
            worst = max(ages.values())
            status = "BROKEN" if wrong or worst > SILENT else "LATE" if worst > LATE else "OK"
            out[name] = {"status": status, "ages": ages, "lines": lines, "problems": wrong[:5]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            out[name] = {"status": "BROKEN", "ages": {}, "lines": 0, "problems": [f"fichier illisible : {type(error).__name__}"]}
    return out

