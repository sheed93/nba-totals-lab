"""Fail if any generated JSON or JSONL file is unreadable."""
import json
from pathlib import Path

for path in Path("data").glob("*.json"):
    json.loads(path.read_text(encoding="utf-8"))
for path in Path("data").glob("*.jsonl"):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                json.loads(line)
