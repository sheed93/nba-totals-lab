"""Download a narrow ESPN/SportsDataverse cross-check bundle for NBA 2024-25.

The bundle is for exact-ID validation of NBA Stats M:60 player-minute rows.
No normalization or name-based matching is performed by this downloader.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "raw" / "sportsdataverse" / "espn_crosscheck_2024_25"

ASSETS = (
    {
        "name": "play_by_play_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2025.parquet",
        "release_tag": "espn_nba_pbp",
        "resource": "espn_play_by_play",
    },
    {
        "name": "player_box_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2025.parquet",
        "release_tag": "espn_nba_player_boxscores",
        "resource": "espn_player_boxscore",
    },
    {
        "name": "team_box_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_team_boxscores/team_box_2025.parquet",
        "release_tag": "espn_nba_team_boxscores",
        "resource": "espn_team_boxscore",
    },
    {
        "name": "nba_schedule_crosswalk_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_crosswalk/nba_schedule_crosswalk_2025.parquet",
        "release_tag": "nba_crosswalk",
        "resource": "espn_schedule_crosswalk",
    },
    {
        "name": "nba_team_crosswalk_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_crosswalk/nba_team_crosswalk_2025.parquet",
        "release_tag": "nba_crosswalk",
        "resource": "espn_team_crosswalk",
    },
    {
        "name": "nba_player_crosswalk_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_crosswalk/nba_player_crosswalk_2025.parquet",
        "release_tag": "nba_crosswalk",
        "resource": "espn_player_crosswalk",
    },
    {
        "name": "team_box_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_team_boxscores/team_box_2025.parquet",
        "release_tag": "espn_nba_team_boxscores",
        "resource": "espn_team_boxscore",
    },
)


def git_blob_sha1(payload: bytes) -> str:
    header = b"blob " + str(len(payload)).encode("ascii") + b"\0"
    return hashlib.sha1(header + payload).hexdigest()


def download_asset(asset: dict, output_dir: Path, previous_manifest: dict | None,
                   force: bool = False) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / asset["name"]
    old = {
        item.get("name"): item
        for item in (previous_manifest or {}).get("assets", [])
    }.get(asset["name"])

    if destination.exists() and not force:
        payload = destination.read_bytes()
        sha256 = hashlib.sha256(payload).hexdigest()
        if old is None or old.get("sha256") != sha256:
            raise RuntimeError("existing_file_not_verified_against_manifest:" + asset["name"])
        if not payload.startswith(b"PAR1") or not payload.endswith(b"PAR1"):
            raise RuntimeError("existing_file_not_parquet:" + asset["name"])
        return {
            **asset,
            "path": str(destination.resolve()),
            "byte_count": len(payload),
            "sha256": sha256,
            "git_blob_sha1": git_blob_sha1(payload),
            "downloaded_at_utc": old.get("downloaded_at_utc"),
            "download_status": "ALREADY_PRESENT_VERIFIED",
        }

    request = urllib.request.Request(
        asset["url"],
        headers={"User-Agent": "JUPITER-1.2-ESPN-crosscheck/1.0"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = response.read()
        final_url = response.geturl()
        etag = response.headers.get("ETag")
        last_modified = response.headers.get("Last-Modified")
        content_length = response.headers.get("Content-Length")

    if not payload.startswith(b"PAR1") or not payload.endswith(b"PAR1"):
        raise RuntimeError("download_not_parquet:" + asset["name"])

    temporary = destination.with_suffix(destination.suffix + ".part")
    temporary.write_bytes(payload)
    temporary.replace(destination)
    return {
        **asset,
        "path": str(destination.resolve()),
        "final_url": final_url,
        "etag": etag,
        "last_modified": last_modified,
        "content_length_header": content_length,
        "byte_count": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "git_blob_sha1": git_blob_sha1(payload),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "download_status": "DOWNLOADED_AND_HASHED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    manifest_path = args.output_dir / "download_manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    assets = [
        download_asset(asset, args.output_dir, previous, force=args.force)
        for asset in ASSETS
    ]
    manifest = {
        "manifest_version": "jupiter-espn-crosscheck-download-1.0",
        "provider": "sportsdataverse_espn_nba",
        "season_ending_year": 2025,
        "attribution": "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0",
        "use_scope": "private_personal_research; ESPN upstream terms remain separate",
        "network_access_performed": True,
        "assets": assets,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"manifest_path": str(manifest_path), "assets": assets}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
