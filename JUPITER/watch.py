#!/usr/bin/env python3
"""The watcher of the ultimate intuition: one pass every five minutes, until the last game starts.

Usage, from a clone of the repository: python JUPITER/watch.py [early]
"early" also watches the next night while games are still being played.
Exit code 0: nothing left to watch for now. Exit code 3: time is up, start me again.

Passes stay in memory and go to the `data` branch every half-hour, and at once after the last
pass before the lock. The branch is read again before each push: other jobs write there too.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import collect  # noqa: E402
from jupiter import coach, ledger, markets, store, ultimate  # noqa: E402
from jupiter.facts import parse_time, season_of  # noqa: E402

EVERY, PUBLISH, LIFE = timedelta(minutes=5), timedelta(minutes=30), timedelta(hours=5, minutes=30)
LAST_CALL = timedelta(seconds=90)   # the last pass starts this long before the lock
PATIENCE = timedelta(minutes=45)    # wait for the end of a night when it is that close
KINDS = [kind for kind, (group, _) in markets.KINDS.items() if group == "player"]


def clock():
    return datetime.now(timezone.utc).replace(microsecond=0)


class Branch:
    """The data branch, in its own worktree."""

    def __init__(self, repository="."):
        self.repository, self.path = repository, Path(tempfile.mkdtemp()) / "store"
        self.git("fetch", "-q", "--depth", "1", "origin", "data")
        self.git("worktree", "add", "-q", "--detach", str(self.path), "FETCH_HEAD")
        self.folder = self.path / "data" / "jupiter"

    def git(self, *words, inside=False, check=True):
        return subprocess.run(["git", "-C", str(self.path if inside else self.repository), *words], check=check).returncode == 0

    def refresh(self):
        self.git("fetch", "-q", "--depth", "1", "origin", "data", inside=True)
        self.git("reset", "-q", "--hard", "FETCH_HEAD", inside=True)
        self.git("clean", "-qfd", inside=True)

    def push(self):
        self.git("add", "-A", "data", inside=True)
        if self.git("diff", "--cached", "--quiet", inside=True, check=False):
            return True
        self.git("commit", "-qm", "chore: JUPITER ultimate intuition", inside=True)
        return self.git("push", "-q", "origin", "HEAD:data", inside=True, check=False)


class Known:
    """What a pass needs from the branch: forecasts, experience, results."""

    def __init__(self, folder, now):
        season = season_of(now)
        checked = json.loads((folder / "quality.json").read_text(encoding="utf-8"))["generated_at"]
        self.fresh = now - parse_time(checked) <= coach.STALE  # COACH's own rule: no word on old results
        self.rows = ledger.load(folder)
        self.nights = ultimate.calendar(self.rows)
        self.players, self.teams = store.load(folder, "players", season), store.load(folder, "teams", season)
        self.learned = coach.experience(coach.settle(coach.load(folder), self.players, self.teams))


def publish(branch, pools, waiting, at, attempts=6):
    """Everything seen since the last push. Returns what is known now, or None when the push failed."""
    for attempt in range(attempts):
        try:
            branch.refresh()
            known = Known(branch.folder, at)
            written = ultimate.save(branch.folder, pools, waiting, at, ultimate.evening_nights(known.nights, at))
            told = ultimate.publish(branch.folder, known.nights, known.players, known.teams, clock())
            if branch.push():
                print("Published:", [(n["day"], n["slots"], len(n["picks"])) for n in told["live"]], written, "lines.", flush=True)
                return known
        except (OSError, subprocess.CalledProcessError) as error:
            print("Push problem:", error, flush=True)
        time.sleep(3 + 4 * attempt)
    return None


def pause(now, nights, early):
    """Seconds until the next pass; None when there is nothing to wait for."""
    watched = ultimate.open_nights(nights, now, early)
    if watched:
        last = min(ultimate.lock(nights[day]) for day in watched) - LAST_CALL
        step = EVERY.total_seconds() - now.timestamp() % EVERY.total_seconds()
        left = (last - now).total_seconds()
        return max(1.0, min(step, left)) if left > 0 else step
    if ultimate.evening_nights(nights, now):
        return EVERY.total_seconds() - now.timestamp() % EVERY.total_seconds()
    later = [now + timedelta(minutes=m) for m in range(5, int(PATIENCE.total_seconds() // 60) + 1, 5)]
    return next(((t - now).total_seconds() for t in later if ultimate.open_nights(nights, t, early)), None)


def main(early=False):
    started, branch = clock(), Branch()
    known, waiting, pools, at, published = Known(branch.folder, started), {}, {}, None, None
    while True:
        now = clock()
        watched = ultimate.open_nights(known.nights, now, early)
        active = watched or ultimate.evening_nights(known.nights, now)
        if active and not known.fresh:
            print("Results too old: no pass.", flush=True)
        elif active:
            prices = {}
            for kind in KINDS:
                try:
                    prices[kind] = markets.fetch(collect.download, kind)
                except (OSError, KeyError, TypeError, ValueError) as error:
                    print("Prices missing:", kind, str(error)[:120], flush=True)
            now = clock()
            if len(prices) == len(KINDS):  # Half a view would wrongly count picks as absent.
                items = ultimate.candidates(known.rows, prices, known.learned, now)
                fresh, lines = ultimate.look(items, known.nights, now, early)
                print(f"{now:%H:%M:%S}", {day: len(pool) for day, pool in fresh.items()} or "no price yet", len(items), "lines", flush=True)
                for day, rows in lines.items():
                    waiting.setdefault(day, []).extend(rows)
                    pools[day], at = fresh[day], now
        closing = any(ultimate.lock(known.nights[day]) - LAST_CALL <= now for day in watched)
        ending = clock() - started >= LIFE
        if (waiting and (closing or ending)) or published is None or clock() - published >= PUBLISH:
            again = publish(branch, pools, waiting, at or now)
            if again:
                known, waiting, pools, published = again, {}, {}, clock()
        if ending:
            return 3 if pause(clock(), known.nights, early) is not None else 0
        wait = pause(clock(), known.nights, early)
        if wait is None:
            if waiting:
                again = publish(branch, pools, waiting, at)
                if not again:
                    raise SystemExit("The last passes could not be published.")
            print("Nothing to watch for now.", flush=True)
            return 0
        time.sleep(wait)


if __name__ == "__main__":
    sys.exit(main("early" in sys.argv[1:]))
