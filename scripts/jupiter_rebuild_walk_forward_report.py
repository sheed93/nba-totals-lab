"""Rebuild the historical walk-forward report from the committed research archive.

This command performs no network requests and writes no source data. It replays
the current archived game set through the leakage-safe JUPITER evaluator.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.walk_forward import evaluate_archive
ARCHIVE = ROOT / "data" / "game_history.json"
REPORT = ROOT / "data" / "walk_forward_report.json"


def main() -> int:
    if not ARCHIVE.is_file():
        raise FileNotFoundError("historical_game_archive_missing")
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    result = evaluate_archive(archive)
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    common = result.get("common_cohort", {})
    print(json.dumps({
        "status": result.get("status"),
        "games_archived": result.get("games_archived"),
        "common_cohort_size": common.get("sample_size"),
        "common_cohort_comparable": common.get("comparable"),
        "best_by_mae": result.get("best_by_mae"),
        "report_path": str(REPORT.relative_to(ROOT)),
        "network_requests": 0,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
