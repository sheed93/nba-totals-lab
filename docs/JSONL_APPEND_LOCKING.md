# NEPTUNE JSONL append locking

## Local writers

`append_once` takes an exclusive POSIX `fcntl.flock` on the persistent
sidecar `<ledger>.lock`. The lock covers duplicate detection, append, flush,
and `fsync`. Do not delete a sidecar while a process may have it open: two
processes could otherwise lock different inodes. Runtime sidecars are ignored
by Git via `.gitignore`.

If `fcntl` is unavailable, the function fails closed with `RuntimeError`.
There is deliberately no unlocked fallback. Windows writers are unsupported
until a separately reviewed cross-platform locking primitive is implemented.
The lock is advisory: every writer must use this function and the same
filesystem path.

## Separate GitHub Actions runners

A filesystem lock cannot coordinate two hosted runners with separate filesystems.
The repository workflows therefore share the `neptune-quant-ledger`
concurrency group, do not cancel an active writer, and publish only from
`main`. Before publishing, a runner fetches and resets to the latest `main`,
recomputes from that state, and pushes normally. A rejected non-fast-forward
push causes a fresh fetch/reset/recompute retry. Never force-push generated
ledger data or publish a stale checkout over newer history.

## Regression proof

`tests/test_append_once_concurrency.py` contains:
- an eight-process race test requiring exactly one append;
- an explicit negative control that disables the lock and synchronizes all
  processes after they have read the same empty ledger, requiring duplicates
  to appear. This proves the test harness exposes the race without mutual
  exclusion;
- a sidecar-creation check.

Run with `python -m unittest tests.test_append_once_concurrency -v` or the
repository-wide `python -m unittest discover -s tests -v`.

## CI evidence contract

A successful workflow on `main` is not evidence that a pull request passed.
For PR validation, workflows must run on `pull_request` and the reported
`head_sha` must equal the PR's current head SHA. A cancelled run, a skipped
job, or a run against another SHA is not a passing validation. PR jobs must
not publish generated data; publishing remains restricted to `main`.

## Sidecar cleanup authority

Only a repository maintainer/operator may remove a `.jsonl.lock` sidecar, and
only during a controlled maintenance window. Before cleanup, disable or stop
all NEPTUNE scheduled/manual workflows and local writers, then verify that no
writer process remains active. Remove a sidecar only after every process that
could have opened it has exited. Never unlink a sidecar to clear a live lock:
a process holding the old inode and a new process opening a recreated path
could then hold different locks. Sidecars are persistent runtime coordination
files; routine operation does not require cleanup.
