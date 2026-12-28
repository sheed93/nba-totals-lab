"""Download reviewed public SportsDataverse 2024-25 pilot assets.

No API key, scraping, or third-party package is required. The schedule master
is pinned by Git blob SHA-1. Release assets are identified by official tag and
their exact SHA-256/Git blob SHA-1 are captured at retrieval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "raw" / "sportsdataverse" / "pilot_2024_25"

ASSETS = (
    {
        "name": "nba_stats_schedule_master.parquet",
        "url": "https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-stats-data/344a1e8391a12f2acb446c8f56f4197f8f840226/nba_stats/nba_stats_schedule_master.parquet",
        "source_kind": "commit_pinned_repository_file",
        "source_commit_sha": "344a1e8391a12f2acb446c8f56f4197f8f840226",
        "expected_git_blob_sha1": "8a65d70bb02ff46643868515eff2659dbc97e1a1",
        "resource": "schedule_master",
    },
    {
        "name": "nba_play_by_play_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_stats_pbp/nba_play_by_play_2025.parquet",
        "release_tag": "nba_stats_pbp",
        "source_kind": "github_release_asset",
        "resource": "play_by_play",
    },
    {
        "name": "player_boxscores_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_stats_player_boxscores/player_boxscores_2025.parquet",
        "release_tag": "nba_stats_player_boxscores",
        "source_kind": "github_release_asset",
        "repository_blob_sha1_reference": "f4039f9c172d8052dc250552c3a51aeedecde78a",
        "resource": "player_game_boxscore",
    },
    {
        "name": "team_boxscores_2025.parquet",
        "url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/nba_stats_team_boxscores/team_boxscores_2025.parquet",
        "release_tag": "nba_stats_team_boxscores",
        "source_kind": "github_release_asset",
        "repository_blob_sha1_reference": "f100e08ff6f050aa2fb51afbe6246c90c0711ede",
        "resource": "team_game_boxscore",
    },
)


def git_blob_sha1(payload: bytes) -> str:
    header = b"blob " + str(len(payload)).encode("ascii") + b"\0"
    return hashlib.sha1(header + payload).hexdigest()


def download_asset(asset: dict, output_dir: Path, *, force: bool = False,
                   previous_manifest: dict | None = None) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / asset["name"]
    previous_assets = {
        item.get("name"): item for item in (previous_manifest or {}).get("assets", [])
    }
    if destination.exists() and not force:
        payload = destination.read_bytes()
        actual_sha256 = hashlib.sha256(payload).hexdigest()
        previous = previous_assets.get(asset["name"])
        if previous is None or previous.get("sha256") != actual_sha256:
            raise RuntimeError("existing_file_not_verified_against_download_manifest:" + asset["name"])
        actual_git_sha = git_blob_sha1(payload)
        expected_git_sha = asset.get("expected_git_blob_sha1")
        if expected_git_sha and actual_git_sha != expected_git_sha:
            raise RuntimeError("existing_file_hash_mismatch:" + asset["name"])
        return {
            **asset,
            "path": str(destination.resolve()),
            "byte_count": len(payload),
            "git_blob_sha1": actual_git_sha,
            "repository_blob_sha1_matches": (
                actual_git_sha == asset["repository_blob_sha1_reference"]
                if asset.get("repository_blob_sha1_reference") else None
            ),
            "sha256": actual_sha256,
            "download_status": "ALREADY_PRESENT_VERIFIED",
            "downloaded_at_utc": previous.get("downloaded_at_utc"),
        }

    request = urllib.request.Request(
        asset["url"],
        headers={"User-Agent": "JUPITER-1.2-historical-research-pilot/1.0"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = response.read()
        final_url = response.geturl()
        etag = response.headers.get("ETag")
        last_modified = response.headers.get("Last-Modified")
        content_length = response.headers.get("Content-Length")

    if not payload.startswith(b"PAR1") or not payload.endswith(b"PAR1"):
        raise RuntimeError("download_not_parquet:" + asset["name"])
    actual_git_sha = git_blob_sha1(payload)
    expected_git_sha = asset.get("expected_git_blob_sha1")
    if expected_git_sha and actual_git_sha != expected_git_sha:
        raise RuntimeError(
            "pinned_source_blob_mismatch:" + asset["name"]
            + ":expected=" + expected_git_sha
            + ":actual=" + actual_git_sha
        )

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
        "git_blob_sha1": actual_git_sha,
        "repository_blob_sha1_matches": (
            actual_git_sha == asset["repository_blob_sha1_reference"]
            if asset.get("repository_blob_sha1_reference") else None
        ),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "download_status": "DOWNLOADED_AND_HASH_VERIFIED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--force", action="store_true", help="redownload assets; pinned schedule hash and Parquet format are still enforced")
    args = parser.parse_args()

    old_manifest_path = args.output_dir / "download_manifest.json"
    old_manifest = json.loads(old_manifest_path.read_text(encoding="utf-8")) if old_manifest_path.exists() else None
    results = [download_asset(asset, args.output_dir, force=args.force,
                              previous_manifest=old_manifest) for asset in ASSETS]
    manifest = {
        "manifest_version": "jupiter-sportsdataverse-pilot-download-1.0",
        "provider": "sportsdataverse_nba_stats",
        "season_ending_year": 2025,
        "attribution": "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0",
        "use_scope": "private_personal_research; upstream provider terms remain separate",
        "network_access_performed": True,
        "assets": results,
    }
    manifest_path = args.output_dir / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"manifest_path": str(manifest_path), "assets": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
