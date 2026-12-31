#!/usr/bin/env bash
# Run a pipeline on the latest code and data, then publish to the `data` branch.
# Usage: publish_data.sh "commit message" engine/job.py [publish only if this data file changed]
set -euo pipefail
message=$1; job=$2; guard=${3:-}
store="$(mktemp -d)/store"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for attempt in 1 2 3 4 5 6; do
  git fetch origin main
  git reset --hard origin/main
  git fetch origin data
  git worktree add --detach "$store" FETCH_HEAD
  rm -rf data
  cp -r "$store/data" data
  python "$job"
  python scripts/validate_data.py
  if [ -n "$guard" ] && cmp -s "data/$guard" "$store/data/$guard"; then
    echo "No change in $guard; nothing to publish."; exit 0
  fi
  cp -r data/. "$store/data/"
  git -C "$store" add -A data
  if git -C "$store" diff --cached --quiet; then echo "No data changes."; exit 0; fi
  git -C "$store" commit -qm "$message"
  if git -C "$store" push origin HEAD:data; then exit 0; fi
  echo "Data branch moved (attempt $attempt); recomputing."
  git worktree remove --force "$store"
  sleep $((RANDOM % 10 + 3 * attempt))  # Jobs started together must not collide again and again.
done
echo "Could not publish data after 6 attempts."; exit 1
